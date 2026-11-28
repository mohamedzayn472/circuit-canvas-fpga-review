"""Unit and integration tests for Yosys counting rules, target flows, timeouts, and comparison math."""

from __future__ import annotations

import math
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from scripts.elaborate_rtl import elaborate_and_synthesize
from scripts.manifest_utils import compare_estimate_to_measured, find_yosys_binary_strict


def test_comparison_helper_handles_zero_and_non_comparable_safely():
    exact_zero = compare_estimate_to_measured(0, 0, comparable=True)
    assert exact_zero["comparable"] is True
    assert exact_zero["abs_error"] == 0.0
    assert exact_zero["pct_error"] is None
    assert exact_zero["is_exact_zero"] is True
    assert exact_zero["summary"] == "Exact match · 0 cells"

    meas_zero_pos_est = compare_estimate_to_measured(1, 0, comparable=True)
    assert meas_zero_pos_est["abs_error"] == 1.0
    assert meas_zero_pos_est["pct_error"] is None
    assert "percentage error unavailable" in meas_zero_pos_est["summary"]

    unrounded = compare_estimate_to_measured(10.3277, 20, comparable=True)
    assert unrounded["abs_error"] == pytest.approx(9.6723, rel=1e-6)
    assert unrounded["signed_error"] == pytest.approx(-9.6723, rel=1e-6)
    assert unrounded["pct_error"] == pytest.approx(48.3615, rel=1e-4)

    fpga_incomp = compare_estimate_to_measured(10, 6, comparable=False)
    assert fpga_incomp["comparable"] is False
    assert fpga_incomp["abs_error"] is None
    assert fpga_incomp["summary"] == "Comparable estimate unavailable"

    nan_case = compare_estimate_to_measured(math.nan, 10, comparable=True)
    assert nan_case["comparable"] is False


def test_hierarchy_excludes_wrapper_double_counting_scopeinfo_and_blackbox():
    if not find_yosys_binary_strict():
        pytest.skip("Yosys unavailable")

    code = """
    (* blackbox *) module bb_pll(input wire clk, output wire lock); endmodule
    module leaf_and(input wire a, input wire b, output wire y); assign y = a & b; endmodule
    module top_hier(input wire a, input wire b, input wire c, input wire d, input wire clk,
                    output wire y0, output wire y1, output wire lock);
      leaf_and u0(.a(a), .b(b), .y(y0));
      leaf_and u1(.a(c), .b(d), .y(y1));
      bb_pll u_bb(.clk(clk), .lock(lock));
    endmodule
    """
    res_asic = elaborate_and_synthesize(code, target="asic", requested_top="top_hier", estimate_structure=True)
    assert res_asic["ok"] is True
    assert res_asic["top_module"] == "top_hier"
    assert res_asic["synthesis"]["cell_count"] == 2
    assert res_asic["synthesis"]["blackbox_cells"] == {"bb_pll": 1}
    assert res_asic["pre_abc_generic_cell_estimate"] == 2
    assert "$scopeinfo" not in res_asic["synthesis"]["cell_types"]

    res_xil = elaborate_and_synthesize(code, target="xilinx", requested_top="top_hier", estimate_structure=True)
    assert res_xil["ok"] is True
    assert res_xil["synthesis"]["cell_count"] == 2
    assert res_xil["synthesis"]["blackbox_cells"] == {"bb_pll": 1}
    assert res_xil["synthesis"]["resources"]["luts"] == 2
    assert res_xil["synthesis"]["resources"]["io_clock"] == 0
    assert res_xil["structural_estimate"]["available"] is False


def test_xilinx_noiopad_wire_and_ram_resources():
    if not find_yosys_binary_strict():
        pytest.skip("Yosys unavailable")

    wire = "module wire_bus(input wire [3:0] a, output wire [3:0] y); assign y = a; endmodule\n"
    res_w = elaborate_and_synthesize(wire, target="xilinx", estimate_structure=True)
    assert res_w["ok"] is True
    assert res_w["synthesis"]["cell_count"] == 0
    assert res_w["structural_estimate"]["available"] is False

    ram = (
        "module ram16x8(input wire clk, input wire we, input wire [3:0] addr,\n"
        "               input wire [7:0] din, output reg [7:0] dout);\n"
        "  reg [7:0] mem [0:15];\n"
        "  always @(posedge clk) begin if (we) mem[addr] <= din; dout <= mem[addr]; end\n"
        "endmodule\n"
    )
    res_ram = elaborate_and_synthesize(ram, target="xilinx", estimate_structure=True)
    assert res_ram["ok"] is True
    assert res_ram["synthesis"]["resources"]["lutram"] >= 1
    assert res_ram["synthesis"]["resources"]["ffs"] == 8
    assert res_ram["synthesis"]["cell_count"] < 20  # no IBUF/OBUF pad inflation


def test_generate_loop_and_parameter_override_elaboration():
    if not find_yosys_binary_strict():
        pytest.skip("Yosys unavailable")

    gen_code = """
    module sub_inv #(parameter W = 2) (input wire [W-1:0] a, output wire [W-1:0] y);
      assign y = ~a;
    endmodule
    module top_gen(input wire [5:0] a, output wire [5:0] y);
      genvar i;
      generate for (i = 0; i < 6; i = i + 1) begin : g
        assign y[i] = ~a[i];
      end endgenerate
      sub_inv #(.W(6)) unused_helper();
    endmodule
    """
    res = elaborate_and_synthesize(gen_code, target="asic", requested_top="top_gen", estimate_structure=True)
    assert res["ok"] is True
    assert res["synthesis"]["cell_count"] == 6
    assert res["pre_abc_generic_cell_estimate"] == 6


def test_synthesis_timeout_returns_structured_error(monkeypatch):
    if not find_yosys_binary_strict():
        pytest.skip("Yosys unavailable")

    calls = {"n": 0}

    def fake_run(yosys_bin, script_path, timeout=120):
        calls["n"] += 1
        if calls["n"] == 1:
            from scripts.elaborate_rtl import _run_yosys_script as real_run
            return real_run(yosys_bin, script_path, timeout=timeout)
        return -2, "", "Yosys synthesis timed out after 1s."

    monkeypatch.setattr("scripts.elaborate_rtl._run_yosys_script", fake_run)
    res = elaborate_and_synthesize(
        "module tiny(input wire a, output wire y); assign y = ~a; endmodule\n",
        target="asic",
        timeout=1,
    )
    assert res["ok"] is False
    assert res["error_code"] == "synthesis_timeout"
