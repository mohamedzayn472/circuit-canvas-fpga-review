"""Yosys-backed RTL elaboration, top-module resolution, and target synthesis."""

from __future__ import annotations

import json
import os
import re
import tempfile
from collections import deque
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import subprocess
import sys

from scripts.manifest_utils import find_yosys_binary_strict

METADATA_CELL_TYPES = frozenset({
    "$scopeinfo", "$print", "$check", "$assert", "$assume",
    "$cover", "$live", "$fair", "$initstate",
})

BUILTIN_VERILOG_PRIMITIVES = frozenset({
    "and", "nand", "or", "nor", "xor", "xnor", "not", "buf",
    "bufif0", "bufif1", "notif0", "notif1",
    "cmos", "nmos", "pmos", "rcmos", "rnmos", "rpmos",
    "tran", "rtran", "tranif0", "tranif1", "rtranif0", "rtranif1",
    "pullup", "pulldown",
})

TARGET_METADATA: Dict[str, Dict[str, str]] = {
    "asic": {
        "target_id": "asic",
        "target_label": "Generic ASIC",
        "device_family": "Technology-independent Yosys internal generic cell library (no Liberty .lib mapping)",
        "unit": "generic_yosys_cells",
        "unit_display": "generic synthesized cells",
        "synth_command": "synth -top <top>",
        "counting_rule": "Leaf hardware primitive cells summed from `stat -json` across reachable hierarchy (`$scopeinfo`, metadata cells, expanded user-module wrappers, and `(* blackbox *)` stubs excluded).",
    },
    "xilinx": {
        "target_id": "xilinx",
        "target_label": "Xilinx FPGA",
        "device_family": "Xilinx 7-Series (xc7)",
        "unit": "xilinx_xc7_cells",
        "unit_display": "Xilinx xc7 fabric cells",
        "synth_command": "synth_xilinx -flatten -noiopad -top <top>",
        "counting_rule": "Flattened Xilinx 7-Series fabric primitives (`LUT*`, `FD*`/`LD*`, `CARRY4`, `MUXF*`, `RAM*`/`SRL*`, `DSP48E1`) from `stat -json` (`-noiopad` omits automatic I/O pads; `$scopeinfo` and blackbox stubs excluded).",
    },
    "intel": {
        "target_id": "intel",
        "target_label": "Intel FPGA",
        "device_family": "Intel MAX 10 (fiftyfivenm)",
        "unit": "intel_max10_cells",
        "unit_display": "Intel MAX 10 fabric cells",
        "synth_command": "synth_intel -family max10 -top <top>",
        "counting_rule": "Intel MAX 10 fabric primitives (`fiftyfivenm_lcell_comb`, `dffeas`, `altsyncram`/`fiftyfivenm_ram_block`, `fiftyfivenm_mac_*`) from `stat -json` (`$scopeinfo` and blackbox stubs excluded).",
    },
}

_UNSUPPORTED_RE = re.compile(
    r"(not synthesizable|unsynthesizable|unsupported|real\s+type|cannot\s+synthesize|"
    r"system\s+task|fork|deassign|force\b|release\b|specify\b|event\s+control|"
    r"multiple\s+edge|async\s+reset\s+not\s+supported)",
    re.IGNORECASE,
)

_UNRESOLVED_RE = re.compile(
    r"Module\s+[`'\"]\\?([A-Za-z_][A-Za-z0-9_$]*)[`'\"]\s+referenced\s+in\s+module\s+[`'\"]\\?([A-Za-z_][A-Za-z0-9_$]*)[`'\"]\s+in\s+cell\s+[`'\"]\\?([^`'\"]+)[`'\"]\s+is\s+not\s+part\s+of\s+the\s+design",
    re.IGNORECASE,
)

_UNSUPPORTED_SOURCE_HINTS = (
    (re.compile(r"\b(?:force|release|deassign)\b"), "Procedural force/release/deassign statements are not synthesizable RTL."),
    (re.compile(r"\b(?:fork|join)\b"), "Parallel fork/join blocks are simulation-only constructs."),
    (re.compile(r"\b(?:real|realtime)\b"), "Floating-point real/realtime variables are not synthesizable RTL."),
    (re.compile(r"\bspecify\b"), "Timing specify blocks are not synthesizable RTL."),
    (re.compile(r"#\s*\d+"), "Explicit simulation time delays (#delay) are not synthesizable RTL."),
    (re.compile(r"\$(?:display|finish|stop|monitor|write|random|urandom)\b"), "Simulation system tasks are not synthesizable RTL."),
)


