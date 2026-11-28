# Streaming Data-Acquisition Subsystem Case Study (Routed ECP5 Reference Design)

This self-contained example demonstrates the FPGA design-change review workflow from RTL simulation through native Yosys (`synth_ecp5`), `nextpnr-ecp5` place-and-route, `ecppack` packing, and policy evaluation for `LFE5U-25F-6BG381C`.

> **Hardware Scope Notice:** The builds under `examples/streaming_daq/builds/` are a **routed ECP5 silicon timing/utilization reference design**, **NOT a board-ready bitstream**. Do not flash these `.bit` files to a physical board without completing the pinout and clock checklist below.

## Stream Contract & Simulation Semantics (`tb/tb_streaming_daq.v`)
- **Architecture:** `sample_gen.v` -> `sync_fifo.v` (`DEPTH = 2^ADDR_WIDTH`, `DATA_WIDTH = 16`) -> `daq_consumer.v`, integrated inside `streaming_daq_top.v`.
- **Operating Condition:** `clk_sys = 100.0 MHz`, non-stallable sensor cadence (`SAMPLE_INTERVAL_CYCLES = 2`), periodic downstream backpressure (`STALL_BURST_CYCLES = 36` every `128` cycles — producing up to 18 samples per stall burst).
- **Why frozen `streaming_daq_top` ends with `occ = 1` vs. decoupled drain (`occ = 0`):**
  - `streaming_daq_top` routes `acq_enable` to **both** `u_sample_gen.enable` and `u_daq_consumer.enable`. When `tb_streaming_daq` deasserts `acq_enable = 0` at posedge 512, consumer reads (`fifo_rd_en`) stop simultaneously with the sample generated on cycle 511, leaving **1 valid unread sample frozen inside `sync_fifo` (`occ = 1`, `accepted = emitted + 1`)**.
  - `tb_streaming_daq` also instantiates a decoupled `sample_gen -> sync_fifo(ADDR_WIDTH=9) -> daq_consumer` path where `gen_enable` drops to `0` while `cons_enable` remains `1` for 64 drain cycles, proving full drain to **`occ = 0`, `empty = 1`, `emitted == accepted` (`256/256`), `overflow = 0`, `seq_err = 0`**.

## Native ECP5 Measured Comparison (`LFE5U-25F-6BG381C`)

| Metric | Rev A (`ADDR_WIDTH=4`) | Rev B (`ADDR_WIDTH=9`, Accept) | Rev C (`ADDR_WIDTH=14`, Reserve Fail) |
| --- | ---: | ---: | ---: |
| `TRELLIS_COMB` (cap 24,288; min reserve 20,000) | 397 | 536 (+35.0%) | 514 (+29.5%) |
| `TRELLIS_FF` (cap 24,288; min reserve 20,000) | 243 | 285 (+17.3%) | 305 (+25.5%) |
| `DP16KD` 18Kb EBR (cap 56; min reserve 44) | 0 | 1 (+1; baseline 0) | 16 (**FAIL**: 40 rem < 44) |
| `TRELLIS_RAMW` (cap 3,036) | 4 | 0 (-100.0%) | 0 (-100.0%) |
| `clk_sys` Routed Fmax (target 100.0 MHz) | 173.10 MHz | 123.32 MHz (+1.891 ns slack) | 130.74 MHz (+2.351 ns slack) |
| Overall Review Verdict | Baseline | **PASS** (exit 0) | **FAIL** (`PROJECT_RESERVE_VIOLATION`, exit 2) |

## Reproduce Simulation & Local Comparison (PowerShell)

`iverilog.exe` and `vvp.exe` on Windows require both `oss-cad-suite\bin` and `oss-cad-suite\lib` on `PATH` plus explicit `.v` file paths (PowerShell does not expand `*.v` inside native tool arguments). Use either the helper script or explicit PowerShell commands below:

```powershell
# Option 1: Recompile and run fresh simulation in a temp workspace
.\.venv\portable\python.exe rtl_gate_estimator\scripts\run_daq_simulation.py

# Option 2: Direct PowerShell commands using explicit source files and $env:TEMP
$env:PATH = "C:\Users\moham\oss-cad-suite\bin;C:\Users\moham\oss-cad-suite\lib;" + $env:PATH
$simOut = Join-Path $env:TEMP "tb_streaming_daq.vvp"
iverilog -g2012 -o $simOut `
  examples\streaming_daq\rtl\sample_gen.v `
  examples\streaming_daq\rtl\sync_fifo.v `
  examples\streaming_daq\rtl\daq_consumer.v `
  examples\streaming_daq\rtl\streaming_daq_top.v `
  examples\streaming_daq\tb\tb_streaming_daq.v
vvp $simOut

# Run local comparison (PASS: depth 16 -> depth 512)
.\rtl-review.ps1 compare `
  --base examples\streaming_daq\builds\rev_a_fifo16 `
  --candidate examples\streaming_daq\builds\rev_b_fifo512 `
  --config examples\streaming_daq\daq_project.yaml `
  --out "$env:TEMP\daq_review_pass"
```

## Physical Board Validation Status: PENDING

`nextpnr.log` reports **23 unconstrained external I/O pins** (4 explicit `LOCATE COMP` pins in `ecp5_daq.lpf`, 4 `IOBUF`-only LEDs, and 19 auto-placed `stat_sel[2:0]` / `stat_out[15:0]` debug bus pins via `--lpf-allow-unconstrained`). Before programming any physical ECP5 board, the board owner must:

1. Verify exact FPGA part/package/speed grade against board hardware (this reference targets `LFE5U-25F-6BG381C`).
2. Verify onboard oscillator pin (`LOCATE COMP "clk_sys"`) and exact oscillator frequency (`FREQUENCY PORT "clk_sys"`).
3. Replace placeholder sites and assign valid `LOCATE COMP` + `IOBUF` bank voltages/pulls for **all 27 ports** (or route `stat_out[15:0]` to a UART/JTAG/internal register bridge) and rebuild **without** `--lpf-allow-unconstrained`.
4. Reset polarity: `rst_n` in `streaming_daq_top` is active-low (`!rst_n`); verify button/switch polarity matches.
5. Re-run `nextpnr-ecp5` and probe the attached hardware (`openFPGALoader --detect`) before programming.
