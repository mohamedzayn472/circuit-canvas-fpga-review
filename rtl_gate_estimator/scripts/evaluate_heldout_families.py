"""Evaluate the serving model on held-out width sweeps and unseen RTL families."""

import json
import sys
from pathlib import Path
from typing import Any, Dict, List

import numpy as np
from sklearn.metrics import mean_absolute_error, r2_score

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.elaborate_rtl import elaborate_and_synthesize
from scripts.manifest_utils import LABEL_UNIT, sha256_file
from scripts.predict import predict_from_content
from scripts.utils import ConfigLoader


def _heldout_designs() -> List[Dict[str, Any]]:
    designs: List[Dict[str, Any]] = []

    # Width sweeps: parameterized adders (4, 8, 16, 32)
    for w in (4, 8, 16, 32):
        designs.append({
            "id": f"heldout_adder_{w}b",
            "family": "width_sweep_adder",
            "width": w,
            "top": "heldout_adder",
            "code": f"""module heldout_adder #(parameter WIDTH = {w}) (
    input  wire [WIDTH-1:0] a,
    input  wire [WIDTH-1:0] b,
    input  wire             cin,
    output wire [WIDTH-1:0] sum,
    output wire             cout
);
    assign {{cout, sum}} = a + b + cin;
endmodule
""",
        })

    # Width sweeps: parameterized multipliers (2, 4, 8, 16)
    for w in (2, 4, 8, 16):
        designs.append({
            "id": f"heldout_mul_{w}b",
            "family": "width_sweep_multiplier",
            "width": w,
            "top": "heldout_mul",
            "code": f"""module heldout_mul #(parameter WIDTH = {w}) (
    input  wire [WIDTH-1:0]   a,
    input  wire [WIDTH-1:0]   b,
    output wire [2*WIDTH-1:0] p
);
    assign p = a * b;
endmodule
""",
        })

    # Unseen RTL families (never generated in synthetic templates)
    designs.extend([
        {
            "id": "heldout_barrel_shifter_8b",
            "family": "unseen_rtl_family",
            "width": 8,
            "top": "barrel_shifter_8b",
            "code": """module barrel_shifter_8b (
    input  wire [7:0] data_in,
    input  wire [2:0] shamt,
    input  wire       dir_right,
    output wire [7:0] data_out
);
    assign data_out = dir_right ? (data_in >> shamt) : (data_in << shamt);
endmodule
""",
        },
        {
            "id": "heldout_gray_to_bin_8b",
            "family": "unseen_rtl_family",
            "width": 8,
            "top": "gray_to_bin_8b",
            "code": """module gray_to_bin_8b (
    input  wire [7:0] gray,
    output wire [7:0] bin
);
    assign bin[7] = gray[7];
    assign bin[6] = bin[7] ^ gray[6];
    assign bin[5] = bin[6] ^ gray[5];
    assign bin[4] = bin[5] ^ gray[4];
    assign bin[3] = bin[4] ^ gray[3];
    assign bin[2] = bin[3] ^ gray[2];
    assign bin[1] = bin[2] ^ gray[1];
    assign bin[0] = bin[1] ^ gray[0];
endmodule
""",
        },
        {
            "id": "heldout_priority_enc_8to3",
            "family": "unseen_rtl_family",
            "width": 8,
            "top": "priority_enc_8to3",
            "code": """module priority_enc_8to3 (
    input  wire [7:0] req,
    output reg  [2:0] grant,
    output reg        valid
);
    always @(*) begin
        valid = 1'b1;
        if (req[7]) grant = 3'd7;
        else if (req[6]) grant = 3'd6;
        else if (req[5]) grant = 3'd5;
        else if (req[4]) grant = 3'd4;
        else if (req[3]) grant = 3'd3;
        else if (req[2]) grant = 3'd2;
        else if (req[1]) grant = 3'd1;
        else if (req[0]) grant = 3'd0;
        else begin
            grant = 3'd0;
            valid = 1'b0;
        end
    end
endmodule
""",
        },
        {
            "id": "heldout_crc8_step",
            "family": "unseen_rtl_family",
            "width": 8,
            "top": "crc8_step",
            "code": """module crc8_step (
    input  wire [7:0] crc_in,
    input  wire [7:0] data_byte,
    output wire [7:0] crc_out
);
    wire [7:0] d = crc_in ^ data_byte;
    assign crc_out[0] = d[0] ^ d[6] ^ d[7];
    assign crc_out[1] = d[0] ^ d[1] ^ d[6];
    assign crc_out[2] = d[0] ^ d[1] ^ d[2] ^ d[6];
    assign crc_out[3] = d[1] ^ d[2] ^ d[3] ^ d[7];
    assign crc_out[4] = d[2] ^ d[3] ^ d[4];
    assign crc_out[5] = d[3] ^ d[4] ^ d[5];
    assign crc_out[6] = d[4] ^ d[5] ^ d[6];
    assign crc_out[7] = d[5] ^ d[6] ^ d[7];
endmodule
""",
        },
        {
            "id": "heldout_sync_ram_16x8",
            "family": "unseen_rtl_family",
            "width": 8,
            "top": "sync_ram_16x8",
            "code": """module sync_ram_16x8 (
    input  wire       clk,
    input  wire       we,
    input  wire [3:0] addr,
    input  wire [7:0] din,
    output reg  [7:0] dout
);
    reg [7:0] mem [0:15];
    always @(posedge clk) begin
        if (we) mem[addr] <= din;
        dout <= mem[addr];
    end
endmodule
""",
        },
    ])
    return designs


