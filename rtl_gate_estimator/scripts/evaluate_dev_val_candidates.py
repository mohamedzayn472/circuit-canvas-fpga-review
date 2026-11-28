"""Evaluate ML (v1 24-feat vs v2 32-feat models) and pre-ABC structural calibration
strictly on family-separated Dev (480 modules, 8 families) -> Val (120 modules, 2 unseen families).
Selection happens strictly BEFORE opening the final untouched test set.
"""

from __future__ import annotations

import csv
import json
import os
import random
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List

import numpy as np
import pandas as pd
from sklearn.ensemble import ExtraTreesRegressor, GradientBoostingRegressor, RandomForestRegressor
from sklearn.metrics import mean_absolute_error, r2_score
from sklearn.model_selection import GroupKFold

PROJECT_ROOT = Path(__file__).resolve().parent.parent
os.chdir(PROJECT_ROOT)
sys.path.insert(0, str(PROJECT_ROOT))

from scripts.elaborate_rtl import METADATA_CELL_TYPES, _analyze_pre_abc_muxes, _summarize_stat_json
from scripts.extract_features import RTLFeatureExtractor
from scripts.generate_rtl import RTLGenerator
from scripts.manifest_utils import FEATURE_ORDER, find_yosys_binary_strict
from scripts.utils import ConfigLoader

V1_24_FEATURES = [
    "struct_num_inputs",
    "struct_num_outputs",
    "struct_num_wires",
    "struct_num_instances",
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
]


def _metrics_dict(y_true: np.ndarray, y_pred: np.ndarray) -> Dict[str, Any]:
    diff = y_pred - y_true
    abs_err = np.abs(diff)
    return {
        "n": int(len(y_true)),
        "mae": round(float(mean_absolute_error(y_true, y_pred)), 3),
        "median_ae": round(float(np.median(abs_err)), 3),
        "mean_signed_error": round(float(np.mean(diff)), 3),
        "worst_abs_error": round(float(np.max(abs_err)), 3),
        "r2": round(float(r2_score(y_true, y_pred)), 4),
    }


