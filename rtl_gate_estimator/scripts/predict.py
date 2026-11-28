"""
RTL Gate Count Predictor — single-file and content inference.

Loads the trained model (models/model.pkl) and runs prediction on Verilog RTL,
returning finite numeric estimates, applicability signals, and TreeSHAP attributions.
"""
import argparse
import json
import logging
import math
import pickle
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

sys.path.append(str(Path(__file__).parent.parent))
from scripts.extract_features import RTLFeatureExtractor
from scripts.manifest_utils import LABEL_UNIT, LABEL_UNIT_DISPLAY, sha256_file
from scripts.utils import ConfigLoader

logging.basicConfig(
    level=logging.INFO,
    format='[%(levelname)s] %(asctime)s - %(message)s',
)
logger = logging.getLogger(__name__)


def load_model(model_path: Path) -> Dict[str, Any]:
    """Load trained model bundle from pickle file."""
    if not model_path.exists():
        logger.error(f"Model file not found: {model_path}")
        sys.exit(1)
    with open(model_path, 'rb') as f:
        bundle = pickle.load(f)
    return bundle


def assess_applicability(
    verilog_content: str,
    features: Dict[str, Any],
    bundle: Dict[str, Any],
    predicted_value: float,
) -> Dict[str, Any]:
    """Assess whether the input RTL sits inside the synthetic training domain."""
    reasons: List[str] = []
    bounds = bundle.get("feature_bounds") or {}
    target_bounds = bundle.get("target_bounds") or {}

    if re.search(r"\b(?:reg|logic|wire)\s+\[[^\]]+\]\s+[a-zA-Z_]\w*\s*\[[^\]]+\]", verilog_content):
        reasons.append("Contains unpacked memory array declarations absent from synthetic training blocks.")

    num_instances = float(features.get("struct_num_instances", 0) or 0)
    if num_instances > 0:
        reasons.append(f"Contains {int(num_instances)} submodule instance(s); training corpus consists of single-module blocks.")

    max_bw = float(features.get("bitwidth_max", 1) or 1)
    bw_bounds = bounds.get("bitwidth_max")
    if bw_bounds and max_bw > float(bw_bounds.get("max", 32)):
        reasons.append(f"Max bus width ({int(max_bw)} bits) exceeds training maximum ({int(bw_bounds['max'])} bits).")

    chars = float(features.get("complex_chars", 0) or 0)
    chars_bounds = bounds.get("complex_chars")
    if chars_bounds and chars > float(chars_bounds.get("max", 5010)):
        reasons.append(f"Source length ({int(chars)} chars) exceeds training maximum ({int(chars_bounds['max'])} chars).")

    if target_bounds and predicted_value > float(target_bounds.get("max", 1e9)):
        reasons.append("Predicted count exceeds observed synthetic training range.")

    status = "out_of_domain" if reasons else "in_domain"
    return {
        "status": status,
        "in_domain": not reasons,
        "reasons": reasons or ["Input structure falls within the synthetic training feature range."],
    }


