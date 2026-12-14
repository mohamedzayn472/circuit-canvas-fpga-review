"""Native Lattice ECP5 / Yosys build artifact discovery and strict parsing."""

from __future__ import annotations

import hashlib
import json
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .schema import (
    ECP5_RESOURCE_MAP,
    STAGE_LABELS,
    canonical_part_to_device_flag,
    normalize_git_sha,
    parse_ecp5_part_descriptor,
    sanitize_path_text,
)


class AmbiguousReportError(RuntimeError):
    """Raised when a build directory has multiple candidate PnR/synth reports without disambiguation."""


def _sha256_file(path: Path) -> Optional[str]:
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except Exception:
        return None


def _normalize_clock_name(raw_name: str) -> str:
    name = raw_name.strip()
    if name.startswith("$glbnet$"):
        name = name[len("$glbnet$") :]
    for suffix in ("$TRELLIS_IO_IN", "$TRELLIS_IO_OUT", "$O"):
        if name.endswith(suffix):
            name = name[: -len(suffix)]
    if name.startswith("\\"):
        name = name[1:]
    return name


def parse_lpf_clocks(lpf_paths: List[Path], anchor: Path, role_label: str) -> Dict[str, Any]:
    clocks: Dict[str, Dict[str, Any]] = {}
    fingerprints: List[str] = []
    source_files: List[str] = []
    errors: List[str] = []

    freq_re = re.compile(
        r'^\s*FREQUENCY\s+(?:PORT|NET)\s+"([^"]+)"\s+([0-9]+(?:\.[0-9]+)?)\s*(MHZ|KHZ|HZ)\s*;',
        re.IGNORECASE,
    )
    for lpf_path in sorted(lpf_paths):
        digest = _sha256_file(lpf_path)
        if digest:
            fingerprints.append(digest)
        rel = sanitize_path_text(str(lpf_path), anchor=anchor, label=role_label) or lpf_path.name
        source_files.append(rel)
        try:
            lines = lpf_path.read_text(encoding="utf-8", errors="replace").splitlines()
        except Exception as exc:
            errors.append(f"Unreadable LPF {rel}: {exc}")
            continue
        for idx, line in enumerate(lines, start=1):
            stripped = line.split("#", 1)[0].split("//", 1)[0].strip()
            if not stripped:
                continue
            m = freq_re.match(stripped)
            if not m:
                continue
            raw_clk = m.group(1)
            val = float(m.group(2))
            unit = m.group(3).upper()
            mhz = val if unit == "MHZ" else (val / 1000.0 if unit == "KHZ" else val / 1_000_000.0)
            norm = _normalize_clock_name(raw_clk)
            clocks[norm] = {
                "clock_name": norm,
                "raw_name": raw_clk,
                "target_mhz": mhz,
                "source_file": f"{rel}:{idx}",
            }

    combined_sha = (
        hashlib.sha256("|".join(fingerprints).encode("utf-8")).hexdigest() if fingerprints else None
    )
    return {
        "clocks": clocks,
        "constraints_sha256": combined_sha,
        "files": source_files,
        "errors": errors,
    }


def _find_candidate_files(build_dir: Path, patterns: List[str]) -> List[Path]:
    found: List[Path] = []
    for pat in patterns:
        for p in sorted(build_dir.glob(pat)):
            if p.is_file() and p not in found:
                found.append(p)
    return found


