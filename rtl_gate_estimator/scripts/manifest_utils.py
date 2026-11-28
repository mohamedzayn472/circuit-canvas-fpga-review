"""Canonical feature metadata, manifest generation, and integrity utilities."""

from __future__ import annotations

import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

FEATURE_ORDER: List[str] = [
    "struct_num_inputs",
    "struct_num_outputs",
    "struct_num_wires",
    "struct_num_instances",
    "struct_generate_iters",
    "complex_and_gates",
    "complex_or_gates",
    "complex_xor_gates",
    "complex_not_gates",
    "complex_nand_gates",
    "complex_nor_gates",
    "complex_add_ops",
    "complex_sub_ops",
    "complex_mul_ops",
    "complex_compare_ops",
    "complex_shift_ops",
    "complex_mux_ops",
    "complex_concat_ops",
    "complex_always_blocks",
    "complex_proc_assigns",
    "complex_case_branches",
    "complex_lines",
    "complex_chars",
    "bitwidth_avg",
    "bitwidth_max",
    "mem_array_count",
    "mem_total_bits",
    "mem_mux_tree_bits",
    "est_mul_bit_area",
    "est_add_sub_bit_work",
    "est_var_shift_work",
    "est_seq_ff_bits",
]

FEATURE_CATEGORIES: Dict[str, str] = {
    "struct_num_inputs": "Structural",
    "struct_num_outputs": "Structural",
    "struct_num_wires": "Structural",
    "struct_num_instances": "Structural",
    "struct_generate_iters": "Structural",
    "complex_and_gates": "Logic Gate",
    "complex_or_gates": "Logic Gate",
    "complex_xor_gates": "Logic Gate",
    "complex_not_gates": "Logic Gate",
    "complex_nand_gates": "Logic Gate",
    "complex_nor_gates": "Logic Gate",
    "complex_add_ops": "Arithmetic & Datapath",
    "complex_sub_ops": "Arithmetic & Datapath",
    "complex_mul_ops": "Arithmetic & Datapath",
    "complex_compare_ops": "Arithmetic & Datapath",
    "complex_shift_ops": "Arithmetic & Datapath",
    "complex_mux_ops": "Arithmetic & Datapath",
    "complex_concat_ops": "Arithmetic & Datapath",
    "complex_always_blocks": "Behavioral Control",
    "complex_proc_assigns": "Behavioral Control",
    "complex_case_branches": "Behavioral Control",
    "complex_lines": "Source Complexity",
    "complex_chars": "Source Complexity",
    "bitwidth_avg": "Bitwidth",
    "bitwidth_max": "Bitwidth",
    "mem_array_count": "Memory Geometry",
    "mem_total_bits": "Memory Geometry",
    "mem_mux_tree_bits": "Memory Geometry",
    "est_mul_bit_area": "Arithmetic & Datapath",
    "est_add_sub_bit_work": "Arithmetic & Datapath",
    "est_var_shift_work": "Arithmetic & Datapath",
    "est_seq_ff_bits": "Behavioral Control",
}

LABEL_UNIT = "generic_yosys_cells"
LABEL_UNIT_DISPLAY = "generic synthesized cells"
LABEL_DEFINITION = (
    "Hierarchy-inclusive Yosys technology-independent cell count from "
    "`read_verilog -sv; synth -top <module>; stat` (no Liberty .lib mapping)."
)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(Path(path).read_bytes())


def _probe_binary_version(binary_path: str | None, args: List[str]) -> str | None:
    if not binary_path:
        return None
    try:
        res = subprocess.run(
            [binary_path, *args],
            capture_output=True,
            text=True,
            timeout=10,
            shell=False,
        )
        if res.returncode == 0 and res.stdout.strip():
            return res.stdout.strip().splitlines()[0].strip()
    except Exception:
        return None
    return None


def find_yosys_binary_strict() -> str | None:
    """Resolve Yosys binary, respecting explicit AICHD_YOSYS_BIN override without fallback."""
    override = os.environ.get("AICHD_YOSYS_BIN", "").strip()
    if override:
        p = Path(override)
        return str(p) if p.exists() else None
    found = shutil.which("yosys")
    if found:
        return found
    win_candidate = Path.home() / "oss-cad-suite" / "bin" / ("yosys.exe" if os.name == "nt" else "yosys")
    return str(win_candidate) if win_candidate.exists() else None


def find_iverilog_binary_strict() -> str | None:
    override = os.environ.get("AICHD_IVERILOG_BIN", "").strip()
    if override:
        p = Path(override)
        return str(p) if p.exists() else None
    found = shutil.which("iverilog")
    if found:
        return found
    win_candidate = Path.home() / "oss-cad-suite" / "bin" / ("iverilog.exe" if os.name == "nt" else "iverilog")
    return str(win_candidate) if win_candidate.exists() else None


def get_tool_versions() -> Dict[str, Any]:
    import numpy
    import pandas
    import shap
    import sklearn

    yosys_bin = find_yosys_binary_strict()
    iverilog_bin = find_iverilog_binary_strict()
    return {
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "numpy": numpy.__version__,
        "pandas": pandas.__version__,
        "scikit_learn": sklearn.__version__,
        "shap": shap.__version__,
        "yosys": _probe_binary_version(yosys_bin, ["-V"]) or "unavailable",
        "iverilog": _probe_binary_version(iverilog_bin, ["-V"]) or "unavailable",
    }