def _run_yosys_script(yosys_bin: str, script_path: Path, timeout: int = 120) -> Tuple[int, str, str]:
    env = os.environ.copy()
    # Keep ABC temporary paths free of spaces on older Linux builds.
    if sys.platform.startswith("linux"):
        env["TMPDIR"] = "."
    oss_bin = Path(yosys_bin).resolve().parent
    oss_lib = oss_bin.parent / "lib"
    extra_parts = [str(oss_bin)]
    if oss_lib.exists():
        extra_parts.append(str(oss_lib))
    sep = ";" if os.name == "nt" else ":"
    env["PATH"] = sep.join(extra_parts) + sep + env.get("PATH", "")

    try:
        res = subprocess.run(
            [str(Path(yosys_bin).absolute()), "-s", script_path.name],
            # Yosys 0.23 tee treats quotes literally. Keep output names relative to this isolated job.
            cwd=script_path.parent,
            capture_output=True,
            text=True,
            env=env,
            timeout=timeout,
            shell=False,
        )
        return res.returncode, res.stdout, res.stderr
    except subprocess.TimeoutExpired:
        return -2, "", f"Yosys synthesis timed out after {timeout}s."
    except OSError as exc:
        return -1, "", f"Failed to execute Yosys: {exc}"


def _sanitize_diagnostics(text: str, temp_paths: List[Path], display_name: str) -> str:
    cleaned = text
    for tp in temp_paths:
        s_native = str(tp)
        s_posix = tp.as_posix()
        s_dir_native = str(tp.parent)
        s_dir_posix = tp.parent.as_posix()
        cleaned = cleaned.replace(s_native, display_name).replace(s_posix, display_name)
        cleaned = cleaned.replace(s_dir_native, ".").replace(s_dir_posix, ".")
    # Trim verbose Yosys banner lines when returning concise errors
    lines = [ln for ln in cleaned.splitlines() if ln.strip()]
    err_lines = [ln for ln in lines if "ERROR:" in ln or "Parser error" in ln or display_name in ln]
    if err_lines:
        return "\n".join(err_lines[:6])
    return "\n".join(lines[-8:])


def _strip_comments_preserve_newlines(code: str) -> str:
    if code.startswith("\ufeff"):
        code = code[1:]
    code = re.sub(r"//[^\n]*", "", code)
    return re.sub(r"/\*.*?\*/", lambda m: "\n" * m.group(0).count("\n"), code, flags=re.DOTALL)


def _extract_module_blocks(code: str) -> Dict[str, str]:
    """Extract individual module ... endmodule blocks keyed by module name."""
    stripped = _strip_comments_preserve_newlines(code)
    blocks: Dict[str, str] = {}
    pattern = re.compile(
        r"\bmodule\s+([A-Za-z_][A-Za-z0-9_$]*)\b.*?\bendmodule\b",
        flags=re.DOTALL,
    )
    for match in pattern.finditer(stripped):
        name = match.group(1)
        blocks[name] = match.group(0).strip()
    return blocks


def _build_canonical_hierarchy_source(
    original_code: str,
    top_module: str,
    edges: Dict[str, List[str]],
) -> str:
    """Emit a deterministic, declaration-order-invariant Verilog source for reachable modules."""
    blocks = _extract_module_blocks(original_code)
    if top_module not in blocks:
        return _strip_comments_preserve_newlines(original_code).strip()

    visited: set[str] = set()
    queue = deque([top_module])
    reachable: List[str] = []
    while queue:
        cur = queue.popleft()
        if cur in visited or cur not in blocks:
            continue
        visited.add(cur)
        reachable.append(cur)
        for child in sorted(edges.get(cur, [])):
            if child not in visited:
                queue.append(child)

    descendants = sorted(m for m in reachable if m != top_module)
    ordered = [top_module, *descendants]
    return "\n\n".join(blocks[m] for m in ordered)


