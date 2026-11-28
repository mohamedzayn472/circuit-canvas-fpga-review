"""Deployment readiness check: verifies manifest, model load, Yosys/Icarus, and 1 known-valid inference."""

from __future__ import annotations

import json
import os
import pickle
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
os.chdir(PROJECT_ROOT)
sys.path.insert(0, str(PROJECT_ROOT))

from scripts.elaborate_rtl import elaborate_and_synthesize
from scripts.manifest_utils import find_iverilog_binary_strict, find_yosys_binary_strict, sha256_file
from scripts.predict import predict_from_content
from scripts.utils import ConfigLoader


def verify_readiness() -> dict:
    manifest_path = PROJECT_ROOT / "results" / "manifest.json"
    model_path = PROJECT_ROOT / "models" / "model.pkl"
    if not manifest_path.exists():
        raise RuntimeError(f"Missing manifest: {manifest_path}")
    if not model_path.exists():
        raise RuntimeError(f"Missing model bundle: {model_path}")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    actual_sha = sha256_file(model_path)
    expected_sha = manifest.get("model", {}).get("sha256")
    if actual_sha != expected_sha:
        raise RuntimeError(f"Model SHA-256 mismatch: expected {expected_sha}, got {actual_sha}")

    bundle = pickle.loads(model_path.read_bytes())
    if list(bundle.get("feature_columns", [])) != list(manifest["model"]["feature_columns"]):
        raise RuntimeError("Model feature_columns do not match manifest.json")

    yosys_bin = find_yosys_binary_strict()
    iverilog_bin = find_iverilog_binary_strict()
    if not yosys_bin:
        raise RuntimeError("Yosys binary unavailable")

    config = ConfigLoader.load_config(str(PROJECT_ROOT / "config" / "config.yaml"))
    known_valid = "module readiness_and(input wire a, input wire b, output wire y); assign y = a & b; endmodule\n"
    elab = elaborate_and_synthesize(known_valid, target="asic", display_name="readiness_and.v")
    if not elab.get("ok"):
        raise RuntimeError(f"Readiness elaboration failed: {elab}")
    pred = predict_from_content(
        elab["canonical_source"],
        config=config,
        model_path=model_path,
        display_name="readiness_and.v",
        use_shap=True,
        is_json=True,
    )
    if not isinstance(pred.get("gate_count"), int) or pred["gate_count"] < 0:
        raise RuntimeError(f"Unexpected readiness prediction: {pred}")

    repo_root = PROJECT_ROOT.parent
    required_public_reviews = [
        ("fifo16_to_fifo512_pass", "PASS"),
        ("fifo16_to_oversized_reserve_fail", "FAIL"),
    ]
    public_reviews_checked = []
    for folder, expected_verdict in required_public_reviews:
        rpath = repo_root / "examples" / "streaming_daq" / "reviews" / folder / "review.json"
        if not rpath.exists():
            raise RuntimeError(f"Missing curated public demo review: {rpath}")
        raw_text = rpath.read_text(encoding="utf-8")
        if "C:\\Users\\" in raw_text or "C:/Users/" in raw_text or "/home/" in raw_text:
            raise RuntimeError(f"Public demo review leaks workstation path: {rpath}")
        doc = json.loads(raw_text)
        if doc.get("schema_version") != "1.0.0" or (doc.get("decision") or {}).get("verdict") != expected_verdict:
            raise RuntimeError(f"Unexpected schema or verdict in public demo review: {rpath}")
        public_reviews_checked.append(folder)

    return {
        "ready": True,
        "run_id": manifest["run_id"],
        "model_sha256": actual_sha,
        "yosys_available": bool(yosys_bin),
        "iverilog_available": bool(iverilog_bin),
        "smoke_prediction_cells": pred["gate_count"],
        "smoke_yosys_cells": elab["synthesis"]["cell_count"],
        "public_demo_reviews": public_reviews_checked,
    }


if __name__ == "__main__":
    summary = verify_readiness()
    print(json.dumps(summary, indent=2))
