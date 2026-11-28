"""
Faithfulness Verifier - Compares explanation rankings (SHAP / Permutation) against
mean-replacement ablation sensitivity rankings.
"""
import argparse
import json
import logging
from pathlib import Path

import numpy as np
from scipy.stats import kendalltau, spearmanr

logging.basicConfig(level=logging.INFO, format='[%(levelname)s] %(asctime)s - %(message)s')
logger = logging.getLogger(__name__)


class FaithfulnessVerifier:
    """Verifies rank agreement between XAI attributions and ablation sensitivity."""

    def __init__(self, explanation_path: Path, ablation_path: Path, output_dir: Path, config_path: Path, method: str = 'shap'):
        self.explanation_path = Path(explanation_path)
        self.ablation_path = Path(ablation_path)
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.config_path = Path(config_path)
        self.method = method.lower()

        self.explanation_data = json.loads(self.explanation_path.read_text(encoding='utf-8'))
        self.ablation_data = json.loads(self.ablation_path.read_text(encoding='utf-8'))

    def extract_feature_rankings(self):
        if isinstance(self.explanation_data, dict) and 'feature_importance' in self.explanation_data:
            exp_importance = {item['feature']: float(item['importance']) for item in self.explanation_data['feature_importance']}
        elif isinstance(self.explanation_data, list):
            exp_importance = {item['feature']: float(item['importance']) for item in self.explanation_data}
        else:
            raise ValueError(f"Unrecognized explanation data format in {self.explanation_path}")

        exp_ranking = sorted(exp_importance.items(), key=lambda x: x[1], reverse=True)
        ablation_importance = {item['feature']: float(item['ablation_score']) for item in self.ablation_data}
        ablation_ranking = sorted(ablation_importance.items(), key=lambda x: x[1], reverse=True)
        return exp_ranking, ablation_ranking

    def compute_rank_correlation(self, exp_ranking, ablation_ranking):
        exp_dict = dict(exp_ranking)
        ablation_dict = dict(ablation_ranking)
        common_features = sorted(set(exp_dict.keys()) & set(ablation_dict.keys()))
        if not common_features:
            return None

        exp_vals = [exp_dict[f] for f in common_features]
        ablation_vals = [ablation_dict[f] for f in common_features]

        spearman_corr, spearman_p = spearmanr(exp_vals, ablation_vals)
        kendall_corr, kendall_p = kendalltau(exp_vals, ablation_vals)

        return {
            'spearman_correlation': float(0.0 if np.isnan(spearman_corr) else spearman_corr),
            'spearman_p_value': float(1.0 if np.isnan(spearman_p) else spearman_p),
            'kendall_correlation': float(0.0 if np.isnan(kendall_corr) else kendall_corr),
            'kendall_p_value': float(1.0 if np.isnan(kendall_p) else kendall_p),
            'num_features': len(common_features),
        }

    def compute_top_k_overlap(self, exp_ranking, ablation_ranking, k_values=(5, 10, 15)):
        universe_size = min(len(exp_ranking), len(ablation_ranking))
        overlap_results = {}
        for requested_k in k_values:
            if requested_k <= 0 or requested_k > universe_size:
                # Omit unsupported k values larger than the feature universe.
                continue
            exp_top = [f[0] for f in exp_ranking[:requested_k]]
            abl_top = [f[0] for f in ablation_ranking[:requested_k]]
            shared = [f for f in exp_top if f in set(abl_top)]
            overlap_results[f'top_{requested_k}_overlap'] = len(shared)
            overlap_results[f'top_{requested_k}_k'] = requested_k
            overlap_results[f'top_{requested_k}_overlap_ratio'] = float(len(shared) / requested_k)
            overlap_results[f'top_{requested_k}_features'] = shared
        return overlap_results

    def compute_faithfulness_score(self, correlation_results, overlap_results):
        spearman_weight = 0.4
        kendall_weight = 0.3
        overlap_weight = 0.3
        spearman_normalized = (correlation_results['spearman_correlation'] + 1) / 2
        kendall_normalized = (correlation_results['kendall_correlation'] + 1) / 2
        overlap_ratios = [v for k, v in overlap_results.items() if 'overlap_ratio' in k]
        avg_overlap = float(np.mean(overlap_ratios)) if overlap_ratios else 0.0
        return float(
            spearman_weight * spearman_normalized
            + kendall_weight * kendall_normalized
            + overlap_weight * avg_overlap
        )

    def generate_report(self, correlation_results, overlap_results, faithfulness_score, exp_ranking, ablation_ranking):
        method_label = self.method.upper()
        cohort_size = None
        if isinstance(self.explanation_data, dict):
            cohort_size = self.explanation_data.get('num_samples')
        if cohort_size is None and self.ablation_data:
            cohort_size = self.ablation_data[0].get('cohort_size')

        return {
            'method': self.method,
            'metric_type': 'global_rank_agreement_score',
            'formula': '0.4 * ((spearman + 1) / 2) + 0.3 * ((kendall + 1) / 2) + 0.3 * mean(top_k_overlap_ratios)',
            'evaluated_cohort_size': cohort_size,
            'perturbation_protocol': 'mean_replacement',
            'faithfulness_score': faithfulness_score,
            'correlation_metrics': correlation_results,
            'overlap_metrics': overlap_results,
            'explanation_ranking': [
                {'rank': idx + 1, 'feature': feat, 'score': float(score)}
                for idx, (feat, score) in enumerate(exp_ranking)
            ],
            'ablation_ranking': [
                {'rank': idx + 1, 'feature': feat, 'score': float(score)}
                for idx, (feat, score) in enumerate(ablation_ranking)
            ],
            'interpretation': self._interpret_score(faithfulness_score, method_label),
        }

    def _interpret_score(self, score, method_label):
        if score >= 0.8:
            return f"High rank agreement - {method_label} global feature ordering aligns closely with mean-replacement ablation"
        if score >= 0.6:
            return f"Moderate rank agreement - {method_label} global feature ordering reasonably aligns with mean-replacement ablation"
        if score >= 0.4:
            return f"Low rank agreement - {method_label} global feature ordering has limited alignment with mean-replacement ablation"
        return f"Poor rank agreement - {method_label} global feature ordering does not align well with mean-replacement ablation"

    def save_report(self, report):
        filename = 'faithfulness_report_permutation.json' if self.method == 'permutation' else 'faithfulness_report.json'
        output_path = self.output_dir / filename
        output_path.write_text(json.dumps(report, indent=2), encoding='utf-8')

        js_filename = 'faithfulness_report_permutation.js' if self.method == 'permutation' else 'faithfulness_report.js'
        js_output_path = self.output_dir / js_filename
        var_name = 'FAITHFULNESS_REPORT_PERMUTATION' if self.method == 'permutation' else 'FAITHFULNESS_REPORT'
        js_output_path.write_text(f"const {var_name} = {json.dumps(report, indent=2)};\n", encoding='utf-8')

    def run(self):
        exp_ranking, ablation_ranking = self.extract_feature_rankings()
        correlation_results = self.compute_rank_correlation(exp_ranking, ablation_ranking)
        if correlation_results is None:
            return None
        overlap_results = self.compute_top_k_overlap(exp_ranking, ablation_ranking, k_values=(5, 10, 15))
        faithfulness_score = self.compute_faithfulness_score(correlation_results, overlap_results)
        report = self.generate_report(correlation_results, overlap_results, faithfulness_score, exp_ranking, ablation_ranking)
        self.save_report(report)
        return report


def main():
    parser = argparse.ArgumentParser(description='Verify XAI faithfulness')
    parser.add_argument('--shap', type=str, help='SHAP values file')
    parser.add_argument('--permutation', type=str, help='Permutation importance file')
    parser.add_argument('--ablation', type=str, required=True, help='Ablation results file')
    parser.add_argument('--method', type=str, default='shap', choices=['shap', 'permutation'])
    parser.add_argument('--output', type=str, default='results', help='Output directory')
    parser.add_argument('--config', type=str, default='config/config.yaml', help='Config file')
    args = parser.parse_args()

    exp_path = args.permutation if args.method == 'permutation' else (args.shap or args.permutation)
    if not exp_path:
        raise ValueError("Must provide either --shap or --permutation file path matching the selected --method")

    verifier = FaithfulnessVerifier(exp_path, args.ablation, args.output, args.config, method=args.method)
    verifier.run()


if __name__ == '__main__':
    main()