def _parse_stat_block(output: str) -> Tuple[int, Dict[str, int]]:
    stat_marker = "Printing statistics."
    idx = output.rfind(stat_marker)
    stat_text = output[idx:] if idx != -1 else output

    cell_count: Optional[int] = None
    standard_match = re.search(r"Number of cells:\s*(\d+)", stat_text)
    if standard_match:
        cell_count = int(standard_match.group(1))
    else:
        hier_match = re.search(
            r"=== design hierarchy ===.*?Count including submodules\.\s*\|\s*(\d+)",
            stat_text,
            re.DOTALL,
        )
        if hier_match:
            cell_count = int(hier_match.group(1))
        else:
            cells_match = re.search(r"^\s*(\d+)\s+cells\s*$", stat_text, re.MULTILINE)
            if cells_match:
                cell_count = int(cells_match.group(1))

    # Extract per-cell counts from the top module / hierarchy stat lines
    cell_types: Dict[str, int] = {}
    for line in stat_text.splitlines():
        line_s = line.strip()
        m = re.match(r"^(\d+)\s+(\S+)$", line_s)
        if not m:
            continue
        cnt, ctype = int(m.group(1)), m.group(2)
        if ctype in {"wires", "bits", "ports", "memories", "processes", "cells"} or ctype.startswith("wire") or ctype.startswith("public") or ctype.startswith("port") or ctype.startswith("memory"):
            continue
        cell_types[ctype] = cell_types.get(ctype, 0) + cnt

    if cell_count is None:
        cell_count = sum(cell_types.values())

    return cell_count, cell_types


def _summarize_stat_json(
    stats: Dict[str, Any],
    *,
    non_blackbox_user_modules: set[str] | None = None,
    blackbox_modules: set[str] | None = None,
) -> Dict[str, Any]:
    """Filter Yosys `stat -json` counts to leaf hardware primitives without double-counting."""
    design = stats.get("design", {}) or {}
    raw_by_type = design.get("num_cells_by_type", {}) or {}
    user_mods = non_blackbox_user_modules or set()
    bb_mods = blackbox_modules or set()

    hardware_types: Dict[str, int] = {}
    blackbox_cells: Dict[str, int] = {}
    unmapped_mem_cells: Dict[str, int] = {}
    excluded_metadata: Dict[str, int] = {}

    for raw_ctype, raw_cnt in raw_by_type.items():
        cnt = int(raw_cnt)
        if cnt <= 0:
            continue
        ctype = raw_ctype[1:] if raw_ctype.startswith("\\") else raw_ctype
        if ctype in METADATA_CELL_TYPES:
            excluded_metadata[ctype] = excluded_metadata.get(ctype, 0) + cnt
            continue
        if ctype in user_mods:
            excluded_metadata[f"submod:{ctype}"] = excluded_metadata.get(f"submod:{ctype}", 0) + cnt
            continue
        if ctype in bb_mods:
            blackbox_cells[ctype] = blackbox_cells.get(ctype, 0) + cnt
            continue
        if ctype.startswith("$mem"):
            unmapped_mem_cells[ctype] = unmapped_mem_cells.get(ctype, 0) + cnt
            continue
        hardware_types[ctype] = hardware_types.get(ctype, 0) + cnt

    return {
        "cell_count": sum(hardware_types.values()),
        "cell_types": hardware_types,
        "blackbox_cells": blackbox_cells,
        "blackbox_count": sum(blackbox_cells.values()),
        "unmapped_mem_cells": unmapped_mem_cells,
        "excluded_metadata": excluded_metadata,
        "retained_memories": int(design.get("num_memories", 0) or 0),
        "retained_memory_bits": int(design.get("num_memory_bits", 0) or 0),
    }


