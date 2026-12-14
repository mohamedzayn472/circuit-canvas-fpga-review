"""Deterministic FPGA revision comparison and engineering policy evaluation engine."""

from __future__ import annotations

import json
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import yaml

from .parser import AmbiguousReportError, parse_build_artifact
from .schema import (
    CONFIG_SCHEMA_VERSION,
    ECP5_RESOURCES,
    REVIEW_SCHEMA_VERSION,
    STAGE_ORDER,
    normalize_git_sha,
    normalize_sha256,
    parse_ecp5_part_descriptor,
)


def load_project_config(config_path: str | Path) -> Dict[str, Any]:
    path = Path(config_path)
    if not path.exists():
        raise FileNotFoundError(f"Project configuration file not found: {config_path}")
    text = path.read_text(encoding="utf-8")
    data = json.loads(text) if path.suffix.lower() == ".json" else yaml.safe_load(text)
    if not isinstance(data, dict):
        raise ValueError(f"Project configuration must be a mapping/object: {config_path}")
    return data


def _calc_delta(base_val: Optional[float | int], cand_val: Optional[float | int], comparable: bool) -> Dict[str, Any]:
    if not comparable:
        return {"delta_abs": None, "delta_pct": None, "display": "Not comparable", "zero_baseline": False}
    if base_val is None or cand_val is None:
        return {"delta_abs": None, "delta_pct": None, "display": "Unavailable", "zero_baseline": False}
    b = float(base_val)
    c = float(cand_val)
    if not (math.isfinite(b) and math.isfinite(c)):
        return {"delta_abs": None, "delta_pct": None, "display": "Unavailable", "zero_baseline": False}
    diff = c - b
    if isinstance(base_val, int) and isinstance(cand_val, int):
        diff_out: float | int = int(cand_val - base_val)
        signed = f"{diff_out:+d}" if diff_out != 0 else "0"
    else:
        diff_out = round(diff, 3)
        signed = f"{diff_out:+.3f}" if diff_out != 0 else "0"
    if b == 0.0:
        if c == 0.0:
            return {"delta_abs": 0, "delta_pct": None, "display": "0 (0 baseline)", "zero_baseline": True}
        return {
            "delta_abs": diff_out,
            "delta_pct": None,
            "display": f"{signed} (baseline 0; % undefined)",
            "zero_baseline": True,
        }
    pct = round((diff / b) * 100.0, 2)
    return {
        "delta_abs": diff_out,
        "delta_pct": pct,
        "display": f"{signed} ({pct:+.1f}%)",
        "zero_baseline": False,
    }


def _check_device_match(expected_part: str, actual: Dict[str, Any], expected_pkg: Optional[str] = None, expected_speed: Optional[str] = None) -> Tuple[bool, str]:
    exp_desc = parse_ecp5_part_descriptor(expected_part)
    exp_base = exp_desc["base_device"]
    act_base = (actual.get("base_device") or "unknown").upper()
    if act_base in ("", "UNKNOWN") or exp_base in ("", "UNKNOWN"):
        return False, f"Actual device unknown ('{actual.get('part')}') vs target '{expected_part}'."
    if act_base != exp_base:
        return False, f"Device mismatch: built for '{actual.get('part')}' ({act_base}), project requires '{expected_part}' ({exp_base})."
    eff_pkg = (expected_pkg or exp_desc.get("package") or "").upper()
    act_pkg = (actual.get("package") or "").upper()
    if eff_pkg and act_pkg and eff_pkg != act_pkg:
        return False, f"Package mismatch: built for '{act_pkg}', project requires '{eff_pkg}'."
    eff_spd = str(expected_speed or exp_desc.get("speed_grade") or "")
    act_spd = str(actual.get("speed_grade") or "")
    if eff_spd and act_spd and eff_spd != act_spd:
        return False, f"Speed grade mismatch: built for speed -{act_spd}, project requires -{eff_spd}."
    return True, "Device matches project target."


def _compare_hierarchy(base_hier: Dict[str, Any], cand_hier: Dict[str, Any]) -> Dict[str, Any]:
    if not base_hier.get("available") or not cand_hier.get("available"):
        return {
            "available": False,
            "note": cand_hier.get("attribution_note") or base_hier.get("attribution_note") or "Pre-flatten hierarchy stats unavailable.",
            "modules": [],
        }
    base_mods = base_hier.get("modules") or {}
    cand_mods = cand_hier.get("modules") or {}
    all_mods = sorted(set(base_mods.keys()) | set(cand_mods.keys()))
    rows: List[Dict[str, Any]] = []
    for mod in all_mods:
        b_cells = base_mods.get(mod) or {}
        c_cells = cand_mods.get(mod) or {}
        # Separate LUT4 / TRELLIS_FF / DP16KD / MULT18X18D — never combine them!
        lut_b = b_cells.get("LUT4", 0)
        lut_c = c_cells.get("LUT4", 0)
        ff_b = b_cells.get("TRELLIS_FF", 0)
        ff_c = c_cells.get("TRELLIS_FF", 0)
        ebr_b = b_cells.get("DP16KD", 0)
        ebr_c = c_cells.get("DP16KD", 0)
        dsp_b = b_cells.get("MULT18X18D", 0)
        dsp_c = c_cells.get("MULT18X18D", 0)
        ccu_b = b_cells.get("CCU2C", 0)
        ccu_c = c_cells.get("CCU2C", 0)
        rows.append({
            "module": mod,
            "in_base": mod in base_mods,
            "in_candidate": mod in cand_mods,
            "lut4_base": lut_b if mod in base_mods else None,
            "lut4_candidate": lut_c if mod in cand_mods else None,
            "lut4_delta": (lut_c - lut_b) if (mod in base_mods and mod in cand_mods) else None,
            "ff_base": ff_b if mod in base_mods else None,
            "ff_candidate": ff_c if mod in cand_mods else None,
            "ff_delta": (ff_c - ff_b) if (mod in base_mods and mod in cand_mods) else None,
            "dp16kd_base": ebr_b if mod in base_mods else None,
            "dp16kd_candidate": ebr_c if mod in cand_mods else None,
            "dp16kd_delta": (ebr_c - ebr_b) if (mod in base_mods and mod in cand_mods) else None,
            "dsp_base": dsp_b if mod in base_mods else None,
            "dsp_candidate": dsp_c if mod in cand_mods else None,
            "ccu2c_base": ccu_b if mod in base_mods else None,
            "ccu2c_candidate": ccu_c if mod in cand_mods else None,
        })
    return {
        "available": True,
        "note": cand_hier.get("attribution_note"),
        "modules": rows,
    }


