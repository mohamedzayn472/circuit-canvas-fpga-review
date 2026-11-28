# FPGA Design-Change Review: Streaming DAQ Subsystem (ECP5)

**Engineering Verdict:** [PASS] — PASS — candidate fits LFE5U-25F-6BG381C, meets clock targets, and respects project reserves
**Review Mode:** `Bundled Example Demonstration (Non-PR Reference)` | **Execution Mode:** `report_only_advisory`
**Target Device:** `LFE5U-25F-6BG381C` | **Required Stage:** `placed_and_routed` | **Policy File:** `daq_project.yaml` (SHA-256 `0e680f084b99`) | **Schema:** `v1.0.0`
**Generated (UTC):** `2026-11-28T07:43:58.093246+00:00`

> **[DEMO EXAMPLE ONLY]** Uses bundled reference artifacts from `examples/streaming_daq`; not pull-request revision evidence.

## 1. Revisions & Build Stages Compared

| Attribute | Base Build | Candidate Build |
| --- | --- | --- |
| Directory / Label | `rev_a_fifo16` | `rev_b_fifo512` |
| Git Commit SHA | `unrecorded / unverified` | `unrecorded / unverified` |
| Revision Label | `rev-a-fifo16` | `rev-b-fifo512` |
| Top Module | `streaming_daq_top` | `streaming_daq_top` |
| Device | `LFE5U-25F-6BG381C` | `LFE5U-25F-6BG381C` |
| Build Stage | Placed, routed & bitstream packed | Placed, routed & bitstream packed |
| Toolchain | `"nextpnr-ecp5" -- Next Generation Place and Route (Version nextpnr-0.10-95-gddc6c8c8)` | `"nextpnr-ecp5" -- Next Generation Place and Route (Version nextpnr-0.10-95-gddc6c8c8)` |
| Parameters | `{"ADDR_WIDTH": 4}` | `{"ADDR_WIDTH": 9}` |
| Constraints SHA-256 | `6404b1ffe365` | `6404b1ffe365` |

**Largest relevant change:** DP16KD: 0 -> 1 (+1 (baseline 0; % undefined))

## 2. Requirement Checks

| Check | Category | Status | Details |
| --- | --- | --- | --- |
| `build_readiness:base` | build | [PASS] | Base build completed at stage 'Placed, routed & bitstream packed'. |
| `build_readiness:candidate` | build | [PASS] | Candidate build completed at stage 'Placed, routed & bitstream packed'. |
| `device_target:candidate` | device | [PASS] | Device matches project target. |
| `project_reserve:TRELLIS_COMB` | project_reserve | [PASS] | TRELLIS_COMB: 536/24288 used, 23752 remaining >= reserve requirement. |
| `project_reserve:TRELLIS_FF` | project_reserve | [PASS] | TRELLIS_FF: 285/24288 used, 24003 remaining >= reserve requirement. |
| `project_reserve:DP16KD` | project_reserve | [PASS] | DP16KD: 1/56 used, 55 remaining >= reserve requirement. |
| `project_reserve:MULT18X18D` | project_reserve | [PASS] | MULT18X18D: 0/28 used, 28 remaining >= reserve requirement. |
| `clock_timing:clk_sys` | timing | [PASS] | Clock 'clk_sys' met timing: 123.32 MHz achieved >= 100.00 MHz target (setup slack +1.891 ns). |

## 3. Separated FPGA Resource Utilization

