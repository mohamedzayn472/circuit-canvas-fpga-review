"""Manifest consistency, metric recomputation, faithfulness k-bounds, and readiness checks."""

import json
import sys
from pathlib import Path

import numpy as np
from sklearn.metrics import mean_absolute_error, r2_score

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from scripts.compare_faithfulness import FaithfulnessVerifier
from scripts.manifest_utils import FEATURE_ORDER, sha256_file
from scripts.verify_deployment_readiness import verify_readiness


def test_manifest_matches_model_and_active_artifacts():
    results_dir = PROJECT_ROOT / "results"
    manifest = json.loads((results_dir / "manifest.json").read_text(encoding="utf-8"))
    model_sha = sha256_file(PROJECT_ROOT / "models" / "model.pkl")

    assert manifest["model"]["sha256"] == model_sha
    assert manifest["model"]["num_features"] == len(FEATURE_ORDER) == 32
    assert manifest["label_contract"]["unit"] == "generic_yosys_cells"
    assert manifest["label_contract"]["liberty_mapped"] is False

    for fname in [
        "training_metrics.json",
        "faithfulness_report.json",
        "latency_benchmark.json",
        "cv_results.json",
        "real_rtl_evaluation.json",
    ]:
        obj = json.loads((results_dir / fname).read_text(encoding="utf-8"))
        assert obj["run_id"] == manifest["run_id"]
        assert obj["model_sha256"] == model_sha


def test_real_rtl_evaluation_arithmetic_matches_stored_metrics():
    eval_data = json.loads((PROJECT_ROOT / "results" / "real_rtl_evaluation.json").read_text(encoding="utf-8"))
    rows = eval_data["per_module_predictions"]
    assert len(rows) == 17

    yt = np.array([r["actual_gates"] for r in rows], dtype=float)
    yp = np.array([r["predicted_gates"] for r in rows], dtype=float)
    mask = np.array([r["module_id"] != "axis_fifo" for r in rows], dtype=bool)

    assert abs(eval_data["out_of_distribution_metrics"]["r2"] - r2_score(yt, yp)) < 1e-6
    assert abs(eval_data["out_of_distribution_metrics"]["mae"] - mean_absolute_error(yt, yp)) < 1e-4
    assert abs(eval_data["excluding_axis_fifo_metrics"]["r2"] - r2_score(yt[mask], yp[mask])) < 1e-6
    assert abs(eval_data["excluding_axis_fifo_metrics"]["mae"] - mean_absolute_error(yt[mask], yp[mask])) < 1e-4
    assert abs(eval_data["excluding_axis_fifo_metrics"]["median_ae"] - np.median(np.abs(yt[mask] - yp[mask]))) < 1e-4


def test_faithfulness_omits_k_exceeding_feature_universe(tmp_path):
    exp_path = tmp_path / "exp.json"
    abl_path = tmp_path / "abl.json"
    feats = [f"f_{i}" for i in range(10)]
    exp_path.write_text(
        json.dumps({"feature_importance": [{"feature": f, "importance": 10 - i} for i, f in enumerate(feats)]}),
        encoding="utf-8",
    )
    abl_path.write_text(
        json.dumps([{"feature": f, "ablation_score": 10 - i} for i, f in enumerate(feats)]),
        encoding="utf-8",
    )

    verifier = FaithfulnessVerifier(exp_path, abl_path, tmp_path, PROJECT_ROOT / "config" / "config.yaml")
    exp_rank, abl_rank = verifier.extract_feature_rankings()
    overlaps = verifier.compute_top_k_overlap(exp_rank, abl_rank, k_values=(5, 10, 15))

    assert "top_5_overlap" in overlaps
    assert "top_10_overlap" in overlaps
    assert "top_15_overlap" not in overlaps


def test_deployment_readiness_probe_passes():
    summary = verify_readiness()
    assert summary["ready"] is True
    assert summary["yosys_available"] is True
    assert summary["smoke_prediction_cells"] >= 0