def build_manifest(
    *,
    run_id: str,
    model_path: Path,
    model_bundle: Dict[str, Any],
    features_path: Path,
    labels_path: Path,
    training_metrics: Dict[str, Any],
    config: Dict[str, Any],
) -> Dict[str, Any]:
    feature_cols = list(model_bundle.get("feature_columns", FEATURE_ORDER))
    return {
        "schema_version": "2.0.0",
        "run_id": run_id,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "model": {
            "path": "models/model.pkl",
            "sha256": sha256_file(model_path),
            "model_type": config.get("model", {}).get("type", "RandomForest"),
            "sklearn_version": model_bundle.get("sklearn_version"),
            "num_features": len(feature_cols),
            "feature_columns": feature_cols,
            "feature_categories": {col: FEATURE_CATEGORIES.get(col, "Unknown") for col in feature_cols},
            "preprocessing": "None (raw integer/float feature vector in exact feature_columns order)",
            "target_independent": True,
            "feature_bounds": model_bundle.get("feature_bounds", {}),
            "target_bounds": model_bundle.get("target_bounds", {}),
        },
        "label_contract": {
            "unit": LABEL_UNIT,
            "unit_display": LABEL_UNIT_DISPLAY,
            "definition": LABEL_DEFINITION,
            "source_method": "yosys",
            "liberty_mapped": False,
        },
        "structural_estimator": {
            "target_scope": "asic",
            "method": "Yosys RTL lowering before ABC mapping (`synth -noabc`) via `stat -json` leaf primitive count",
            "mux_dual_var_alpha": 0.0,
            "selection_basis": "Retained raw synth -noabc (alpha=0.0) over Dev-fitted alpha=1.1879 because calibration regressed unseen Val families (15.03 -> 50.81 MAE) and zero/tiny primitives.",
        },
        "dataset": {
            "features_sha256": sha256_file(features_path),
            "labels_sha256": sha256_file(labels_path),
            "total_samples": sum(training_metrics.get("split_sizes", {}).values()),
            "split_sizes": training_metrics.get("split_sizes", {}),
            "split_methodology": "Random 70/15/15 train/val/test split with seed=42 (plus 5-fold KFold and template-family GroupKFold CV)",
            "seed": config.get("data", {}).get("seed", 42),
        },
        "metrics_summary": {
            "synthetic_test": training_metrics.get("metrics", {}).get("test", {}),
            "synthetic_val": training_metrics.get("metrics", {}).get("val", {}),
            "synthetic_train": training_metrics.get("metrics", {}).get("train", {}),
            "mean_baseline_test": training_metrics.get("mean_baseline", {}).get("test", {}),
        },
        "tool_versions": get_tool_versions(),
    }


def compare_estimate_to_measured(
    estimate: float | int | None,
    measured: float | int | None,
    *,
    comparable: bool = True,
    unit_display: str = LABEL_UNIT_DISPLAY,
) -> Dict[str, Any]:
    """Compare an estimate against measured synthesis using exact definitions."""
    import math

    if (
        not comparable
        or not isinstance(estimate, (int, float))
        or not isinstance(measured, (int, float))
        or isinstance(estimate, bool)
        or isinstance(measured, bool)
        or not math.isfinite(float(estimate))
        or not math.isfinite(float(measured))
    ):
        return {
            "comparable": False,
            "abs_error": None,
            "signed_error": None,
            "pct_error": None,
            "is_exact_zero": False,
            "summary": "Comparable estimate unavailable",
        }

    est = float(estimate)
    meas = float(measured)
    abs_err = abs(est - meas)
    signed_err = est - meas

    if est == 0.0 and meas == 0.0:
        return {
            "comparable": True,
            "abs_error": 0.0,
            "signed_error": 0.0,
            "pct_error": None,
            "is_exact_zero": True,
            "summary": "Exact match · 0 cells",
        }

    if meas == 0.0 and est > 0.0:
        disp = str(int(round(abs_err))) if abs(abs_err - round(abs_err)) < 1e-6 else f"{abs_err:.2f}"
        return {
            "comparable": True,
            "abs_error": abs_err,
            "signed_error": signed_err,
            "pct_error": None,
            "is_exact_zero": False,
            "summary": f"+{disp} cells · percentage error unavailable (measured = 0)",
        }

    pct_err = (abs_err / meas) * 100.0 if meas > 0.0 else None
    disp = str(int(round(abs_err))) if abs(abs_err - round(abs_err)) < 1e-6 else f"{abs_err:.2f}"
    summary = (
        f"{disp} cells ({pct_err:.1f}%)"
        if pct_err is not None
        else f"{disp} cells · percentage error unavailable"
    )
    return {
        "comparable": True,
        "abs_error": abs_err,
        "signed_error": signed_err,
        "pct_error": pct_err,
        "is_exact_zero": False,
        "summary": summary,
    }


def stamp_artifact(payload: Any, *, run_id: str, model_sha256: str, extra: Dict[str, Any] | None = None) -> Any:
    """Attach manifest provenance metadata when payload is a dict."""
    if isinstance(payload, dict):
        stamped = dict(payload)
        stamped["run_id"] = run_id
        stamped["model_sha256"] = model_sha256
        if extra:
            stamped.update(extra)
        return stamped
    return payload
