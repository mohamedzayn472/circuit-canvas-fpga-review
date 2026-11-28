"""
Inference Latency Benchmark - Separates model-only single-sample latency, amortized
batch latency, single-module feature+model+SHAP latency, full workbench pipeline latency,
and technology-independent Yosys logical synthesis latency.
"""
import argparse
import json
import logging
import os
import pickle
import platform
import shutil
import sys
import time
from pathlib import Path
from typing import Any, Dict

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.elaborate_rtl import elaborate_and_synthesize
from scripts.predict import predict_from_content
from scripts.utils import ConfigLoader
from scripts.yosys_synthesis import YosysSynthesizer

logging.basicConfig(level=logging.INFO, format='[%(levelname)s] %(asctime)s - %(message)s')
logger = logging.getLogger(__name__)


class LatencyBenchmarker:
    """Separately measures ML model-only, Python feature+SHAP, full workbench, and Yosys synthesis timings."""

    def __init__(self, model_path: Path, features_path: Path, rtl_dir: Path, output_dir: Path, num_modules: int = 100):
        self.model_path = Path(model_path)
        self.features_path = Path(features_path)
        self.rtl_dir = Path(rtl_dir)
        self.output_dir = Path(output_dir).resolve()
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.num_modules = num_modules
        self.config = ConfigLoader.load_config(str(Path("config/config.yaml")))

        with open(self.model_path, 'rb') as f:
            model_data = pickle.load(f)
        self.model = model_data['model']
        if hasattr(self.model, 'n_jobs'):
            self.model.n_jobs = 1
        self.feature_columns = list(model_data['feature_columns'])

        df = pd.read_csv(self.features_path)
        extracted = df['module_id'].astype(str).str.extract(r'(\d+)')
        df['module_id'] = pd.to_numeric(extracted[0], errors='coerce')
        df = df.dropna(subset=['module_id'])
        df['module_id'] = df['module_id'].astype(int)
        df = df.sort_values('module_id').reset_index(drop=True)
        self.features_df = df.head(num_modules)
        self.X_batch = self.features_df[self.feature_columns]

    def benchmark_single_inference(self, num_runs: int = 1000) -> Dict[str, Any]:
        """Measure single prepared feature-row model.predict() latency (n_jobs=1)."""
        single_row = self.X_batch.iloc[[0]]
        for _ in range(25):
            self.model.predict(single_row)

        start = time.perf_counter()
        for _ in range(num_runs):
            self.model.predict(single_row)
        total_time = time.perf_counter() - start
        avg_ms = (total_time / num_runs) * 1000.0
        return {
            'total_time_sec': total_time,
            'num_runs': num_runs,
            'warmup_runs': 25,
            'n_jobs': 1,
            'timing_boundary': 'In-memory model.predict() on 1 prepared 24-feature row (excludes file I/O, parsing, SHAP, and Yosys).',
            'avg_latency_ms': avg_ms,
            'throughput_qps': num_runs / total_time,
        }

    def benchmark_batch_inference(self, num_runs: int = 100) -> Dict[str, Any]:
        """Measure amortized batch model.predict() latency for N prepared feature rows."""
        for _ in range(10):
            self.model.predict(self.X_batch)

        start = time.perf_counter()
        for _ in range(num_runs):
            self.model.predict(self.X_batch)
        total_time = time.perf_counter() - start
        avg_batch_ms = (total_time / num_runs) * 1000.0
        per_module_ms = avg_batch_ms / len(self.X_batch)
        return {
            'total_time_sec': total_time,
            'num_runs': num_runs,
            'warmup_runs': 10,
            'batch_size': len(self.X_batch),
            'timing_boundary': f'In-memory model.predict() on {len(self.X_batch)} prepared 24-feature rows.',
            'avg_batch_time_ms': avg_batch_ms,
            'per_module_latency_ms': per_module_ms,
        }

    def benchmark_feature_plus_shap_and_workbench(self, sample_count: int = 10) -> Dict[str, Any]:
        """Measure single-module parse+ML+SHAP vs full elaboration+Yosys+ML+SHAP."""
        sample_files = [
            self.rtl_dir / f"rtl_module_{int(mid)}.v"
            for mid in self.features_df['module_id'].head(sample_count)
            if (self.rtl_dir / f"rtl_module_{int(mid)}.v").exists()
        ]
        if not sample_files:
            raise FileNotFoundError("No sample RTL files found for end-to-end timing")

        # Warmup
        warm_code = sample_files[0].read_text(encoding='utf-8')
        predict_from_content(warm_code, config=self.config, model_path=self.model_path, display_name=sample_files[0].name, use_shap=True, is_json=True)

        t0 = time.perf_counter()
        for rf in sample_files:
            code = rf.read_text(encoding='utf-8')
            predict_from_content(code, config=self.config, model_path=self.model_path, display_name=rf.name, use_shap=True, is_json=True)
        feat_shap_ms = ((time.perf_counter() - t0) / len(sample_files)) * 1000.0

        t1 = time.perf_counter()
        for rf in sample_files:
            code = rf.read_text(encoding='utf-8')
            elab = elaborate_and_synthesize(code, target='asic', display_name=rf.name)
            predict_from_content(elab['canonical_source'], config=self.config, model_path=self.model_path, display_name=rf.name, use_shap=True, is_json=True)
        full_workbench_ms = ((time.perf_counter() - t1) / len(sample_files)) * 1000.0

        return {
            'sample_count': len(sample_files),
            'feature_extract_plus_ml_plus_shap_ms': round(feat_shap_ms, 2),
            'full_workbench_elab_synth_ml_shap_ms': round(full_workbench_ms, 2),
            'timing_boundary': 'Full Python runtime path: feature_extract_plus_ml_plus_shap excludes Yosys; full_workbench includes Yosys elaboration+synth+ML+TreeSHAP.',
        }

    def benchmark_yosys_synthesis_run(self) -> Dict[str, Any]:
        """Measure Yosys technology-independent logical synthesis (`synth -top <mod>; stat`) per module."""
        synthesis_dir = self.output_dir / "temp_synth_benchmark"
        synthesizer = YosysSynthesizer(synthesis_dir=synthesis_dir)

        rtl_files = [
            self.rtl_dir / f"rtl_module_{int(mid)}.v"
            for mid in self.features_df['module_id']
            if (self.rtl_dir / f"rtl_module_{int(mid)}.v").exists()
        ]
        if not rtl_files:
            raise FileNotFoundError(f"No matching RTL module files found in {self.rtl_dir}")

        start = time.perf_counter()
        for rtl_file in rtl_files:
            synthesizer.run_synthesis(rtl_file)
        total_sec = time.perf_counter() - start
        avg_ms = (total_sec / len(rtl_files)) * 1000.0

        shutil.rmtree(synthesis_dir, ignore_errors=True)
        return {
            'total_yosys_time_sec': total_sec,
            'modules_synthesized': len(rtl_files),
            'avg_yosys_per_module_ms': avg_ms,
            'synthesis_scope': 'Technology-independent logical synthesis (`read_verilog -sv; synth -top <mod>; stat`); excludes Liberty mapping and physical place-and-route.',
        }

    def run(self) -> Dict[str, Any]:
        single_ml = self.benchmark_single_inference()
        batch_ml = self.benchmark_batch_inference()
        workbench = self.benchmark_feature_plus_shap_and_workbench()
        yosys_bench = self.benchmark_yosys_synthesis_run()

        batch_speedup = yosys_bench['avg_yosys_per_module_ms'] / batch_ml['per_module_latency_ms']
        single_model_speedup = yosys_bench['avg_yosys_per_module_ms'] / single_ml['avg_latency_ms']
        ml_pipeline_speedup = yosys_bench['avg_yosys_per_module_ms'] / workbench['feature_extract_plus_ml_plus_shap_ms']

        results = {
            'benchmark_config': {
                'num_modules': self.num_modules,
                'model_type': type(self.model).__name__,
                'n_jobs': 1,
                'hardware_platform': f"{platform.system()} {platform.machine()}",
                'processor': platform.processor() or os.environ.get('PROCESSOR_IDENTIFIER', 'unknown'),
                'python_version': platform.python_version(),
                'note': 'Model-only latencies use prepared 24-feature DataFrames and do not represent end-to-end website HTTP response time.',
            },
            'single_module_ml_inference': single_ml,
            'batch_ml_inference': batch_ml,
            'end_to_end_python_stages': workbench,
            'real_yosys_synthesis': yosys_bench,
            'speedup_metrics': {
                'speedup_ratio': float(batch_speedup),
                'speedup_formatted': f"{batch_speedup:,.1f}x",
                'single_model_only_speedup': float(single_model_speedup),
                'single_feature_ml_shap_speedup': float(ml_pipeline_speedup),
                'ml_latency_per_module_ms': float(batch_ml['per_module_latency_ms']),
                'single_model_only_ms': float(single_ml['avg_latency_ms']),
                'yosys_latency_per_module_ms': float(yosys_bench['avg_yosys_per_module_ms']),
                'time_saved_percent': float((1.0 - (batch_ml['per_module_latency_ms'] / yosys_bench['avg_yosys_per_module_ms'])) * 100.0),
            },
        }

        output_json = self.output_dir / 'latency_benchmark.json'
        output_json.write_text(json.dumps(results, indent=2), encoding='utf-8')
        (self.output_dir / 'latency_benchmark.js').write_text(f"const LATENCY_BENCHMARK = {json.dumps(results, indent=2)};\n", encoding='utf-8')
        return results


def main():
    parser = argparse.ArgumentParser(description='Run Inference Latency Benchmark')
    parser.add_argument('--model', type=str, default='models/model.pkl')
    parser.add_argument('--features', type=str, default='data/features/features.csv')
    parser.add_argument('--rtl-dir', type=str, default='data/rtl')
    parser.add_argument('--output', type=str, default='results')
    parser.add_argument('--num-modules', type=int, default=100)
    args = parser.parse_args()
    LatencyBenchmarker(Path(args.model), Path(args.features), Path(args.rtl_dir), Path(args.output), args.num_modules).run()


if __name__ == '__main__':
    main()
