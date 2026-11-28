"""Model Comparison Suite on identical 350/75/75 Yosys-labelled synthetic split."""

import json
import logging
import sys
import time
from pathlib import Path

import lightgbm as lgb
import numpy as np
import xgboost as xgb
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.train_model import ModelTrainer

logging.basicConfig(level=logging.INFO, format='[%(levelname)s] %(asctime)s - %(message)s')
logger = logging.getLogger(__name__)


def run_model_comparison():
    config_path = Path("config/config.yaml")
    features_path = Path("data/features/features.csv")
    labels_path = Path("data/labels/labels.csv")
    results_dir = Path("results")
    results_dir.mkdir(parents=True, exist_ok=True)

    trainer = ModelTrainer(
        features_path=features_path,
        labels_path=labels_path,
        output_path=Path("models/model.pkl"),
        config_path=config_path,
    )
    df = trainer.load_data()
    X, y, _feature_cols = trainer.prepare_data(df)
    X_train, X_val, X_test, y_train, y_val, y_test = trainer.split_data(X, y)

    seed = trainer.config['data']['seed']

    models = {
        "RandomForest": RandomForestRegressor(
            n_estimators=trainer.config['model']['n_estimators'],
            max_depth=trainer.config['model']['max_depth'],
            min_samples_split=trainer.config['model']['min_samples_split'],
            min_samples_leaf=trainer.config['model']['min_samples_leaf'],
            random_state=seed,
            n_jobs=1,
        ),
        "XGBoost": xgb.XGBRegressor(
            n_estimators=150,
            max_depth=6,
            learning_rate=0.08,
            random_state=seed,
            n_jobs=1,
        ),
        "LightGBM": lgb.LGBMRegressor(
            n_estimators=150,
            max_depth=6,
            learning_rate=0.08,
            random_state=seed,
            n_jobs=1,
            verbose=-1,
        ),
        "LinearRegression": LinearRegression(),
    }

    comparison_results = []
    single_row = X_test.iloc[[0]]

    for name, model in models.items():
        logger.info(f"Training and benchmarking {name}...")
        t0 = time.perf_counter()
        model.fit(X_train, y_train)
        t_train = time.perf_counter() - t0

        # Warmup and measure true single-sample prepared-feature latency (n_jobs=1)
        for _ in range(10):
            _ = model.predict(single_row)
        n_single = 200
        t0 = time.perf_counter()
        for _ in range(n_single):
            _ = model.predict(single_row)
        single_sample_ms = ((time.perf_counter() - t0) / n_single) * 1000.0

        # Batch inference latency over test set (amortized per sample)
        n_batch = 50
        t0 = time.perf_counter()
        for _ in range(n_batch):
            _ = model.predict(X_test)
        batch_per_sample_ms = ((time.perf_counter() - t0) / (n_batch * len(X_test))) * 1000.0
        latency_batch_100_ms = batch_per_sample_ms * 100.0

        y_pred = model.predict(X_test)
        r2 = float(r2_score(y_test, y_pred))
        mae = float(mean_absolute_error(y_test, y_pred))
        rmse = float(mean_squared_error(y_test, y_pred) ** 0.5)

        y_val_pred = model.predict(X_val)
        val_r2 = float(r2_score(y_val, y_val_pred))
        val_mae = float(mean_absolute_error(y_val, y_val_pred))

        comparison_results.append({
            "model_name": name,
            "train_time_sec": round(t_train, 4),
            "latency_per_sample_ms": round(single_sample_ms, 4),
            "batch_amortized_per_sample_ms": round(batch_per_sample_ms, 4),
            "latency_batch_100_ms": round(latency_batch_100_ms, 4),
            "val_r2": round(val_r2, 4),
            "val_mae": round(val_mae, 4),
            "test_r2": round(r2, 4),
            "test_mae": round(mae, 4),
            "test_rmse": round(rmse, 4),
            "split": f"{len(X_train)}/{len(X_val)}/{len(X_test)}",
            "label_unit": "generic_yosys_cells",
        })

    json_path = results_dir / "model_comparison.json"
    json_path.write_text(json.dumps(comparison_results, indent=2), encoding="utf-8")

    md_lines = [
        "# Model Comparison Suite Report",
        "",
        "## Overview",
        f"Evaluated on the identical 350/75/75 synthetic split (seed={seed}) targeting Yosys generic synthesized cell count (`synth -top <module>; stat`).",
        "",
        "| Model Name | Test R2 | Test MAE (cells) | Test RMSE | Val R2 | Val MAE | Train (s) | Single Row (ms) | Batch-100 (ms) |",
        "| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
    ]
    for item in comparison_results:
        md_lines.append(
            f"| **{item['model_name']}** | {item['test_r2']:.4f} | {item['test_mae']:.4f} | {item['test_rmse']:.4f} | "
            f"{item['val_r2']:.4f} | {item['val_mae']:.4f} | {item['train_time_sec']:.4f}s | "
            f"{item['latency_per_sample_ms']:.4f}ms | {item['latency_batch_100_ms']:.2f}ms |"
        )
    (results_dir / "model_comparison.md").write_text("\n".join(md_lines), encoding="utf-8")
    print(f"[OK] Model comparison suite completed. Saved to {json_path}")


if __name__ == "__main__":
    run_model_comparison()
