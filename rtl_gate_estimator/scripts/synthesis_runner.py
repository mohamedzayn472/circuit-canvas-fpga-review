"""
Synthesis runner module for RTL Code Optimization Pipeline.
Provides an abstract interface for running synthesis to extract PPA metrics.
"""
import logging
import re
import uuid
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, Dict

from scripts.utils import CommandExecutor
from scripts.yosys_synthesis import YosysSynthesizer

logger = logging.getLogger(__name__)


class SynthesisRunner(ABC):
    @abstractmethod
    def run_synthesis(self, verilog_file: str, top_module: str = "", target: str = "asic") -> Dict[str, Any]:
        pass


class YosysRunner(SynthesisRunner):
    def __init__(self, work_dir: str = "temp/synth"):
        self.work_dir = Path(work_dir)
        self.work_dir.mkdir(parents=True, exist_ok=True)
        try:
            self.yosys_bin = YosysSynthesizer.get_yosys_binary()
        except RuntimeError as e:
            self.yosys_bin = None
            logger.error(f"Yosys not found: {e}")

    def run_synthesis(self, verilog_file: str, top_module: str = "", target: str = "asic") -> Dict[str, Any]:
        if not self.yosys_bin:
            return {"error": "Yosys not available in environment."}

        verilog_path = Path(verilog_file).resolve()
        if not top_module:
            top_module = verilog_path.stem

        uid = uuid.uuid4().hex[:8]
        bom_free_path = None
        yosys_input_path = verilog_path
        try:
            source_bytes = verilog_path.read_bytes()
            if source_bytes.startswith(b'\xef\xbb\xbf'):
                bom_free_path = self.work_dir / f"source_{top_module}_{uid}.v"
                bom_free_path.write_bytes(source_bytes[3:])
                yosys_input_path = bom_free_path
        except OSError as exc:
            return {"error": f"Unable to prepare RTL for synthesis: {exc}"}

        synth_cmd = {
            "xilinx": f"synth_xilinx -flatten -noiopad -top {top_module}",
            "intel": f"synth_intel -family max10 -top {top_module}",
        }.get(target, f"synth -top {top_module}")

        script_path = self.work_dir / f"synth_{top_module}_{uid}.ys"
        with open(script_path, "w", encoding="utf-8") as f:
            f.write(f'read_verilog -sv "{str(yosys_input_path).replace(chr(92), "/")}"\n')
            f.write(f'hierarchy -check -top {top_module}\n')
            f.write(f'{synth_cmd}\n')
            f.write('stat\n')
            f.write('ltp\n')

        cmd = f'"{self.yosys_bin}" -s "{script_path}"'
        returncode, stdout, stderr = CommandExecutor.run_command(cmd, timeout=300)

        for temporary_path in (script_path, bom_free_path):
            try:
                if temporary_path and temporary_path.exists():
                    temporary_path.unlink()
            except OSError:
                pass
        output = stdout + "\n" + stderr

        if returncode != 0:
            logger.warning(f"Yosys synthesis failed for {top_module}: {stderr}")
            return {"error": f"Synthesis failed: {stderr.strip()}"}

        cell_count = self._parse_stat(output)
        logic_levels = self._parse_ltp(output)

        return {
            "area": {"cell_count": cell_count},
            "timing": {"logic_levels": logic_levels},
            "power": {},
            "raw_log": output,
        }

    def build_optimized_candidate(self, verilog_file: str, top_module: str = "") -> Dict[str, Any]:
        """Create a generic Yosys-derived Verilog candidate for supported RTL."""
        if not self.yosys_bin:
            return {"error": "Yosys not available in environment."}

        verilog_path = Path(verilog_file).resolve()
        top_module = top_module or verilog_path.stem
        uid = uuid.uuid4().hex[:8]
        script_path = self.work_dir / f"candidate_{top_module}_{uid}.ys"
        output_path = self.work_dir / f"candidate_{top_module}_{uid}.v"
        bom_free_path = None
        yosys_input_path = verilog_path

        try:
            source_bytes = verilog_path.read_bytes()
            if source_bytes.startswith(b"\xef\xbb\xbf"):
                bom_free_path = self.work_dir / f"candidate_source_{top_module}_{uid}.v"
                bom_free_path.write_bytes(source_bytes[3:])
                yosys_input_path = bom_free_path

            with open(script_path, "w", encoding="utf-8") as script:
                source = str(yosys_input_path).replace(chr(92), "/")
                candidate = str(output_path).replace(chr(92), "/")
                script.write(f'read_verilog -sv "{source}"\n')
                script.write(f'hierarchy -check -top {top_module}\n')
                script.write('proc; opt; memory; opt; flatten; opt\n')
                script.write('techmap; opt; abc; opt_clean\n')
                script.write(f'write_verilog -noattr "{candidate}"\n')

            command = f'"{self.yosys_bin}" -s "{script_path}"'
            returncode, stdout, stderr = CommandExecutor.run_command(command, timeout=300)
            raw_log = stdout + "\n" + stderr
            if returncode != 0 or not output_path.exists():
                output_path.unlink(missing_ok=True)
                return {"error": f"Generic Yosys rewrite failed: {stderr.strip() or 'no candidate was written'}", "raw_log": raw_log}

            optimized_code = output_path.read_text(encoding="utf-8")
            if not optimized_code.strip():
                output_path.unlink(missing_ok=True)
                return {"error": "Generic Yosys rewrite produced an empty candidate.", "raw_log": raw_log}

            return {"optimized_code": optimized_code, "path": str(output_path), "raw_log": raw_log}
        except OSError as exc:
            output_path.unlink(missing_ok=True)
            return {"error": f"Unable to build generic Yosys candidate: {exc}"}
        finally:
            for temporary_path in (script_path, bom_free_path):
                try:
                    if temporary_path and temporary_path.exists():
                        temporary_path.unlink()
                except OSError:
                    pass

    def _parse_stat(self, text: str) -> int:
        stat_marker = 'Printing statistics.'
        stat_section_start = text.rfind(stat_marker)
        stat_text = text[stat_section_start:] if stat_section_start != -1 else text

        standard_match = re.search(r'Number of cells:\s*(\d+)', stat_text)
        if standard_match:
            return int(standard_match.group(1))

        hier_match = re.search(
            r'=== design hierarchy ===.*?Count including submodules\.\s*\|\s*(\d+)',
            stat_text,
            re.DOTALL,
        )
        if hier_match:
            return int(hier_match.group(1))

        cells_match = re.search(r'^\s*(\d+)\s+cells\s*$', stat_text, re.MULTILINE)
        if cells_match:
            return int(cells_match.group(1))

        return 0

    def _parse_ltp(self, text: str) -> int:
        match = re.search(r'Longest topological path in .*? \(length=(\d+)\):', text)
        if match:
            return int(match.group(1))
        return 0


def get_synthesis_runner(runner_type: str = "yosys", work_dir: str = "temp/synth") -> SynthesisRunner:
    if runner_type.lower() == "yosys":
        return YosysRunner(work_dir)
    raise ValueError(f"Unknown synthesis runner: {runner_type}")
