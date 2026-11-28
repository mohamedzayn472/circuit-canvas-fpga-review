# AICHD Circuit Canvas — Project Engineering Summary

## Overview

**AICHD Circuit Canvas** is an explainable RTL cell-count estimation and synthesis-validated optimization workbench built with **Next.js 15**, **Python**, **scikit-learn**, **SHAP**, **Yosys**, and **Icarus Verilog**.

- **Canonical Web Application**: `dashboard/` (Next.js App Router across 9 routes)
- **ML & Verification Backend**: `rtl_gate_estimator/`
- **Versioned Provenance**: `rtl_gate_estimator/results/manifest.json` (verified at build time by `dashboard/scripts/sync-data.js`)

## Verified Engineering Capabilities

1. **Elaboration-First Inference & Top Resolution**: Every submitted `.v`/`.sv` design is compiled and elaborated via Yosys before ML inference or reporting. Invalid syntax, ambiguous top modules, unresolved dependencies, unsupported constructs, and unavailable tooling are separated cleanly from valid estimates.
2. **Target Transparency**:
   - **ML Pre-Synthesis Estimate**: Target-independent Random Forest prediction trained on 24 RTL features targeting **Yosys hierarchy-inclusive generic synthesized cell count** (`synth -top <module>; stat`).
   - **Measured Yosys Synthesis**: Target-specific logical synthesis for **Generic ASIC** (technology-independent generic cells), **Xilinx FPGA (`xc7`)**, and **Intel FPGA (`MAX 10`)**, with device family and resource counts reported alongside logic depth (`ltp`).
3. **Proof-Gated RTL Optimization**: Candidate rewrites are exposed only after Yosys formal equivalence (`equiv_status -assert`), independent Icarus Verilog exhaustive simulation (within the bounded combinational domain), and a measured reduction in cell count or logic depth.
4. **Immutable Run & Report Binding**: Every completed run is bound to its source SHA-256 digest, filename, resolved top module, target, model SHA-256, and timestamp. Editing the canvas marks the draft dirty and never mutates or re-labels an existing run report.
5. **Honest Evaluation & Historical Reconciliation**:
   - Synthetic split: `350` train / `75` validation / `75` test (`500` total modules across 6 clean single-driver families).
   - Held-out real-RTL benchmark: `17` open-source modules (`alexforencich` cores), reported for both All-17 and Excluding-`axis_fifo` ($n=16$) cohorts, plus held-out width sweeps (`4–32` bits).
   - Pre-audit artifacts from commit `1599672` (`13`-feature, `14`-feature, and `24`-feature heuristic snapshots) are preserved in `results/historical/pre_audit_1599672/` and reconciled in `results/historical_reconciliation.json`.

## Remaining Limitations

- **No Liberty `.lib` Physical Signoff**: Generic cell counts and FPGA cell estimates do not model standard-cell silicon area ($\mu\text{m}^2$), static timing closure, or FPGA place-and-route routing congestion.
- **Out-of-Distribution Shift on Large Parameterized IP**: Large hierarchical modules and unpacked memory arrays (`axis_fifo` at 133,594 cells) sit outside the synthetic training range and trigger explicit applicability warnings.
- **Sequential Rewrite Proof Boundary**: Exhaustive simulation covers bounded combinational designs; sequential candidates without complete stateful equivalence proofs are withheld.
