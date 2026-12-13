"""Phase 8 verification suite covering all 12 failure modes, CLI exit codes, oracle agreement, and simulation."""

from __future__ import annotations

import copy
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

BACKEND_ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = BACKEND_ROOT.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from fpga_review.builder import resolve_fpga_tool, run_iverilog_simulation
from fpga_review.comparator import compare_builds, load_project_config
from fpga_review.renderers import render_html, render_markdown, write_review_bundle


DAQ_BASE = REPO_ROOT / "examples" / "streaming_daq" / "builds" / "rev_a_fifo16"
DAQ_PASS = REPO_ROOT / "examples" / "streaming_daq" / "builds" / "rev_b_fifo512"
DAQ_RESERVE_FAIL = REPO_ROOT / "examples" / "streaming_daq" / "builds" / "rev_c_oversized_reserve_fail"
DAQ_CFG_PATH = REPO_ROOT / "examples" / "streaming_daq" / "daq_project.yaml"


def _copy_build(src: Path, dst: Path) -> Path:
    shutil.copytree(src, dst)
    return dst


def test_01_identical_builds_zero_delta_pass():
    cfg = load_project_config(DAQ_CFG_PATH)
    review = compare_builds(DAQ_BASE, DAQ_BASE, cfg, config_name=str(DAQ_CFG_PATH))
    assert review["decision"]["verdict"] == "PASS"
    assert review["decision"]["exit_code"] == 0
    for r in review["resources"]:
        if r["base_used"] is not None:
            assert r["delta_abs"] == 0


def test_02_within_budget_increase_pass():
    cfg = load_project_config(DAQ_CFG_PATH)
    review = compare_builds(DAQ_BASE, DAQ_PASS, cfg, config_name=str(DAQ_CFG_PATH))
    assert review["decision"]["verdict"] == "PASS"
    assert review["decision"]["exit_code"] == 0
    dp = next(r for r in review["resources"] if r["resource_id"] == "DP16KD")
    assert dp["base_used"] == 0
    assert dp["candidate_used"] == 1
    assert dp["delta_abs"] == 1
    assert dp["delta_pct"] is None
    assert "baseline 0" in dp["delta_display"]


def test_03_reserve_violation_vs_device_overflow(tmp_path):
    cfg = load_project_config(DAQ_CFG_PATH)
    # 3a: Fits physical ECP5 (16 <= 56 DP16KD) but violates min_reserve_remaining (40 < 44)
    rev_res = compare_builds(DAQ_BASE, DAQ_RESERVE_FAIL, cfg, config_name=str(DAQ_CFG_PATH))
    assert rev_res["decision"]["verdict"] == "FAIL"
    assert rev_res["decision"]["exit_code"] == 2
    codes = {c["code"] for c in rev_res["checks"] if c["status"] == "FAIL"}
    assert "PROJECT_RESERVE_VIOLATION" in codes
    assert "DEVICE_OVERFLOW" not in codes

    # 3b: Physical device overflow (used 60 > available 56)
    cand = _copy_build(DAQ_PASS, tmp_path / "cand_overflow")
    rpt_path = cand / "nextpnr_report.json"
    rpt = json.loads(rpt_path.read_text(encoding="utf-8"))
    rpt["utilization"]["DP16KD"]["used"] = 60
    rpt_path.write_text(json.dumps(rpt), encoding="utf-8")

    rev_ovf = compare_builds(DAQ_BASE, cand, cfg, config_name=str(DAQ_CFG_PATH))
    assert rev_ovf["decision"]["verdict"] == "FAIL"
    assert any(c["code"] == "DEVICE_OVERFLOW" and c["status"] == "FAIL" for c in rev_ovf["checks"])


def test_04_clock_fails_timing(tmp_path):
    cfg = copy.deepcopy(load_project_config(DAQ_CFG_PATH))
    cfg["clocks"]["clk_sys"]["target_mhz"] = 180.0
    cand = _copy_build(DAQ_PASS, tmp_path / "cand_slow")
    lpf = cand / "ecp5_daq.lpf"
    lpf.write_text('FREQUENCY PORT "clk_sys" 180.0 MHz;\nFREQUENCY NET "clk_sys" 180.0 MHz;\n', encoding="utf-8")

    review = compare_builds(DAQ_BASE, cand, cfg, config_name="strict.yaml")
    assert review["decision"]["verdict"] == "FAIL"
    assert review["decision"]["exit_code"] == 2
    clk_chk = next(c for c in review["checks"] if c["id"] == "clock_timing:clk_sys")
    assert clk_chk["status"] == "FAIL"