def _select_report_file(
    build_dir: Path,
    explicit_report: Optional[Path],
    top_module: Optional[str],
    role_label: str,
) -> Tuple[Optional[Path], List[str]]:
    notes: List[str] = []
    if explicit_report is not None:
        if not explicit_report.exists():
            raise FileNotFoundError(f"Explicit report path does not exist for {role_label}: {explicit_report}")
        return explicit_report, notes

    candidates = _find_candidate_files(
        build_dir,
        ["nextpnr_report.json", "*nextpnr*report*.json", "*_report.json"],
    )
    # Exclude yosys stat files from nextpnr report discovery
    candidates = [p for p in candidates if "yosys" not in p.name.lower() and "stat" not in p.name.lower()]
    if not candidates:
        return None, notes
    if len(candidates) == 1:
        return candidates[0], notes

    if top_module:
        top_matches = [p for p in candidates if top_module.lower() in p.name.lower()]
        if len(top_matches) == 1:
            notes.append(f"Selected report {top_matches[0].name} matching top module '{top_module}'.")
            return top_matches[0], notes

    names = ", ".join(p.name for p in candidates)
    raise AmbiguousReportError(
        f"Multiple candidate place-and-route report files found in '{role_label}' ({names}). "
        f"Pass explicit --{role_label}-report or --top to disambiguate."
    )


def _clean_yosys_mod_name(raw_name: str) -> str:
    clean = str(raw_name).lstrip("\\")
    m = re.match(r"^\$paramod\$[0-9a-fA-F]+\\(.+)$", clean)
    return m.group(1) if m else clean


def _extract_yosys_synth_info(stat_path: Optional[Path], yosys_log_path: Optional[Path], meta: Dict[str, Any]) -> Dict[str, Any]:
    yosys_version = meta.get("yosys_version")
    yosys_failed = False
    yosys_error = None
    hier_modules: Dict[str, Dict[str, int]] = {}
    flat_cells: Dict[str, int] = {}

    if yosys_log_path and yosys_log_path.exists():
        log_text = yosys_log_path.read_text(encoding="utf-8", errors="replace")
        for line in log_text.splitlines():
            if not yosys_version and line.strip().startswith("Yosys "):
                yosys_version = line.strip()
            if line.strip().startswith("ERROR:"):
                yosys_failed = True
                yosys_error = line.strip()

    if stat_path and stat_path.exists():
        try:
            data = json.loads(stat_path.read_text(encoding="utf-8"))
            design = data.get("design") or {}
            flat_raw = design.get("num_cells_by_type") or {}
            if isinstance(flat_raw, dict):
                flat_cells = {str(k): int(v) for k, v in flat_raw.items() if isinstance(v, (int, float))}
            mods = data.get("modules") or {}
            if isinstance(mods, dict):
                raw_names = [str(mname).lstrip("\\") for mname in mods.keys()]
                base_counts: Dict[str, int] = {}
                for rn in raw_names:
                    bn = _clean_yosys_mod_name(rn)
                    base_counts[bn] = base_counts.get(bn, 0) + 1
                for mname, mdata in mods.items():
                    rn = str(mname).lstrip("\\")
                    bn = _clean_yosys_mod_name(rn)
                    display_name = bn if base_counts.get(bn, 0) == 1 else rn
                    cells = (mdata or {}).get("num_cells_by_type") or {}
                    if isinstance(cells, dict):
                        hier_modules[display_name] = {
                            str(k).lstrip("\\"): int(v)
                            for k, v in cells.items()
                            if isinstance(v, (int, float))
                        }
        except Exception as exc:
            yosys_error = f"Corrupt Yosys stat JSON ({stat_path.name}): {exc}"

    return {
        "yosys_version": yosys_version,
        "yosys_failed": yosys_failed,
        "yosys_error": yosys_error,
        "hier_modules": hier_modules,
        "flat_cells": flat_cells,
    }


