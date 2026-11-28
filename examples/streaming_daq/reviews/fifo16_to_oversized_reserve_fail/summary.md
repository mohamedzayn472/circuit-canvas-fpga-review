# FPGA Design-Change Review: Streaming DAQ Subsystem (ECP5)

**Engineering Verdict:** [FAIL] — FAIL — 1 requirement check(s) failed
**Review Mode:** `Bundled Example Demonstration (Non-PR Reference)` | **Execution Mode:** `report_only_advisory`
**Target Device:** `LFE5U-25F-6BG381C` | **Required Stage:** `placed_and_routed` | **Policy File:** `daq_project.yaml` (SHA-256 `unrecorded`) | **Schema:** `v1.0.0`
**Generated (UTC):** `2026-11-28T07:43:58.667969+00:00`

> **[DEMO EXAMPLE ONLY]** Uses bundled reference artifacts from `examples/streaming_daq`; not pull-request revision evidence.

> **[ADVISORY CI MODE]** Process exited `0` because `--report-only` is active, **NOT** because engineering checks passed. Actual verdict: **`FAIL`**.

## 1. Revisions & Build Stages Compared

| Attribute | Base Build | Candidate Build |
| --- | --- | --- |
| Directory / Label | `rev_a_fifo16` | `rev_c_oversized_reserve_fail` |
| Git Commit SHA | `unrecorded / unverified` | `unrecorded / unverified` |
| Revision Label | `rev-a-fifo16` | `rev-c-fifo16384` |
| Top Module | `streaming_daq_top` | `streaming_daq_top` |
| Device | `LFE5U-25F-6BG381C` | `LFE5U-25F-6BG381C` |
| Build Stage | Placed, routed & bitstream packed | Placed, routed & bitstream packed |
| Toolchain | `"nextpnr-ecp5" -- Next Generation Place and Route (Version nextpnr-0.10-95-gddc6c8c8)` | `"nextpnr-ecp5" -- Next Generation Place and Route (Version nextpnr-0.10-95-gddc6c8c8)` |
| Parameters | `{"ADDR_WIDTH": 4}` | `{"ADDR_WIDTH": 14}` |
| Constraints SHA-256 | `6404b1ffe365` | `6404b1ffe365` |

**Largest relevant change:** DP16KD: 0 -> 16 (+16 (baseline 0; % undefined))

## 2. Requirement Checks

| Check | Category | Status | Details |
| --- | --- | --- | --- |
| `build_readiness:base` | build | [PASS] | Base build completed at stage 'Placed, routed & bitstream packed'. |
| `build_readiness:candidate` | build | [PASS] | Candidate build completed at stage 'Placed, routed & bitstream packed'. |
| `device_target:candidate` | device | [PASS] | Device matches project target. |
| `project_reserve:TRELLIS_COMB` | project_reserve | [PASS] | TRELLIS_COMB: 514/24288 used, 23774 remaining >= reserve requirement. |
| `project_reserve:TRELLIS_FF` | project_reserve | [PASS] | TRELLIS_FF: 305/24288 used, 23983 remaining >= reserve requirement. |
| `project_reserve:DP16KD` | project_reserve | [FAIL] | Project reserve violated for DP16KD: remaining 40 falls below project min_reserve 44 (fits device 16/56). |
| `project_reserve:MULT18X18D` | project_reserve | [PASS] | MULT18X18D: 0/28 used, 28 remaining >= reserve requirement. |
| `clock_timing:clk_sys` | timing | [PASS] | Clock 'clk_sys' met timing: 130.74 MHz achieved >= 100.00 MHz target (setup slack +2.351 ns). |

## 3. Separated FPGA Resource Utilization

| Resource | Base Used | Candidate Used | Delta | Device Capacity | Project Reserve / Remaining | Status |
| --- | --- | --- | --- | --- | --- | --- |
| `TRELLIS_COMB` | 397 | 514 | +117 (+29.5%) | 24,288 | 23,774 remaining (min reserve 20,000) | [PASS] |
| `TRELLIS_FF` | 243 | 305 | +62 (+25.5%) | 24,288 | 23,983 remaining (min reserve 20,000) | [PASS] |
| `DP16KD` | 0 | 16 | +16 (baseline 0; % undefined) | 56 | 40 remaining (min reserve 44) | [FAIL] |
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
| `clk_sys` | 100.00 MHz | 173.10 MHz | 130.74 MHz | +2.351 ns | -42.364 (-24.5%) | [PASS] |

## 5. Hierarchy Attribution

_Measured per-module after technology mapping prior to flattening. Cross-boundary optimization and slice packing in nextpnr-ecp5 can shift final LUT/FF totals slightly relative to pre-flatten counts._

| Module | LUT4 (Base -> Cand) | FFs (Base -> Cand) | DP16KD EBR (Base -> Cand) | CCU2C (Base -> Cand) |
| --- | --- | --- | --- | --- |
| `daq_consumer` | 32 -> 32 | 153 -> 153 | 0 -> 0 | 63 -> 63 |
| `sample_gen` | 14 -> 14 | 42 -> 42 | 0 -> 0 | 12 -> 12 |
| `streaming_daq_top` | 91 -> 101 | 50 -> 50 | 0 -> 0 | 16 -> 16 |
| `sync_fifo` | 28 -> 76 | 30 -> 92 | 0 -> 16 | 5 -> 30 |

## 6. Advisories & Comparability Notes

- **[NOTICE: EXAMPLE_DEMO_ARTIFACTS]** Bundled streaming_daq example demonstration only. Not revision-verified pull-request evidence.
- **[NOTICE: PARAMETER_CHANGE]** RTL parameter override changed from {'ADDR_WIDTH': 4} to {'ADDR_WIDTH': 14}.
- **[NOTICE: UNCONSTRAINED_IO_WARNING]** 23 IO pin(s) reported unconstrained in candidate nextpnr log.
- **[INFO: RESOURCE_JUMP]** TRELLIS_COMB increased by +117 (+29.5%) (397 -> 514).
- **[INFO: RESOURCE_JUMP]** TRELLIS_FF increased by +62 (+25.5%) (243 -> 305).
- **[INFO: FMAX_REGRESSION]** Clock 'clk_sys' Fmax dropped by 24.5% (173.10 -> 130.74 MHz).

## 7. Native Evidence Pointers

- **Base files:** base/build_meta.json, base/nextpnr_report.json, base/yosys_stat_hier.json, base/yosys_stat_flat.json, base/yosys.log, base/nextpnr.log, base/ecp5_daq.lpf
- **Candidate files:** candidate/build_meta.json, candidate/nextpnr_report.json, candidate/yosys_stat_hier.json, candidate/yosys_stat_flat.json, candidate/yosys.log, candidate/nextpnr.log, candidate/ecp5_daq.lpf
- **Scope:** Measured static Yosys synthesis + nextpnr-ecp5 placed-and-routed utilization and setup Fmax. Hardware board programming/measurement is tracked separately and never inferred from static timing.

