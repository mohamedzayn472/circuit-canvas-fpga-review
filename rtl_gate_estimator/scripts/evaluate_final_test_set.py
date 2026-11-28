"""Untouched 26-design final test set across 4 RTL families + multi-target FPGA verification.
Opened and executed strictly AFTER estimator selection is frozen from Dev -> Val.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parent.parent
os.chdir(PROJECT_ROOT)
sys.path.insert(0, str(PROJECT_ROOT))

from scripts.elaborate_rtl import elaborate_and_synthesize
from scripts.manifest_utils import (
    LABEL_UNIT,
    compare_estimate_to_measured,
    find_yosys_binary_strict,
    sha256_file,
)
from scripts.predict import predict_from_content
from scripts.utils import ConfigLoader


def _final_test_designs() -> List[Dict[str, Any]]:
    """26 untouched Verilog/SystemVerilog designs distinct from Dev, Val, and the 13 regression designs."""
    return [
        # --- Family 1: zero_and_tiny (6 designs) ---
        {
            "id": "ft_wire_bus_4b",
            "family": "zero_and_tiny",
            "top": "wire_bus_4b",
            "code": "module wire_bus_4b(input wire [3:0] a, output wire [3:0] y); assign y = a; endmodule\n",
        },
        {
            "id": "ft_const_tie_8b",
            "family": "zero_and_tiny",
            "top": "const_tie_8b",
            "code": "module const_tie_8b(output wire [7:0] y); assign y = 8'hA5; endmodule\n",
        },
        {
            "id": "ft_dead_logic_dce",
            "family": "zero_and_tiny",
            "top": "dead_logic_dce",
            "code": (
                "module dead_logic_dce(input wire [3:0] a, input wire [3:0] b, output wire [3:0] y);\n"
                "  wire [3:0] unused_xor = a ^ b;\n"
                "  wire [3:0] unused_and = unused_xor & a;\n"
                "  assign y = a;\n"
                "endmodule\n"
            ),
        },
        {
            "id": "ft_single_and2",
            "family": "zero_and_tiny",
            "top": "single_and2",
            "code": "module single_and2(input wire a, input wire b, output wire y); assign y = a & b; endmodule\n",
        },
        {
            "id": "ft_single_inv",
            "family": "zero_and_tiny",
            "top": "single_inv",
            "code": "module single_inv(input wire a, output wire y); assign y = ~a; endmodule\n",
        },
        {
            "id": "ft_single_dff_p",
            "family": "zero_and_tiny",
            "top": "single_dff_p",
            "code": "module single_dff_p(input wire clk, input wire d, output reg q); always @(posedge clk) q <= d; endmodule\n",
        },
        # --- Family 2: combinational (8 designs) ---
        {
            "id": "ft_mux4_bus_8b",
            "family": "combinational",
            "top": "mux4_bus_8b",
            "code": (
                "module mux4_bus_8b(input wire [7:0] d0, input wire [7:0] d1, input wire [7:0] d2, input wire [7:0] d3,\n"
                "                   input wire [1:0] sel, output reg [7:0] y);\n"
                "  always @(*) case (sel)\n"
                "    2'd0: y = d0; 2'd1: y = d1; 2'd2: y = d2; default: y = d3;\n"
                "  endcase\nendmodule\n"
            ),
        },
        {
            "id": "ft_decoder_3to8_en",
            "family": "combinational",
            "top": "decoder_3to8_en",
            "code": "module decoder_3to8_en(input wire en, input wire [2:0] a, output wire [7:0] y); assign y = en ? (8'b1 << a) : 8'b0; endmodule\n",
        },
        {
            "id": "ft_priority_enc_16to4",
            "family": "combinational",
            "top": "priority_enc_16to4",
            "code": (
                "module priority_enc_16to4(input wire [15:0] req, output reg [3:0] code, output reg valid);\n"
                "  integer k;\n"
                "  always @(*) begin\n"
                "    valid = 1'b0; code = 4'd0;\n"
                "    for (k = 0; k < 16; k = k + 1) if (req[k]) begin valid = 1'b1; code = k[3:0]; end\n"
                "  end\nendmodule\n"
            ),
        },
        {
            "id": "ft_mag_cmp_12b",
            "family": "combinational",
            "top": "mag_cmp_12b",
            "code": (
                "module mag_cmp_12b(input wire [11:0] a, input wire [11:0] b, output wire eq, output wire gt, output wire lt);\n"
                "  assign eq = (a == b); assign gt = (a > b); assign lt = (a < b);\n"
                "endmodule\n"
            ),
        },
        {
            "id": "ft_adder_carry_24b",
            "family": "combinational",
            "top": "adder_carry_24b",
            "code": "module adder_carry_24b(input wire [23:0] a, input wire [23:0] b, input wire cin, output wire [23:0] s, output wire cout); assign {cout, s} = a + b + cin; endmodule\n",
        },
        {
            "id": "ft_arith_shifter_16b",
            "family": "combinational",
            "top": "arith_shifter_16b",
            "code": "module arith_shifter_16b(input wire signed [15:0] a, input wire [3:0] sh, output wire signed [15:0] y); assign y = a >>> sh; endmodule\n",
        },
        {
            "id": "ft_mul_unsigned_12x12",
            "family": "combinational",
            "top": "mul_unsigned_12x12",
            "code": "module mul_unsigned_12x12(input wire [11:0] a, input wire [11:0] b, output wire [23:0] p); assign p = a * b; endmodule\n",
        },
        {
            "id": "ft_mul_signed_8x8",
            "family": "combinational",
            "top": "mul_signed_8x8",
            "code": "module mul_signed_8x8(input wire signed [7:0] a, input wire signed [7:0] b, output wire signed [15:0] p); assign p = a * b; endmodule\n",
        },
        # --- Family 3: sequential_and_memory (7 designs) ---
        {
            "id": "ft_updown_counter_12b",
            "family": "sequential_and_memory",
            "top": "updown_counter_12b",
            "code": (
                "module updown_counter_12b(input wire clk, input wire rst, input wire en, input wire up,\n"
                "                          input wire load, input wire [11:0] d, output reg [11:0] q);\n"
                "  always @(posedge clk) begin\n"
                "    if (rst) q <= 12'd0;\n"
                "    else if (load) q <= d;\n"
                "    else if (en) q <= up ? (q + 12'd1) : (q - 12'd1);\n"
                "  end\nendmodule\n"
            ),
        },
        {
            "id": "ft_reg_en_16b",
            "family": "sequential_and_memory",
            "top": "reg_en_16b",
            "code": "module reg_en_16b(input wire clk, input wire en, input wire [15:0] d, output reg [15:0] q); always @(posedge clk) if (en) q <= d; endmodule\n",
        },
        {
            "id": "ft_reg_sync_rst_8b",
            "family": "sequential_and_memory",
            "top": "reg_sync_rst_8b",
            "code": "module reg_sync_rst_8b(input wire clk, input wire rst, input wire [7:0] d, output reg [7:0] q); always @(posedge clk) q <= rst ? 8'd0 : d; endmodule\n",
        },
        {
            "id": "ft_reg_async_rst_8b",
            "family": "sequential_and_memory",
            "top": "reg_async_rst_8b",
            "code": (
                "module reg_async_rst_8b(input wire clk, input wire arst, input wire [7:0] d, output reg [7:0] q);\n"
                "  always @(posedge clk or posedge arst) if (arst) q <= 8'd0; else q <= d;\n"
                "endmodule\n"
            ),
        },
        {
            "id": "ft_packet_fsm_4state",
            "family": "sequential_and_memory",
            "top": "packet_fsm_4state",
            "code": (
                "module packet_fsm_4state(input wire clk, input wire rst, input wire sof, input wire eof,\n"
                "                         input wire err, output reg active, output reg done);\n"
                "  localparam IDLE=2'd0, RECV=2'd1, TAIL=2'd2, ERR_S=2'd3;\n"
                "  reg [1:0] state;\n"
                "  always @(posedge clk) begin\n"
                "    if (rst) begin state <= IDLE; active <= 1'b0; done <= 1'b0; end\n"
                "    else begin\n"
                "      done <= 1'b0;\n"
                "      case (state)\n"
                "        IDLE: if (sof) begin state <= RECV; active <= 1'b1; end\n"
                "        RECV: if (err) state <= ERR_S; else if (eof) state <= TAIL;\n"
                "        TAIL: begin state <= IDLE; active <= 1'b0; done <= 1'b1; end\n"
                "        default: begin state <= IDLE; active <= 1'b0; end\n"
                "      endcase\n"
                "    end\n"
                "  end\nendmodule\n"
            ),
        },
        {
            "id": "ft_regfile_8x8_2r1w",
            "family": "sequential_and_memory",
            "top": "regfile_8x8_2r1w",
            "code": (
                "module regfile_8x8_2r1w(input wire clk, input wire we, input wire [2:0] wa,\n"
                "                        input wire [2:0] ra, input wire [2:0] rb, input wire [7:0] wd,\n"
                "                        output wire [7:0] da, output wire [7:0] db);\n"
                "  reg [7:0] rf [0:7];\n"
                "  always @(posedge clk) if (we) rf[wa] <= wd;\n"
                "  assign da = rf[ra];\n"
                "  assign db = rf[rb];\n"
                "endmodule\n"
            ),
        },
        {
            "id": "ft_sync_ram_32x8",
            "family": "sequential_and_memory",
            "top": "sync_ram_32x8",
            "code": (
                "module sync_ram_32x8(input wire clk, input wire we, input wire [4:0] addr,\n"
                "                     input wire [7:0] din, output reg [7:0] dout);\n"
                "  reg [7:0] mem [0:31];\n"
                "  always @(posedge clk) begin if (we) mem[addr] <= din; dout <= mem[addr]; end\n"
                "endmodule\n"
            ),
        },
        # --- Family 4: elaboration_and_hierarchy (5 designs) ---
        {
            "id": "ft_param_override_sub",
            "family": "elaboration_and_hierarchy",
            "top": "param_top",
            "code": (
                "module sub_add #(parameter W = 4) (input wire [W-1:0] a, input wire [W-1:0] b, output wire [W:0] y); assign y = a + b; endmodule\n"
                "module param_top(input wire [11:0] x, input wire [11:0] y, output wire [12:0] z); sub_add #(.W(12)) u0(.a(x), .b(y), .y(z)); endmodule\n"
            ),
        },
        {
            "id": "ft_gen_xor_reduce_16b",
            "family": "elaboration_and_hierarchy",
            "top": "gen_xor_pairs_16b",
            "code": (
                "module gen_xor_pairs_16b(input wire [15:0] a, input wire [15:0] b, output wire [15:0] y);\n"
                "  genvar i;\n"
                "  generate for (i = 0; i < 16; i = i + 1) begin : g_xor\n"
                "    assign y[i] = a[i] ^ b[i];\n"
                "  end endgenerate\nendmodule\n"
            ),
        },
        {
            "id": "ft_hier_alu4_x4",
            "family": "elaboration_and_hierarchy",
            "top": "hier_alu4_x4",
            "code": (
                "module alu4_slice(input wire [3:0] a, input wire [3:0] b, input wire op, output wire [3:0] y);\n"
                "  assign y = op ? (a + b) : (a ^ b);\n"
                "endmodule\n"
                "module hier_alu4_x4(input wire [15:0] a, input wire [15:0] b, input wire op, output wire [15:0] y);\n"
                "  alu4_slice u0(a[3:0], b[3:0], op, y[3:0]);\n"
                "  alu4_slice u1(a[7:4], b[7:4], op, y[7:4]);\n"
                "  alu4_slice u2(a[11:8], b[11:8], op, y[11:8]);\n"
                "  alu4_slice u3(a[15:12], b[15:12], op, y[15:12]);\n"
                "endmodule\n"
            ),
        },
        {
            "id": "ft_child_first_datapath",
            "family": "elaboration_and_hierarchy",
            "top": "parent_dp",
            "code": (
                "module child_inc(input wire [7:0] x, output wire [7:0] y); assign y = x + 8'd1; endmodule\n"
                "module parent_dp(input wire clk, input wire [7:0] a, output reg [7:0] q);\n"
                "  wire [7:0] nxt;\n"
                "  child_inc u_inc(.x(a), .y(nxt));\n"
                "  always @(posedge clk) q <= nxt;\nendmodule\n"
            ),
        },
        {
            "id": "ft_multi_root_explicit_top",
            "family": "elaboration_and_hierarchy",
            "top": "candidate_b",
            "code": (
                "module candidate_a(input wire a, output wire y); assign y = ~a; endmodule\n"
                "module candidate_b(input wire [3:0] a, input wire [3:0] b, output wire [3:0] y); assign y = a & b; endmodule\n"
            ),
        },
    ]


def _cohort_metrics(rows: List[Dict[str, Any]], pred_key: str) -> Dict[str, Any]:
    yt = np.array([r["actual_yosys_cells"] for r in rows], dtype=float)
    yp = np.array([r[pred_key] for r in rows], dtype=float)
    diff = yp - yt
    abs_err = np.abs(diff)
    pct_errs = [abs(r[pred_key] - r["actual_yosys_cells"]) * 100.0 / r["actual_yosys_cells"] for r in rows if r["actual_yosys_cells"] > 0]
    return {
        "n": int(len(rows)),
        "mae": round(float(np.mean(abs_err)), 3),
        "median_ae": round(float(np.median(abs_err)), 3),
        "mean_signed_error": round(float(np.mean(diff)), 3),
        "worst_abs_error": round(float(np.max(abs_err)), 3),
        "mape_pct_nonzero": round(float(np.mean(pct_errs)), 2) if pct_errs else None,
        "mape_n": int(len(pct_errs)),
    }


def evaluate_final_test_set() -> Dict[str, Any]:
    if not find_yosys_binary_strict():
        raise RuntimeError("Yosys binary required for final untouched test set.")

    config = ConfigLoader.load_config("config/config.yaml")
    model_path = Path("models/model.pkl")
    v1_path = Path("models/model_v1_24feat.pkl")
    manifest = json.loads(Path("results/manifest.json").read_text(encoding="utf-8"))

    rows: List[Dict[str, Any]] = []
    for item in _final_test_designs():
        t_el = time.perf_counter()
        elab = elaborate_and_synthesize(
            item["code"],
            target="asic",
            requested_top=item["top"],
            display_name=f"{item['id']}.v",
            estimate_structure=True,
        )
        elab_ms = (time.perf_counter() - t_el) * 1000.0
        if not elab.get("ok"):
            raise RuntimeError(f"Final test design {item['id']} failed: {elab}")

        t_ml = time.perf_counter()
        ml_v2 = predict_from_content(
            elab["canonical_source"],
            config=config,
            model_path=model_path,
            display_name=f"{item['id']}.v",
            use_shap=False,
            is_json=True,
        )
        ml_ms = (time.perf_counter() - t_ml) * 1000.0

        v1_pred = None
        if v1_path.exists():
            ml_v1 = predict_from_content(
                elab["canonical_source"],
                config=config,
                model_path=v1_path,
                display_name=f"{item['id']}.v",
                use_shap=False,
                is_json=True,
            )
            v1_pred = float(ml_v1["raw_prediction"])

        actual = int(elab["synthesis"]["cell_count"])
        raw_v2 = float(ml_v2["raw_prediction"])
        struct_est = float(elab["pre_abc_generic_cell_estimate"])
        cmp_ml = compare_estimate_to_measured(raw_v2, actual, comparable=True)
        cmp_struct = compare_estimate_to_measured(struct_est, actual, comparable=True)

        rows.append({
            "id": item["id"],
            "family": item["family"],
            "top_module": elab["top_module"],
            "actual_yosys_cells": actual,
            "rf_v2_raw": round(raw_v2, 3),
            "rf_v2_rounded": int(ml_v2["gate_count"]),
            "rf_v1_raw": round(v1_pred, 3) if v1_pred is not None else None,
            "structural_pre_abc": int(struct_est),
            "rf_v2_abs_error": round(float(cmp_ml["abs_error"]), 3),
            "rf_v2_pct_error": round(float(cmp_ml["pct_error"]), 2) if cmp_ml["pct_error"] is not None else None,
            "structural_abs_error": round(float(cmp_struct["abs_error"]), 3),
            "structural_pct_error": round(float(cmp_struct["pct_error"]), 2) if cmp_struct["pct_error"] is not None else None,
            "ml_runtime_ms": round(ml_ms, 2),
            "structural_runtime_ms": elab.get("structural_estimate", {}).get("runtime_ms"),
            "full_elab_synth_runtime_ms": round(elab_ms, 2),
            "applicability": ml_v2["applicability"]["status"],
        })

    # Target matrix verification across ASIC, Xilinx xc7, and Intel MAX 10
    target_checks = []
    target_cases = [d for d in _final_test_designs() if d["id"] in {
        "ft_wire_bus_4b", "ft_adder_carry_24b", "ft_packet_fsm_4state", "ft_sync_ram_32x8", "ft_hier_alu4_x4"
    }]
    for item in target_cases:
        per_t = {}
        for t in ("asic", "xilinx", "intel"):
            el = elaborate_and_synthesize(
                item["code"], target=t, requested_top=item["top"], display_name=f"{item['id']}.v", estimate_structure=True
            )
            assert el["ok"], el
            per_t[t] = {
                "cell_count": el["synthesis"]["cell_count"],
                "unit": el["synthesis"]["unit"],
                "flow": el["synthesis"]["flow"],
                "resources": el["synthesis"]["resources"],
                "structural_available": el["structural_estimate"]["available"],
            }
        target_checks.append({"id": item["id"], "targets": per_t})

    by_family = {}
    for fam in sorted({r["family"] for r in rows}):
        sub = [r for r in rows if r["family"] == fam]
        by_family[fam] = {
            "rf_v2": _cohort_metrics(sub, "rf_v2_raw"),
            **({"rf_v1": _cohort_metrics(sub, "rf_v1_raw")} if all(r["rf_v1_raw"] is not None for r in sub) else {}),
            "structural_pre_abc": _cohort_metrics(sub, "structural_pre_abc"),
        }

    top5_rf_misses = sorted(rows, key=lambda r: r["rf_v2_abs_error"], reverse=True)[:5]
    top5_struct_misses = sorted(rows, key=lambda r: r["structural_abs_error"], reverse=True)[:5]

    payload = {
        "role": "Untouched 26-design final test set (run after freezing models/weights from Dev->Val)",
        "run_id": manifest["run_id"],
        "model_sha256": sha256_file(model_path),
        "label_unit": LABEL_UNIT,
        "yosys_version": manifest["tool_versions"]["yosys"],
        "num_designs": len(rows),
        "overall": {
            "rf_v2": _cohort_metrics(rows, "rf_v2_raw"),
            **({"rf_v1": _cohort_metrics(rows, "rf_v1_raw")} if all(r["rf_v1_raw"] is not None for r in rows) else {}),
            "structural_pre_abc": _cohort_metrics(rows, "structural_pre_abc"),
        },
        "by_family": by_family,
        "top5_rf_v2_misses": top5_rf_misses,
        "top5_structural_misses": top5_struct_misses,
        "target_flow_checks": target_checks,
        "designs": rows,
    }
    out_path = Path("results/final_untouched_test_evaluation.json")
    out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(json.dumps({"overall": payload["overall"], "by_family": payload["by_family"]}, indent=2))
    return payload


if __name__ == "__main__":
    evaluate_final_test_set()
