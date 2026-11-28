"""Build a forensic reconciliation artifact from archived pre-audit results."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Dict, List

import numpy as np
from sklearn.metrics import mean_absolute_error, r2_score


def _sha256(path: Path) -> str | None:
    if not path.exists():
        return None
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def build_reconciliation(project_root: Path | None = None) -> Dict[str, Any]:
    root = Path(project_root or Path(__file__).resolve().parent.parent)
    hist_dir = root / "results" / "historical" / "pre_audit_1599672"

    training_heur = _load_json(hist_dir / "training_metrics.json")
    training_yosys = _load_json(hist_dir / "training_metrics_yosys.json")
    model_comp = _load_json(hist_dir / "model_comparison.json")
    learning_curve = _load_json(hist_dir / "learning_curve.json")
    cv_results = _load_json(hist_dir / "cv_results.json")
    real_eval = _load_json(hist_dir / "real_rtl_evaluation.json")
    faith_shap = _load_json(hist_dir / "faithfulness_report.json")
    faith_perm = _load_json(hist_dir / "faithfulness_report_permutation.json")
    ablation = _load_json(hist_dir / "ablation_study_results.json")
    latency = _load_json(hist_dir / "latency_benchmark.json")

    rows: List[Dict[str, Any]] = real_eval.get("per_module_predictions", [])
    y_true = np.array([r["actual_gates"] for r in rows], dtype=float)
    y_pred = np.array([r["predicted_gates"] for r in rows], dtype=float)
    no_fifo_mask = np.array([r["module_id"] != "axis_fifo" for r in rows], dtype=bool)

    recomputed_all17 = {
        "n": int(len(rows)),
        "r2_rounded_rows": round(float(r2_score(y_true, y_pred)), 6),
        "mae_rounded_rows": round(float(mean_absolute_error(y_true, y_pred)), 4),
        "median_ae_rounded_rows": round(float(np.median(np.abs(y_true - y_pred))), 4),
        "published_full_precision_r2": round(float(real_eval["out_of_distribution_metrics"]["r2"]), 6),
        "published_full_precision_mae": round(float(real_eval["out_of_distribution_metrics"]["mae"]), 4),
    }
    recomputed_no_fifo16 = {
        "n": int(no_fifo_mask.sum()),
        "r2_rounded_rows": round(float(r2_score(y_true[no_fifo_mask], y_pred[no_fifo_mask])), 6),
        "mae_rounded_rows": round(float(mean_absolute_error(y_true[no_fifo_mask], y_pred[no_fifo_mask])), 4),
        "median_ae_rounded_rows": round(float(np.median(np.abs(y_true[no_fifo_mask] - y_pred[no_fifo_mask]))), 4),
    }

    payload = {
        "title": "Pre-Audit Historical Artifact Reconciliation (Base Commit 1599672)",
        "archive_dir": "rtl_gate_estimator/results/historical/pre_audit_1599672",
        "historical_model_hashes": {
            "model_pre_audit_24feat_sha256": _sha256(hist_dir / "model_pre_audit.pkl"),
            "model_yosys_pre_audit_13feat_sha256": _sha256(hist_dir / "model_yosys_pre_audit.pkl"),
        },
        "runs": [
            {
                "version_id": "hist-v0.1-regex13-20260721",
                "date": "2026-07-21T12:04",
                "num_features": 13,
                "label_regime": "Synthetic regex/generator formula labels",
                "artifacts": ["model_comparison.json", "learning_curve.json"],
                "rf_test_r2": next((m["test_r2"] for m in model_comp if m["model_name"] == "RandomForest"), None),
                "rf_test_mae": next((m["test_mae"] for m in model_comp if m["model_name"] == "RandomForest"), None),
                "rf_latency_ms": next((m["latency_per_sample_ms"] for m in model_comp if m["model_name"] == "RandomForest"), None),
                "learning_curve_final_train_samples": learning_curve[-1]["train_samples"],
                "learning_curve_note": "80/20 split of 500 samples leaves 400 max training samples (was mislabelled 500 in UI).",
            },
            {
                "version_id": "hist-v0.2-yosys13-20260721",
                "date": "2026-07-21T13:40-14:17",
                "num_features": 13,
                "label_regime": "labels_yosys.csv (random multi-driver/dead-net boolean modules; r=0.0312 vs regex)",
                "artifacts": ["training_metrics_yosys.json", "cv_results.json", "real_rtl_evaluation.json", "faithfulness_report_permutation.json"],
                "rf_test_r2": training_yosys["metrics"]["test"]["r2"],
                "rf_test_mae": training_yosys["metrics"]["test"]["mae"],
                "cv_5fold_mean_r2": cv_results["metrics"]["r2_mean"],
                "cv_5fold_per_fold_r2": [f["r2"] for f in cv_results["per_fold"]],
                "cv_note": "5-fold KFold (shuffle=True, seed=42) on labels_yosys.csv yielded negative R2 in all 5 folds because dead-code/multi-driver Yosys labels were uncorrelated with 13 surface regex counts.",
                "permutation_faithfulness_score": faith_perm["faithfulness_score"],
            },
            {
                "version_id": "hist-v0.3-xai14-20260820",
                "date": "2026-08-20T20:57-20:59",
                "num_features": 14,
                "label_regime": "14-feature model snapshot (added struct_num_instances)",
                "artifacts": ["shap_values.json", "ablation_study_results.json", "faithfulness_report.json", "latency_benchmark.json"],
                "shap_faithfulness_score": faith_shap["faithfulness_score"],
                "shap_top15_bug_note": f"Requested k=15 on a {faith_shap['correlation_metrics']['num_features']}-feature universe, yielding 14/15.",
                "ablation_top_feature": ablation[0],
                "latency_single_ms": latency["single_module_ml_inference"]["avg_latency_ms"],
                "latency_batch_per_module_ms": latency["batch_ml_inference"]["per_module_latency_ms"],
                "latency_yosys_per_module_ms": latency["real_yosys_synthesis"]["avg_yosys_per_module_ms"],
                "latency_speedup_formatted": latency["speedup_metrics"]["speedup_formatted"],
                "latency_note": "51.17 ms came from 1-row predict() with n_jobs=-1 thread-pool dispatch; 9.33 ms in model_comparison.json came from 75-row batch predict()/75; 548.9x was from an earlier July run (0.3633 ms vs 199.43 ms) kept in stale markdown.",
            },
            {
                "version_id": "hist-v0.4-heur24-20260824",
                "date": "2026-08-24T16:01",
                "num_features": 24,
                "label_regime": "500 heuristic ground_truth_gates.csv rows + 1 regex test_simple_module row (350/75/75 split)",
                "artifacts": ["training_metrics.json", "model.pkl (pre-audit)"],
                "rf_test_r2": training_heur["metrics"]["test"]["r2"],
                "rf_test_mae": training_heur["metrics"]["test"]["mae"],
                "note": "collect_labels.py auto mode silently preferred ground_truth_gates.csv over Yosys; downstream XAI/comparison/validation JSONs were not regenerated after this run.",
            },
        ],
        "real_rtl_pre_audit_recomputation": {
            "all_17": recomputed_all17,
            "excluding_axis_fifo_16": recomputed_no_fifo16,
            "explanation": "Predictions in the pre-audit 13-feature real_rtl_evaluation.json clustered in [43.15, 51.35] because [WIDTH-1:0] parameterized ports gave bitwidth_avg=0. Even after removing axis_fifo (133,594 cells), the remaining 16 modules still had negative R2 (-0.1509) and MAE 385.95 cells.",
        },
    }

    out_path = root / "results" / "historical_reconciliation.json"
    out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload


if __name__ == "__main__":
    build_reconciliation()
    print("[OK] Generated results/historical_reconciliation.json")