def _analyze_pre_abc_muxes(netlist_path: Path) -> Dict[str, int]:
    """Inspect pre-ABC JSON netlist to count variable-input vs constant-input $_MUX_ cells."""
    if not netlist_path.exists():
        return {"mux_dual_var": 0, "mux_const_branch": 0}
    try:
        data = json.loads(netlist_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"mux_dual_var": 0, "mux_const_branch": 0}

    mux_dual_var = 0
    mux_const_branch = 0
    for mod_data in (data.get("modules", {}) or {}).values():
        for cell in (mod_data.get("cells", {}) or {}).values():
            if cell.get("type") != "$_MUX_":
                continue
            conns = cell.get("connections", {}) or {}
            a_bits = conns.get("A", [])
            b_bits = conns.get("B", [])
            a_const = bool(a_bits) and all(isinstance(bit, str) for bit in a_bits)
            b_const = bool(b_bits) and all(isinstance(bit, str) for bit in b_bits)
            if a_const or b_const:
                mux_const_branch += 1
            else:
                mux_dual_var += 1
    return {"mux_dual_var": mux_dual_var, "mux_const_branch": mux_const_branch}


def _structural_breakdown(cell_types: Dict[str, int], mux_split: Dict[str, int]) -> Dict[str, int]:
    seq = sum(v for k, v in cell_types.items() if "DFF" in k.upper() or "DLATCH" in k.upper())
    mux_total = sum(v for k, v in cell_types.items() if "MUX" in k.upper())
    other_comb = max(0, sum(cell_types.values()) - seq - mux_total)
    return {
        "sequentialCells": int(seq),
        "muxDualVarCells": int(mux_split.get("mux_dual_var", 0)),
        "muxConstCells": int(mux_split.get("mux_const_branch", 0)),
        "logic2InCells": int(other_comb),
    }


def load_frozen_structural_alpha() -> float:
    """Read frozen structural mux_dual_var excess weight from active manifest if present."""
    manifest_path = Path(__file__).resolve().parent.parent / "results" / "manifest.json"
    if manifest_path.exists():
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            alpha = manifest.get("structural_estimator", {}).get("mux_dual_var_alpha", 0.0)
            if isinstance(alpha, (int, float)) and alpha >= 0.0:
                return float(alpha)
        except Exception:
            pass
    return 0.0