def run_dev_val_evaluation(num_dev: int = 480, num_val: int = 120) -> Dict[str, Any]:
    config = ConfigLoader.load_config("config/config.yaml")
    yosys_bin = find_yosys_binary_strict()
    if not yosys_bin:
        raise RuntimeError("Yosys is required for Dev/Val evaluation.")

    split_dir = PROJECT_ROOT / "data" / "dev_val_split"
    rtl_dir = split_dir / "rtl"
    if rtl_dir.exists():
        for f in rtl_dir.glob("*.v"):
            f.unlink()
    rtl_dir.mkdir(parents=True, exist_ok=True)

    random.seed(int(config["data"]["seed"]))
    gen = RTLGenerator(config)
    extractor = RTLFeatureExtractor(config)

    rows: List[Dict[str, Any]] = []
    t_feat_start = time.perf_counter()
    for mid in range(num_dev):
        code, _, family = gen.generate_module_with_family(mid)
        fpath = rtl_dir / f"rtl_module_{mid}.v"
        fpath.write_text(code, encoding="utf-8")
        feats = extractor.extract_features_from_content(code, fpath.name)
        assert feats is not None
        feats["split"] = "dev"
        feats["template_family"] = family
        feats["module_num"] = mid
        feats["file_path"] = str(fpath)
        rows.append(feats)

    for offset in range(num_val):
        mid = num_dev + offset
        code, _, family = gen.generate_validation_module_with_family(mid)
        fpath = rtl_dir / f"rtl_module_{mid}.v"
        fpath.write_text(code, encoding="utf-8")
        feats = extractor.extract_features_from_content(code, fpath.name)
        assert feats is not None
        feats["split"] = "val"
        feats["template_family"] = family
        feats["module_num"] = mid
        feats["file_path"] = str(fpath)
        rows.append(feats)
    feat_time_ms = ((time.perf_counter() - t_feat_start) * 1000.0) / len(rows)

    # Batch collect pre-ABC (synth -noabc) + mux_dual_var + final post-ABC (synth) counts
    batch_size = 40
    pre_counts: Dict[int, int] = {}
    mux_dual_counts: Dict[int, int] = {}
    post_counts: Dict[int, int] = {}
    t_yosys_start = time.perf_counter()
    for start in range(0, len(rows), batch_size):
        chunk = rows[start:start + batch_size]
        with tempfile.TemporaryDirectory(prefix="aichd_devval_") as td:
            td_p = Path(td)
            ys_lines: List[str] = []
            for r in chunk:
                mid = r["module_num"]
                rf = Path(r["file_path"]).resolve()
                mod_name = rf.stem
                pre_stat = td_p / f"pre_{mid}.json"
                pre_net = td_p / f"net_{mid}.json"
                post_stat = td_p / f"post_{mid}.json"
                ys_lines.extend([
                    "design -reset",
                    f'read_verilog -sv "{rf.as_posix()}"',
                    f"hierarchy -check -top {mod_name}",
                    f"synth -noabc -top {mod_name}",
                    f'tee -q -o "{pre_stat.as_posix()}" stat -json',
                    f'write_json "{pre_net.as_posix()}"',
                    "design -reset",
                    f'read_verilog -sv "{rf.as_posix()}"',
                    f"hierarchy -check -top {mod_name}",
                    f"synth -top {mod_name}",
                    f'tee -q -o "{post_stat.as_posix()}" stat -json',
                ])
            ys_path = td_p / "batch.ys"
            ys_path.write_text("\n".join(ys_lines) + "\n", encoding="utf-8")
            subprocess.run([yosys_bin, "-s", str(ys_path)], capture_output=True, text=True, timeout=300, shell=False, check=True)
            for r in chunk:
                mid = r["module_num"]
                pre_s = _summarize_stat_json(json.loads((td_p / f"pre_{mid}.json").read_text()))
                post_s = _summarize_stat_json(json.loads((td_p / f"post_{mid}.json").read_text()))
                mux_s = _analyze_pre_abc_muxes(td_p / f"net_{mid}.json")
                pre_counts[mid] = int(pre_s["cell_count"])
                mux_dual_counts[mid] = int(mux_s["mux_dual_var"])
                post_counts[mid] = int(post_s["cell_count"])
    yosys_ms_per_mod = ((time.perf_counter() - t_yosys_start) * 1000.0) / len(rows)

    df = pd.DataFrame(rows)
    df["pre_abc_cells"] = df["module_num"].map(pre_counts)
    df["mux_dual_var"] = df["module_num"].map(mux_dual_counts)
    df["gate_count"] = df["module_num"].map(post_counts)
    df.to_csv(split_dir / "dev_val_dataset.csv", index=False)

    dev_df = df[df["split"] == "dev"].reset_index(drop=True)
    val_df = df[df["split"] == "val"].reset_index(drop=True)
    y_dev = dev_df["gate_count"].to_numpy(dtype=float)
    y_val = val_df["gate_count"].to_numpy(dtype=float)

    # Track A: Source-only ML models trained strictly on Dev -> evaluated on unseen Val
    candidates = {
        "RF_v1_24feat": (
            V1_24_FEATURES,
            lambda: RandomForestRegressor(n_estimators=200, max_depth=20, min_samples_split=5, min_samples_leaf=2, random_state=42, n_jobs=1),
        ),
        "RF_v2_32feat": (
            FEATURE_ORDER,
            lambda: RandomForestRegressor(n_estimators=200, max_depth=20, min_samples_split=5, min_samples_leaf=2, random_state=42, n_jobs=1),
        ),
        "ExtraTrees_v2_32feat": (
            FEATURE_ORDER,
            lambda: ExtraTreesRegressor(n_estimators=200, max_depth=20, min_samples_split=4, min_samples_leaf=2, random_state=42, n_jobs=1),
        ),
        "GradientBoosting_v2_32feat": (
            FEATURE_ORDER,
            lambda: GradientBoostingRegressor(n_estimators=250, learning_rate=0.05, max_depth=4, random_state=42),
        ),
    }

    ml_results: Dict[str, Any] = {}
    for name, (cols, factory) in candidates.items():
        X_dev = dev_df[cols]
        X_val = val_df[cols]
        m = factory()
        t0 = time.perf_counter()
        m.fit(X_dev, y_dev)
        fit_ms = (time.perf_counter() - t0) * 1000.0
        t1 = time.perf_counter()
        pred_val = m.predict(X_val)
        pred_ms_per_sample = ((time.perf_counter() - t1) * 1000.0) / len(X_val)

        # Within-Dev family GroupKFold
        gkf = GroupKFold(n_splits=len(dev_df["template_family"].unique()))
        oof = np.zeros_like(y_dev)
        for tr, va in gkf.split(X_dev, y_dev, dev_df["template_family"]):
            gm = factory()
            gm.fit(X_dev.iloc[tr], y_dev[tr])
            oof[va] = gm.predict(X_dev.iloc[va])

        per_val_fam = {}
        for fam, grp in val_df.groupby("template_family"):
            idx = grp.index.to_numpy()
            per_val_fam[fam] = _metrics_dict(val_df.loc[idx, "gate_count"].to_numpy(dtype=float), pred_val[idx])

        ml_results[name] = {
            "num_features": len(cols),
            "fit_ms": round(fit_ms, 2),
            "predict_ms_per_sample_batched": round(pred_ms_per_sample, 4),
            "dev_groupkfold_oof": _metrics_dict(y_dev, oof),
            "val_unseen_families": _metrics_dict(y_val, pred_val),
            "val_by_family": per_val_fam,
        }

    # Track B: Pre-ABC structural calibration fit strictly on Dev -> evaluated on unseen Val
    raw_dev = dev_df["pre_abc_cells"].to_numpy(dtype=float)
    mux_dev = dev_df["mux_dual_var"].to_numpy(dtype=float)
    raw_val = val_df["pre_abc_cells"].to_numpy(dtype=float)
    mux_val = val_df["mux_dual_var"].to_numpy(dtype=float)

    resid_dev = y_dev - raw_dev
    denom = float(np.sum(mux_dev ** 2))
    alpha_ols = max(0.0, float(np.sum(mux_dev * resid_dev) / denom)) if denom > 0 else 0.0
    # Also check positive-mux median ratio capped via non-negative OLS vs Huber
    alpha_rounded = round(alpha_ols, 4)
    cal_val = raw_val + alpha_rounded * mux_val

    zero_tiny_dev = dev_df[dev_df["template_family"].isin(["connectivity_and_constants", "scalar_and_narrow_primitives"])]
    zero_tiny_non_reg = bool(
        np.mean(np.abs((zero_tiny_dev["pre_abc_cells"] + alpha_rounded * zero_tiny_dev["mux_dual_var"]) - zero_tiny_dev["gate_count"]))
        <= np.mean(np.abs(zero_tiny_dev["pre_abc_cells"] - zero_tiny_dev["gate_count"])) + 1e-9
    )

    raw_val_metrics = _metrics_dict(y_val, raw_val)
    cal_val_metrics = _metrics_dict(y_val, cal_val)
    adopt_alpha = (cal_val_metrics["mae"] < raw_val_metrics["mae"]) and zero_tiny_non_reg
    chosen_alpha = alpha_rounded if adopt_alpha else 0.0

    best_ml_name = min(ml_results.keys(), key=lambda k: ml_results[k]["val_unseen_families"]["mae"])

    report = {
        "split_summary": {
            "dev_modules": int(len(dev_df)),
            "dev_families": sorted(dev_df["template_family"].unique().tolist()),
            "val_modules": int(len(val_df)),
            "val_families": sorted(val_df["template_family"].unique().tolist()),
            "feature_extract_ms_per_module": round(feat_time_ms, 3),
            "yosys_pre_plus_post_ms_per_module": round(yosys_ms_per_mod, 2),
        },
        "ml_candidates": ml_results,
        "structural_candidates": {
            "raw_synth_noabc": {
                "dev": _metrics_dict(y_dev, raw_dev),
                "val_unseen_families": raw_val_metrics,
                "val_by_family": {
                    fam: _metrics_dict(val_df.loc[grp.index, "gate_count"].to_numpy(dtype=float), raw_val[grp.index])
                    for fam, grp in val_df.groupby("template_family")
                },
            },
            "mux_dual_var_calibrated": {
                "fitted_alpha_on_dev": alpha_rounded,
                "dev": _metrics_dict(y_dev, raw_dev + alpha_rounded * mux_dev),
                "val_unseen_families": cal_val_metrics,
                "zero_tiny_non_regression": zero_tiny_non_reg,
                "val_by_family": {
                    fam: _metrics_dict(val_df.loc[grp.index, "gate_count"].to_numpy(dtype=float), cal_val[grp.index])
                    for fam, grp in val_df.groupby("template_family")
                },
            },
        },
        "frozen_selection": {
            "selected_ml_model": best_ml_name,
            "use_32_features": ml_results["RF_v2_32feat"]["val_unseen_families"]["mae"] < ml_results["RF_v1_24feat"]["val_unseen_families"]["mae"],
            "adopt_mux_dual_var_alpha": adopt_alpha,
            "frozen_mux_dual_var_alpha": chosen_alpha,
            "note": "Frozen strictly from Dev -> Val prior to evaluating the untouched final test set.",
        },
    }

    out_path = PROJECT_ROOT / "results" / "dev_val_selection_report.json"
    out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    return report


if __name__ == "__main__":
    run_dev_val_evaluation()
