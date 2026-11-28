"""Matrix D: Verification-gated optimization acceptance, rejection, and inconclusive-proof retention."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from scripts.exhaustive_checker import ExhaustiveEquivalenceChecker
from scripts.manifest_utils import find_iverilog_binary_strict, find_yosys_binary_strict


def test_matrix_d_legitimate_combinational_rewrite_applies_and_reruns(tmp_path):
    if not find_yosys_binary_strict() or not find_iverilog_binary_strict():
        pytest.skip("Yosys or Icarus unavailable")

    # Multi-minterm 3-bit equality & less-than comparator (6 inputs = 64 vectors):
    # `synth -top` maps this to ~50 cells / 8 levels while full ABC rewrites to ~13 cells / 4 levels.
    redundant_cmp = """module cmp3_unopt (
    input [2:0] a,
    input [2:0] b,
    output eq,
    output lt
);
    wire m0, m1, m2, m3, m4, m5, m6, m7;
    assign m0 = (a == 3'd0) & (b == 3'd0);
    assign m1 = (a == 3'd1) & (b == 3'd1);
    assign m2 = (a == 3'd2) & (b == 3'd2);
    assign m3 = (a == 3'd3) & (b == 3'd3);
    assign m4 = (a == 3'd4) & (b == 3'd4);
    assign m5 = (a == 3'd5) & (b == 3'd5);
    assign m6 = (a == 3'd6) & (b == 3'd6);
    assign m7 = (a == 3'd7) & (b == 3'd7);
    assign eq = m0 | m1 | m2 | m3 | m4 | m5 | m6 | m7;
    assign lt = ((a == 3'd0) & (b != 3'd0)) | ((a == 3'd1) & (b > 3'd1)) | ((a == 3'd2) & (b > 3'd2))
              | ((a == 3'd3) & (b > 3'd3)) | ((a == 3'd4) & (b > 3'd4)) | ((a == 3'd5) & (b > 3'd5))
              | ((a == 3'd6) & (b == 3'd7));
endmodule
"""
    f1 = tmp_path / "cmp3_orig.v"
    f1.write_text(redundant_cmp, encoding="utf-8")
    p1 = subprocess.run(
        [sys.executable, "-m", "scripts.optimize_rtl", "--input", str(f1), "--target", "asic", "--no-shap"],
        cwd=str(PROJECT_ROOT),
        capture_output=True,
        text=True,
        timeout=90,
        shell=False,
    )
    assert p1.returncode == 0, p1.stderr
    r1 = json.loads(p1.stdout)
    assert r1["optimization_status"] == "rewrite_available"
    assert r1["optimizable"] is True
    assert r1["functional_equivalence"] == "PASS"
    assert r1["bounded_verification"]["status"] == "PASS"
    assert r1["bounded_verification"]["vector_count"] == 64
    assert r1["impact"]["area"]["cell_count"]["optimized"] < r1["impact"]["area"]["cell_count"]["baseline"]
    assert r1["optimized_code"]

    # Apply the verified rewrite and rerun it through the full pipeline
    f2 = tmp_path / "cmp3_applied.v"
    f2.write_text(r1["optimized_code"], encoding="utf-8")
    p2 = subprocess.run(
        [sys.executable, "-m", "scripts.optimize_rtl", "--input", str(f2), "--target", "asic", "--no-shap"],
        cwd=str(PROJECT_ROOT),
        capture_output=True,
        text=True,
        timeout=90,
        shell=False,
    )
    assert p2.returncode == 0, p2.stderr
    r2 = json.loads(p2.stdout)
    assert r2["measured_synthesis"]["cell_count"] == r1["impact"]["area"]["cell_count"]["optimized"]


def test_matrix_d_withholds_cosmetic_rewrite_when_baseline_synth_already_minimal(tmp_path):
    if not find_yosys_binary_strict():
        pytest.skip("Yosys unavailable")

    # Standard Yosys `synth` already minimizes 1-bit SOP full_adder to 6 cells / 3 levels;
    # optimize_rtl must honestly withhold any rewrite that does not beat baseline `synth`.
    sop_adder = """module full_adder_unoptimized (
    input a, input b, input cin, output sum, output cout
);
    wire na, nb, ncin, s0, s1, s2, s3, c0, c1, c2;
    not inv_a (na, a); not inv_b (nb, b); not inv_cin (ncin, cin);
    and and_s0 (s0, na, nb, cin); and and_s1 (s1, na, b, ncin);
    and and_s2 (s2, a, nb, ncin); and and_s3 (s3, a, b, cin);
    or or_sum (sum, s0, s1, s2, s3);
    and and_c0 (c0, a, b); and and_c1 (c1, b, cin); and and_c2 (c2, a, cin);
    or or_cout (cout, c0, c1, c2);
endmodule
"""
    f1 = tmp_path / "fa_orig.v"
    f1.write_text(sop_adder, encoding="utf-8")
    p1 = subprocess.run(
        [sys.executable, "-m", "scripts.optimize_rtl", "--input", str(f1), "--target", "asic", "--no-shap"],
        cwd=str(PROJECT_ROOT),
        capture_output=True,
        text=True,
        timeout=90,
        shell=False,
    )
    assert p1.returncode == 0, p1.stderr
    r1 = json.loads(p1.stdout)
    assert r1["optimization_status"] == "no_measurable_improvement"
    assert r1["optimizable"] is False
    assert r1["optimized_code"] is None


def test_matrix_d_inconclusive_unknown_output_is_rejected_and_preserves_original(tmp_path):
    if not find_yosys_binary_strict() or not find_iverilog_binary_strict():
        pytest.skip("Yosys or Icarus unavailable")

    # Broken carry chain producing X outputs on simulation
    broken_adder = """module ripple_adder_broken (
  input  wire [3:0] a,
  input  wire [3:0] b,
  input  wire       cin,
  output wire [3:0] sum,
  output wire       cout
);
  wire [3:0] carry;
  assign {cout, sum[0]} = a[0] + b[0] + cin;
  assign {carry[0], sum[1]} = a[1] + b[1] + carry[0];
  assign {carry[1], sum[2]} = a[2] + b[2] + carry[1];
  assign {carry[2], sum[3]} = a[3] + b[3] + carry[2];
endmodule
"""
    f_broken = tmp_path / "broken.v"
    f_broken.write_text(broken_adder, encoding="utf-8")

    # Independent bounded check directly catches X outputs as UNVERIFIED
    checker = ExhaustiveEquivalenceChecker(work_dir=str(tmp_path / "exh"))
    exh_res = checker.check_equivalence(str(f_broken), str(f_broken), "ripple_adder_broken")
    assert exh_res["status"] == "UNVERIFIED"
    assert "unknown" in exh_res["reason"].lower()

    # Full optimize_rtl path must withhold candidate and preserve original
    p = subprocess.run(
        [sys.executable, "-m", "scripts.optimize_rtl", "--input", str(f_broken), "--target", "asic", "--no-shap"],
        cwd=str(PROJECT_ROOT),
        capture_output=True,
        text=True,
        timeout=90,
        shell=False,
    )
    assert p.returncode == 0, p.stderr
    res = json.loads(p.stdout)
    assert res["optimizable"] is False
    assert res["optimized_code"] is None
    assert res["optimization_status"] in {"failed_optimization_proof", "no_measurable_improvement"}
