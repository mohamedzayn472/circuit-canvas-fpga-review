"""Evaluate the exact serving model on the 17 held-out open-source real-RTL modules."""

import json
import logging
import pickle
import sys
from pathlib import Path
from typing import Any, Dict, List

import numpy as np
import pandas as pd
import yaml
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.extract_features import RTLFeatureExtractor
from scripts.manifest_utils import LABEL_UNIT, sha256_file

logging.basicConfig(level=logging.INFO, format='[%(levelname)s] %(asctime)s - %(message)s')
logger = logging.getLogger(__name__)


def _compute_cohort_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> Dict[str, Any]:
    mse = float(mean_squared_error(y_true, y_pred))
    mae = float(mean_absolute_error(y_true, y_pred))
    med_ae = float(np.median(np.abs(y_true - y_pred)))
    rmse = float(mse ** 0.5)
    r2 = float(r2_score(y_true, y_pred))
    return {
        "n": int(len(y_true)),
        "r2": r2,
        "mae": mae,
        "median_ae": med_ae,
        "rmse": rmse,
    }


def evaluate_real_rtl():
    real_dir = Path("data/real_rtl")
    config = yaml.safe_load(Path("config/config.yaml").read_text(encoding="utf-8"))
    extractor = RTLFeatureExtractor(config)

    verilog_files = sorted(real_dir.glob("*.v"))
    feature_rows = []
    for vf in verilog_files:
        if vf.stem.endswith("_opt"):
            continue
        feats = extractor.extract_features_from_content(vf.read_text(encoding="utf-8-sig"), vf.name)
        if feats is not None:
            feats["module_id"] = vf.stem
            feature_rows.append(feats)

    features_df = pd.DataFrame(feature_rows)
    features_df.to_csv(str(real_dir / "features_real.csv"), index=False)

    labels_df = pd.read_csv(str(real_dir / "labels_real.csv"))
    all_module_count = len(labels_df)
    excluded_names: List[str] = []
    if 'synthesis_status' in labels_df.columns:
        excluded = labels_df[labels_df['synthesis_status'] != 'success']
        excluded_names = excluded['module_id'].tolist() if 'module_id' in excluded.columns else []
        labels_df = labels_df[labels_df['synthesis_status'] == 'success'].copy()

    labels_df['gate_count'] = pd.to_numeric(labels_df['gate_count'], errors='coerce')
    labels_df = labels_df.dropna(subset=['gate_count'])

    model_path = Path("models/model.pkl")
    bundle = pickle.loads(model_path.read_bytes())
    model = bundle["model"]
    if hasattr(model, "n_jobs"):
        model.n_jobs = 1
    feature_cols = list(bundle["feature_columns"])

    features_df["module_id_str"] = features_df["module_id"].astype(str)
    labels_df["module_id_str"] = labels_df["module_id"].astype(str)
    merged = features_df.merge(labels_df, on="module_id_str", suffixes=("_feat", "_lbl")).sort_values("module_id_str").reset_index(drop=True)

    X = merged[feature_cols]
    y_true = merged["gate_count"].to_numpy(dtype=float)
    y_pred = np.clip(model.predict(X).astype(float), 0.0, None)

    all_metrics = _compute_cohort_metrics(y_true, y_pred)
    no_fifo_mask = (merged["module_id_str"] != "axis_fifo").to_numpy()
    no_fifo_metrics = _compute_cohort_metrics(y_true[no_fifo_mask], y_pred[no_fifo_mask])

    per_module_table = []
    for idx, row in merged.iterrows():
        pred_val = float(y_pred[idx])
        act_val = float(row["gate_count"])
        err_abs = abs(act_val - pred_val)
        per_module_table.append({
            "module_id": str(row["module_id_str"]),
            "actual_gates": int(act_val),
            "predicted_gates": pred_val,
            "predicted_gates_rounded": int(round(pred_val)),
            "error_abs": round(err_abs, 4),
            "error_pct": round(err_abs / max(act_val, 1.0) * 100.0, 2),
        })

    # Verify rounded-row arithmetic transparently alongside full precision
    y_pred_round = np.array([r["predicted_gates_rounded"] for r in per_module_table], dtype=float)
    rounded_check = {
        "all_17": _compute_cohort_metrics(y_true, y_pred_round),
        "excluding_axis_fifo_16": _compute_cohort_metrics(y_true[no_fifo_mask], y_pred_round[no_fifo_mask]),
    }

    eval_json = {
        "num_modules": int(len(merged)),
        "total_corpus_modules": int(all_module_count),
        "excluded_modules": excluded_names,
        "model_evaluated": "RandomForest (Active Serving Bundle)",
        "model_sha256": sha256_file(model_path),
        "run_id": bundle.get("run_id"),
        "label_unit": LABEL_UNIT,
        "strict_holdout_note": "All 17 open-source modules are kept strictly out of training and hyperparameter selection.",
        "out_of_distribution_metrics": all_metrics,
        "excluding_axis_fifo_metrics": no_fifo_metrics,
        "rounded_display_arithmetic": rounded_check,
        "per_module_predictions": per_module_table,
    }

    results_dir = Path("results")
    results_dir.mkdir(parents=True, exist_ok=True)
    json_path = results_dir / "real_rtl_evaluation.json"
    json_path.write_text(json.dumps(eval_json, indent=2), encoding="utf-8")

    md_lines = [
        "# Real-World RTL Out-of-Distribution Validation Report",
        "",
        "## Methodology",
        f"- **Ground truth**: Yosys hierarchy-inclusive generic synthesized cell count (`synth -top <module>; stat`).",
        f"- **Strict holdout**: All {len(merged)} modules ({all_module_count} in corpus, {len(excluded_names)} excluded due to synthesis timeout/failure) were never used for training or hyperparameter tuning.",
        "",
        "## Cohort Metrics (Full-Precision Model Output)",
        "",
        "| Cohort | n | R2 | MAE (generic cells) | Median AE (generic cells) | RMSE |",
        "| :--- | ---: | ---: | ---: | ---: | ---: |",
        f"| **All evaluated real modules** | {all_metrics['n']} | {all_metrics['r2']:.4f} | {all_metrics['mae']:.2f} | {all_metrics['median_ae']:.2f} | {all_metrics['rmse']:.2f} |",
        f"| **Excluding `axis_fifo`** | {no_fifo_metrics['n']} | {no_fifo_metrics['r2']:.4f} | {no_fifo_metrics['mae']:.2f} | {no_fifo_metrics['median_ae']:.2f} | {no_fifo_metrics['rmse']:.2f} |",
        "",
        "## Per-Module Predictions",
        "",
        "| Module ID | Yosys Cells | Predicted (Full) | Abs. Error | % Error |",
        "| :--- | ---: | ---: | ---: | ---: |",
    ]
    for item in per_module_table:
        md_lines.append(
            f"| `{item['module_id']}` | {item['actual_gates']:,} | {item['predicted_gates']:.2f} | {item['error_abs']:.2f} | {item['error_pct']:.2f}% |"
        )
    (results_dir / "real_rtl_evaluation.md").write_text("\n".join(md_lines), encoding="utf-8")
    print(f"[OK] Saved real RTL evaluation: all17 R2={all_metrics['r2']:.4f} MAE={all_metrics['mae']:.2f}; no-FIFO16 R2={no_fifo_metrics['r2']:.4f} MAE={no_fifo_metrics['mae']:.2f}")


if __name__ == "__main__":
    evaluate_real_rtl()