def _parse_nextpnr_log(log_path: Optional[Path]) -> Dict[str, Any]:
    version = None
    device_line = None
    pack_error = None
    route_failed = False
    max_delay_warnings: List[str] = []
    hold_violations: List[str] = []
    unconstrained_warnings: List[str] = []
    fmax_lines: Dict[str, float] = {}
    completed = False

    if not log_path or not log_path.exists():
        return {
            "nextpnr_version": None,
            "device_line": None,
            "pack_error": None,
            "route_failed": False,
            "completed": False,
            "max_delay_warnings": [],
            "hold_violations": [],
            "unconstrained_warnings": [],
            "fmax_lines": {},
        }

    text = log_path.read_text(encoding="utf-8", errors="replace")
    fmax_re = re.compile(r"Max frequency for clock '([^']+)':\s*([0-9]+(?:\.[0-9]+)?)\s*MHz", re.IGNORECASE)
    hold_re = re.compile(r"(hold\s+violation|min\s+delay.*fail)", re.IGNORECASE)
    for line in text.splitlines():
        s = line.strip()
        if not version and "nextpnr" in s.lower() and "version" in s.lower():
            version = s
        if not device_line and "Device:" in s:
            device_line = s
        if s.startswith("ERROR:"):
            pack_error = s
            route_failed = True
        if "Program finished normally" in s or "Routing.." in s:
            if "Program finished normally" in s:
                completed = True
        if "unconstrained" in s.lower() and "warning:" in s.lower():
            unconstrained_warnings.append(s)
        if hold_re.search(s):
            hold_violations.append(s)
        m = fmax_re.search(s)
        if m:
            fmax_lines[_normalize_clock_name(m.group(1))] = float(m.group(2))

    return {
        "nextpnr_version": version,
        "device_line": device_line,
        "pack_error": pack_error,
        "route_failed": route_failed,
        "completed": completed,
        "max_delay_warnings": max_delay_warnings,
        "hold_violations": hold_violations,
        "unconstrained_warnings": unconstrained_warnings,
        "fmax_lines": fmax_lines,
    }


