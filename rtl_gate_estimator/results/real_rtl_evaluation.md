# Real-World RTL Out-of-Distribution Validation Report

## Methodology
- **Ground truth**: Yosys hierarchy-inclusive generic synthesized cell count (`synth -top <module>; stat`).
- **Strict holdout**: All 17 modules (20 in corpus, 3 excluded due to synthesis timeout/failure) were never used for training or hyperparameter tuning.

## Cohort Metrics (Full-Precision Model Output)

| Cohort | n | R2 | MAE (generic cells) | Median AE (generic cells) | RMSE |
| :--- | ---: | ---: | ---: | ---: | ---: |
| **All evaluated real modules** | 17 | -0.0655 | 8368.26 | 180.30 | 32360.00 |
| **Excluding `axis_fifo`** | 16 | -0.3913 | 557.11 | 139.14 | 1132.94 |

## Per-Module Predictions

| Module ID | Yosys Cells | Predicted (Full) | Abs. Error | % Error |
| :--- | ---: | ---: | ---: | ---: |
| `arbiter` | 15 | 98.35 | 83.35 | 555.68% |
| `axis_adapter` | 18 | 63.76 | 45.76 | 254.22% |
| `axis_arb_mux` | 177 | 274.97 | 97.97 | 55.35% |
| `axis_broadcast` | 60 | 1242.86 | 1182.86 | 1971.44% |
| `axis_crosspoint` | 228 | 1379.93 | 1151.93 | 505.23% |
| `axis_demux` | 96 | 1240.53 | 1144.53 | 1192.21% |
| `axis_fifo` | 133,594 | 247.28 | 133346.72 | 99.81% |
| `axis_mux` | 104 | 84.32 | 19.68 | 18.93% |
| `axis_pipeline_register` | 88 | 268.30 | 180.30 | 204.88% |
| `axis_rate_limit` | 462 | 253.26 | 208.74 | 45.18% |
| `axis_register` | 44 | 62.30 | 18.30 | 41.60% |
| `i2c_master` | 492 | 204.80 | 287.20 | 58.37% |
| `i2c_master_axil` | 4,092 | 67.95 | 4024.05 | 98.34% |
| `priority_encoder` | 7 | 34.56 | 27.56 | 393.77% |
| `uart` | 420 | 67.25 | 352.75 | 83.99% |
| `uart_rx` | 246 | 221.70 | 24.30 | 9.88% |
| `uart_tx` | 171 | 235.40 | 64.40 | 37.66% |