def estimate_generic_cells_before_abc(
    yosys_bin: str, source_path: Path, top_module: str, timeout: int
) -> Optional[int]:
    """Count leaf primitive cells after generic RTL lowering, before ABC mapping."""
    estimate_script = source_path.with_name("estimate_generic.ys")
    stats_path = source_path.with_name("estimate_generic.json")
    pass1_path = source_path.with_name("estimate_pass1.json")
    try:
        estimate_script.write_text(
            f'read_verilog -sv "{source_path.as_posix()}"\n'
            f'proc\n'
            f'write_json "{pass1_path.as_posix()}"\n'
            f'hierarchy -check -top {top_module}\n'
            f'synth -noabc -top {top_module}\n'
            f'tee -o {stats_path.name} stat -json\n',
            encoding="utf-8",
        )
        rc, _, _ = _run_yosys_script(yosys_bin, estimate_script, timeout=min(timeout, 15))
        if rc != 0 or not stats_path.exists():
            return None
        stats = json.loads(stats_path.read_text(encoding="utf-8"))
        user_mods: set[str] = set()
        bb_mods: set[str] = set()
        if pass1_path.exists():
            pass1 = json.loads(pass1_path.read_text(encoding="utf-8"))
            for mname, mdata in (pass1.get("modules", {}) or {}).items():
                if mname.startswith("$"):
                    continue
                attrs = mdata.get("attributes", {}) or {}
                is_bb = bool(attrs.get("blackbox")) and str(attrs.get("blackbox")) not in ("0", "00000000000000000000000000000000")
                (bb_mods if is_bb else user_mods).add(mname)
        summary = _summarize_stat_json(
            stats,
            non_blackbox_user_modules=user_mods,
            blackbox_modules=bb_mods,
        )
        return int(summary["cell_count"])
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _summarize_resources(target: str, cell_types: Dict[str, int]) -> Dict[str, int]:
    if target == "xilinx":
        luts = sum(v for k, v in cell_types.items() if k.upper().startswith("LUT"))
        ffs = sum(v for k, v in cell_types.items() if any(t in k.upper() for t in ("FDRE", "FDSE", "FDCE", "FDPE", "LDCE", "LDPE")))
        carry = sum(v for k, v in cell_types.items() if "CARRY" in k.upper())
        muxf = sum(v for k, v in cell_types.items() if "MUXF" in k.upper())
        lutram = sum(
            v for k, v in cell_types.items()
            if any(p in k.upper() for p in ("RAM32", "RAM64", "RAM128", "RAM256", "SRL16", "SRLC32"))
        )
        bram = sum(v for k, v in cell_types.items() if "RAMB" in k.upper())
        dsp = sum(v for k, v in cell_types.items() if "DSP" in k.upper())
        io_clk = sum(
            v for k, v in cell_types.items()
            if k.upper().startswith(("IBUF", "OBUF", "IOBUF", "BUFG"))
        )
        return {"luts": luts, "ffs": ffs, "carry4": carry, "muxf": muxf, "lutram": lutram, "bram": bram, "dsp": dsp, "io_clock": io_clk}

    if target == "intel":
        luts = sum(v for k, v in cell_types.items() if "LUT" in k.upper() or "LCELL" in k.upper())
        ffs = sum(v for k, v in cell_types.items() if "DFF" in k.upper() or "FF" in k.upper())
        ram = sum(v for k, v in cell_types.items() if "RAM" in k.upper() or "M9K" in k.upper())
        dsp = sum(v for k, v in cell_types.items() if "DSP" in k.upper() or "MULT" in k.upper())
        io_clk = sum(v for k, v in cell_types.items() if "_IO_" in k.upper() or "CLKCTRL" in k.upper())
        return {"luts": luts, "ffs": ffs, "ram_blocks": ram, "dsp": dsp, "io_clock": io_clk}

    # Generic ASIC primitives
    summary = {"and": 0, "nand": 0, "or": 0, "nor": 0, "xor": 0, "xnor": 0, "not": 0, "mux": 0, "dff": 0, "other": 0}
    for k, v in cell_types.items():
        ku = k.upper()
        if "XNOR" in ku:
            summary["xnor"] += v
        elif "XOR" in ku:
            summary["xor"] += v
        elif "NAND" in ku:
            summary["nand"] += v
        elif "ANDNOT" in ku or "$_AND_" in ku or ku == "AND":
            summary["and"] += v
        elif "NOR" in ku:
            summary["nor"] += v
        elif "ORNOT" in ku or "$_OR_" in ku or ku == "OR":
            summary["or"] += v
        elif "$_NOT_" in ku or ku == "NOT":
            summary["not"] += v
        elif "MUX" in ku:
            summary["mux"] += v
        elif "DFF" in ku or "SDFF" in ku or "ADFF" in ku or "DLATCH" in ku:
            summary["dff"] += v
        else:
            summary["other"] += v
    return summary


