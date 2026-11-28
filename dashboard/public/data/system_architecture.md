# End-to-End System Architecture

This document describes the active **AICHD Circuit Canvas** architecture (Next.js 15 workbench + Python ML/XAI backend + Yosys/Icarus Verilog verification). Retired static HTML and Streamlit prototypes are preserved only in `archive/`.

---

## High-Level Architecture

```
[Browser: Next.js 15 Circuit Canvas (9 Routes)]
   ├── Route 02 /predict  ──POST /api/predict──▶ [Node.js Route (execFile, shell:false)]
   │                                                 │
   │                                                 ▼
   │                                        [1. Yosys Elaboration & Target Synth]
   │                                           - Top-module graph & dependency check
   │                                           - ASIC (generic), Xilinx (xc7), Intel (MAX 10)
   │                                                 │
   │                                                 ▼
   │                                        [2. Canonical 24-Feature Extraction & RF+SHAP]
   │                                           - Target-independent ML generic-cell estimate
   │                                           - Applicability domain check + TreeSHAP
   │                                                 │
   │                                                 ▼
   │                                        [3. Proof-Gated Candidate Optimization]
   │                                           - Yosys formal equiv_status -assert
   │                                           - Icarus bounded exhaustive simulation
   │                                           - Retained only on verified PPA reduction
   └── Routes 01, 03–09  ◀── build-time manifest sync (`sync-data.js`) ──▶ [results/manifest.json]
```

## Pipeline Components

1. **Synthetic Dataset & Yosys Labels**: `generate_rtl.py` generates 500 single-driver Verilog modules across 6 template families (`connectivity_and_constants`, `scalar_and_narrow_primitives`, `combinational_boolean_dag`, `arithmetic_datapath`, `behavioral_control_mux`, `sequential_registers_counters`). `collect_labels.py` synthesizes every module via Yosys (`read_verilog -sv; synth -top <module>; stat`) to record hierarchy-inclusive **generic synthesized cell counts** (no Liberty `.lib` physical mapping).
2. **24-Feature Vector (`extract_features.py`)**: Extracts 4 structural counts (`struct_num_inputs`, `struct_num_outputs`, `struct_num_wires`, `struct_num_instances`), 6 boolean gate operator counts, 7 arithmetic/datapath/mux/concat counts, 3 behavioral control counts, 2 source complexity counts (`complex_lines`, `complex_chars`), and 2 parameter-resolved bitwidth statistics (`bitwidth_avg`, `bitwidth_max`).
3. **Versioned Model & Manifest (`manifest.json`)**: `train_model.py` trains a 200-tree `RandomForestRegressor` on a 350/75/75 train/val/test split (`seed=42`) and stamps `models/model.pkl` SHA-256, `run_id`, feature bounds, tool versions, and metric summaries into `results/manifest.json`. `dashboard/scripts/sync-data.js` fails the Next.js build if any synced JSON is missing or mismatches `manifest.json`.
4. **Explainability & Rank Agreement**: `run_shap.py`, `compute_permutation_importance.py`, `ablation_sweep.py`, and `compare_faithfulness.py` evaluate global rank agreement (Spearman $\rho$, Kendall $\tau$, and feasible top-$k$ overlap) against column-mean replacement ablation. This is reported as an empirical, protocol-dependent rank diagnostic rather than causal proof.
5. **Out-of-Distribution Validation**: `evaluate_real_rtl.py` evaluates the exact serving model zero-shot on 17 open-source modules from `alexforencich` repositories (`verilog-uart`, `verilog-i2c`, `verilog-axis`), reporting both All-17 and Excluding-`axis_fifo` ($n=16$) cohorts, alongside held-out width sweeps and unseen RTL families in `evaluate_heldout_families.py`.
6. **Latency Boundaries (`benchmark_latency.py`)**: Separately measures (a) 1-row prepared-feature `model.predict()` (`n_jobs=1`), (b) 100-row amortized batch `model.predict()`, (c) single-module parse + ML + TreeSHAP, (d) full Python elaboration + Yosys + ML + TreeSHAP, and (e) technology-independent Yosys logical synthesis.
