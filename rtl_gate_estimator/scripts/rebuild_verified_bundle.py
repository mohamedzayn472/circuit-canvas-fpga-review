"""Rebuild the complete Yosys-grounded model bundle, metrics, XAI reports, and manifest."""

from __future__ import annotations

import json
import os
import shutil
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
os.chdir(PROJECT_ROOT)
sys.path.insert(0, str(PROJECT_ROOT))

from run_pipeline import RTLGateCountPipeline
from scripts.benchmark_latency import LatencyBenchmarker
from scripts.build_historical_reconciliation import build_reconciliation
from scripts.compute_permutation_importance import compute_permutation_importance
from scripts.compare_faithfulness import FaithfulnessVerifier
from scripts.evaluate_heldout_families import evaluate_heldout_families
from scripts.evaluate_real_rtl import evaluate_real_rtl
from scripts.learning_curve import generate_learning_curve
from scripts.manifest_utils import build_manifest, sha256_file, stamp_artifact
from scripts.train_model import ModelTrainer
from scripts.train_model_comparison import run_model_comparison
from scripts.utils import ConfigLoader


def _clean_generated_synthetic_data() -> None:
    rtl_dir = PROJECT_ROOT / "data" / "rtl"
    if rtl_dir.exists():
        for vf in rtl_dir.glob("*.v"):
            vf.unlink()
    synth_dir = PROJECT_ROOT / "data" / "labels" / "synthesis"
    if synth_dir.exists():
        shutil.rmtree(synth_dir, ignore_errors=True)
    raw_logs = PROJECT_ROOT / "data" / "labels" / "yosys_raw_logs"
    if raw_logs.exists():
        shutil.rmtree(raw_logs, ignore_errors=True)


def rebuild_all() -> None:
    config_path = PROJECT_ROOT / "config" / "config.yaml"
    config = ConfigLoader.load_config(str(config_path))
    results_dir = PROJECT_ROOT / "results"
    model_path = PROJECT_ROOT / "models" / "model.pkl"
    features_path = PROJECT_ROOT / "data" / "features" / "features.csv"
    labels_path = PROJECT_ROOT / "data" / "labels" / "labels.csv"

    print("1. Cleaning stale synthetic files and running 7-phase Yosys pipeline...")
    _clean_generated_synthetic_data()
    pipeline = RTLGateCountPipeline(str(config_path.relative_to(PROJECT_ROOT)), project_root=PROJECT_ROOT)
    pipeline.run(num_samples=500, label_method="yosys")

    training_metrics = json.loads((results_dir / "training_metrics.json").read_text(encoding="utf-8"))
    run_id = training_metrics["run_id"]
    model_sha256 = sha256_file(model_path)

    print("2. Running 5-fold KFold and template-family GroupKFold CV...")
    trainer = ModelTrainer(features_path, labels_path, model_path, config_path)
    trainer.run_id = run_id
    trainer.cross_validate(k=5)

    print("3. Computing permutation importance & permutation faithfulness...")
    compute_permutation_importance(
        model_path=model_path,
        features_path=features_path,
        labels_path=labels_path,
        output_path=results_dir / "permutation_importance.json",
        n_repeats=10,
    )
    FaithfulnessVerifier(
        results_dir / "permutation_importance.json",
        results_dir / "ablation_study_results.json",
        results_dir,
        config_path,
        method="permutation",
    ).run()

    print("4. Generating learning curve, model comparison, and latency benchmarks...")
    generate_learning_curve()
    run_model_comparison()
    LatencyBenchmarker(model_path, features_path, PROJECT_ROOT / "data" / "rtl", results_dir, num_modules=100).run()

    print("5. Evaluating held-out real RTL (n=17 & n=16) and held-out RTL families...")
    evaluate_real_rtl()
    evaluate_heldout_families()

    print("6. Generating historical reconciliation and canonical manifest.json...")
    build_reconciliation(PROJECT_ROOT)
    import pickle
    model_bundle = pickle.loads(model_path.read_bytes())
    manifest = build_manifest(
        run_id=run_id,
        model_path=model_path,
        model_bundle=model_bundle,
        features_path=features_path,
        labels_path=labels_path,
        training_metrics=training_metrics,
        config=config,
    )
    (results_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    # Stamp every active JSON artifact with matching run_id and model_sha256
    active_json_files = [
        "training_metrics.json",
        "model_comparison.json",
        "faithfulness_report.json",
        "faithfulness_report_permutation.json",
        "latency_benchmark.json",
        "learning_curve.json",
        "cv_results.json",
        "real_rtl_evaluation.json",
        "heldout_families_evaluation.json",
        "ablation_study_results.json",
        "shap_values.json",
        "permutation_importance.json",
        "pipeline_summary.json",
    ]
    for fname in active_json_files:
        fpath = results_dir / fname
        if fpath.exists():
            data = json.loads(fpath.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                stamped = stamp_artifact(data, run_id=run_id, model_sha256=model_sha256)
                fpath.write_text(json.dumps(stamped, indent=2), encoding="utf-8")
            elif isinstance(data, list):
                # Wrap? Keep list schema intact for existing consumers, and stamp metadata inside items
                stamped_list = [
                    {**item, "run_id": run_id, "model_sha256": model_sha256} if isinstance(item, dict) else item
                    for item in data
                ]
                fpath.write_text(json.dumps(stamped_list, indent=2), encoding="utf-8")

    print(f"[OK] Rebuild complete. run_id={run_id}, model_sha256={model_sha256}")


if __name__ == "__main__":
    rebuild_all()