def test_05_multi_clock_pass_fail_and_missing(tmp_path):
    cfg = copy.deepcopy(load_project_config(DAQ_CFG_PATH))
    cfg["clocks"] = {
        "clk_sys": {"target_mhz": 100.0, "required": True},
        "clk_adc": {"target_mhz": 200.0, "required": True},
        "clk_aux": {"target_mhz": 50.0, "required": True},
    }
    cand = _copy_build(DAQ_PASS, tmp_path / "cand_multiclk")
    (cand / "ecp5_daq.lpf").write_text(
        'FREQUENCY PORT "clk_sys" 100.0 MHz;\n'
        'FREQUENCY PORT "clk_adc" 200.0 MHz;\n'
        'FREQUENCY PORT "clk_aux" 50.0 MHz;\n',
        encoding="utf-8",
    )
    rpt_path = cand / "nextpnr_report.json"
    rpt = json.loads(rpt_path.read_text(encoding="utf-8"))
    rpt["fmax"]["$glbnet$clk_adc$TRELLIS_IO_IN"] = {"achieved": 162.5, "constraint": 200.0}
    rpt_path.write_text(json.dumps(rpt), encoding="utf-8")

    review = compare_builds(DAQ_BASE, cand, cfg, config_name="multiclk.yaml")
    assert review["decision"]["verdict"] == "FAIL"
    assert review["decision"]["summary_counts"]["incomplete_or_uncomparable"] >= 1
    by_clk = {c["clock_name"]: c for c in review["clocks"]}
    assert by_clk["clk_sys"]["status"] == "PASS"
    assert by_clk["clk_adc"]["status"] == "FAIL"
    assert by_clk["clk_aux"]["status"] == "INCOMPLETE"


def test_06_missing_constraints_synth_only_and_truncated_report(tmp_path):
    cfg = load_project_config(DAQ_CFG_PATH)

    # 6a: Missing constraints / underconstrained clock never gets PASS
    cand_unconstrained = _copy_build(DAQ_PASS, tmp_path / "cand_nolpf")
    (cand_unconstrained / "ecp5_daq.lpf").unlink()
    rpt_p = cand_unconstrained / "nextpnr_report.json"
    rpt = json.loads(rpt_p.read_text(encoding="utf-8"))
    rpt["fmax"] = {}
    rpt_p.write_text(json.dumps(rpt), encoding="utf-8")
    r_nolpf = compare_builds(DAQ_BASE, cand_unconstrained, cfg)
    assert r_nolpf["decision"]["verdict"] == "INCOMPLETE"
    assert r_nolpf["decision"]["exit_code"] == 3

    # 6b: Synthesized-only stage
    cand_synth = tmp_path / "cand_synth"
    cand_synth.mkdir()
    shutil.copy2(DAQ_PASS / "yosys_stat_flat.json", cand_synth / "yosys_stat_flat.json")
    r_synth = compare_builds(DAQ_BASE, cand_synth, cfg)
    assert r_synth["decision"]["verdict"] == "INCOMPLETE"

    # 6c: Truncated/corrupt JSON report
    cand_trunc = _copy_build(DAQ_PASS, tmp_path / "cand_trunc")
    (cand_trunc / "nextpnr_report.json").write_text('{"utilization": {"TRELLIS_COMB":', encoding="utf-8")
    r_trunc = compare_builds(DAQ_BASE, cand_trunc, cfg)
    assert r_trunc["decision"]["verdict"] == "INCOMPLETE"
    assert r_trunc["decision"]["exit_code"] == 3


def test_07_device_tool_parameter_and_constraint_changes(tmp_path):
    cfg = load_project_config(DAQ_CFG_PATH)

    # 7a: Wrong device fails device target check
    cand_wrong_dev = _copy_build(DAQ_PASS, tmp_path / "cand_45k")
    m = json.loads((cand_wrong_dev / "build_meta.json").read_text(encoding="utf-8"))
    m["device_part"] = "LFE5U-45F-6BG381C"
    (cand_wrong_dev / "build_meta.json").write_text(json.dumps(m), encoding="utf-8")
    r_dev = compare_builds(DAQ_BASE, cand_wrong_dev, cfg)
    assert r_dev["decision"]["verdict"] == "FAIL"
    assert r_dev["decision"]["resources_comparable"] is False

    # 7b: Tool version mismatch marks deltas NOT_COMPARABLE
    cand_tool = _copy_build(DAQ_PASS, tmp_path / "cand_tool")
    m = json.loads((cand_tool / "build_meta.json").read_text(encoding="utf-8"))
    m["nextpnr_version"] = "nextpnr-0.99-other"
    (cand_tool / "build_meta.json").write_text(json.dumps(m), encoding="utf-8")
    r_tool = compare_builds(DAQ_BASE, cand_tool, cfg)
    assert r_tool["decision"]["verdict"] == "INCOMPLETE"
    assert r_tool["decision"]["resources_comparable"] is False

    # 7c: Constraint change triggers NOTICE and non-comparable timing by default
    cand_lpf = _copy_build(DAQ_PASS, tmp_path / "cand_lpf")
    (cand_lpf / "ecp5_daq.lpf").write_text(
        'FREQUENCY PORT "clk_sys" 105.0 MHz;\nFREQUENCY NET "clk_sys" 105.0 MHz;\n', encoding="utf-8"
    )
    r_lpf = compare_builds(DAQ_BASE, cand_lpf, cfg)
    assert r_lpf["decision"]["timing_comparable"] is False
    assert any(a["code"] == "CONSTRAINT_CHANGED" for a in r_lpf["advisories"])