def predict_from_content(
    verilog_content: str,
    *,
    config: dict,
    model_path: Path,
    display_name: str = "design.v",
    use_shap: bool = True,
    is_json: bool = False,
) -> Dict[str, Any]:
    """Predict generic cell count from Verilog text and compute TreeSHAP attributions."""
    extractor = RTLFeatureExtractor(config)
    is_valid, validation_error = extractor.validate_verilog(verilog_content)
    if not is_valid:
        raise ValueError(validation_error)

    features = extractor.extract_features_from_content(verilog_content, display_name)
    if features is None:
        raise ValueError("Feature extraction failed — check RTL file is valid Verilog.")

    feature_df = pd.DataFrame([features])
    bundle = load_model(model_path)
    model = bundle['model']
    feature_cols = list(bundle.get('feature_columns', [c for c in feature_df.columns if c != 'module_id']))
    scaler = bundle.get('scaler', None)

    if hasattr(model, "n_jobs"):
        model.n_jobs = 1

    if 'struct_num_instances' not in feature_cols and 'struct_num_instances' in feature_df.columns:
        feature_df['struct_num_wires'] = feature_df.get('struct_num_wires', 0) + feature_df['struct_num_instances']

    for col in feature_cols:
        if col not in feature_df.columns:
            feature_df[col] = 0

    X = feature_df[feature_cols]
    X_scaled = scaler.transform(X) if scaler is not None else X

    raw_array = model.predict(X_scaled)
    if raw_array is None or len(raw_array) == 0:
        raise RuntimeError("Model returned empty prediction.")
    raw_pred = float(raw_array[0])
    if not math.isfinite(raw_pred):
        raise RuntimeError(f"Model returned non-finite prediction: {raw_pred!r}")

    predicted_gate_count = max(0, int(round(raw_pred)))

    # Tree spread across ensemble estimators for uncertainty interval
    tree_std = 0.0
    p10 = raw_pred
    p90 = raw_pred
    if hasattr(model, "estimators_") and len(model.estimators_) > 0:
        X_arr = X_scaled.to_numpy() if hasattr(X_scaled, "to_numpy") else np.asarray(X_scaled)
        tree_preds = np.array([float(est.predict(X_arr)[0]) for est in model.estimators_], dtype=float)
        tree_std = float(np.std(tree_preds))
        p10 = float(np.percentile(tree_preds, 10))
        p90 = float(np.percentile(tree_preds, 90))

    shap_data: List[Dict[str, Any]] = []
    expected_value: Optional[float] = None
    if use_shap:
        try:
            import shap
            explainer = shap.TreeExplainer(model)
            shap_values = explainer.shap_values(X_scaled)
            shap_row = shap_values[0] if getattr(shap_values, "ndim", 1) > 1 else shap_values

            ev = explainer.expected_value
            if isinstance(ev, np.ndarray):
                expected_value = float(np.ravel(ev)[0])
            else:
                expected_value = float(ev)

            shap_series = pd.Series(shap_row, index=feature_cols)
            shap_sorted = shap_series.reindex(shap_series.abs().sort_values(ascending=False).index)

            for feat, val in shap_sorted.head(10).items():
                raw_val = float(feature_df[feat].iloc[0])
                shap_data.append({
                    'feature': feat,
                    'importance': round(float(val), 4),
                    'raw_value': round(raw_val, 4),
                })
        except ImportError:
            logger.warning("SHAP not installed — skipping explanation.")
        except Exception as e:
            logger.warning(f"SHAP explanation failed: {e}")

    clean_features = {col: float(feature_df[col].iloc[0]) for col in feature_cols}
    applicability = assess_applicability(verilog_content, clean_features, bundle, raw_pred)

    return {
        "gate_count": predicted_gate_count,
        "raw_prediction": round(raw_pred, 4),
        "tree_std": round(tree_std, 4),
        "interval_p10": round(max(0.0, p10), 2),
        "interval_p90": round(max(0.0, p90), 2),
        "expected_value": round(expected_value, 4) if expected_value is not None else None,
        "unit": bundle.get("label_unit", LABEL_UNIT),
        "unit_display": LABEL_UNIT_DISPLAY,
        "model_sha256": sha256_file(model_path),
        "run_id": bundle.get("run_id"),
        "features": clean_features,
        "shap_values": shap_data,
        "applicability": applicability,
    }


def predict_single(
    rtl_path: Path,
    config: dict,
    model_path: Path,
    use_shap: bool = True,
    is_json: bool = False,
) -> Tuple[int, Dict[str, float], List[Dict[str, Any]]]:
    """Predict gate count for a single RTL file and return (gate_count, features, shap_data)."""
    if not rtl_path.exists():
        logger.error(f"RTL file not found: {rtl_path}")
        sys.exit(1)

    with open(rtl_path, 'r', encoding='utf-8-sig') as f:
        verilog_content = f.read()

    try:
        res = predict_from_content(
            verilog_content,
            config=config,
            model_path=model_path,
            display_name=rtl_path.name,
            use_shap=use_shap,
            is_json=is_json,
        )
    except ValueError as exc:
        logger.error(f"Invalid Verilog: {exc}")
        if is_json:
            print(json.dumps({'error': str(exc)}))
        sys.exit(1)

    if not is_json:
        print("\n" + "=" * 55)
        print(f"  RTL File  : {rtl_path.name}")
        print(f"  Estimated Generic Cells : {res['gate_count']:,}")
        print("=" * 55)

    return res["gate_count"], res["features"], res["shap_values"]


def main():
    parser = argparse.ArgumentParser(description='Predict generic cell count for a single RTL Verilog file')
    parser.add_argument('--input', '-i', required=True, help='Path to the RTL .v file to predict on')
    parser.add_argument('--model', '-m', default='models/model.pkl', help='Path to trained model.pkl')
    parser.add_argument('--config', '-c', default='config/config.yaml', help='Path to config.yaml')
    parser.add_argument('--no-shap', action='store_true', help='Skip SHAP explanation')
    parser.add_argument('--json', action='store_true', help='Output result as JSON')
    args = parser.parse_args()

    if args.json:
        logging.getLogger().setLevel(logging.WARNING)

    config = ConfigLoader.load_config(args.config)
    rtl_path = Path(args.input)
    model_path = Path(args.model)

    with open(rtl_path, 'r', encoding='utf-8-sig') as f:
        verilog_content = f.read()

    try:
        res = predict_from_content(
            verilog_content,
            config=config,
            model_path=model_path,
            display_name=rtl_path.name,
            use_shap=not args.no_shap,
            is_json=args.json,
        )
    except ValueError as exc:
        if args.json:
            print(json.dumps({'error': str(exc)}))
        sys.exit(1)

    if args.json:
        result = {
            'file': str(rtl_path),
            'predicted_gate_count': res['gate_count'],
            'raw_prediction': res['raw_prediction'],
            'expected_value': res['expected_value'],
            'unit': res['unit'],
            'model_sha256': res['model_sha256'],
            'features': res['features'],
            'shap_values': res['shap_values'],
            'applicability': res['applicability'],
        }
        print(json.dumps(result, indent=2))
    else:
        print(f"\nEstimated generic synthesized cells ({rtl_path.name}): {res['gate_count']}")


if __name__ == '__main__':
    main()
