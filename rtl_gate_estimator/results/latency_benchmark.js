const LATENCY_BENCHMARK = {
  "benchmark_config": {
    "num_modules": 100,
    "model_type": "RandomForestRegressor",
    "n_jobs": 1,
    "hardware_platform": "Windows AMD64",
    "processor": "AMD64 Family 25 Model 117 Stepping 2, AuthenticAMD",
    "python_version": "3.13.14",
    "note": "Model-only latencies use prepared 24-feature DataFrames and do not represent end-to-end website HTTP response time."
  },
  "single_module_ml_inference": {
    "total_time_sec": 7.092404399998486,
    "num_runs": 1000,
    "warmup_runs": 25,
    "n_jobs": 1,
    "timing_boundary": "In-memory model.predict() on 1 prepared 24-feature row (excludes file I/O, parsing, SHAP, and Yosys).",
    "avg_latency_ms": 7.092404399998486,
    "throughput_qps": 140.99590824237455
  },
  "batch_ml_inference": {
    "total_time_sec": 0.8668502999935299,
    "num_runs": 100,
    "warmup_runs": 10,
    "batch_size": 100,
    "timing_boundary": "In-memory model.predict() on 100 prepared 24-feature rows.",
    "avg_batch_time_ms": 8.6685029999353,
    "per_module_latency_ms": 0.08668502999935299
  },
  "end_to_end_python_stages": {
    "sample_count": 10,
    "feature_extract_plus_ml_plus_shap_ms": 34.1,
    "full_workbench_elab_synth_ml_shap_ms": 273.21,
    "timing_boundary": "Full Python runtime path: feature_extract_plus_ml_plus_shap excludes Yosys; full_workbench includes Yosys elaboration+synth+ML+TreeSHAP."
  },
  "real_yosys_synthesis": {
    "total_yosys_time_sec": 19.61645739999949,
    "modules_synthesized": 100,
    "avg_yosys_per_module_ms": 196.1645739999949,
    "synthesis_scope": "Technology-independent logical synthesis (`read_verilog -sv; synth -top <mod>; stat`); excludes Liberty mapping and physical place-and-route."
  },
  "speedup_metrics": {
    "speedup_ratio": 2262.957906358907,
    "speedup_formatted": "2,263.0x",
    "single_model_only_speedup": 27.658402276107772,
    "single_feature_ml_shap_speedup": 5.752626803518912,
    "ml_latency_per_module_ms": 0.08668502999935299,
    "single_model_only_ms": 7.092404399998486,
    "yosys_latency_per_module_ms": 196.1645739999949,
    "time_saved_percent": 99.9558100485568
  }
};