| Resource | Base Used | Candidate Used | Delta | Device Capacity | Project Reserve / Remaining | Status |
| --- | --- | --- | --- | --- | --- | --- |
| `TRELLIS_COMB` | 397 | 536 | +139 (+35.0%) | 24,288 | 23,752 remaining (min reserve 20,000) | [PASS] |
| `TRELLIS_FF` | 243 | 285 | +42 (+17.3%) | 24,288 | 24,003 remaining (min reserve 20,000) | [PASS] |
| `DP16KD` | 0 | 1 | +1 (baseline 0; % undefined) | 56 | 55 remaining (min reserve 44) | [PASS] |
| `MULT18X18D` | 0 | 0 | 0 (0 baseline) | 28 | 28 remaining (min reserve 24) | [PASS] |
| `ALU54B` | 0 | 0 | 0 (0 baseline) | 14 | 14 remaining (no reserve rule) | [PASS] |
| `TRELLIS_RAMW` | 4 | 0 | -4 (-100.0%) | 3,036 | 3,036 remaining (no reserve rule) | [PASS] |
| `TRELLIS_IO` | 27 | 27 | 0 (+0.0%) | 197 | 170 remaining (no reserve rule) | [PASS] |
| `DCCA` | 1 | 1 | 0 (+0.0%) | 56 | 55 remaining (no reserve rule) | [PASS] |
| `EHXPLLL` | 0 | 0 | 0 (0 baseline) | 2 | 2 remaining (no reserve rule) | [PASS] |
| `CLKDIVF` | 0 | 0 | 0 (0 baseline) | 4 | 4 remaining (no reserve rule) | [PASS] |
| `DCSC` | 0 | 0 | 0 (0 baseline) | 2 | 2 remaining (no reserve rule) | [PASS] |
| `DCUA` | 0 | 0 | 0 (0 baseline) | 1 | 1 remaining (no reserve rule) | [PASS] |
| `DDRDLL` | 0 | 0 | 0 (0 baseline) | 4 | 4 remaining (no reserve rule) | [PASS] |
| `DLLDELD` | 0 | 0 | 0 (0 baseline) | 8 | 8 remaining (no reserve rule) | [PASS] |
| `DQSBUFM` | 0 | 0 | 0 (0 baseline) | 8 | 8 remaining (no reserve rule) | [PASS] |
| `DTR` | 0 | 0 | 0 (0 baseline) | 1 | 1 remaining (no reserve rule) | [PASS] |
| `ECLKBRIDGECS` | 0 | 0 | 0 (0 baseline) | 2 | 2 remaining (no reserve rule) | [PASS] |
| `ECLKSYNCB` | 0 | 0 | 0 (0 baseline) | 10 | 10 remaining (no reserve rule) | [PASS] |
| `EXTREFB` | 0 | 0 | 0 (0 baseline) | 1 | 1 remaining (no reserve rule) | [PASS] |
| `GSR` | 0 | 0 | 0 (0 baseline) | 1 | 1 remaining (no reserve rule) | [PASS] |
| `IOLOGIC` | 0 | 0 | 0 (0 baseline) | 128 | 128 remaining (no reserve rule) | [PASS] |
| `JTAGG` | 0 | 0 | 0 (0 baseline) | 1 | 1 remaining (no reserve rule) | [PASS] |
| `OSCG` | 0 | 0 | 0 (0 baseline) | 1 | 1 remaining (no reserve rule) | [PASS] |
| `PCSCLKDIV` | 0 | 0 | 0 (0 baseline) | 2 | 2 remaining (no reserve rule) | [PASS] |
| `SEDGA` | 0 | 0 | 0 (0 baseline) | 1 | 1 remaining (no reserve rule) | [PASS] |
| `SIOLOGIC` | 0 | 0 | 0 (0 baseline) | 69 | 69 remaining (no reserve rule) | [PASS] |
| `TRELLIS_ECLKBUF` | 0 | 0 | 0 (0 baseline) | 8 | 8 remaining (no reserve rule) | [PASS] |
| `USRMCLK` | 0 | 0 | 0 (0 baseline) | 1 | 1 remaining (no reserve rule) | [PASS] |

## 4. Per-Clock Routed Timing

| Clock | Target (MHz) | Base Fmax | Candidate Fmax | Setup Slack | Delta | Status |
| --- | --- | --- | --- | --- | --- | --- |
| `clk_sys` | 100.00 MHz | 173.10 MHz | 123.32 MHz | +1.891 ns | -49.780 (-28.8%) | [PASS] |

## 5. Hierarchy Attribution

_Measured per-module after technology mapping prior to flattening. Cross-boundary optimization and slice packing in nextpnr-ecp5 can shift final LUT/FF totals slightly relative to pre-flatten counts._

| Module | LUT4 (Base -> Cand) | FFs (Base -> Cand) | DP16KD EBR (Base -> Cand) | CCU2C (Base -> Cand) |
| --- | --- | --- | --- | --- |
| `daq_consumer` | 32 -> 32 | 153 -> 153 | 0 -> 0 | 63 -> 63 |
| `sample_gen` | 14 -> 14 | 42 -> 42 | 0 -> 0 | 12 -> 12 |
| `streaming_daq_top` | 91 -> 97 | 50 -> 50 | 0 -> 0 | 16 -> 16 |
| `sync_fifo` | 28 -> 99 | 30 -> 72 | 0 -> 1 | 5 -> 19 |

## 6. Advisories & Comparability Notes

- **[NOTICE: EXAMPLE_DEMO_ARTIFACTS]** Bundled streaming_daq example demonstration only. Not revision-verified pull-request evidence.
- **[NOTICE: PARAMETER_CHANGE]** RTL parameter override changed from {'ADDR_WIDTH': 4} to {'ADDR_WIDTH': 9}.
- **[NOTICE: UNCONSTRAINED_IO_WARNING]** 23 IO pin(s) reported unconstrained in candidate nextpnr log.
- **[INFO: RESOURCE_JUMP]** TRELLIS_COMB increased by +139 (+35.0%) (397 -> 536).
- **[INFO: RESOURCE_JUMP]** TRELLIS_FF increased by +42 (+17.3%) (243 -> 285).
- **[INFO: FMAX_REGRESSION]** Clock 'clk_sys' Fmax dropped by 28.8% (173.10 -> 123.32 MHz).

## 7. Native Evidence Pointers

- **Base files:** base/build_meta.json, base/nextpnr_report.json, base/yosys_stat_hier.json, base/yosys_stat_flat.json, base/yosys.log, base/nextpnr.log, base/ecp5_daq.lpf
- **Candidate files:** candidate/build_meta.json, candidate/nextpnr_report.json, candidate/yosys_stat_hier.json, candidate/yosys_stat_flat.json, candidate/yosys.log, candidate/nextpnr.log, candidate/ecp5_daq.lpf
- **Scope:** Measured static Yosys synthesis + nextpnr-ecp5 placed-and-routed utilization and setup Fmax. Hardware board programming/measurement is tracked separately and never inferred from static timing.

