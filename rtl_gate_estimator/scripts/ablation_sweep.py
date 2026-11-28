"""
Ablation Sweep - Performs systematic mean-replacement feature ablation studies.
Measures mean |Δ prediction| (generic synthesized cells) and held-out ΔR² when labels are provided.
"""
import argparse
import json
import logging
import pickle
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd
from sklearn.metrics import r2_score

logging.basicConfig(level=logging.INFO, format='[%(levelname)s] %(asctime)s - %(message)s')
logger = logging.getLogger(__name__)


class AblationStudy:
    """Performs feature ablation studies to evaluate model sensitivity."""

    def __init__(self, model_path: Path, features_path: Path, output_dir: Path, config_path: Path, labels_path: Optional[Path] = None):
        self.model_path = Path(model_path)
        self.features_path = Path(features_path)
        self.labels_path = Path(labels_path) if labels_path else None
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.config_path = Path(config_path)

        with open(self.model_path, 'rb') as f:
            model_data = pickle.load(f)

        self.model = model_data['model']
        if hasattr(self.model, 'n_jobs'):
            self.model.n_jobs = 1
        self.feature_columns = list(model_data['feature_columns'])

    def load_data(self):
        df = pd.read_csv(self.features_path)
        extracted = df['module_id'].astype(str).str.extract(r'(\d+)')
        df['module_id'] = pd.to_numeric(extracted[0], errors='coerce')
        df = df.dropna(subset=['module_id'])
        df['module_id'] = df['module_id'].astype(int)
        df = df.sort_values('module_id').reset_index(drop=True)

        y = None
        if self.labels_path and self.labels_path.exists():
            ldf = pd.read_csv(self.labels_path)
            ldf['module_id'] = pd.to_numeric(ldf['module_id'], errors='coerce')
            ldf = ldf.dropna(subset=['module_id'])
            ldf['module_id'] = ldf['module_id'].astype(int)
            merged = df.merge(ldf, on='module_id')
            return merged[self.feature_columns], merged['gate_count'].to_numpy(dtype=float)

        return df[self.feature_columns], y

    def run_feature_importance_ablation(self, X: pd.DataFrame, y: Optional[np.ndarray] = None):
        """Measure mean absolute prediction change (generic cells) under column-mean replacement."""
        baseline_pred = self.model.predict(X)
        baseline_r2 = float(r2_score(y, baseline_pred)) if y is not None else None
        results = []

        for feature in self.feature_columns:
            X_ablated = X.copy()
            X_ablated[feature] = X_ablated[feature].mean()
            pred_ablated = self.model.predict(X_ablated)
            pred_diff = float(np.abs(pred_ablated - baseline_pred).mean())

            r2_drop = None
            if y is not None and baseline_r2 is not None:
                ablated_r2 = float(r2_score(y, pred_ablated))
                r2_drop = float(baseline_r2 - ablated_r2)

            results.append({
                'feature': feature,
                'ablation_score': pred_diff,
                'mean_abs_pred_change_cells': pred_diff,
                'r2_drop': r2_drop,
                'unit': 'generic_yosys_cells',
                'perturbation': 'mean_replacement',
                'cohort_size': int(len(X)),
            })

        return sorted(results, key=lambda x: x['ablation_score'], reverse=True)

    def save_results(self, results):
        output_path = self.output_dir / 'ablation_study_results.json'
        output_path.write_text(json.dumps(results, indent=2), encoding='utf-8')
        logger.info(f"Ablation results saved to {output_path}")

    def run(self):
        X, y = self.load_data()
        results = self.run_feature_importance_ablation(X, y)
        self.save_results(results)
        return results


def main():
    parser = argparse.ArgumentParser(description='Run feature ablation study')
    parser.add_argument('--model', type=str, required=True, help='Trained model path')
    parser.add_argument('--features', type=str, required=True, help='Features CSV file')
    parser.add_argument('--labels', type=str, default=None, help='Labels CSV file (optional for delta R2)')
    parser.add_argument('--output', type=str, default='results', help='Output directory')
    parser.add_argument('--config', type=str, default='config/config.yaml', help='Config file')
    args = parser.parse_args()

    study = AblationStudy(args.model, args.features, args.output, args.config, labels_path=args.labels)
    study.run()


if __name__ == '__main__':
    main()
