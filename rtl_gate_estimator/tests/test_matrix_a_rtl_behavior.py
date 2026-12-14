"""Matrix A: RTL behavior & target synthesis verification across standard/edge designs."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from scripts.elaborate_rtl import elaborate_and_synthesize
from scripts.manifest_utils import find_iverilog_binary_strict, find_yosys_binary_strict

MATRIX_A_CASES = [
    {
        "id": "direct_wire",
        "top": "direct_wire",
        "target": "asic",
        "expected_min_cells": 0,
        "expected_max_cells": 0,
        "code": "module direct_wire(input wire a, output wire y); assign y = a; endmodule\n",
    },
    {
        "id": "const_zero",
        "top": "const_zero",
        "target": "asic",
        "expected_min_cells": 0,
        "expected_max_cells": 0,
        "code": "module const_zero(output wire y); assign y = 1'b0; endmodule\n",
    },
    {
        "id": "const_one",
        "top": "const_one",
        "target": "asic",
        "expected_min_cells": 0,
        "expected_max_cells": 0,
        "code": "module const_one(output wire y); assign y = 1'b1; endmodule\n",
    },
    {
        "id": "inverter",
        "top": "inv_gate",
        "target": "asic",
        "expected_min_cells": 1,
        "expected_max_cells": 1,
        "code": "module inv_gate(input wire a, output wire y); assign y = ~a; endmodule\n",
    },
    {
        "id": "and_gate",
        "top": "and_gate",
        "target": "asic",
        "expected_min_cells": 1,
        "expected_max_cells": 1,
        "code": "module and_gate(input wire a, input wire b, output wire y); assign y = a & b; endmodule\n",
    },
    {
        "id": "xor_gate",
        "top": "xor_gate",
        "target": "asic",
        "expected_min_cells": 1,
        "expected_max_cells": 1,
        "code": "module xor_gate(input wire a, input wire b, output wire y); assign y = a ^ b; endmodule\n",
    },
    {
        "id": "mux_2to1",
        "top": "mux2",
        "target": "asic",
        "expected_min_cells": 1,
        "expected_max_cells": 4,
        "code": "module mux2(input wire a, input wire b, input wire sel, output wire y); assign y = sel ? b : a; endmodule\n",
    },
    {
        "id": "dff_basic",
        "top": "dff_basic",
        "target": "asic",
        "expected_min_cells": 1,
        "expected_max_cells": 1,
        "code": "module dff_basic(input wire clk, input wire d, output reg q); always @(posedge clk) q <= d; endmodule\n",
    },
    {
        "id": "reg_en_rst",
        "top": "reg_en_rst",
        "target": "asic",
        "expected_min_cells": 1,
        "expected_max_cells": 20,
        "code": (
            "module reg_en_rst(input wire clk, input wire rst, input wire en, input wire [3:0] d, output reg [3:0] q);\n"
            "  always @(posedge clk) if (rst) q <= 4'b0; else if (en) q <= d;\n"
            "endmodule\n"
        ),
    },
    {
        "id": "counter_8b",
        "top": "counter_8b",
        "target": "asic",
        "expected_min_cells": 8,
        "expected_max_cells": 80,
        "code": (
            "module counter_8b(input wire clk, input wire rst, input wire en, output reg [7:0] q);\n"
            "  always @(posedge clk) if (rst) q <= 8'b0; else if (en) q <= q + 8'd1;\n"
            "endmodule\n"
        ),
    },
    {
        "id": "adder_4b",
        "top": "adder_4b",
        "target": "asic",
        "expected_min_cells": 4,
        "expected_max_cells": 60,
        "code": (
            "module adder_4b(input wire [3:0] a, input wire [3:0] b, input wire cin, output wire [3:0] sum, output wire cout);\n"
            "  assign {cout, sum} = a + b + cin;\n"
            "endmodule\n"
        ),
    },
    {
        "id": "param_adder_8b",
        "top": "param_adder",
        "target": "asic",
        "expected_min_cells": 8,
        "expected_max_cells": 120,
        "code": (
            "module param_adder #(parameter W = 8) (input wire [W-1:0] a, input wire [W-1:0] b, output wire [W:0] y);\n"
            "  assign y = a + b;\n"
            "endmodule\n"
        ),
    },
    {
        "id": "param_mul_8b",
        "top": "param_mul",
        "target": "asic",
        "expected_min_cells": 50,
        "expected_max_cells": 1000,
        "code": (
            "module param_mul #(parameter W = 8) (input wire [W-1:0] a, input wire [W-1:0] b, output wire [2*W-1:0] p);\n"
            "  assign p = a * b;\n"
            "endmodule\n"
        ),
    },
    {
        "id": "small_sync_ram",
        "top": "small_ram",
        "target": "asic",
        "expected_min_cells": 10,
        "expected_max_cells": 2000,
        "code": (
            "module small_ram(input wire clk, input wire we, input wire [3:0] addr, input wire [7:0] din, output reg [7:0] dout);\n"
            "  reg [7:0] mem [0:15];\n"
            "  always @(posedge clk) begin\n"
            "    if (we) mem[addr] <= din;\n"
            "    dout <= mem[addr];\n"
            "  end\n"
            "endmodule\n"
        ),
    },
    {
        "id": "sv_always_comb",
        "top": "sv_xor",
        "target": "asic",
        "expected_min_cells": 1,
        "expected_max_cells": 1,
        "code": "module sv_xor(input logic a, input logic b, output logic y); always_comb y = a ^ b; endmodule\n",
    },
]


@pytest.mark.parametrize("case", MATRIX_A_CASES, ids=[c["id"] for c in MATRIX_A_CASES])
def test_matrix_a_rtl_elaboration_and_optimize_rtl(tmp_path, case):
    if not find_yosys_binary_strict():
        pytest.skip("Yosys unavailable")

    elab = elaborate_and_synthesize(
        case["code"],
        target=case["target"],
        display_name=f"{case['id']}.v",
    )
    assert elab["ok"] is True, f"{case['id']} elaboration failed: {elab}"
    assert elab["top_module"] == case["top"]
    cells = elab["synthesis"]["cell_count"]
    assert case["expected_min_cells"] <= cells <= case["expected_max_cells"], (
        f"{case['id']} cell count {cells} outside expected [{case['expected_min_cells']}, {case['expected_max_cells']}]"
    )

    rtl_file = tmp_path / f"{case['id']}.v"
    rtl_file.write_text(case["code"], encoding="utf-8")
    proc = subprocess.run(
        [sys.executable, "-m", "scripts.optimize_rtl", "--input", str(rtl_file), "--target", case["target"], "--display-name", f"{case['id']}.v"],
        cwd=str(PROJECT_ROOT),
        capture_output=True,
        text=True,
        timeout=90,
        shell=False,
    )
    assert proc.returncode == 0, f"optimize_rtl failed for {case['id']}: {proc.stderr}\n{proc.stdout}"
    payload = json.loads(proc.stdout)
    assert payload["status"] == "ok"
    assert payload["top_module"] == case["top"]
    assert payload["measured_synthesis"]["cell_count"] == cells
    assert isinstance(payload["ml_prediction"]["gate_count"], int)
    assert payload["ml_prediction"]["gate_count"] >= 0


def test_matrix_a_targets_asic_xilinx_intel_and_iverilog_compile(tmp_path):
    if not find_yosys_binary_strict() or not find_iverilog_binary_strict():
        pytest.skip("Yosys or Icarus unavailable")

    code = (
        "module alu_mux(input wire [3:0] a, input wire [3:0] b, input wire sel, output wire [3:0] y);\n"
        "  assign y = sel ? (a + b) : (a ^ b);\n"
        "endmodule\n"
    )
    rtl_file = tmp_path / "alu_mux.v"
    rtl_file.write_text(code, encoding="utf-8")

    # Verify independent Icarus compilation succeeds
    iv = find_iverilog_binary_strict()
    comp = subprocess.run([iv, "-g2012", "-o", str(tmp_path / "alu_sim"), str(rtl_file)], input="", capture_output=True, text=True, shell=False)
    assert comp.returncode == 0, comp.stderr

    ml_counts = {}
    synth_families = {}
    for target in ("asic", "xilinx", "intel"):
        proc = subprocess.run(
            [sys.executable, "-m", "scripts.optimize_rtl", "--input", str(rtl_file), "--target", target, "--no-shap"],
            cwd=str(PROJECT_ROOT),
            capture_output=True,
            text=True,
            timeout=90,
            shell=False,
        )
        assert proc.returncode == 0, proc.stderr
        data = json.loads(proc.stdout)
        ml_counts[target] = data["ml_prediction"]["gate_count"]
        synth_families[target] = data["measured_synthesis"]["device_family"]
        assert data["measured_synthesis"]["target"] == target

    # ML prediction is explicitly target-independent, while synthesis uses target-specific device flows
    assert ml_counts["asic"] == ml_counts["xilinx"] == ml_counts["intel"]
    assert "generic" in synth_families["asic"].lower()
    assert "xilinx" in synth_families["xilinx"].lower()
    assert "max 10" in synth_families["intel"].lower()
