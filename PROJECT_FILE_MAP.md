# AICD Project File Map

Generated from the current workspace on 2026-09-21. `rtl_gate_estimator/` and `dashboard/` are active; `archive/` is historical.

## Root

| Path | Role | Responsibility |
|---|---|---|
| `README.md` | Documentation | Project overview, setup, pipeline and dashboard commands; partly historical relative to current source. |
| `requirements.txt` | Configuration | Python research/runtime dependencies. |
| `requirements.runtime.txt` | Configuration | Minimal Python runtime dependencies used by deployment inference. |
| `pytest.ini` | Test configuration | Points pytest to `rtl_gate_estimator/tests` and adds backend to import path. |
| `Dockerfile` | Deployment | Builds Next.js dashboard image with Python, Yosys, and Icarus. |
| `render.yaml` | Deployment | Render Docker web service configuration on port 3000. |
| `AICD_Dashboard.html` | Legacy/static UI | Root dashboard artifact; not the canonical current Next.js UI. |
| `Open_Dashboard.bat`, `add_to_startup.ps1`, `create_shortcut.ps1` | Utilities | Windows launch/startup helpers. |
| `todo.md`, `ui_redesign_todo.md` | Planning | Historical and current implementation/deployment task notes. |
| `PROJECT_CONTEXT.md` | Generated documentation | Detailed architecture, data flow, execution, limitations, and AI handoff. |
| `PROJECT_FILE_MAP.md` | Generated documentation | This concise file inventory. |
| `PROJECT_CONTEXT.json` | Generated documentation | Structured machine-readable project summary. |

## Active Python Backend: `rtl_gate_estimator/`

| Path | Role | Responsibility |
|---|---|---|
| `run_pipeline.py` | Entry point/orchestrator | Runs the seven research phases and exports result summaries/browser mirrors. |
| `config/config.yaml` | Configuration | Dataset, feature, model, SHAP, ablation, synthesis, faithfulness, paths, logging, execution values. |
| `scripts/generate_rtl.py` | Core generator | Creates synthetic Verilog and generator-side gate counts. |
| `scripts/extract_features.py` | Core parser | Validates Verilog and extracts structural/operator/complexity/bitwidth features. |
| `scripts/collect_labels.py` | Data pipeline | Selects generator truth, Yosys, or regex labels and writes CSV/metadata. |
| `scripts/yosys_synthesis.py` | EDA integration | Runs Yosys and parses hierarchy-inclusive cells and primitive counts. |
| `scripts/synthesis_runner.py` | Optimization abstraction | Runs baseline/candidate Yosys synthesis, cell count, and logic-depth metrics. |
| `scripts/train_model.py` | ML training | Trains/evaluates RandomForest and optionally performs k-fold CV. |
| `scripts/predict.py` | Inference entry point | Predicts one RTL file and returns features plus optional TreeSHAP attributions. |
| `scripts/run_shap.py` | Explainability | Generates SHAP JSON and summary/beeswarm/dependence plots. |
| `scripts/ablation_sweep.py` | Explainability validation | Measures prediction sensitivity from mean-replaced features. |
| `scripts/compare_faithfulness.py` | Verification/reporting | Computes rank correlations, top-k overlap, and faithfulness score. |
| `scripts/optimize_rtl.py` | Live inference pipeline | Combines ML estimate, candidate generation, formal proof, bounded checking, and PPA acceptance. |
| `scripts/rules_engine.py` | Rewrite engine | Applies narrow constant/identity rules; experimental LLM/Yosys paths also exist. |
| `scripts/equivalence_checker.py` | Formal verification | Requires final Yosys equivalence success marker and successful command. |
| `scripts/exhaustive_checker.py` | Independent verification | Exhaustively simulates small combinational designs with Icarus. |
| `scripts/utils.py` | Shared utilities | YAML, CSV/JSON/pickle I/O, shell execution, metrics, logging, path handling. |
| `scripts/benchmark_latency.py`, `learning_curve.py`, `train_model_comparison.py`, `compute_permutation_importance.py` | Research utilities | Additional benchmarking, learning-curve, model-comparison, and importance analyses. |
| `scripts/evaluate_real_rtl.py`, `populate_real_rtl.py`, `synthesize_real_rtl.py`, `run_eval_real.py` | Evaluation utilities | Real-RTL corpus population, synthesis, and out-of-distribution evaluation. |
| `scripts/equivalence_checker.py`, `scripts/run_comp.py`, `scripts/llm_rewrite.py` | Specialized/experimental | Formal comparison, compiler-like flows, and optional LLM rewrite integration. |
| `models/model.pkl`, `models/model_yosys.pkl` | Generated model artifacts | Pickled trained model bundles and feature-column metadata. |
| `data/rtl/` | Generated inputs | Approximately 500 generated Verilog modules and generator truth CSV. |
| `data/features/` | Generated features | Extracted feature matrices. |
| `data/labels/` | Generated labels | Label CSVs, metadata, synthesis outputs/logs. |
| `data/real_rtl/` | Evaluation corpus | Real Verilog sources, source notes, labels, and evaluation inputs. |
| `results/` | Generated outputs | Metrics, SHAP/ablation/faithfulness reports, plots, logs, summaries, model JS mirrors. |
| `docs/system_architecture.md` | Documentation | Earlier architecture narrative; contains historical/static-dashboard and multi-model claims. |
| `docs/related_work_comparison.md` | Documentation | Literature comparison. |
| `offline_dashboard.html` | Static artifact | Self-contained read-only result snapshot. |
| `run_pipeline.py` | Backend CLI | Main end-to-end entry point. |