def elaborate_and_synthesize(
    code: str,
    *,
    target: str = "asic",
    requested_top: Optional[str] = None,
    display_name: str = "design.v",
    timeout: int = 120,
    estimate_structure: bool = False,
) -> Dict[str, Any]:
    """Compile, elaborate, resolve top module, and synthesize RTL through Yosys."""
    if target not in TARGET_METADATA:
        return {
            "ok": False,
            "error_code": "invalid_target",
            "error": f"Unsupported target '{target}'. Allowed targets: asic, xilinx, intel.",
        }

    normalized = code[1:] if code.startswith("\ufeff") else code
    stripped = _strip_comments_preserve_newlines(normalized).strip()
    if not stripped:
        return {
            "ok": False,
            "error_code": "invalid_rtl",
            "error": "Empty Verilog source (no module declarations after stripping comments/whitespace).",
        }

    for pattern, hint in _UNSUPPORTED_SOURCE_HINTS:
        if pattern.search(stripped):
            return {
                "ok": False,
                "error_code": "unsupported_construct",
                "error": hint,
            }

    yosys_bin = find_yosys_binary_strict()
    if not yosys_bin:
        return {
            "ok": False,
            "error_code": "unavailable_tooling",
            "error": "Yosys elaboration and synthesis tooling is unavailable in this environment.",
        }
    try:
        probe = subprocess.run([yosys_bin, "-V"], capture_output=True, text=True, timeout=10, shell=False)
        if probe.returncode != 0:
            return {
                "ok": False,
                "error_code": "unavailable_tooling",
                "error": "Yosys binary failed to start.",
            }
    except Exception as exc:
        return {
            "ok": False,
            "error_code": "unavailable_tooling",
            "error": f"Yosys binary could not be launched: {exc}",
        }

    with tempfile.TemporaryDirectory(prefix="aichd_elab_") as td:
        tmp = Path(td)
        src_path = tmp / "design.v"
        src_path.write_text(normalized, encoding="utf-8")
        modules_json = tmp / "modules.json"
        pass1_ys = tmp / "pass1.ys"
        pass1_ys.write_text(
            "\n".join([
                f'read_verilog -sv "{src_path.as_posix()}"',
                "proc",
                f'write_json "{modules_json.as_posix()}"',
                "",
            ]),
            encoding="utf-8",
        )

        rc1, out1, err1 = _run_yosys_script(yosys_bin, pass1_ys, timeout=timeout)
        combined1 = out1 + "\n" + err1
        if rc1 == -2:
            return {
                "ok": False,
                "error_code": "synthesis_timeout",
                "error": f"Yosys elaboration timed out after {timeout}s.",
                "diagnostics": {"elaboration": err1.strip()},
            }
        if rc1 != 0 or not modules_json.exists():
            diag = _sanitize_diagnostics(combined1, [src_path, pass1_ys, modules_json], display_name)
            diag_text = diag or ""
            is_syntax_err = bool(re.search(r"ERROR:\s*syntax error", diag_text, re.IGNORECASE))
            code_kind = "unsupported_construct" if (not is_syntax_err and _UNSUPPORTED_RE.search(diag_text)) else "invalid_rtl"
            return {
                "ok": False,
                "error_code": code_kind,
                "error": diag or "HDL compilation failed.",
                "diagnostics": {"elaboration": diag},
            }

        try:
            netlist = json.loads(modules_json.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            return {
                "ok": False,
                "error_code": "invalid_rtl",
                "error": f"Failed to parse elaborated module graph: {exc}",
            }

        raw_modules = netlist.get("modules", {})
        defined_modules = sorted(m for m in raw_modules.keys() if not m.startswith("$"))
        if not defined_modules:
            return {
                "ok": False,
                "error_code": "invalid_rtl",
                "error": "No synthesizable module declarations were found during elaboration.",
            }

        blackbox_modules: set[str] = set()
        for mname in defined_modules:
            attrs = raw_modules[mname].get("attributes", {}) or {}
            bb_val = attrs.get("blackbox")
            if bb_val is not None and str(bb_val) not in ("0", "00000000000000000000000000000000", ""):
                blackbox_modules.add(mname)
        non_blackbox_modules = set(defined_modules) - blackbox_modules

        defined_set = set(defined_modules)
        edges: Dict[str, List[str]] = {m: [] for m in defined_modules}
        instantiated_children: set[str] = set()
        for mod_name in defined_modules:
            cells = raw_modules[mod_name].get("cells", {}) or {}
            for cell_info in cells.values():
                ctype = str(cell_info.get("type", ""))
                if ctype in defined_set:
                    instantiated_children.add(ctype)
                    if ctype not in edges[mod_name]:
                        edges[mod_name].append(ctype)
                elif ctype.startswith("$paramod\\"):
                    # Extract base module name from $paramod\sub\...
                    parts = ctype.split("\\")
                    if len(parts) >= 2 and parts[1] in defined_set:
                        instantiated_children.add(parts[1])
                        if parts[1] not in edges[mod_name]:
                            edges[mod_name].append(parts[1])

        req_top = (requested_top or "").strip()
        if req_top:
            if req_top not in defined_set:
                return {
                    "ok": False,
                    "error_code": "invalid_rtl",
                    "error": f"Requested top module '{req_top}' was not found. Defined modules: {', '.join(defined_modules)}.",
                    "available_modules": defined_modules,
                }
            top_module = req_top
        else:
            candidate_pool = sorted(non_blackbox_modules) if non_blackbox_modules else defined_modules
            roots = sorted(m for m in candidate_pool if m not in instantiated_children)
            if len(candidate_pool) == 1:
                top_module = candidate_pool[0]
            elif len(roots) == 1:
                top_module = roots[0]
            else:
                candidates = roots if roots else candidate_pool
                return {
                    "ok": False,
                    "error_code": "ambiguous_top",
                    "error": (
                        f"Multiple plausible top modules found ({', '.join(candidates)}). "
                        "Select a top module explicitly and re-run."
                    ),
                    "candidate_tops": candidates,
                    "available_modules": defined_modules,
                }

        # Pass 2: hierarchy -check -top + (optional pre-ABC ASIC lowering) + target synthesis (`stat -json`)
        import time as _time

        target_info = TARGET_METADATA[target]
        synth_cmd = {
            "asic": f"synth -top {top_module}",
            "xilinx": f"synth_xilinx -flatten -noiopad -top {top_module}",
            "intel": f"synth_intel -family max10 -top {top_module}",
        }[target]

        pre_stat_path = tmp / "pre_stat.json"
        pre_net_path = tmp / "pre_net.json"
        if estimate_structure and target == "asic":
            pre_ys = tmp / "pre_abc.ys"
            pre_ys.write_text(
                "\n".join([
                    f'read_verilog -sv "{src_path.as_posix()}"',
                    f"hierarchy -check -top {top_module}",
                    f"synth -noabc -top {top_module}",
                    f'tee -q -o {pre_stat_path.name} stat -json',
                    f'write_json "{pre_net_path.as_posix()}"',
                    "",
                ]),
                encoding="utf-8",
            )
            _run_yosys_script(yosys_bin, pre_ys, timeout=timeout)

        post_stat_path = tmp / "post_stat.json"
        pass2_ys = tmp / "pass2.ys"
        ys_lines = [
            f'read_verilog -sv "{src_path.as_posix()}"',
            f"hierarchy -check -top {top_module}",
            synth_cmd,
            f'tee -q -o {post_stat_path.name} stat -json',
            "ltp",
            "",
        ]
        pass2_ys.write_text("\n".join(ys_lines), encoding="utf-8")

        t_synth0 = _time.perf_counter()
        rc2, out2, err2 = _run_yosys_script(yosys_bin, pass2_ys, timeout=timeout)
        combined2 = out2 + "\n" + err2
        logic_levels: Optional[int] = None

        if rc2 == -2:
            return {
                "ok": False,
                "error_code": "synthesis_timeout",
                "error": f"Yosys synthesis timed out after {timeout}s for '{top_module}' ({target_info['target_label']}).",
                "top_module": top_module,
                "available_modules": defined_modules,
                "diagnostics": {"synthesis": err2.strip()},
            }

        # If ltp failed (e.g. combinational loop) after stat succeeded, re-run without ltp.
        if rc2 != 0 and post_stat_path.exists() and "ltp" in combined2.lower():
            pass2_stat_ys = tmp / "pass2_stat.ys"
            ys_noltp = [
                f'read_verilog -sv "{src_path.as_posix()}"',
                f"hierarchy -check -top {top_module}",
                synth_cmd,
                f'tee -q -o {post_stat_path.name} stat -json',
                "",
            ]
            pass2_stat_ys.write_text("\n".join(ys_noltp), encoding="utf-8")
            rc2, out2, err2 = _run_yosys_script(yosys_bin, pass2_stat_ys, timeout=timeout)
            combined2 = out2 + "\n" + err2
        synth_elapsed_ms = round((_time.perf_counter() - t_synth0) * 1000.0, 2)

        if rc2 != 0 or not post_stat_path.exists():
            diag2 = _sanitize_diagnostics(combined2, [src_path, pass2_ys, post_stat_path, pre_stat_path, pre_net_path], display_name)
            unres = _UNRESOLVED_RE.search(combined2)
            if unres:
                missing_mod, parent_mod, inst_name = unres.group(1), unres.group(2), unres.group(3)
                return {
                    "ok": False,
                    "error_code": "unresolved_dependency",
                    "error": f"Unresolved module '{missing_mod}' instantiated as '{inst_name}' inside '{parent_mod}'.",
                    "top_module": top_module,
                    "available_modules": defined_modules,
                    "diagnostics": {"elaboration": diag2},
                }
            diag2_text = diag2 or ""
            is_syntax_err = bool(re.search(r"ERROR:\s*syntax error", diag2_text, re.IGNORECASE))
            code_kind = "unsupported_construct" if (not is_syntax_err and _UNSUPPORTED_RE.search(diag2_text)) else "invalid_rtl"
            return {
                "ok": False,
                "error_code": code_kind,
                "error": diag2 or f"Elaboration/synthesis failed for top module '{top_module}'.",
                "top_module": top_module,
                "available_modules": defined_modules,
                "diagnostics": {"synthesis": diag2},
            }

        post_stats_raw = json.loads(post_stat_path.read_text(encoding="utf-8"))
        post_summary = _summarize_stat_json(
            post_stats_raw,
            non_blackbox_user_modules=non_blackbox_modules,
            blackbox_modules=blackbox_modules,
        )
        cell_count = int(post_summary["cell_count"])
        cell_types = post_summary["cell_types"]
        resources = _summarize_resources(target, cell_types)

        pre_abc_cells: Optional[int] = None
        structural_payload: Dict[str, Any] = {
            "available": False,
            "estimated_cells": None,
            "raw_pre_abc_cells": None,
            "unit": None,
            "unit_display": None,
            "method": None,
            "breakdown": None,
            "runtime_ms": None,
            "reason": (
                f"Comparable pre-synthesis estimate unavailable for {target_info['target_label']}: "
                "estimators predict generic ASIC cells rather than target-specific FPGA LUT/FF/RAM/DSP primitives."
                if target != "asic"
                else "Pre-ABC structural estimate was not requested."
            ),
        }
        if estimate_structure and target == "asic" and pre_stat_path.exists():
            pre_stats_raw = json.loads(pre_stat_path.read_text(encoding="utf-8"))
            pre_summary = _summarize_stat_json(
                pre_stats_raw,
                non_blackbox_user_modules=non_blackbox_modules,
                blackbox_modules=blackbox_modules,
            )
            raw_pre = int(pre_summary["cell_count"])
            mux_split = _analyze_pre_abc_muxes(pre_net_path)
            alpha = load_frozen_structural_alpha()
            est_val = float(raw_pre) + alpha * float(mux_split["mux_dual_var"])
            pre_abc_cells = int(round(est_val))
            structural_payload = {
                "available": True,
                "estimated_cells": pre_abc_cells,
                "raw_estimate": round(est_val, 3),
                "raw_pre_abc_cells": raw_pre,
                "mux_dual_var_alpha": alpha,
                "unit": target_info["unit"],
                "unit_display": target_info["unit_display"],
                "method": (
                    "Yosys RTL lowering before ABC mapping (`synth -noabc`) + dual-var mux calibration"
                    if alpha > 0.0
                    else "Yosys RTL lowering before ABC mapping (`synth -noabc`)"
                ),
                "breakdown": _structural_breakdown(pre_summary["cell_types"], mux_split),
                "runtime_ms": round(synth_elapsed_ms / 2.0, 2),
                "reason": None,
            }

        ltp_match = re.search(r"Longest topological path in .*? \(length=(\d+)\):", combined2)
        if ltp_match:
            logic_levels = int(ltp_match.group(1))

        canonical_source = _build_canonical_hierarchy_source(normalized, top_module, edges)

        return {
            "ok": True,
            "top_module": top_module,
            "available_modules": defined_modules,
            "module_edges": edges,
            "canonical_source": canonical_source,
            "pre_abc_generic_cell_estimate": pre_abc_cells,
            "structural_estimate": structural_payload,
            "synthesis": {
                "target": target_info["target_id"],
                "target_label": target_info["target_label"],
                "device_family": target_info["device_family"],
                "unit": target_info["unit"],
                "unit_display": target_info["unit_display"],
                "yosys_version": probe.stdout.strip(),
                "flow": synth_cmd.rsplit(" -top ", 1)[0],
                "counting_rule": target_info["counting_rule"],
                "hierarchy_policy": "Reachable hierarchy leaf hardware primitives only (wrapper instances & $scopeinfo excluded)",
                "cell_count": cell_count,
                "logic_levels": logic_levels,
                "cell_types": cell_types,
                "resources": resources,
                "blackbox_cells": post_summary["blackbox_cells"],
                "blackbox_count": post_summary["blackbox_count"],
                "retained_memories": post_summary["retained_memories"],
                "retained_memory_bits": post_summary["retained_memory_bits"],
                "runtime_ms": synth_elapsed_ms,
            },
        }