def test_08_genuine_zero_vs_absent_resource_unknown(tmp_path):
    cfg = load_project_config(DAQ_CFG_PATH)
    cand_absent = _copy_build(DAQ_PASS, tmp_path / "cand_absent")
    rpt_p = cand_absent / "nextpnr_report.json"
    rpt = json.loads(rpt_p.read_text(encoding="utf-8"))
    del rpt["utilization"]["MULT18X18D"]
    rpt_p.write_text(json.dumps(rpt), encoding="utf-8")

    review = compare_builds(DAQ_BASE, cand_absent, cfg)
    mult = next(r for r in review["resources"] if r["resource_id"] == "MULT18X18D")
    assert mult["candidate_used"] is None
    assert mult["status"] == "INCOMPLETE"
    assert review["decision"]["verdict"] == "INCOMPLETE"


def test_09_flattened_hierarchy_duplicate_reports_and_stale_baseline(tmp_path):
    cfg = load_project_config(DAQ_CFG_PATH)

    # 9a: Missing yosys_stat_hier.json explains flattened attribution limits
    cand_flat = _copy_build(DAQ_PASS, tmp_path / "cand_flat")
    (cand_flat / "yosys_stat_hier.json").unlink()
    r_flat = compare_builds(DAQ_BASE, cand_flat, cfg)
    assert r_flat["hierarchy"]["available"] is False
    assert "flattened" in r_flat["hierarchy"]["note"].lower()

    # 9b: Ambiguous duplicate reports in directory -> INCOMPLETE (exit 3)
    cand_dup = _copy_build(DAQ_PASS, tmp_path / "cand_dup")
    shutil.copy2(cand_dup / "nextpnr_report.json", cand_dup / "alt_nextpnr_report.json")
    r_dup = compare_builds(DAQ_BASE, cand_dup, cfg)
    assert r_dup["decision"]["verdict"] == "INCOMPLETE"
    assert r_dup["decision"]["exit_code"] == 3

    # 9c: Stale / unrecorded baseline SHA triggers INCOMPLETE revision provenance gate
    r_stale = compare_builds(DAQ_BASE, DAQ_PASS, cfg, expected_base_git_sha="deadbeef" * 5)
    assert r_stale["decision"]["verdict"] == "INCOMPLETE"
    assert any(
        c["id"] == "revision_provenance:base" and c["status"] == "INCOMPLETE"
        for c in r_stale["checks"]
    )


def test_10_cli_exit_codes_report_only_and_path_privacy(tmp_path):
    script = REPO_ROOT / "rtl_gate_estimator" / "scripts" / "rtl_review.py"

    # PASS -> exit 0
    out_pass = tmp_path / "out_pass"
    p_pass = subprocess.run(
        [sys.executable, str(script), "compare", "--base", str(DAQ_BASE), "--candidate", str(DAQ_PASS), "--config", str(DAQ_CFG_PATH), "--out", str(out_pass)],
        capture_output=True,
        text=True,
    )
    assert p_pass.returncode == 0

    # FAIL -> exit 2
    out_fail = tmp_path / "out_fail"
    p_fail = subprocess.run(
        [sys.executable, str(script), "compare", "--base", str(DAQ_BASE), "--candidate", str(DAQ_RESERVE_FAIL), "--config", str(DAQ_CFG_PATH), "--out", str(out_fail)],
        capture_output=True,
        text=True,
    )
    assert p_fail.returncode == 2

    # FAIL with --report-only -> exit 0
    p_ro = subprocess.run(
        [sys.executable, str(script), "compare", "--base", str(DAQ_BASE), "--candidate", str(DAQ_RESERVE_FAIL), "--config", str(DAQ_CFG_PATH), "--out", str(tmp_path / "out_ro"), "--report-only"],
        capture_output=True,
        text=True,
    )
    assert p_ro.returncode == 0

    # Privacy check: no private workstation home path leaked in exported files
    for fname in ("review.json", "summary.md", "report.html"):
        text = (out_pass / fname).read_text(encoding="utf-8")
        assert "C:\\Users\\" not in text and "C:/Users/" not in text


