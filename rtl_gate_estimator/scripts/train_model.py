"""
Model Trainer - Trains Random Forest generic synthesized cell-count estimator.
Usage: python train_model.py --features data/features/features.csv --labels data/labels/labels.csv
"""
import argparse
import json
import logging
import pickle
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd
import sklearn
import yaml
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import GroupKFold, KFold, train_test_split

sys.path.append(str(Path(__file__).parent.parent))
from scripts.manifest_utils import FEATURE_ORDER, LABEL_UNIT

logging.basicConfig(level=logging.INFO, format='[%(levelname)s] %(asctime)s - %(message)s')
logger = logging.getLogger(__name__)


class ModelTrainer:
    """Trains RandomForest model for generic cell count estimation."""

    def __init__(
        self,
        features_path: Path,
        labels_path: Path,
        output_path: Path,
        config_path: Path,
        metrics_path: Path = None,
        catalog_path: Path = None,
    ):
        self.features_path = Path(features_path)
        self.labels_path = Path(labels_path)
        self.output_path = Path(output_path)
        if self.output_path.suffix == '' or self.output_path.is_dir():
            self.output_path = self.output_path / 'model.pkl'
        self.output_path.parent.mkdir(parents=True, exist_ok=True)
        self.config_path = Path(config_path)
        self.config = self._load_config()
        self.metrics_path = Path(
            metrics_path or Path(self.config['paths']['results_dir']) / 'training_metrics.json'
        )
        self.metrics_path.parent.mkdir(parents=True, exist_ok=True)
        default_catalog = Path(self.config['paths']['rtl_dir']) / 'synthetic_catalog.csv'
        self.catalog_path = Path(catalog_path) if catalog_path else default_catalog
        self.run_id = f"run-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}-{uuid.uuid4().hex[:8]}"

    def _load_config(self) -> dict:
        with open(self.config_path, 'r', encoding='utf-8') as f:
            return yaml.safe_load(f)

    def load_data(self) -> pd.DataFrame:
        logger.info(f"Loading features from {self.features_path}")
        features_df = pd.read_csv(self.features_path)
        logger.info(f"Loading labels from {self.labels_path}")
        labels_df = pd.read_csv(self.labels_path)

        extracted = features_df['module_id'].astype(str).str.extract(r'(\d+)')
        features_df['module_id'] = pd.to_numeric(extracted[0], errors='coerce')
        features_df = features_df.dropna(subset=['module_id'])
        features_df['module_id'] = features_df['module_id'].astype(int)

        labels_df['module_id'] = pd.to_numeric(labels_df['module_id'], errors='coerce')
        labels_df = labels_df.dropna(subset=['module_id'])
        labels_df['module_id'] = labels_df['module_id'].astype(int)

        df = features_df.merge(labels_df, on='module_id')
        if self.catalog_path.exists():
            cat_df = pd.read_csv(self.catalog_path)[['module_id', 'template_family']]
            df = df.merge(cat_df, on='module_id', how='left')
        else:
            df['template_family'] = 'synthetic_default'
        df = df.sort_values('module_id').reset_index(drop=True)
        logger.info(f"Merged data: {len(df)} samples")
        return df

    def prepare_data(self, df: pd.DataFrame):
        feature_cols = [c for c in FEATURE_ORDER if c in df.columns]
        if not feature_cols:
            feature_cols = [
                col for col in df.columns
                if col.startswith('struct_') or col.startswith('complex_') or col.startswith('bitwidth_')
            ]
        X = df[feature_cols]
        y = df['gate_count']
        return X, y, feature_cols

    def split_data(self, X, y):
        val_split = self.config['data']['val_split']
        test_split = self.config['data']['test_split']
        seed = self.config['data']['seed']

        X_temp, X_test, y_temp, y_test = train_test_split(X, y, test_size=test_split, random_state=seed)
        val_ratio = val_split / (1 - test_split)
        X_train, X_val, y_train, y_val = train_test_split(X_temp, y_temp, test_size=val_ratio, random_state=seed)
        return X_train, X_val, X_test, y_train, y_val, y_test

    def train_model(self, X_train, y_train):
        mc = self.config['model']
        model = RandomForestRegressor(
            n_estimators=mc['n_estimators'],
            max_depth=mc['max_depth'],
            min_samples_split=mc['min_samples_split'],
            min_samples_leaf=mc['min_samples_leaf'],
            random_state=mc['random_state'],
            n_jobs=1,
            verbose=0,
        )
        model.fit(X_train, y_train)
        return model

    def evaluate_model(self, model, X, y, split_name: str) -> Dict[str, float]:
        y_pred = model.predict(X)
        mse = float(mean_squared_error(y, y_pred))
        mae = float(mean_absolute_error(y, y_pred))
        rmse = float(mse ** 0.5)
        r2 = float(r2_score(y, y_pred))
        med_ae = float(np.median(np.abs(np.asarray(y, dtype=float) - np.asarray(y_pred, dtype=float))))
        logger.info(f"{split_name} - MAE: {mae:.4f}, MedAE: {med_ae:.4f}, R2: {r2:.4f}")
        return {'mse': mse, 'rmse': rmse, 'mae': mae, 'median_ae': med_ae, 'r2': r2}

    @staticmethod
    def _mean_baseline_metrics(y_train, y_eval) -> Dict[str, float]:
        mean_val = float(np.mean(y_train))
        y_base = np.full(shape=(len(y_eval),), fill_value=mean_val, dtype=float)
        y_true = np.asarray(y_eval, dtype=float)
        mse = float(mean_squared_error(y_true, y_base))
        return {
            'train_mean_prediction': mean_val,
            'mse': mse,
            'rmse': float(mse ** 0.5),
            'mae': float(mean_absolute_error(y_true, y_base)),
            'r2': float(r2_score(y_true, y_base)),
        }

    def save_model(
        self,
        model,
        feature_cols: List[str],
        feature_bounds: Dict[str, Dict[str, float]],
        target_bounds: Dict[str, float],
    ):
        model_data = {
            'model': model,
            'feature_columns': feature_cols,
            'feature_bounds': feature_bounds,
            'target_bounds': target_bounds,
            'label_unit': LABEL_UNIT,
            'sklearn_version': sklearn.__version__,
            'run_id': self.run_id,
        }
        with open(self.output_path, 'wb') as f:
            pickle.dump(model_data, f)
        logger.info(f"Model saved to {self.output_path}")

    def save_metrics(
        self,
        *,
        feature_cols: List[str],
        split_sizes: Dict[str, int],
        metrics: Dict[str, Any],
        mean_baseline: Dict[str, Any],
        feature_importance: List[Dict[str, Any]],
    ):
        payload = {
            'run_id': self.run_id,
            'timestamp': datetime.now(timezone.utc).isoformat(),
            'model_type': self.config['model']['type'],
            'target': 'gate_count',
            'label_unit': LABEL_UNIT,
            'num_features': len(feature_cols),
            'feature_columns': feature_cols,
            'split_sizes': split_sizes,
            'metrics': metrics,
            'mean_baseline': mean_baseline,
            'feature_importance': feature_importance,
            'hyperparameters': {
                'n_estimators': self.config['model']['n_estimators'],
                'max_depth': self.config['model']['max_depth'],
                'min_samples_split': self.config['model']['min_samples_split'],
                'min_samples_leaf': self.config['model']['min_samples_leaf'],
                'random_state': self.config['model']['random_state'],
            },
        }
        self.metrics_path.write_text(json.dumps(payload, indent=2), encoding='utf-8')
        logger.info(f"Training metrics saved to {self.metrics_path}")

    def train(self):
        df = self.load_data()
        X, y, feature_cols = self.prepare_data(df)
        X_train, X_val, X_test, y_train, y_val, y_test = self.split_data(X, y)

        model = self.train_model(X_train, y_train)
        train_metrics = self.evaluate_model(model, X_train, y_train, 'Train')
        val_metrics = self.evaluate_model(model, X_val, y_val, 'Val')
        test_metrics = self.evaluate_model(model, X_test, y_test, 'Test')

        mean_baseline = {
            'val': self._mean_baseline_metrics(y_train, y_val),
            'test': self._mean_baseline_metrics(y_train, y_test),
        }

        feature_bounds = {
            col: {
                'min': float(X_train[col].min()),
                'p01': float(X_train[col].quantile(0.01)),
                'p99': float(X_train[col].quantile(0.99)),
                'max': float(X_train[col].max()),
            }
            for col in feature_cols
        }
        target_bounds = {
            'min': float(y_train.min()),
            'median': float(y_train.median()),
            'mean': float(y_train.mean()),
            'max': float(y_train.max()),
        }

        feature_importance = sorted(
            [{'feature': col, 'importance': float(imp)} for col, imp in zip(feature_cols, model.feature_importances_)],
            key=lambda item: item['importance'],
            reverse=True,
        )

        self.save_metrics(
            feature_cols=feature_cols,
            split_sizes={'train': len(X_train), 'val': len(X_val), 'test': len(X_test)},
            metrics={'train': train_metrics, 'val': val_metrics, 'test': test_metrics},
            mean_baseline=mean_baseline,
            feature_importance=feature_importance,
        )
        self.save_model(model, feature_cols, feature_bounds, target_bounds)
        return model, test_metrics

    def cross_validate(self, k: int = 5):
        """Perform 5-fold KFold and template-family GroupKFold CV with mean baseline comparison."""
        df = self.load_data()
        X, y, feature_cols = self.prepare_data(df)
        seed = self.config['data']['seed']

        kf = KFold(n_splits=k, shuffle=True, random_state=seed)
        r2_scores, mae_scores, rmse_scores = [], [], []
        base_r2_scores, base_mae_scores = [], []
        per_fold = []

        for fold, (train_idx, val_idx) in enumerate(kf.split(X), start=1):
            X_tr, y_tr = X.iloc[train_idx], y.iloc[train_idx]
            X_va, y_va = X.iloc[val_idx], y.iloc[val_idx]

            model = self.train_model(X_tr, y_tr)
            y_pred = model.predict(X_va)

            r2_v = float(r2_score(y_va, y_pred))
            mae_v = float(mean_absolute_error(y_va, y_pred))
            rmse_v = float(mean_squared_error(y_va, y_pred) ** 0.5)
            base = self._mean_baseline_metrics(y_tr, y_va)

            r2_scores.append(r2_v)
            mae_scores.append(mae_v)
            rmse_scores.append(rmse_v)
            base_r2_scores.append(base['r2'])
            base_mae_scores.append(base['mae'])
            per_fold.append({
                'fold': fold,
                'train_size': int(len(train_idx)),
                'val_size': int(len(val_idx)),
                'r2': r2_v,
                'mae': mae_v,
                'rmse': rmse_v,
                'mean_baseline_r2': base['r2'],
                'mean_baseline_mae': base['mae'],
            })

        group_cv = []
        if 'template_family' in df.columns and df['template_family'].nunique() >= 2:
            n_groups = min(k, int(df['template_family'].nunique()))
            gkf = GroupKFold(n_splits=n_groups)
            for fold, (train_idx, val_idx) in enumerate(gkf.split(X, y, groups=df['template_family']), start=1):
                X_tr, y_tr = X.iloc[train_idx], y.iloc[train_idx]
                X_va, y_va = X.iloc[val_idx], y.iloc[val_idx]
                model = self.train_model(X_tr, y_tr)
                y_pred = model.predict(X_va)
                held_families = sorted(df.iloc[val_idx]['template_family'].unique().tolist())
                base = self._mean_baseline_metrics(y_tr, y_va)
                group_cv.append({
                    'fold': fold,
                    'held_out_families': held_families,
                    'val_size': int(len(val_idx)),
                    'r2': float(r2_score(y_va, y_pred)),
                    'mae': float(mean_absolute_error(y_va, y_pred)),
                    'rmse': float(mean_squared_error(y_va, y_pred) ** 0.5),
                    'mean_baseline_mae': base['mae'],
                })

        cv_payload = {
            'run_id': self.run_id,
            'k_folds': k,
            'total_samples': int(len(X)),
            'splitter': f'KFold(n_splits={k}, shuffle=True, random_state={seed})',
            'label_unit': LABEL_UNIT,
            'num_features': len(feature_cols),
            'metrics': {
                'r2_mean': float(np.mean(r2_scores)),
                'r2_std': float(np.std(r2_scores)),
                'mae_mean': float(np.mean(mae_scores)),
                'mae_std': float(np.std(mae_scores)),
                'rmse_mean': float(np.mean(rmse_scores)),
                'rmse_std': float(np.std(rmse_scores)),
                'mean_baseline_r2_mean': float(np.mean(base_r2_scores)),
                'mean_baseline_mae_mean': float(np.mean(base_mae_scores)),
            },
            'per_fold': per_fold,
            'group_kfold_by_template_family': group_cv,
        }

        cv_path = Path(self.config['paths']['results_dir']) / 'cv_results.json'
        cv_path.parent.mkdir(parents=True, exist_ok=True)
        cv_path.write_text(json.dumps(cv_payload, indent=2), encoding='utf-8')
        return cv_payload


def main():
    parser = argparse.ArgumentParser(description='Train gate count model')
    parser.add_argument('--features', type=str, required=True, help='Features CSV file')
    parser.add_argument('--labels', type=str, required=True, help='Labels CSV file')
    parser.add_argument('--output', type=str, default='models/model.pkl', help='Output model path')
    parser.add_argument('--metrics-output', type=str, default='results/training_metrics.json', help='Training metrics JSON path')
    parser.add_argument('--config', type=str, default='config/config.yaml', help='Config file')
    parser.add_argument('--cross-validate', action='store_true', help='Run k-fold cross validation')
    parser.add_argument('--k-folds', type=int, default=5, help='Number of CV folds')
    args = parser.parse_args()

    trainer = ModelTrainer(args.features, args.labels, args.output, args.config, metrics_path=args.metrics_output)
    if args.cross_validate:
        trainer.cross_validate(k=args.k_folds)
    else:
        trainer.train()


if __name__ == '__main__':
    main()
