# Lab Reviewer Pilot Kit (Status: PENDING HUMAN STUDY)

> **Status Note:** Zero human pilot sessions have been run yet. No timings, preferences, or reviewer outcomes have been simulated or backfilled. Record real timed trials strictly in `docs/reviewer_pilot_sheet.csv`.

## Objective
Evaluate whether **AICHD Circuit Canvas (`rtl-review` + `/compare`)** reduces FPGA design-change review time by at least **50%** compared to manual inspection of raw `yosys.log`, `nextpnr.log`, `nextpnr_report.json`, and `.lpf` files across 5 real engineering revisions, without missing reserve or timing failures.

## Counterbalanced Study Design (Within-Subjects A/B)
- **Participants:** Target 4–6 FPGA engineers reviewing two matched revision pairs each:
  - **Pair X (`fifo16_to_fifo512`):** EBR inference (`DP16KD: 0 -> 1`), 100 MHz timing closure, resource increase within project reserve (**ACCEPT / PASS**).
  - **Pair Y (`fifo16_to_oversized_reserve_fail` or timing fail pair):** Physically fits device (`16/56` `DP16KD`) and meets timing, but violates project EBR reserve (`remaining 40 < 44`) (**HOLD / FAIL**).
- **Assignment Alternation:**
  - Odd participants (`P01, P03, ...`): **Manual native reports first (Pair X) -> AICHD `/compare` second (Pair Y)**.
  - Even participants (`P02, P04, ...`): **AICHD `/compare` first (Pair X) -> Manual native reports second (Pair Y)**.

## Standard Reviewer Task Prompt
1. Identify target device, clock targets, and build stages for baseline and candidate.
2. Determine physical fit, project reserve compliance, and per-clock setup timing status.
3. Identify the largest resource change and locate the exact file/section in native reports verifying it.
4. Record final merge recommendation (`ACCEPT`, `HOLD - RESERVE`, `HOLD - TIMING`, `INCOMPLETE`) and total elapsed seconds.

## 5-Change Follow-Up Field Tracker
Track the next 5 real PR/engineering changes in the lab (`C1..C5`) in `docs/reviewer_pilot_sheet.csv` recording wall-clock review seconds, misses caught by the automated gate, and false alarms.