def parse_build_artifact(
    target_path: str | Path,
    *,
    role_label: str = "build",
    explicit_report: Optional[str | Path] = None,
    top_module: Optional[str] = None,
) -> Dict[str, Any]:
    """Parse one FPGA build directory (or explicit report file) into normalized evidence."""
    path = Path(target_path)
    explicit_path = Path(explicit_report) if explicit_report else None

    if not path.exists():
        return {
            "role": role_label,
            "exists": False,
            "build_dir_label": role_label,
            "stage": "unknown",
            "stage_label": STAGE_LABELS["unknown"],
            "build_completed": False,
            "report_valid": False,
            "parse_errors": [f"Build path not found: {role_label}"],
            "warnings": [],
            "provenance": {},
            "device": parse_ecp5_part_descriptor("unknown"),
            "toolchain": {"tool": "yosys + nextpnr-ecp5"},
            "resources": {},
            "clocks": {},
            "lpf_clocks": {},
            "constraints_sha256": None,
            "unconstrained_warnings": [],
            "hold_violations": [],
            "hierarchy": {"available": False, "reason": "Build path missing", "modules": {}},
            "critical_paths": [],
            "provenance_files": [],
        }

    if path.is_file():
        build_dir = path.parent
        if explicit_path is None:
            explicit_path = path
    else:
        build_dir = path

    meta_path = build_dir / "build_meta.json"
    meta: Dict[str, Any] = {}
    parse_errors: List[str] = []
    warnings: List[str] = []
    provenance_files: List[str] = []

    if meta_path.exists():
        provenance_files.append(sanitize_path_text(str(meta_path), anchor=build_dir, label=role_label) or "build_meta.json")
        try:
            raw_meta = json.loads(meta_path.read_text(encoding="utf-8"))
            if isinstance(raw_meta, dict):
                meta = raw_meta
            else:
                parse_errors.append("build_meta.json is not a JSON object.")
        except Exception as exc:
            parse_errors.append(f"Corrupt build_meta.json: {exc}")

    sel_top = top_module or meta.get("top_module")
    report_path, select_notes = _select_report_file(build_dir, explicit_path, sel_top, role_label)
    warnings.extend(select_notes)

    # Locate ancillary logs & Yosys stats
    yosys_hier_path = next((p for p in [build_dir / "yosys_stat_hier.json"] if p.exists()), None)
    yosys_flat_path = next((p for p in [build_dir / "yosys_stat_flat.json", build_dir / "yosys_stat.json"] if p.exists()), None)
    yosys_log_path = next((p for p in [build_dir / "yosys.log"] if p.exists()), None)
    nextpnr_log_path = next((p for p in [build_dir / "nextpnr.log"] if p.exists()), None)
    lpf_paths = sorted(build_dir.glob("*.lpf"))
    config_files = sorted(build_dir.glob("*.config"))
    bit_files = sorted(build_dir.glob("*.bit"))

    for p in [report_path, yosys_hier_path, yosys_flat_path, yosys_log_path, nextpnr_log_path, *lpf_paths]:
        if p and p.exists():
            rel = sanitize_path_text(str(p), anchor=build_dir, label=role_label) or p.name
            if rel not in provenance_files:
                provenance_files.append(rel)

    yosys_hier_info = _extract_yosys_synth_info(yosys_hier_path, yosys_log_path, meta)
    yosys_flat_info = _extract_yosys_synth_info(yosys_flat_path, yosys_log_path, meta)
    pnr_log_info = _parse_nextpnr_log(nextpnr_log_path)
    lpf_info = parse_lpf_clocks(lpf_paths, anchor=build_dir, role_label=role_label)
    parse_errors.extend(lpf_info["errors"])

    raw_report: Optional[Dict[str, Any]] = None
    report_valid = False
    if report_path is not None:
        try:
            loaded = json.loads(report_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict) and ("utilization" in loaded or "fmax" in loaded):
                raw_report = loaded
                report_valid = True
            else:
                parse_errors.append(
                    f"Report JSON {report_path.name} missing required 'utilization' or 'fmax' sections (truncated or non-nextpnr JSON)."
                )
        except Exception as exc:
            parse_errors.append(f"Corrupt or truncated PnR report JSON ({report_path.name}): {exc}")

    # Determine part & device descriptor
    part_str = str(meta.get("device_part") or meta.get("part") or "unknown")
    if part_str == "unknown" and pnr_log_info.get("device_line"):
        m_dev = re.search(r"Device:\s*([A-Za-z0-9_-]+)", pnr_log_info["device_line"])
        if m_dev:
            part_str = m_dev.group(1)
    device_desc = parse_ecp5_part_descriptor(part_str)
    if meta.get("package"):
        device_desc["package"] = str(meta["package"]).upper()
    if meta.get("speed_grade"):
        device_desc["speed_grade"] = str(meta["speed_grade"])

    # Determine build completion & stage honestly
    if meta.get("failed_stage") == "synthesis" or yosys_flat_info["yosys_failed"]:
        stage = "failed_synthesis"
        build_completed = False
    elif report_valid and not pnr_log_info["route_failed"] and not parse_errors:
        if meta.get("bitstream_generated") or bit_files:
            stage = "bitstream_packed"
        else:
            stage = "placed_and_routed"
        build_completed = bool(meta.get("build_completed", True))
    elif (report_path is not None and not report_valid) or pnr_log_info["route_failed"] or meta.get("failed_stage") == "place_and_route":
        stage = "place_and_route_failed"
        build_completed = False
    elif (build_dir / "synth.json").exists() or yosys_flat_info["flat_cells"] or yosys_hier_info["hier_modules"]:
        stage = "synthesized_only"
        build_completed = False
    else:
        stage = "unknown"
        build_completed = False

    # Extract resources with STRICT missing-vs-zero semantics
    resources: Dict[str, Dict[str, Any]] = {}
    util_dict = (raw_report or {}).get("utilization")
    if isinstance(util_dict, dict) and report_valid:
        for res_id, res_spec in ECP5_RESOURCE_MAP.items():
            entry = util_dict.get(res_id)
            if isinstance(entry, dict) and entry.get("used") is not None and entry.get("available") is not None:
                used = int(entry["used"])
                avail = int(entry["available"])
                util_pct = (used * 100.0 / avail) if avail > 0 else None
                resources[res_id] = {
                    "resource_id": res_id,
                    "label": res_spec["label"],
                    "unit": res_spec["unit"],
                    "category": res_spec["category"],
                    "used": used,
                    "available": avail,
                    "utilization_pct": round(util_pct, 2) if util_pct is not None else None,
                    "report_section": f"nextpnr_report.utilization.{res_id}",
                    "present_in_report": True,
                }
            else:
                resources[res_id] = {
                    "resource_id": res_id,
                    "label": res_spec["label"],
                    "unit": res_spec["unit"],
                    "category": res_spec["category"],
                    "used": None,
                    "available": None,
                    "utilization_pct": None,
                    "report_section": f"nextpnr_report.utilization.{res_id} (absent)",
                    "present_in_report": False,
                }
        # Also retain any extra vendor resources reported dynamically
        for res_id, entry in util_dict.items():
            if res_id not in resources and isinstance(entry, dict) and entry.get("used") is not None:
                used = int(entry["used"])
                avail = int(entry["available"]) if entry.get("available") is not None else None
                resources[res_id] = {
                    "resource_id": res_id,
                    "label": res_id,
                    "unit": "units",
                    "category": "other",
                    "used": used,
                    "available": avail,
                    "utilization_pct": round(used * 100.0 / avail, 2) if (avail and avail > 0) else None,
                    "report_section": f"nextpnr_report.utilization.{res_id}",
                    "present_in_report": True,
                }

    # Extract per-clock routed timing
    clocks: Dict[str, Dict[str, Any]] = {}
    fmax_dict = (raw_report or {}).get("fmax")
    if isinstance(fmax_dict, dict) and report_valid:
        for raw_clk, clk_data in fmax_dict.items():
            if not isinstance(clk_data, dict):
                continue
            norm_clk = _normalize_clock_name(str(raw_clk))
            achieved = clk_data.get("achieved")
            constraint = clk_data.get("constraint")
            lpf_entry = lpf_info["clocks"].get(norm_clk)
            clocks[norm_clk] = {
                "clock_name": norm_clk,
                "raw_net_name": str(raw_clk),
                "achieved_mhz": float(achieved) if isinstance(achieved, (int, float)) else None,
                "report_constraint_mhz": float(constraint) if isinstance(constraint, (int, float)) else None,
                "lpf_constraint_mhz": lpf_entry["target_mhz"] if lpf_entry else None,
                "lpf_source": lpf_entry["source_file"] if lpf_entry else None,
                "report_section": f"nextpnr_report.fmax.{raw_clk}",
                "stage": stage,
            }

    # Sanitized critical paths summary
    critical_paths: List[Dict[str, Any]] = []
    raw_cps = (raw_report or {}).get("critical_paths")
    if isinstance(raw_cps, list):
        for idx, cp in enumerate(raw_cps[:5]):
            if not isinstance(cp, dict):
                continue
            hops = cp.get("path") if isinstance(cp.get("path"), list) else []
            total_delay = sum(
                float(h.get("delay", 0.0)) for h in hops if isinstance(h, dict) and isinstance(h.get("delay"), (int, float))
            )
            src_hints: List[str] = []
            for h in hops:
                if isinstance(h, dict) and isinstance(h.get("sources"), list):
                    for s in h["sources"][:2]:
                        clean_src = sanitize_path_text(str(s), anchor=build_dir, label=role_label)
                        if clean_src and clean_src not in src_hints:
                            src_hints.append(clean_src)
            critical_paths.append({
                "index": idx,
                "from_domain": _normalize_clock_name(str(cp.get("from", "unknown"))),
                "to_domain": _normalize_clock_name(str(cp.get("to", "unknown"))),
                "hop_count": len(hops),
                "total_delay_ns": round(total_delay, 3),
                "source_locations": src_hints[:6],
            })

    # Pre-flatten hierarchy stats
    hier_modules = yosys_hier_info["hier_modules"]
    if hier_modules:
        hierarchy = {
            "available": True,
            "source_stage": "yosys synth_ecp5 -noflatten (pre-flatten cell breakdown)",
            "attribution_note": (
                "Measured per-module after technology mapping prior to flattening. "
                "Cross-boundary optimization and slice packing in nextpnr-ecp5 can shift final LUT/FF totals slightly relative to pre-flatten counts."
            ),
            "modules": hier_modules,
        }
    else:
        hierarchy = {
            "available": False,
            "source_stage": "unavailable (flattened netlist only)",
            "attribution_note": (
                "Pre-flatten hierarchy stats (yosys_stat_hier.json) were not present in this build directory; "
                "nextpnr-ecp5 routes a flattened JSON netlist so exact post-route per-submodule breakdown is unavailable."
            ),
            "modules": {},
        }

    # Toolchain summary
    yosys_ver = meta.get("yosys_version") or yosys_flat_info.get("yosys_version") or yosys_hier_info.get("yosys_version")
    nextpnr_ver = meta.get("nextpnr_version") or pnr_log_info.get("nextpnr_version")
    elapsed_sec = meta.get("elapsed_seconds")

    verified_git_sha = normalize_git_sha(meta.get("git_commit_sha"))
    revision_label = str(meta.get("revision_label") or meta.get("revision") or "unrecorded")
    dirty_inputs = meta.get("git_dirty_inputs")

    provenance = {
        "has_storage": meta.get("has_storage"),
        "frontend": meta.get("frontend"),
        "target_id": meta.get("target_id"),
        "build_spec_sha256": meta.get("build_spec_sha256"),
        "revision": meta.get("revision") or meta.get("git_sha") or "unrecorded",
        "git_commit_sha": verified_git_sha,
        "revision_label": revision_label,
        "git_dirty_inputs": dirty_inputs if isinstance(dirty_inputs, bool) else None,
        "git_branch": meta.get("git_branch"),
        "top_module": sel_top or "unrecorded",
        "parameters": meta.get("parameters") if isinstance(meta.get("parameters"), dict) else {},
        "source_digest": meta.get("source_digest") or "unrecorded",
        "constraints_sha256": lpf_info["constraints_sha256"] or meta.get("constraints_sha256"),
        "flow_strategy": meta.get("flow_strategy") or "yosys synth_ecp5 + nextpnr-ecp5",
        "placement_seed": meta.get("seed"),
        "timing_allow_fail_flag": meta.get("timing_allow_fail", None),
        "elapsed_seconds": float(elapsed_sec) if isinstance(elapsed_sec, (int, float)) else None,
        "build_timestamp_utc": meta.get("timestamp_utc"),
        "bitstream_file": sanitize_path_text(str(bit_files[0]), anchor=build_dir, label=role_label) if bit_files else None,
        "config_file": sanitize_path_text(str(config_files[0]), anchor=build_dir, label=role_label) if config_files else None,
        "synth_cells_flat": yosys_flat_info["flat_cells"],
    }

    if pnr_log_info["hold_violations"]:
        parse_errors.append("Hold timing violation reported in nextpnr.log: " + pnr_log_info["hold_violations"][0])

    return {
        "role": role_label,
        "exists": True,
        "build_dir_label": sanitize_path_text(build_dir.name, anchor=build_dir.parent, label=build_dir.name) or build_dir.name,
        "stage": stage,
        "stage_label": STAGE_LABELS.get(stage, stage),
        "build_completed": build_completed,
        "report_valid": report_valid,
        "parse_errors": parse_errors,
        "warnings": warnings,
        "provenance": provenance,
        "device": device_desc,
        "toolchain": {
            "tool": "yosys + nextpnr-ecp5",
            "yosys_version": yosys_ver or "unknown",
            "nextpnr_version": nextpnr_ver or "unknown",
            "ecppack_version": meta.get("ecppack_version") or "unknown",
            "ecp5_flag": canonical_part_to_device_flag(device_desc["base_device"]),
        },
        "resources": resources,
        "clocks": clocks,
        "lpf_clocks": lpf_info["clocks"],
        "constraints_sha256": provenance["constraints_sha256"],
        "unconstrained_warnings": pnr_log_info["unconstrained_warnings"],
        "hold_violations": pnr_log_info["hold_violations"],
        "critical_paths": critical_paths,
        "hierarchy": hierarchy,
        "provenance_files": provenance_files,
    }