## Active Frontend: `dashboard/`

| Path | Role | Responsibility |
|---|---|---|
| `package.json` | Node configuration | Next.js scripts and React/UI/chart dependencies. |
| `app/layout.tsx` | App shell | Metadata, fonts, global CSS, shell wrapper. |
| `app/page.tsx` | Page | Root overview route. |
| `app/dashboard/page.tsx` | Page | KPI, SHAP, ablation, and searchable feature analysis dashboard. |
| `app/predict/page.tsx` | Core page | Circuit Canvas live RTL editor/upload, prediction, SHAP, optimization, evidence, report, and local history. |
| `app/api/predict/route.ts` | API entry point | Validates request, writes UUID temp source, invokes Python optimizer, sanitizes/parses response, cleans up. |
| `app/faithfulness/page.tsx` | Page | Faithfulness report visualization. |
| `app/latency/page.tsx` | Page | Latency benchmark visualization. |
| `app/learning-curve/page.tsx` | Page | Learning curve visualization. |
| `app/model-comparison/page.tsx` | Page | Persisted model comparison view. |
| `app/validation/page.tsx` | Page | Real-RTL validation view. |
| `app/docs/page.tsx` | Page | Project documentation view. |
| `app/globals.css`, `styles/globals.css` | Styling | Current dashboard visual system and responsive styles. |
| `components/dashboard/` | UI | Layout, sidebar, cards, charts, widgets, notifications, stats. |
| `components/observatory/` | Shell/instrument UI | Retained shell component names and premium instrument surfaces used by current app. |
| `components/ui/` | UI primitives | Radix/Tailwind-style reusable controls. |
| `components/chat/` | UI feature | Chat/contact surfaces. |
| `lib/`, `hooks/`, `types/` | Supporting frontend | Utilities, mobile/toast hooks, context, and chat/dashboard types. |
| `scripts/sync-data.js` | Build utility | Copies backend result JSON/Markdown into frontend data and public data. |
| `data/` | Synced artifacts | Frontend copies of backend results and docs. |
| `public/data/` | Static artifacts | Browser-served copies of synced data. |

## Tests

| Path | Coverage |
|---|---|
| `rtl_gate_estimator/tests/conftest.py` | Shared pytest fixtures and temporary project setup. |
| `tests/test_pipeline.py` | Feature extraction, regex labels, training, SHAP, ablation, faithfulness, full pipeline, skip phases. |
| `tests/test_predict_shap.py` | Direct prediction JSON and SHAP output contract. |
| `tests/test_prediction_resilience.py` | BOM handling, Yosys parser/candidate behavior, synthesis failure preservation, optimization safety cases. |
| `tests/test_equivalence_checker_contract.py` | Formal equivalence acceptance/rejection parsing. |
| `tests/test_exhaustive_equivalence.py` | Truth-table equivalence for gates/adders/muxes and sequential skip behavior. |
| `test_optimizer.py`, `test_adder.v`, `test_adder.v` at backend root | Additional local optimization experiments/regressions. |
| Root `tests/README.md` | Test-area notes; root pytest configuration directs execution to backend tests. |

## Historical / Generated Areas

- `archive/legacy_static_dashboard/`: retired HTML/JS/CSS dashboard.
- `archive/streamlit_dashboard/`: retired Streamlit implementation.
- `archive/rtl_gate_estimator_old/`: older Python implementation and artifacts.
- `paper/`: LaTeX manuscript, bibliography, figures, build logs, and research notes.
- `notebooks/` and `rtl_gate_estimator/notebooks/`: exploratory Jupyter analysis.
- `_integration_test_output/`, `_test_all/`, `dashboard/temp/`, backend `temp/`, caches, raw logs, and generated PNG/JS/CSV/JSON files: validation or generated artifacts, not primary implementation.
