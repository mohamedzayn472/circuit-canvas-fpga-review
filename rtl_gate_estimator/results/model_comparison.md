# Model Comparison Suite Report

## Overview
Evaluated on the identical 350/75/75 synthetic split (seed=42) targeting Yosys generic synthesized cell count (`synth -top <module>; stat`).

| Model Name | Test R2 | Test MAE (cells) | Test RMSE | Val R2 | Val MAE | Train (s) | Single Row (ms) | Batch-100 (ms) |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **RandomForest** | 0.9820 | 20.9336 | 44.1190 | 0.9643 | 40.6331 | 0.2587s | 7.0623ms | 12.02ms |
| **XGBoost** | 0.9813 | 19.6715 | 45.0338 | 0.9636 | 33.5309 | 1.9642s | 2.2122ms | 3.17ms |
| **LightGBM** | 0.9667 | 29.7953 | 60.0050 | 0.9154 | 61.8989 | 0.0410s | 0.6118ms | 1.31ms |
| **LinearRegression** | 0.9852 | 26.9832 | 40.0309 | 0.9640 | 42.7802 | 0.0085s | 0.5210ms | 0.71ms |