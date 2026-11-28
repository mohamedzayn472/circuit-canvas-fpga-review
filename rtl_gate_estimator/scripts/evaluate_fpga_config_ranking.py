"""Phase 10 experiment: evaluate pre-build estimators for ranking parameterized FPGA configurations."""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List

import numpy as np
from scipy.stats import spearmanr

BACKEND_ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = BACKEND_ROOT.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from fpga_review.builder import run_ecp5_build
from fpga_review.comparator import load_project_config
from fpga_review.parser import parse_build_artifact
from scripts.elaborate_rtl import elaborate_and_synthesize
from scripts.predict import predict_from_content


def main() -> int:
    rtl_dir = REPO_ROOT / "examples" / "streaming_daq" / "rtl"
    lpf_file = REPO_ROOT / "examples" / "streaming_daq" / "constraints" / "ecp5_daq.lpf"
    rtl_files = [
        rtl_dir / "sample_gen.v",
        rtl_dir / "sync_fifo.v",
        rtl_dir / "daq_consumer.v",
        rtl_dir / "streaming_daq_top.v",
    ]
    concat_rtl = "\n\n".join(p.read_text(encoding="utf-8") for p in rtl_files)

    cfg = load_project_config(BACKEND_ROOT / "config" / "config.yaml")
    model_path = BACKEND_ROOT / "models" / "model.pkl"
    base_ml = float(predict_from_content(concat_rtl, config=cfg, model_path=model_path, use_shap=False, is_json=True)["raw_prediction"])

    # 6 real ECP5 parameter sweep points spanning LUTRAM vs EBR and 16-bit vs 24/32-bit datapath
    configs = [
        {"DATA_WIDTH": 16, "ADDR_WIDTH": 4},
        {"DATA_WIDTH": 16, "ADDR_WIDTH": 6},
        {"DATA_WIDTH": 16, "ADDR_WIDTH": 8},
        {"DATA_WIDTH": 16, "ADDR_WIDTH": 9},
        {"DATA_WIDTH": 24, "ADDR_WIDTH": 9},
        {"DATA_WIDTH": 32, "ADDR_WIDTH": 9},
    ]

    rows: List[Dict[str, Any]] = []
    with tempfile.TemporaryDirectory() as td:
        for idx, params in enumerate(configs):
            out_dir = Path(td) / f"cfg_{idx}"
            run_ecp5_build(
                rtl_files=rtl_files,
                top_module="streaming_daq_top",
                lpf_file=lpf_file,
                out_dir=out_dir,
                parameters=params,
                pack_bitstream=False,
            )
            parsed = parse_build_artifact(out_dir, role_label=f"cfg_{idx}")
            res = parsed["resources"]
            clks = parsed["clocks"]
            # Substitute top-level parameters in source text so structural lowering reflects chosen depth/width
            inst_rtl = concat_rtl
            for k, v in params.items():
                inst_rtl = inst_rtl.replace(f"parameter integer {k} = 16", f"parameter integer {k} = {v}")
                inst_rtl = inst_rtl.replace(f"parameter integer {k} = 4", f"parameter integer {k} = {v}")
            ml_inst = float(predict_from_content(inst_rtl, config=cfg, model_path=model_path, use_shap=False, is_json=True)["raw_prediction"])
            elab = elaborate_and_synthesize(
                inst_rtl,
                target="asic",
                requested_top="streaming_daq_top",
                estimate_structure=True,
            )
            pre_abc = (elab.get("structural_estimate") or {}).get("estimated_cells")

            rows.append({
                "parameters": params,
                "routed_trellis_comb": res.get("TRELLIS_COMB", {}).get("used"),
                "routed_trellis_ff": res.get("TRELLIS_FF", {}).get("used"),
                "routed_dp16kd": res.get("DP16KD", {}).get("used"),
                "routed_fmax_mhz": round(clks.get("clk_sys", {}).get("achieved_mhz", 0.0), 2),
                "rf_v2_source_only_constant_params": round(base_ml, 2),
                "rf_v2_with_param_substitution": round(ml_inst, 2),
                "pre_abc_asic_structural": pre_abc,
            })

    comb_vals = [r["routed_trellis_comb"] for r in rows]
    pre_abc_vals = [r["pre_abc_asic_structural"] for r in rows]
    rf_sub_vals = [r["rf_v2_with_param_substitution"] for r in rows]

    rho_pre_abc_comb = float(spearmanr(pre_abc_vals, comb_vals).statistic)
    rho_rf_comb = float(spearmanr(rf_sub_vals, comb_vals).statistic)

    report = {
        "experiment": "Parameter-sweep FPGA configuration ranking assessment (ECP5 LFE5U-25F)",
        "num_configs": len(rows),
        "configs": rows,
        "rank_correlations_vs_routed_trellis_comb": {
            "pre_abc_asic_structural_spearman": round(rho_pre_abc_comb, 4) if np.isfinite(rho_pre_abc_comb) else None,
            "rf_v2_param_substituted_spearman": round(rho_rf_comb, 4) if np.isfinite(rho_rf_comb) else None,
            "rf_v2_source_only_spearman": None,
        },
        "findings": [
            "Source-only RF_v2 yields a constant score across external -chparam overrides unless parameters are expanded in source text.",
            "Even after text substitution, RF_v2 operates in generic ASIC cells and cannot anticipate FPGA EBR inference thresholds (ADDR_WIDTH >= 9 switching TRELLIS_RAMW -> DP16KD).",
            "Measured ECP5 synthesis/PnR remains the sole authoritative source for DP16KD fit and Fmax ranking; pre-build ASIC estimators are retained strictly for /predict early exploration.",
        ],
    }

    out_path = BACKEND_ROOT / "results" / "fpga_config_ranking_eval.json"
    out_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