def _verify_side_revision(
    side: str,
    obj: Dict[str, Any],
    expected_sha: Optional[str],
    other_expected_sha: Optional[str] = None,
    other_recorded_sha: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """Verify recorded Git commit SHA strictly for one build side when expected_sha is requested."""
    if expected_sha is None:
        return None

    side_upper = side.upper()
    side_cap = side.capitalize()
    check_id = f"revision_provenance:{side}"

    norm_expected = normalize_git_sha(expected_sha)
    if norm_expected is None:
        return {
            "id": check_id,
            "category": "provenance",
            "status": "INCOMPLETE",
            "code": f"INVALID_EXPECTED_{side_upper}_COMMIT",
            "message": (
                f"Expected {side} commit '{expected_sha}' is missing, blank, or not a valid full Git commit SHA "
                f"(40/64 hex characters required)."
            ),
        }

    if not obj.get("exists"):
        return {
            "id": check_id,
            "category": "provenance",
            "status": "INCOMPLETE",
            "code": f"MISSING_{side_upper}_ARTIFACT",
            "message": f"Missing revision-matched {side} FPGA build artifact for required commit '{norm_expected}'.",
        }

    prov = obj.get("provenance") or {}
    rec_sha = normalize_git_sha(prov.get("git_commit_sha"))
    rec_label = prov.get("revision_label") or prov.get("revision") or "unrecorded"

    if rec_sha is None:
        return {
            "id": check_id,
            "category": "provenance",
            "status": "INCOMPLETE",
            "code": f"MISSING_OR_INVALID_{side_upper}_COMMIT",
            "message": (
                f"{side_cap} build artifact lacks a valid full git_commit_sha (artifact label: '{rec_label}'); "
                f"cannot verify required {side} commit '{norm_expected}'."
            ),
        }

    if rec_sha != norm_expected:
        norm_other_exp = normalize_git_sha(other_expected_sha)
        swap_hint = ""
        if (norm_other_exp and rec_sha == norm_other_exp) or (other_recorded_sha and other_recorded_sha == norm_expected):
            swap_hint = " Artifacts appear swapped between baseline and candidate revisions."
        return {
            "id": check_id,
            "category": "provenance",
            "status": "INCOMPLETE",
            "code": f"MISMATCHED_{side_upper}_COMMIT",
            "message": (
                f"{side_cap} build artifact was built from commit '{rec_sha}', "
                f"which does not match required {side} commit '{norm_expected}'.{swap_hint}"
            ),
        }

    dirty_inputs = prov.get("git_dirty_inputs")
    if dirty_inputs is not False:
        dirty = dirty_inputs is True
        return {
            "id": check_id,
            "category": "provenance",
            "status": "INCOMPLETE",
            "code": f"DIRTY_{side_upper}_SOURCE_TREE" if dirty else f"UNKNOWN_{side_upper}_SOURCE_TREE_STATUS",
            "message": (
                f"{side_cap} build artifact records uncommitted RTL/constraint edits on top of commit '{norm_expected}'."
                if dirty else
                f"{side_cap} build artifact lacks explicit clean-input evidence (git_dirty_inputs: false) for commit '{norm_expected}'."
            ),
        }

    return {
        "id": check_id,
        "category": "provenance",
        "status": "PASS",
        "code": f"VERIFIED_{side_upper}_COMMIT",
        "message": f"{side_cap} artifact verified against exact commit '{norm_expected}'.",
    }


def _verify_side_target_binding(
    side: str,
    obj: Dict[str, Any],
    norm_expected_tid: Optional[str],
) -> Optional[Dict[str, Any]]:
    """Require an existing build artifact to record the exact expected target_id."""
    if not obj.get("exists"):
        return None
    side_upper = side.upper()
    side_cap = side.capitalize()
    check_id = f"target_binding:{side}"
    if norm_expected_tid is None:
        return {
            "id": check_id,
            "category": "provenance",
            "status": "INCOMPLETE",
            "code": "INVALID_EXPECTED_TARGET_ID",
            "message": "Expected target_id supplied to review is empty or invalid.",
        }
    raw_tid = (obj.get("provenance") or {}).get("target_id")
    rec_tid = raw_tid.strip() if isinstance(raw_tid, str) else ""
    if not rec_tid:
        return {
            "id": check_id,
            "category": "provenance",
            "status": "INCOMPLETE",
            "code": f"MISSING_{side_upper}_TARGET_ID",
            "message": f"{side_cap} build artifact is missing required target_id (expected '{norm_expected_tid}').",
        }
    if rec_tid != norm_expected_tid:
        return {
            "id": check_id,
            "category": "provenance",
            "status": "INCOMPLETE",
            "code": f"MISMATCHED_{side_upper}_TARGET_ID",
            "message": f"{side_cap} artifact target_id '{rec_tid}' does not match expected target '{norm_expected_tid}'.",
        }
    return {
        "id": check_id,
        "category": "provenance",
        "status": "PASS",
        "code": f"VERIFIED_{side_upper}_TARGET_ID",
        "message": f"{side_cap} artifact target_id matches '{norm_expected_tid}'.",
    }


def _verify_side_build_spec(
    side: str,
    obj: Dict[str, Any],
    expected_spec_raw: Optional[str],
) -> Tuple[Optional[Dict[str, Any]], Optional[str], bool]:
    """Validate recorded build_spec_sha256 for one side and compare against an expected digest if given."""
    side_upper = side.upper()
    side_cap = side.capitalize()
    check_id = f"build_spec_provenance:{side}"

    norm_expected: Optional[str] = None
    if expected_spec_raw is not None:
        norm_expected = normalize_sha256(expected_spec_raw)
        if norm_expected is None:
            return (
                {
                    "id": check_id,
                    "category": "provenance",
                    "status": "INCOMPLETE",
                    "code": f"INVALID_EXPECTED_{side_upper}_BUILD_SPEC_SHA256",
                    "message": f"Expected {side} build_spec_sha256 is empty or not a valid 64-char hex SHA-256 digest.",
                },
                None,
                False,
            )

    if not obj.get("exists"):
        return None, norm_expected, False

    raw_spec = (obj.get("provenance") or {}).get("build_spec_sha256")
    if raw_spec is None or (isinstance(raw_spec, str) and not raw_spec.strip()):
        return (
            {
                "id": check_id,
                "category": "provenance",
                "status": "INCOMPLETE",
                "code": f"MISSING_{side_upper}_BUILD_SPEC_SHA256",
                "message": f"{side_cap} build artifact is missing required build_spec_sha256 digest.",
            },
            norm_expected,
            False,
        )

    rec_spec = normalize_sha256(raw_spec)
    if rec_spec is None:
        return (
            {
                "id": check_id,
                "category": "provenance",
                "status": "INCOMPLETE",
                "code": f"MALFORMED_{side_upper}_BUILD_SPEC_SHA256",
                "message": f"{side_cap} artifact build_spec_sha256 '{raw_spec}' is not a valid 64-char hex SHA-256 digest.",
            },
            norm_expected,
            False,
        )

    if norm_expected is not None:
        if rec_spec != norm_expected:
            return (
                {
                    "id": check_id,
                    "category": "provenance",
                    "status": "INCOMPLETE",
                    "code": f"MISMATCHED_{side_upper}_BUILD_SPEC_SHA256",
                    "message": (
                        f"{side_cap} artifact build_spec_sha256 '{rec_spec[:12]}' does not match "
                        f"expected trusted digest '{norm_expected[:12]}'."
                    ),
                },
                norm_expected,
                False,
            )
        return (
            {
                "id": check_id,
                "category": "provenance",
                "status": "PASS",
                "code": f"VERIFIED_{side_upper}_BUILD_SPEC_SHA256",
                "message": f"{side_cap} build_spec_sha256 verified ('{rec_spec[:12]}').",
            },
            norm_expected,
            True,
        )

    return None, norm_expected, False


def compare_builds(
    base_path: str | Path,
    candidate_path: str | Path,
    config: Dict[str, Any],
    *,
    base_report: Optional[str | Path] = None,
    candidate_report: Optional[str | Path] = None,
    top_module: Optional[str] = None,
    expected_base_git_sha: Optional[str] = None,
    expected_candidate_git_sha: Optional[str] = None,
    expected_target_id: Optional[str] = None,
    expected_build_spec_sha256: Optional[str] = None,
    expected_base_build_spec_sha256: Optional[str] = None,
    expected_candidate_build_spec_sha256: Optional[str] = None,
    policy_sha256: Optional[str] = None,
    policy_modified_in_pr: Optional[bool] = None,
    config_name: str = "project_config.yaml",
    execution_mode: str = "enforcing",
    is_demo_example: bool = False,
    evidence_errors: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    """Run deterministic FPGA engineering review comparing candidate build against baseline build."""
    try:
        base = parse_build_artifact(base_path, role_label="base", explicit_report=base_report, top_module=top_module)
        cand = parse_build_artifact(candidate_path, role_label="candidate", explicit_report=candidate_report, top_module=top_module)
    except AmbiguousReportError as exc:
        return _build_fatal_incomplete_review(str(exc), config=config, config_name=config_name, execution_mode=execution_mode, is_demo_example=is_demo_example)
    except FileNotFoundError as exc:
        return _build_fatal_incomplete_review(str(exc), config=config, config_name=config_name, execution_mode=execution_mode, is_demo_example=is_demo_example)

    proj_dev = config.get("device") or {}
    target_part = str(proj_dev.get("part") or "unknown")
    target_pkg = proj_dev.get("package")
    target_speed = proj_dev.get("speed_grade")
    required_stage = str(config.get("required_stage") or "placed_and_routed")
    req_stage_rank = STAGE_ORDER.get(required_stage, 4)

    policy = config.get("comparability") or {}
    require_same_tool = bool(policy.get("require_same_tool_version", True))
    allow_param_change = bool(policy.get("allow_parameter_changes", True))
    allow_constraint_change = bool(policy.get("allow_constraint_changes", False))

    info_cfg = config.get("info_thresholds") or {}
    lut_warn_pct = float(info_cfg.get("resource_increase_pct", 10.0))
    fmax_drop_warn_pct = float(info_cfg.get("fmax_drop_pct", 5.0))
    near_margin_pct = float(info_cfg.get("near_timing_margin_pct", 5.0))

    checks: List[Dict[str, Any]] = []
    advisories: List[Dict[str, str]] = []
    comparability_issues: List[str] = []

    # 1. Exact Git commit provenance verification (applied independently per side)
    base_rec_sha = normalize_git_sha(base["provenance"].get("git_commit_sha"))
    cand_rec_sha = normalize_git_sha(cand["provenance"].get("git_commit_sha"))

    base_rev_chk = _verify_side_revision(
        "base", base, expected_base_git_sha, expected_candidate_git_sha, cand_rec_sha
    )
    if base_rev_chk is not None:
        checks.append(base_rev_chk)

    cand_rev_chk = _verify_side_revision(
        "candidate", cand, expected_candidate_git_sha, expected_base_git_sha, base_rec_sha
    )
    if cand_rev_chk is not None:
        checks.append(cand_rev_chk)

    if expected_target_id is not None:
        norm_tid = expected_target_id.strip() if isinstance(expected_target_id, str) and expected_target_id.strip() else None
        for side_lbl, obj in (("base", base), ("candidate", cand)):
            tid_chk = _verify_side_target_binding(side_lbl, obj, norm_tid)
            if tid_chk is not None:
                checks.append(tid_chk)

    enforce_build_spec = (
        expected_target_id is not None
        or expected_build_spec_sha256 is not None
        or expected_base_build_spec_sha256 is not None
        or expected_candidate_build_spec_sha256 is not None
    )
    eff_exp_base_spec = (
        expected_base_build_spec_sha256 if expected_base_build_spec_sha256 is not None else expected_build_spec_sha256
    )
    eff_exp_cand_spec = (
        expected_candidate_build_spec_sha256 if expected_candidate_build_spec_sha256 is not None else expected_build_spec_sha256
    )
    norm_exp_base_spec: Optional[str] = None
    norm_exp_cand_spec: Optional[str] = None
    build_spec_changed = False

    if enforce_build_spec:
        b_spec_chk, norm_exp_base_spec, b_spec_ok = _verify_side_build_spec("base", base, eff_exp_base_spec)
        if b_spec_chk is not None:
            checks.append(b_spec_chk)
        c_spec_chk, norm_exp_cand_spec, c_spec_ok = _verify_side_build_spec("candidate", cand, eff_exp_cand_spec)
        if c_spec_chk is not None:
            checks.append(c_spec_chk)

        base_rec_spec = normalize_sha256((base.get("provenance") or {}).get("build_spec_sha256"))
        cand_rec_spec = normalize_sha256((cand.get("provenance") or {}).get("build_spec_sha256"))
        if base.get("exists") and cand.get("exists") and base_rec_spec is not None and cand_rec_spec is not None:
            if base_rec_spec != cand_rec_spec:
                explicit_distinct_ok = bool(
                    expected_base_build_spec_sha256 is not None
                    and expected_candidate_build_spec_sha256 is not None
                    and norm_exp_base_spec is not None
                    and norm_exp_cand_spec is not None
                    and b_spec_ok
                    and c_spec_ok
                )
                if explicit_distinct_ok:
                    build_spec_changed = True
                    advisories.append({
                        "severity": "WARNING",
                        "code": "BUILD_SPEC_CHANGED_EXPECTED",
                        "message": (
                            f"Approved build specifications differ across revisions: "
                            f"base '{base_rec_spec[:12]}' -> candidate '{cand_rec_spec[:12]}'."
                        ),
                    })
                else:
                    checks.append({
                        "id": "build_spec_provenance:consistency",
                        "category": "provenance",
                        "status": "INCOMPLETE",
                        "code": "MISMATCHED_BUILD_SPEC_SHA256_ACROSS_REVISIONS",
                        "message": (
                            f"Base build_spec_sha256 '{base_rec_spec[:12]}' differs from candidate '{cand_rec_spec[:12]}' "
                            "without explicit approved expected digests for both sides."
                        ),
                    })
            elif norm_exp_base_spec is None and norm_exp_cand_spec is None:
                checks.append({
                    "id": "build_spec_provenance:consistency",
                    "category": "provenance",
                    "status": "PASS",
                    "code": "MATCHING_BUILD_SPEC_SHA256",
                    "message": f"Baseline and candidate build_spec_sha256 match ('{base_rec_spec[:12]}').",
                })

    # Recheck the native constraints even on an extracted local evidence bundle.
    # A recorded LPF alone does not prove that the router applied a clock target.
    if config.get("strict_routed_domains") is True:
        required = config.get("clocks") or {}
        for side, build in (("base", base), ("candidate", cand)):
            if not build["build_completed"]:
                continue
            observed = build["clocks"]
            problems = []
            if set(observed) != set(required):
                problems.append(f"expected {', '.join(required) or 'no clocks'}, "
                                f"observed {', '.join(observed) or 'no register-to-register paths'}")
            for name in sorted(observed.keys() & required.keys()):
                if (observed[name].get("report_constraint_mhz") or 0) + 0.001 < required[name]["target_mhz"]:
                    problems.append(f"{name} was routed with a weaker constraint than requested")
            if problems:
                checks.append({"id":f"domain_coverage:{side}", "category":"timing",
                               "status":"INCOMPLETE", "code":"UNVERIFIED_CLOCKS",
                               "message":f"{side}: " + ". ".join(problems) + ". Check clock names and paths."})
        if base["provenance"].get("frontend") != cand["provenance"].get("frontend"):
            comparability_issues.append("The revisions used different frontends. Select one frontend for both builds.")

    for key, message in (evidence_errors or {}).items():
        checks.append({
            "id": f"ci_evidence:{key}",
            "category": "provenance",
            "status": "INCOMPLETE",
            "code": f"INVALID_{key.upper()}",
            "message": message,
        })

    if policy_modified_in_pr is True:
        advisories.append({
            "severity": "WARNING",
            "code": "POLICY_MODIFIED_IN_PR",
            "message": f"Review policy file '{Path(config_name).name}' was modified in this PR; verify any budget or clock target changes intentionally.",
        })

    if is_demo_example:
        review_mode = "example_demo"
        advisories.append({
            "severity": "NOTICE",
            "code": "EXAMPLE_DEMO_ARTIFACTS",
            "message": "Bundled streaming_daq example demonstration only. Not revision-verified pull-request evidence.",
        })
    elif expected_base_git_sha is not None and expected_candidate_git_sha is not None:
        review_mode = "revision_verified"
    elif expected_base_git_sha is not None or expected_candidate_git_sha is not None:
        review_mode = "partial_revision_check"
    else:
        review_mode = "local_unverified"
        advisories.append({
            "severity": "NOTICE",
            "code": "UNVERIFIED_REVISION_IDENTITY",
            "message": "Local directory comparison ran without commit SHA verification. Revision identity is unverified; do not treat as a revision-verified PR verdict.",
        })

    provenance_bad = any(
        c["status"] != "PASS"
        for c in checks
        if str(c.get("id", "")).startswith(("ci_evidence:", "revision_provenance:", "target_binding:", "build_spec_provenance:"))
    )
    revision_verified = bool(
        expected_base_git_sha is not None
        and expected_candidate_git_sha is not None
        and base_rev_chk is not None
        and base_rev_chk["status"] == "PASS"
        and cand_rev_chk is not None
        and cand_rev_chk["status"] == "PASS"
        and not provenance_bad
    )

    # 2. Build completion, JSON validity, and stage checks
    for side, obj in (("base", base), ("candidate", cand)):
        if not obj["exists"] or obj["parse_errors"] or not obj["build_completed"] or STAGE_ORDER.get(obj["stage"], 0) < req_stage_rank:
            reasons = list(obj["parse_errors"])
            if not obj["exists"]:
                reasons.append(f"{side} build directory not found.")
            elif not obj["build_completed"] or STAGE_ORDER.get(obj["stage"], 0) < req_stage_rank:
                reasons.append(
                    f"{side} build is at stage '{obj['stage_label']}' (completed={obj['build_completed']}), "
                    f"below required stage '{required_stage}'."
                )
            checks.append({
                "id": f"build_readiness:{side}",
                "category": "build",
                "status": "INCOMPLETE",
                "code": "INCOMPLETE_BUILD_EVIDENCE",
                "message": " ".join(reasons),
            })
        else:
            checks.append({
                "id": f"build_readiness:{side}",
                "category": "build",
                "status": "PASS",
                "code": "BUILD_READY",
                "message": f"{side.capitalize()} build completed at stage '{obj['stage_label']}'.",
            })

    # 3. Device verification against project config
    cand_dev_ok, cand_dev_msg = _check_device_match(target_part, cand["device"], target_pkg, target_speed)
    if cand["exists"] and cand["stage"] != "unknown":
        cand_dev_unknown = (cand["device"].get("base_device") or "unknown").lower() == "unknown"
        if cand_dev_unknown and not cand["build_completed"]:
            checks.append({
                "id": "device_target:candidate",
                "category": "device",
                "status": "INCOMPLETE",
                "code": "DEVICE_UNKNOWN",
                "message": cand_dev_msg,
            })
        else:
            checks.append({
                "id": "device_target:candidate",
                "category": "device",
                "status": "PASS" if cand_dev_ok else "FAIL",
                "code": "DEVICE_MATCH" if cand_dev_ok else "WRONG_DEVICE_TARGET",
                "message": cand_dev_msg,
            })
    base_cand_same_dev = (
        base["device"].get("base_device") == cand["device"].get("base_device")
        and (not base["device"].get("package") or not cand["device"].get("package") or base["device"].get("package") == cand["device"].get("package"))
        and (not base["device"].get("speed_grade") or not cand["device"].get("speed_grade") or base["device"].get("speed_grade") == cand["device"].get("speed_grade"))
    )
    if base["exists"] and cand["exists"] and not base_cand_same_dev:
        comparability_issues.append(
            f"Device/package/speed mismatch between base ({base['device'].get('part')}) and candidate ({cand['device'].get('part')})."
        )

    # 4. Top module, parameter, tool version, constraint & seed comparability checks
    base_top = base["provenance"].get("top_module")
    cand_top = cand["provenance"].get("top_module")
    if base_top != "unrecorded" and cand_top != "unrecorded" and base_top != cand_top:
        comparability_issues.append(f"Top module changed from '{base_top}' to '{cand_top}'.")

    if base["provenance"].get("parameters") != cand["provenance"].get("parameters"):
        msg = (
            f"RTL parameter override changed from {base['provenance'].get('parameters')} "
            f"to {cand['provenance'].get('parameters')}."
        )
        if allow_param_change:
            advisories.append({"severity": "NOTICE", "code": "PARAMETER_CHANGE", "message": msg})
        else:
            comparability_issues.append(msg)

    b_yosys = base["toolchain"].get("yosys_version")
    c_yosys = cand["toolchain"].get("yosys_version")
    b_npnr = base["toolchain"].get("nextpnr_version")
    c_npnr = cand["toolchain"].get("nextpnr_version")
    tool_mismatch = (
        (b_yosys not in (None, "unknown") and c_yosys not in (None, "unknown") and b_yosys != c_yosys)
        or (b_npnr not in (None, "unknown") and c_npnr not in (None, "unknown") and b_npnr != c_npnr)
    )
    if tool_mismatch:
        tmsg = f"Toolchain version changed between base ({b_yosys}; {b_npnr}) and candidate ({c_yosys}; {c_npnr})."
        if require_same_tool:
            comparability_issues.append(tmsg)
        else:
            advisories.append({"severity": "NOTICE", "code": "TOOLCHAIN_VERSION_CHANGE", "message": tmsg})

    b_stage_ok = base["build_completed"] and STAGE_ORDER.get(base["stage"], 0) >= 4
    c_stage_ok = cand["build_completed"] and STAGE_ORDER.get(cand["stage"], 0) >= 4
    stage_comparable = b_stage_ok and c_stage_ok
    if (base["exists"] and cand["exists"]) and not stage_comparable:
        comparability_issues.append(
            f"Build stages are not both placed-and-routed (base='{base['stage_label']}', candidate='{cand['stage_label']}')."
        )

    c_sha_b = base.get("constraints_sha256")
    c_sha_c = cand.get("constraints_sha256")
    constraint_changed = bool(c_sha_b and c_sha_c and c_sha_b != c_sha_c)
    if constraint_changed:
        advisories.append({
            "severity": "WARNING" if not allow_constraint_change else "NOTICE",
            "code": "CONSTRAINT_CHANGED",
            "message": f"Constraints (.lpf) SHA-256 changed from {c_sha_b[:12]} to {c_sha_c[:12]}.",
        })

    if (
        base["provenance"].get("placement_seed") is not None
        and cand["provenance"].get("placement_seed") is not None
        and base["provenance"].get("placement_seed") != cand["provenance"].get("placement_seed")
    ):
        advisories.append({
            "severity": "NOTICE",
            "code": "SEED_CHANGED",
            "message": (
                f"Placement seed changed from {base['provenance'].get('placement_seed')} "
                f"to {cand['provenance'].get('placement_seed')}; minor Fmax variation may reflect seed sensitivity."
            ),
        })

    if cand.get("unconstrained_warnings"):
        advisories.append({
            "severity": "NOTICE",
            "code": "UNCONSTRAINED_IO_WARNING",
            "message": f"{len(cand['unconstrained_warnings'])} IO pin(s) reported unconstrained in candidate nextpnr log.",
        })

    resources_comparable = bool(base["report_valid"] and cand["report_valid"] and base_cand_same_dev and not (tool_mismatch and require_same_tool) and stage_comparable and not any("Top module" in x for x in comparability_issues))
    timing_comparable = bool(resources_comparable and not (constraint_changed and not allow_constraint_change))

    # 5. Resource budget, physical fit, and delta evaluation (NEVER summed!)
    budgets = config.get("resource_budgets") or {}
    resource_rows: List[Dict[str, Any]] = []
    all_res_ids = [r["id"] for r in ECP5_RESOURCES]
    for extra_id in sorted(set(cand["resources"].keys()) | set(base["resources"].keys()) | set(budgets.keys())):
        if extra_id not in all_res_ids:
            all_res_ids.append(extra_id)

    for res_id in all_res_ids:
        b_res = base["resources"].get(res_id) or {}
        c_res = cand["resources"].get(res_id) or {}
        budget = budgets.get(res_id) or {}
        b_used = b_res.get("used")
        c_used = c_res.get("used")
        c_avail = c_res.get("available")
        b_avail = b_res.get("available")

        row_comp = resources_comparable and (b_used is not None) and (c_used is not None)
        delta = _calc_delta(b_used, c_used, row_comp)
        remaining = (c_avail - c_used) if (c_avail is not None and c_used is not None) else None
        util_pct = round((c_used * 100.0 / c_avail), 2) if (c_avail and c_used is not None) else None

        max_used_allowed = budget.get("max_used")
        if budget.get("max_utilization_pct") is not None and c_avail is not None:
            pct_cap = int(math.floor(c_avail * float(budget["max_utilization_pct"]) / 100.0))
            max_used_allowed = pct_cap if max_used_allowed is None else min(int(max_used_allowed), pct_cap)

        min_reserve_req = budget.get("min_reserve_remaining")
        if budget.get("min_reserve_pct") is not None and c_avail is not None:
            pct_res = int(math.ceil(c_avail * float(budget["min_reserve_pct"]) / 100.0))
            min_reserve_req = pct_res if min_reserve_req is None else max(int(min_reserve_req), pct_res)

        row_status = "PASS"
        row_note = ""
        if c_used is None:
            if budget:
                row_status = "INCOMPLETE"
                row_note = f"Missing candidate utilization row for budgeted resource {res_id}."
                checks.append({
                    "id": f"resource:{res_id}",
                    "category": "resource",
                    "status": "INCOMPLETE",
                    "code": "MISSING_RESOURCE_EVIDENCE",
                    "message": row_note,
                })
            else:
                row_status = "UNAVAILABLE"
                row_note = f"Resource {res_id} absent from report (treated as unknown, not zero)."
        elif c_avail is not None and c_used > c_avail:
            row_status = "FAIL"
            row_note = f"Physical device overflow: {res_id} used {c_used} > device capacity {c_avail}."
            checks.append({
                "id": f"device_fit:{res_id}",
                "category": "device_fit",
                "status": "FAIL",
                "code": "DEVICE_OVERFLOW",
                "message": row_note,
            })
        else:
            reserve_violations: List[str] = []
            if max_used_allowed is not None and c_used > int(max_used_allowed):
                reserve_violations.append(f"used {c_used} exceeds project max_used budget {int(max_used_allowed)}")
            if min_reserve_req is not None and remaining is not None and remaining < int(min_reserve_req):
                reserve_violations.append(
                    f"remaining {remaining} falls below project min_reserve {int(min_reserve_req)} (fits device {c_used}/{c_avail})"
                )
            if reserve_violations:
                row_status = "FAIL"
                row_note = f"Project reserve violated for {res_id}: " + "; ".join(reserve_violations) + "."
                checks.append({
                    "id": f"project_reserve:{res_id}",
                    "category": "project_reserve",
                    "status": "FAIL",
                    "code": "PROJECT_RESERVE_VIOLATION",
                    "message": row_note,
                })
            elif budget:
                row_status = "PASS"
                row_note = f"Within device capacity and project budget (remaining: {remaining})."
                checks.append({
                    "id": f"project_reserve:{res_id}",
                    "category": "project_reserve",
                    "status": "PASS",
                    "code": "RESERVE_OK",
                    "message": (f"{res_id}: {c_used}/{c_avail} used, {remaining} remaining."
                                + (f" Maximum used: {max_used_allowed}." if max_used_allowed is not None else "")
                                + (f" Minimum reserve: {min_reserve_req}." if min_reserve_req is not None else "")),
                })
            else:
                row_status = "PASS"
                row_note = f"Fits device ({c_used}/{c_avail})."

        if row_comp and delta["delta_pct"] is not None and delta["delta_pct"] > lut_warn_pct and res_id in ("TRELLIS_COMB", "TRELLIS_FF", "DP16KD"):
            advisories.append({
                "severity": "INFO",
                "code": "RESOURCE_JUMP",
                "message": f"{res_id} increased by {delta['display']} ({b_used} -> {c_used}).",
            })

        resource_rows.append({
            "resource_id": res_id,
            "label": (c_res.get("label") or b_res.get("label") or res_id),
            "unit": (c_res.get("unit") or b_res.get("unit") or "units"),
            "base_used": b_used,
            "base_available": b_avail,
            "candidate_used": c_used,
            "candidate_available": c_avail,
            "remaining": remaining,
            "candidate_util_pct": util_pct,
            "project_max_used": max_used_allowed,
            "project_min_reserve": min_reserve_req,
            "delta_abs": delta["delta_abs"],
            "delta_pct": delta["delta_pct"],
            "delta_display": delta["display"],
            "comparable": row_comp,
            "status": row_status,
            "note": row_note,
            "report_source": c_res.get("report_section") or b_res.get("report_section") or "absent",
        })

    # Informational note for EBR-to-LUT trade without claiming unverified root cause
    lut_row = next((r for r in resource_rows if r["resource_id"] == "TRELLIS_COMB"), None)
    ebr_row = next((r for r in resource_rows if r["resource_id"] == "DP16KD"), None)
    if (
        lut_row and ebr_row and lut_row["comparable"] and ebr_row["comparable"]
        and (ebr_row["delta_abs"] or 0) < 0 and (lut_row["delta_abs"] or 0) > 50
    ):
        advisories.append({
            "severity": "INFO",
            "code": "BRAM_TO_LUT_SHIFT_OBSERVED",
            "message": (
                f"DP16KD block RAM decreased ({ebr_row['base_used']} -> {ebr_row['candidate_used']}) while "
                f"TRELLIS_COMB increased ({lut_row['base_used']} -> {lut_row['candidate_used']}); inspect synthesis memory inference logs."
            ),
        })

    # 6. Independent Per-Clock Timing Checks
    req_clocks = config.get("clocks") or {}
    if not isinstance(req_clocks, dict):
        req_clocks = {}
    all_clk_names = list(req_clocks.keys())
    for c_name in sorted(set(cand["clocks"].keys()) | set(base["clocks"].keys())):
        if c_name not in all_clk_names:
            all_clk_names.append(c_name)

    clock_rows: List[Dict[str, Any]] = []
    combinational = (config.get("resource_only") is True and not req_clocks and
                     all(not b["clocks"] and b["provenance"].get("has_storage") is False
                         and b["build_completed"] and b["report_valid"] for b in (base, cand)))
    if combinational:
        checks.append({"id": "combinational_resources", "category": "resource", "status": "PASS",
                       "code": "RESOURCE_ONLY", "message": "Combinational resource review only. No clock timing checked."})
    elif not req_clocks and not cand["clocks"]:
        checks.append({
            "id": "clock_timing:constraints",
            "category": "timing",
            "status": "INCOMPLETE",
            "code": "NO_CLOCK_CONSTRAINTS",
            "message": "Neither project config nor build reports contain constrained clock timing data.",
        })

    for clk_name in all_clk_names:
        cfg_clk = req_clocks.get(clk_name) or {}
        is_required_clk = bool(cfg_clk.get("required", clk_name in req_clocks))
        target_mhz = float(cfg_clk["target_mhz"]) if cfg_clk.get("target_mhz") is not None else None
        b_clk = base["clocks"].get(clk_name) or {}
        c_clk = cand["clocks"].get(clk_name) or {}

        b_ach = b_clk.get("achieved_mhz")
        c_ach = c_clk.get("achieved_mhz")
        c_lpf_mhz = c_clk.get("lpf_constraint_mhz") or c_clk.get("report_constraint_mhz")
        eff_target = target_mhz if target_mhz is not None else c_lpf_mhz

        clk_comp = timing_comparable and (b_ach is not None) and (c_ach is not None)
        if b_clk.get("report_constraint_mhz") and c_clk.get("report_constraint_mhz") and abs(b_clk["report_constraint_mhz"] - c_clk["report_constraint_mhz"]) > 1e-4 and not allow_constraint_change:
            clk_comp = False

        fmax_delta = _calc_delta(b_ach, c_ach, clk_comp)
        slack_ns = None
        if eff_target and eff_target > 0 and c_ach and c_ach > 0:
            slack_ns = round((1000.0 / eff_target) - (1000.0 / c_ach), 3)

        if not cand["build_completed"] or STAGE_ORDER.get(cand["stage"], 0) < 4:
            clk_status = "INCOMPLETE"
            clk_msg = f"Clock '{clk_name}' timing requires a completed placed-and-routed build (current stage: '{cand['stage_label']}')."
        elif c_ach is None:
            clk_status = "INCOMPLETE"
            clk_msg = f"No routed Fmax reported for clock '{clk_name}' (unconstrained or unused in candidate netlist)."
        elif target_mhz is not None and (c_lpf_mhz is None or c_lpf_mhz + 1e-4 < target_mhz):
            if c_ach < target_mhz:
                clk_status = "FAIL"
                clk_msg = f"Clock '{clk_name}' routed Fmax {c_ach:.2f} MHz is below project target {target_mhz:.2f} MHz (and LPF constraint is missing/looser)."
            else:
                clk_status = "INCOMPLETE"
                clk_msg = f"Clock '{clk_name}' achieved {c_ach:.2f} MHz, but build constraint ({c_lpf_mhz} MHz) was weaker than project target ({target_mhz:.2f} MHz)."
        elif eff_target is not None and c_ach < eff_target:
            clk_status = "FAIL"
            clk_msg = f"Clock '{clk_name}' failed timing: {c_ach:.2f} MHz achieved < {eff_target:.2f} MHz target (slack {slack_ns} ns)."
        else:
            clk_status = "PASS"
            margin_pct = ((c_ach - eff_target) * 100.0 / eff_target) if (eff_target and eff_target > 0) else None
            clk_msg = (
                f"Clock '{clk_name}' met timing: {c_ach:.2f} MHz achieved >= {eff_target:.2f} MHz target (setup slack {slack_ns:+.3f} ns)."
                if eff_target is not None
                else f"Clock '{clk_name}' routed Fmax: {c_ach:.2f} MHz."
            )
            if margin_pct is not None and margin_pct < near_margin_pct:
                advisories.append({
                    "severity": "WARNING",
                    "code": "NEAR_TIMING_MARGIN",
                    "message": f"Clock '{clk_name}' margin is tight ({margin_pct:.1f}% above {eff_target:.2f} MHz target); verify across multiple placement seeds.",
                })

        if clk_comp and fmax_delta["delta_pct"] is not None and fmax_delta["delta_pct"] < -fmax_drop_warn_pct:
            advisories.append({
                "severity": "INFO",
                "code": "FMAX_REGRESSION",
                "message": f"Clock '{clk_name}' Fmax dropped by {abs(fmax_delta['delta_pct']):.1f}% ({b_ach:.2f} -> {c_ach:.2f} MHz).",
            })

        if is_required_clk or clk_status in ("FAIL", "INCOMPLETE"):
            checks.append({
                "id": f"clock_timing:{clk_name}",
                "category": "timing",
                "status": clk_status,
                "code": "TIMING_" + clk_status,
                "message": clk_msg,
            })

        clock_rows.append({
            "clock_name": clk_name,
            "required": is_required_clk,
            "target_mhz": target_mhz,
            "base_achieved_mhz": round(b_ach, 3) if b_ach is not None else None,
            "candidate_achieved_mhz": round(c_ach, 3) if c_ach is not None else None,
            "candidate_lpf_mhz": round(c_lpf_mhz, 3) if c_lpf_mhz is not None else None,
            "setup_slack_ns": slack_ns,
            "delta_mhz": fmax_delta["delta_abs"],
            "delta_pct": fmax_delta["delta_pct"],
            "delta_display": fmax_delta["display"],
            "comparable": clk_comp,
            "status": clk_status,
            "hold_check_scope": "nextpnr-ecp5 reports setup Fmax; zero hold violations flagged in nextpnr.log" if not cand.get("hold_violations") else cand["hold_violations"][0],
            "note": clk_msg,
            "report_source": c_clk.get("report_section") or b_clk.get("report_section") or "absent",
        })

    # 7. Comparability & Rollup Decision Precedence
    if comparability_issues and all(c["status"] == "PASS" for c in checks):
        checks.append({
            "id": "comparability:baseline_vs_candidate",
            "category": "comparability",
            "status": "NOT_COMPARABLE",
            "code": "NOT_COMPARABLE",
            "message": " ".join(comparability_issues),
        })
    elif comparability_issues:
        checks.append({
            "id": "comparability:baseline_vs_candidate",
            "category": "comparability",
            "status": "NOT_COMPARABLE",
            "code": "NOT_COMPARABLE",
            "message": " ".join(comparability_issues),
        })

    fail_checks = [c for c in checks if c["status"] == "FAIL"]
    incomplete_checks = [c for c in checks if c["status"] in ("INCOMPLETE", "NOT_COMPARABLE")]
    pass_checks = [c for c in checks if c["status"] == "PASS"]

    if fail_checks:
        overall_verdict = "FAIL"
        exit_code = 2
        headline = f"FAIL — {len(fail_checks)} requirement check(s) failed"
        if incomplete_checks:
            headline += f" ({len(incomplete_checks)} incomplete/uncomparable item(s) also present)"
    elif incomplete_checks:
        overall_verdict = "INCOMPLETE"
        exit_code = 3
        headline = f"INCOMPLETE — {len(incomplete_checks)} check(s) missing required build or constraint evidence"
    else:
        overall_verdict = "PASS"
        exit_code = 0
        headline = f"PASS — candidate fits {target_part}, meets clock targets, and respects project reserves"
        if combinational:
            headline = f"PASS - combinational resource limits met on {target_part}. No timing requirement evaluated."

    # Identify largest relevant change for first-screen answer
    ranked_changes = [
        r for r in resource_rows if r["comparable"] and isinstance(r["delta_abs"], (int, float)) and r["delta_abs"] != 0
    ]
    ranked_changes.sort(key=lambda r: abs(r["delta_pct"]) if isinstance(r["delta_pct"], (int, float)) else abs(r["delta_abs"]) * 100.0, reverse=True)
    if ranked_changes:
        top_chg = ranked_changes[0]
        largest_change = f"{top_chg['resource_id']}: {top_chg['base_used']} -> {top_chg['candidate_used']} ({top_chg['delta_display']})"
    else:
        largest_change = "No comparable resource changes (0 delta across reported metrics)." if resources_comparable else "Deltas marked not comparable or incomplete."

    clocks_cfg_summary = {
        str(k): v.get("target_mhz")
        for k, v in (config.get("clocks") or {}).items()
        if isinstance(v, dict)
    }
    budgets_cfg_summary = {
        str(k): {
            bk: bv for bk, bv in v.items() if bk in ("max_used", "max_utilization_pct", "min_reserve_remaining", "min_reserve_pct")
        }
        for k, v in (config.get("resource_budgets") or {}).items()
        if isinstance(v, dict)
    }

    return {
        "schema_version": REVIEW_SCHEMA_VERSION,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "project": {
            "name": config.get("project_name") or Path(config_name).stem,
            "target_id": expected_target_id,
            "expected_base_build_spec_sha256": norm_exp_base_spec,
            "expected_candidate_build_spec_sha256": norm_exp_cand_spec,
            "build_spec_changed": build_spec_changed,
            "config_file": Path(config_name).name,
            "config_version": str(config.get("schema_version") or CONFIG_SCHEMA_VERSION),
            "target_part": target_part,
            "required_stage": required_stage,
            "policy_sha256": policy_sha256,
            "policy_modified_in_pr": policy_modified_in_pr,
            "clocks_policy": clocks_cfg_summary,
            "budgets_policy": budgets_cfg_summary,
        },
        "decision": {
            "verdict": overall_verdict,
            "exit_code": exit_code,
            "headline": headline,
            "review_mode": review_mode,
            "execution_mode": execution_mode,
            "is_demo_example": is_demo_example,
            "revision_verified": revision_verified,
            "expected_base_commit": normalize_git_sha(expected_base_git_sha) if expected_base_git_sha is not None else None,
            "expected_candidate_commit": normalize_git_sha(expected_candidate_git_sha) if expected_candidate_git_sha is not None else None,
            "summary_counts": {
                "pass": len(pass_checks),
                "fail": len(fail_checks),
                "incomplete_or_uncomparable": len(incomplete_checks),
                "advisories": len(advisories),
            },
            "largest_relevant_change": largest_change,
            "comparability_issues": comparability_issues,
            "resources_comparable": resources_comparable,
            "timing_comparable": timing_comparable,
        },
        "checks": checks,
        "advisories": advisories,
        "builds": {
            "base": _summarize_build_for_json(base),
            "candidate": _summarize_build_for_json(cand),
        },
        "resources": resource_rows,
        "clocks": clock_rows,
        "hierarchy": _compare_hierarchy(base["hierarchy"], cand["hierarchy"]),
        "critical_paths": {
            "base": base["critical_paths"],
            "candidate": cand["critical_paths"],
        },
        "verification_scope": (
            "Measured static Yosys synthesis + nextpnr-ecp5 placed-and-routed utilization and setup Fmax. "
            "Hardware board programming/measurement is tracked separately and never inferred from static timing."
        ),
    }


def _summarize_build_for_json(b: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "role": b["role"],
        "exists": b["exists"],
        "label": b["build_dir_label"],
        "stage": b["stage"],
        "stage_label": b["stage_label"],
        "build_completed": b["build_completed"],
        "report_valid": b["report_valid"],
        "device": b["device"],
        "toolchain": b["toolchain"],
        "provenance": b["provenance"],
        "provenance_files": b["provenance_files"],
        "parse_errors": b["parse_errors"],
        "warnings": b["warnings"],
    }


def _build_fatal_incomplete_review(
    reason: str,
    *,
    config: Dict[str, Any],
    config_name: str,
    execution_mode: str = "enforcing",
    is_demo_example: bool = False,
) -> Dict[str, Any]:
    target_part = str((config.get("device") or {}).get("part") or "unknown")
    return {
        "schema_version": REVIEW_SCHEMA_VERSION,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "project": {
            "name": config.get("project_name") or Path(config_name).stem,
            "config_file": Path(config_name).name,
            "config_version": str(config.get("schema_version") or CONFIG_SCHEMA_VERSION),
            "target_part": target_part,
            "required_stage": str(config.get("required_stage") or "placed_and_routed"),
        },
        "decision": {
            "verdict": "INCOMPLETE",
            "exit_code": 3,
            "headline": f"INCOMPLETE — {reason}",
            "review_mode": "example_demo" if is_demo_example else "error",
            "execution_mode": execution_mode,
            "is_demo_example": is_demo_example,
            "revision_verified": False,
            "expected_base_commit": None,
            "expected_candidate_commit": None,
            "summary_counts": {"pass": 0, "fail": 0, "incomplete_or_uncomparable": 1, "advisories": 0},
            "largest_relevant_change": "Unavailable (build evidence incomplete or ambiguous)",
            "comparability_issues": [reason],
            "resources_comparable": False,
            "timing_comparable": False,
        },
        "checks": [
            {
                "id": "build_readiness:discovery",
                "category": "build",
                "status": "INCOMPLETE",
                "code": "AMBIGUOUS_OR_MISSING_REPORT",
                "message": reason,
            }
        ],
        "advisories": [],
        "builds": {"base": {}, "candidate": {}},
        "resources": [],
        "clocks": [],
        "hierarchy": {"available": False, "note": reason, "modules": []},
        "critical_paths": {"base": [], "candidate": []},
        "verification_scope": "Review could not complete report discovery.",
    }