def evaluate_heldout_families() -> Dict[str, Any]:
    import time
    from scripts.manifest_utils import compare_estimate_to_measured

    config = ConfigLoader.load_config("config/config.yaml")
    model_path = Path("models/model.pkl")
    v1_model_path = Path("models/model_v1_24feat.pkl")
    rows = []

    for item in _heldout_designs():
        t_synth0 = time.perf_counter()
        elab = elaborate_and_synthesize(
            item["code"],
            target="asic",
            requested_top=item["top"],
            display_name=f"{item['id']}.v",
            estimate_structure=True,
        )
        elab_ms = (time.perf_counter() - t_synth0) * 1000.0
        if not elab.get("ok"):
            raise RuntimeError(f"Held-out fixture {item['id']} failed elaboration: {elab}")

        t_ml0 = time.perf_counter()
        ml = predict_from_content(
            elab["canonical_source"],
            config=config,
            model_path=model_path,
            display_name=f"{item['id']}.v",
            use_shap=False,
            is_json=True,
        )
        ml_ms = (time.perf_counter() - t_ml0) * 1000.0

        v1_raw = None
        if v1_model_path.exists():
            ml_v1 = predict_from_content(
                elab["canonical_source"],
                config=config,
                model_path=v1_model_path,
                display_name=f"{item['id']}.v",
                use_shap=False,
                is_json=True,
            )
            v1_raw = float(ml_v1["raw_prediction"])

        actual = int(elab["synthesis"]["cell_count"])
        pred = float(ml["raw_prediction"])
        struct_est = elab.get("pre_abc_generic_cell_estimate")
        struct_cmp = compare_estimate_to_measured(struct_est, actual, comparable=True)
        ml_cmp = compare_estimate_to_measured(pred, actual, comparable=True)

        rows.append({
            "id": item["id"],
            "family": item["family"],
            "width": item["width"],
            "actual_yosys_cells": actual,
            "predicted_cells": round(pred, 2),
            "raw_prediction": round(pred, 4),
            "v1_24feat_predicted": round(v1_raw, 2) if v1_raw is not None else None,
            "structural_pre_abc_cells": struct_est,
            "structural_abs_error": struct_cmp["abs_error"],
            "abs_error": round(float(ml_cmp["abs_error"]), 2),
            "signed_error": round(float(ml_cmp["signed_error"]), 2),
            "pct_error": round(float(ml_cmp["pct_error"]), 2) if ml_cmp["pct_error"] is not None else None,
            "applicability_status": ml["applicability"]["status"],
            "ml_runtime_ms": round(ml_ms, 2),
            "structural_runtime_ms": elab.get("structural_estimate", {}).get("runtime_ms"),
            "elab_synth_runtime_ms": round(elab_ms, 2),
        })

    yt = np.array([r["actual_yosys_cells"] for r in rows], dtype=float)
    yp = np.array([r["raw_prediction"] for r in rows], dtype=float)
    ys = np.array([r["structural_pre_abc_cells"] for r in rows], dtype=float)
    payload = {
        "num_designs": len(rows),
        "role": "Known 13-design regression set (separate from untouched 26-design final test set)",
        "model_sha256": sha256_file(model_path),
        "label_unit": LABEL_UNIT,
        "metrics": {
            "r2": float(r2_score(yt, yp)),
            "mae": float(mean_absolute_error(yt, yp)),
            "median_ae": float(np.median(np.abs(yt - yp))),
            "mean_signed_error": float(np.mean(yp - yt)),
            "worst_abs_error": float(np.max(np.abs(yt - yp))),
        },
        "structural_metrics": {
            "r2": float(r2_score(yt, ys)),
            "mae": float(mean_absolute_error(yt, ys)),
            "median_ae": float(np.median(np.abs(yt - ys))),
            "mean_signed_error": float(np.mean(ys - yt)),
            "worst_abs_error": float(np.max(np.abs(yt - ys))),
        },
        "designs": rows,
    }
    out_path = Path("results/heldout_families_evaluation.json")
    out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(
        f"[OK] Known 13-design regression set -> {out_path} "
        f"(n={len(rows)}, RF MAE={payload['metrics']['mae']:.2f}, R2={payload['metrics']['r2']:.4f}; "
        f"Structural MAE={payload['structural_metrics']['mae']:.2f}, R2={payload['structural_metrics']['r2']:.4f})"
    )
    return payload


if __name__ == "__main__":
    evaluate_heldout_families()
