# Related Work & Comparative Analysis Matrix

This document compares **AICHD Circuit Canvas** against published pre-synthesis PPA estimators and separates theoretical XAI literature from hardware EDA benchmarks. Unverified implementation details are explicitly marked **Unknown** rather than extrapolated.

---

## Pre-Synthesis Hardware Estimation Matrix

| Work / Reference | Input Abstraction | ML / Modeling Approach | Explainability Reported | Ablation Rank-Faithfulness Check | Synthesis Ground Truth | Evaluation Benchmark Scope |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Chattopadhyay & Sutrakar**<br>*(arXiv:2502.16203, 2025)* | Bit-level **Simple Operator Graph (SOG)** + library parameters | Tree-based ML frameworks | Not primary focus / Unknown | No | Commercial synthesis flow | **147 distinct RTL designs** (not synthetic-only) |
| **MasterRTL (Fang et al.)**<br>*(ICCAD 2023)* | Bit-level **Simple Operator Graph (SOG)** | Tree ensembles (XGBoost / Random Forest) & GNNs | Not primary focus / Unknown *(no GNNExplainer claim)* | No | Commercial / standard synthesis flow | **90 RTL designs** including open-source IP |
| **HLS-GNN (Wu et al.)**<br>*(DAC 2022, arXiv:2201.06848)* | **C/C++ HLS IR Graph** *(higher abstraction than Verilog RTL)* | Hierarchical GNNs | Not primary focus / Unknown *(no Integrated Gradients claim)* | No | Vivado HLS / FPGA implementation | **40,000 C programs** *(synthetic + real HLS suites: PolyBench/C, CHStone, MachSuite)* |
| **AICHD Circuit Canvas**<br>*(This Work)* | **Verilog RTL 24-feature vector** *(structural, operators, complexity, bitwidth)* | **Random Forest** *(benchmarked vs XGBoost, LightGBM, LinearRegression)* | **TreeSHAP & Permutation Importance** | **Yes** *(Spearman / Kendall / feasible Top-K vs mean-replacement ablation)* | **Yosys `synth -top` generic cells** *(plus Xilinx `xc7` & Intel `MAX 10` on live workbench)* | **500 synthetic modules** (350/75/75) + **17 open-source RTL cores** + **held-out width sweeps** |

---

## Theoretical XAI Background (Non-EDA)

- **Létoffé, Huang, Asher, & Marques-Silva** (*"From SHAP Scores to Feature Importance Scores"*, [arXiv:2405.11766](https://arxiv.org/abs/2405.11766), 2024): Formalizes axiomatic properties of Feature Importance Scores (FISs) and connects cooperative game-theory SHAP scores to voting-power indices. This work is foundational XAI theory; it **does not** evaluate Verilog RTL, Yosys synthesis, or MLP gate-count models.

---

## Primary Engineering Boundaries of This Work

1. **Generic Cell Count vs Physical Area**: Yosys `synth -top <module>; stat` outputs technology-independent generic cells without Liberty `.lib` standard-cell mapping or place-and-route. Live Xilinx (`xc7`) and Intel (`MAX 10`) synthesis counts are reported separately from the target-independent ML prediction.
2. **Protocol-Dependent Rank Agreement**: Our faithfulness metric measures global feature-ranking agreement between TreeSHAP (or Permutation Importance) and column-mean replacement ablation. It is a useful consistency diagnostic, not causal proof of per-design explanation truth.
3. **Out-of-Distribution Shift**: On the 17 held-out open-source `alexforencich` IP cores, designs with parameterized memories (`axis_fifo`, 133,594 generic cells) and multi-module hierarchies lie far outside the single-module synthetic training distribution, demonstrating why live applicability warnings and measured Yosys synthesis remain essential.
