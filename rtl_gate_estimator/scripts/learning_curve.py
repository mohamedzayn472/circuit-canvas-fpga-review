"""Learning curve generator aligned with active Yosys-labelled synthetic cohort."""

import json
import logging
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import train_test_split

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.manifest_utils import LABEL_UNIT
from scripts.train_model import ModelTrainer

logging.basicConfig(level=logging.INFO, format='[%(levelname)s] %(asctime)s - %(message)s')
logger = logging.getLogger(__name__)


def generate_learning_curve():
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
    seed = trainer.config['data']['seed']

    # Hold out a fixed 20% test set (n=100 of 500 -> max 400 training samples)
    X_train_full, X_test, y_train_full, y_test = train_test_split(
        X, y, test_size=0.20, random_state=seed
    )

    sample_sizes = [50, 100, 150, 200, 250, 300, 350, len(X_train_full)]
    sample_sizes = sorted(list(set(s for s in sample_sizes if s <= len(X_train_full))))

    points = []
    for n_samples in sample_sizes:
        if n_samples == len(X_train_full):
            X_tr, y_tr = X_train_full, y_train_full
        else:
            X_tr, _, y_tr, _ = train_test_split(
                X_train_full, y_train_full, train_size=n_samples, random_state=seed
            )

        model = RandomForestRegressor(
            n_estimators=trainer.config['model']['n_estimators'],
            max_depth=trainer.config['model']['max_depth'],
            min_samples_split=trainer.config['model']['min_samples_split'],
            min_samples_leaf=trainer.config['model']['min_samples_leaf'],
            random_state=seed,
            n_jobs=1,
        )
        model.fit(X_tr, y_tr)

        y_tr_pred = model.predict(X_tr)
        y_test_pred = model.predict(X_test)
        base_pred = np.full(shape=(len(y_test),), fill_value=float(np.mean(y_tr)), dtype=float)

        points.append({
            "train_samples": int(n_samples),
            "test_samples": int(len(X_test)),
            "total_dataset_samples": int(len(X)),
            "train_r2": round(float(r2_score(y_tr, y_tr_pred)), 4),
            "train_mae": round(float(mean_absolute_error(y_tr, y_tr_pred)), 4),
            "test_r2": round(float(r2_score(y_test, y_test_pred)), 4),
            "test_mae": round(float(mean_absolute_error(y_test, y_test_pred)), 4),
            "test_rmse": round(float(mean_squared_error(y_test, y_test_pred) ** 0.5), 4),
            "mean_baseline_test_mae": round(float(mean_absolute_error(y_test, base_pred)), 4),
            "mean_baseline_test_r2": round(float(r2_score(y_test, base_pred)), 4),
            "label_unit": LABEL_UNIT,
            "splitter": f"80/20 holdout (seed={seed})",
        })

    json_path = results_dir / "learning_curve.json"
    json_path.write_text(json.dumps(points, indent=2), encoding="utf-8")

    sizes = [d["train_samples"] for d in points]
    test_r2s = [d["test_r2"] for d in points]
    test_maes = [d["test_mae"] for d in points]

    fig, ax1 = plt.subplots(figsize=(8, 5))
    ax1.set_xlabel("Training Set Size (samples)", fontsize=11, fontweight="bold")
    ax1.set_ylabel("Held-Out Test R2", color="#1f77b4", fontsize=11, fontweight="bold")
    ax1.plot(sizes, test_r2s, marker="o", color="#1f77b4", linewidth=2, label="Test R2")
    ax1.tick_params(axis="y", labelcolor="#1f77b4")
    ax1.grid(True, linestyle="--", alpha=0.5)

    ax2 = ax1.twinx()
    ax2.set_ylabel("Held-Out Test MAE (generic cells)", color="#d62728", fontsize=11, fontweight="bold")
    ax2.plot(sizes, test_maes, marker="s", color="#d62728", linewidth=2, linestyle="--", label="Test MAE")
    ax2.tick_params(axis="y", labelcolor="#d62728")

    plt.title("RTL Cell Count Estimator - Learning Curve (Yosys Labels)", fontsize=12, fontweight="bold", pad=15)
    fig.tight_layout()
    plt.savefig(str(results_dir / "learning_curve.png"), dpi=300)
    plt.close()

    print(f"[OK] Learning curve generated at {json_path}")


if __name__ == "__main__":
    generate_learning_curve()
