"""
Label Collector - Collects ground truth generic cell counts from RTL files.
In 'auto' mode, prefers real Yosys synthesis whenever Yosys is available,
never silently substituting heuristic generator counts.
"""
import argparse
import json
import logging
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Dict, List

import pandas as pd

sys.path.append(str(Path(__file__).parent.parent))

from scripts.yosys_synthesis import YosysSynthesizer

logging.basicConfig(level=logging.INFO, format='[%(levelname)s] %(asctime)s - %(message)s')
logger = logging.getLogger(__name__)


class LabelCollector:
    """Collects gate/cell count labels from RTL files.

    Priority order in auto mode:
      1. Real Yosys synthesis (`read_verilog -sv; synth -top <mod>; stat`)
      2. Regex fallback (only when Yosys is unavailable or method='regex')
    """

    def __init__(
        self,
        rtl_dir: Path,
        output_dir: Path,
        method: str = 'auto',
        config_path: Path = None,
        output_file: Path = None,
    ):
        self.rtl_dir = Path(rtl_dir).resolve()
        self.output_dir = Path(output_dir).resolve()
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.method = method
        if output_file:
            out_p = Path(output_file)
            self.output_file = out_p.resolve() if out_p.is_absolute() else (self.output_dir / out_p.name).resolve()
        else:
            self.output_file = (self.output_dir / ('labels_yosys.csv' if method == 'yosys' else 'labels.csv')).resolve()
        self.output_file.parent.mkdir(parents=True, exist_ok=True)
        self.synthesis_dir = self.output_dir / 'synthesis'
        try:
            self.synthesizer = YosysSynthesizer(synthesis_dir=self.synthesis_dir, timeout=300)
            yosys_ok = self.synthesizer.yosys_available
        except RuntimeError:
            self.synthesizer = None
            yosys_ok = False

        self.use_yosys = (method == 'yosys') or (method == 'auto' and yosys_ok)
        if method == 'yosys' and not yosys_ok:
            raise RuntimeError("Yosys synthesis was requested, but Yosys is unavailable.")
        if method == 'regex':
            self.use_yosys = False

        if self.use_yosys:
            logger.info('Using real Yosys synthesis (`synth -top <module>; stat`) for label collection')
        else:
            logger.info('Using regex-based gate counting for label collection (Yosys unavailable or regex requested)')

    def _count_gates(self, rtl_content: str) -> dict:
        gates = {'and': 0, 'or': 0, 'xor': 0, 'not': 0, 'nand': 0, 'nor': 0}
        assign_pattern = r'assign\s+\w+\s*=\s*([^;]+);'
        assigns = re.findall(assign_pattern, rtl_content)
        for expr in assigns:
            expr = expr.strip()
            nand_matches = re.findall(r'~\(&\s*[^)]+\)', expr)
            gates['nand'] += len(nand_matches)
            expr = re.sub(r'~\(&\s*[^)]+\)', '', expr)
            nor_matches = re.findall(r'~\(\|\s*[^)]+\)', expr)
            gates['nor'] += len(nor_matches)
            expr = re.sub(r'~\(\|\s*[^)]+\)', '', expr)
            gates['not'] += len(re.findall(r'~(?![&|])', expr))
            gates['and'] += len(re.findall(r'&', expr))
            gates['or'] += len(re.findall(r'\|', expr))
            gates['xor'] += len(re.findall(r'\^', expr))
        gates['total'] = sum(gates.values())
        return gates

    def _labels_from_regex(self, content: str) -> dict:
        gate_counts = self._count_gates(content)
        return {
            'gate_count': gate_counts['total'],
            'and_gates': gate_counts['and'],
            'or_gates': gate_counts['or'],
            'xor_gates': gate_counts['xor'],
            'not_gates': gate_counts['not'],
            'nand_gates': gate_counts['nand'],
            'nor_gates': gate_counts['nor'],
            'label_source': 'regex',
        }

    def _batch_synthesize_yosys(self, rtl_files: List[Path], batch_size: int = 25) -> Dict[Path, dict]:
        """Run Yosys in batches using `design -reset` and `stat -json` for fast deterministic synthesis."""
        yosys_bin = YosysSynthesizer.get_yosys_binary()
        results: Dict[Path, dict] = {}
        parser = self.synthesizer
        metadata_types = {"$scopeinfo", "$print", "$check", "$assert", "$assume", "$cover", "$live", "$fair", "$initstate"}

        for start in range(0, len(rtl_files), batch_size):
            chunk = rtl_files[start:start + batch_size]
            with tempfile.TemporaryDirectory(prefix="aichd_lbl_batch_") as td:
                td_p = Path(td)
                ys_lines: List[str] = []
                for idx, rf in enumerate(chunk):
                    mod_name = rf.stem
                    jpath = td_p / f"stat_{idx}.json"
                    ys_lines.append("design -reset")
                    ys_lines.append(f'read_verilog -sv "{rf.resolve().as_posix()}"')
                    ys_lines.append(f"synth -top {mod_name}")
                    ys_lines.append(f'tee -q -o "{jpath.as_posix()}" stat -json')
                ys_path = td_p / "batch.ys"
                ys_path.write_text("\n".join(ys_lines) + "\n", encoding="utf-8")
                res = subprocess.run(
                    [yosys_bin, "-s", str(ys_path)],
                    capture_output=True,
                    text=True,
                    timeout=300,
                    shell=False,
                )
                if res.returncode == 0:
                    for idx, rf in enumerate(chunk):
                        jpath = td_p / f"stat_{idx}.json"
                        if jpath.exists():
                            data = json.loads(jpath.read_text(encoding="utf-8"))
                            by_type = (data.get("design", {}) or {}).get("num_cells_by_type", {}) or {}
                            hw_types = {k: int(v) for k, v in by_type.items() if k not in metadata_types and int(v) > 0}
                            total_cells = sum(hw_types.values())
                            from scripts.yosys_synthesis import YOSYS_GATE_MAP
                            gates = {k: 0 for k in YOSYS_GATE_MAP}
                            for ctype, cnt in hw_types.items():
                                for gkey, pats in YOSYS_GATE_MAP.items():
                                    if any(p in ctype for p in pats):
                                        gates[gkey] += cnt
                            results[rf] = {
                                'gate_count': total_cells,
                                'and_gates': gates['and'],
                                'or_gates': gates['or'],
                                'xor_gates': gates['xor'],
                                'not_gates': gates['not'],
                                'nand_gates': gates['nand'],
                                'nor_gates': gates['nor'],
                                'total_cells': total_cells,
                                'label_source': 'yosys',
                            }
                # Fallback per file in chunk if batch hit an issue
                for rf in chunk:
                    if rf not in results:
                        single = parser.run_synthesis(rf)
                        if single.get('synthesis_status') != 'success':
                            raise RuntimeError(f"Yosys synthesis failed for {rf.name}: {single.get('error')}")
                        single['label_source'] = 'yosys'
                        results[rf] = single
        return results

    def collect_labels(self):
        """Collect labels from all RTL files in rtl_dir."""
        rtl_files = sorted(self.rtl_dir.glob('*.v'))
        logger.info(f'Found {len(rtl_files)} RTL files')

        yosys_map: Dict[Path, dict] = {}
        if self.use_yosys and rtl_files:
            yosys_map = self._batch_synthesize_yosys(rtl_files)

        labels = []
        source_counts = {'yosys': 0, 'regex': 0}

        for rtl_file in rtl_files:
            clean_stem = rtl_file.stem.replace('rtl_module_', '')
            try:
                module_id = int(clean_stem)
            except ValueError:
                module_id = clean_stem

            if self.use_yosys:
                gate_labels = yosys_map[rtl_file]
            else:
                gate_labels = self._labels_from_regex(rtl_file.read_text(encoding='utf-8-sig'))

            source_counts[gate_labels['label_source']] += 1
            labels.append({
                'module_id': module_id,
                'gate_count': int(gate_labels['gate_count']),
                'and_gates': int(gate_labels['and_gates']),
                'or_gates': int(gate_labels['or_gates']),
                'xor_gates': int(gate_labels['xor_gates']),
                'not_gates': int(gate_labels['not_gates']),
                'nand_gates': int(gate_labels['nand_gates']),
                'nor_gates': int(gate_labels['nor_gates']),
            })

        df = pd.DataFrame(labels)
        if 'module_id' in df.columns and pd.api.types.is_numeric_dtype(df['module_id']):
            df = df.sort_values('module_id').reset_index(drop=True)

        df.to_csv(str(self.output_file), index=False)
        logger.info(f'Labels saved to {self.output_file} ({len(df)} rows)')

        metadata = {
            'method_requested': self.method,
            'yosys_available': bool(self.synthesizer and self.synthesizer.yosys_available),
            'label_unit': 'generic_yosys_cells' if self.use_yosys else 'regex_gate_ops',
            'label_sources': source_counts,
            'total_modules': len(df),
        }
        metadata_path = self.output_file.parent / (self.output_file.stem + '_metadata.json')
        metadata_path.write_text(json.dumps(metadata, indent=2), encoding='utf-8')
        return df


def main():
    parser = argparse.ArgumentParser(description='Collect gate/cell count labels')
    parser.add_argument('--input', type=str, required=True, help='Input RTL directory')
    parser.add_argument('--output', type=str, default='data/labels', help='Output directory')
    parser.add_argument('--method', type=str, default='auto', choices=['auto', 'yosys', 'regex'])
    parser.add_argument('--use-yosys', action='store_true', help='Force Yosys synthesis for label collection')
    parser.add_argument('--output-file', type=str, default=None, help='Specific CSV output filepath')
    parser.add_argument('--config', type=str, default='config/config.yaml', help='Config file')
    args = parser.parse_args()

    method = 'yosys' if args.use_yosys else args.method
    collector = LabelCollector(
        args.input,
        args.output,
        method=method,
        output_file=Path(args.output_file) if args.output_file else None,
    )
    collector.collect_labels()


if __name__ == '__main__':
    main()