def test_11_exact_agreement_native_json_md_html(tmp_path):
    cfg = load_project_config(DAQ_CFG_PATH)
    review = compare_builds(DAQ_BASE, DAQ_PASS, cfg, config_name=str(DAQ_CFG_PATH))
    bundle = write_review_bundle(review, tmp_path)

    raw_cand_rpt = json.loads((DAQ_PASS / "nextpnr_report.json").read_text(encoding="utf-8"))
    cand_comb = raw_cand_rpt["utilization"]["TRELLIS_COMB"]["used"]
    cand_ebr = raw_cand_rpt["utilization"]["DP16KD"]["used"]
    cand_fmax = round(raw_cand_rpt["fmax"]["$glbnet$clk_sys$TRELLIS_IO_IN"]["achieved"], 2)

    json_doc = json.loads(bundle["json"].read_text(encoding="utf-8"))
    md_text = bundle["markdown"].read_text(encoding="utf-8")
    html_text = bundle["html"].read_text(encoding="utf-8")

    row_comb = next(r for r in json_doc["resources"] if r["resource_id"] == "TRELLIS_COMB")
    row_ebr = next(r for r in json_doc["resources"] if r["resource_id"] == "DP16KD")
    assert row_comb["candidate_used"] == cand_comb
    assert row_ebr["candidate_used"] == cand_ebr
    assert str(cand_comb) in md_text and str(cand_comb) in html_text
    assert f"{cand_fmax:.2f}" in md_text and f"{cand_fmax:.2f}" in html_text


def test_iverilog_compile_failure_never_runs_previous_output(tmp_path):
    if not resolve_fpga_tool("iverilog", "AICHD_IVERILOG_BIN") or not resolve_fpga_tool("vvp", "AICHD_VVP_BIN"):
        pytest.skip("Icarus Verilog unavailable in test environment")
    source = tmp_path / "check.v"
    source.write_text('module check_top; initial $display("FIRST_RUN"); endmodule\n', encoding="ascii")
    first = run_iverilog_simulation(verilog_files=[source], work_dir=tmp_path)
    assert first["ok"] and "FIRST_RUN" in first["stdout"]
    source.write_text("module check_top; assign = ; endmodule\n", encoding="ascii")
    failed = run_iverilog_simulation(verilog_files=[source], work_dir=tmp_path)
    assert not failed["ok"] and failed["stage"] == "compile"
    assert failed["compile_rc"] != 0
    assert failed["run_cmd"] is None and failed["run_rc"] is None
    assert "FIRST_RUN" not in failed["stdout"]


def test_12_iverilog_daq_simulation(tmp_path):
    iverilog = resolve_fpga_tool("iverilog", "AICHD_IVERILOG_BIN")
    vvp = resolve_fpga_tool("vvp", "AICHD_VVP_BIN")
    if not iverilog or not vvp:
        pytest.skip("Icarus Verilog unavailable in test environment")

    rtl_dir = REPO_ROOT / "examples" / "streaming_daq" / "rtl"
    tb_file = REPO_ROOT / "examples" / "streaming_daq" / "tb" / "tb_streaming_daq.v"
    res = run_iverilog_simulation(
        verilog_files=[
            rtl_dir / "sample_gen.v",
            rtl_dir / "sync_fifo.v",
            rtl_dir / "daq_consumer.v",
            rtl_dir / "streaming_daq_top.v",
            tb_file,
        ],
        work_dir=tmp_path,
        vvp_filename="tb_sim.vvp",
    )
    assert res["compile_rc"] == 0, f"iverilog compile failed: {res['stderr']}\n{res['stdout']}"
    assert res["run_rc"] == 0, f"vvp simulation failed: {res['stderr']}\n{res['stdout']}"
    assert res["ok"], f"iverilog/vvp failed ({res['stage']}): {res['stderr']}\n{res['stdout']}"
    assert "SIM_A_DEPTH16_FREEZE: accepted=245 emitted=244 overflow=11 stalls=143 occ=1 seq_err=0" in res["stdout"]
    assert "SIM_B_DEPTH512_FREEZE: accepted=256 emitted=255 overflow=0 stalls=143 occ=1 seq_err=0" in res["stdout"]
    assert "SIM_B_DEPTH512_DRAINED: accepted=256 emitted=256 overflow=0 stalls=179 occ=0 empty=1 seq_err=0" in res["stdout"]
    assert "PASS: tb_streaming_daq" in res["stdout"]


def test_hold_scope_requires_completed_log(tmp_path):
    cfg = load_project_config(DAQ_CFG_PATH)
    candidate = _copy_build(DAQ_PASS, tmp_path / "candidate")
    def scope():
        return compare_builds(DAQ_BASE, candidate, cfg)["clocks"][0]["hold_check_scope"]

    assert "does not establish hold closure" in scope()
    log = candidate / "nextpnr.log"
    log.write_text("Info: Routing...\n", encoding="utf-8")
    assert "unavailable" in scope()
    log.unlink()
    assert "unavailable" in scope()
