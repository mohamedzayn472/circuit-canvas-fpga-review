"""Freshly compile and execute the Streaming DAQ Icarus Verilog simulation in a clean temp directory."""

from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = BACKEND_ROOT.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from fpga_review.builder import resolve_fpga_tool, run_iverilog_simulation


def main() -> int:
    rtl_dir = REPO_ROOT / "examples" / "streaming_daq" / "rtl"
    tb_file = REPO_ROOT / "examples" / "streaming_daq" / "tb" / "tb_streaming_daq.v"
    sources = [
        rtl_dir / "sample_gen.v",
        rtl_dir / "sync_fifo.v",
        rtl_dir / "daq_consumer.v",
        rtl_dir / "streaming_daq_top.v",
        tb_file,
    ]
    with tempfile.TemporaryDirectory(prefix="aichd_daq_sim_") as td:
        td_path = Path(td)
        # 1. Sanity-check minimal module compilation + execution with oss-cad-suite/lib + TMP configured
        sanity_src = td_path / "sanity.v"
        sanity_src.write_text('module sanity; initial $display("SANITY_OK"); endmodule\n', encoding="utf-8")
        sanity_res = run_iverilog_simulation(verilog_files=[sanity_src], work_dir=td_path / "sanity", vvp_filename="sanity.vvp")

        # 2. Freshly compile and execute the full Streaming DAQ Verilog + testbench
        daq_res = run_iverilog_simulation(verilog_files=sources, work_dir=td_path / "daq", vvp_filename="tb_streaming_daq.vvp")
        print(json.dumps({
            "ok": bool(sanity_res["ok"] and daq_res["ok"]),
            "iverilog_bin": resolve_fpga_tool("iverilog", "AICHD_IVERILOG_BIN"),
            "vvp_bin": resolve_fpga_tool("vvp", "AICHD_VVP_BIN"),
            "iverilog_version": daq_res["iverilog_version"],
            "oss_cad_lib_present": (Path.home() / "oss-cad-suite" / "lib").exists(),
            "sanity_compile_rc": sanity_res["compile_rc"],
            "sanity_run_rc": sanity_res["run_rc"],
            "compile_cmd": " ".join(daq_res["compile_cmd"]),
            "compile_rc": daq_res["compile_rc"],
            "run_cmd": " ".join(daq_res["run_cmd"]) if daq_res["run_cmd"] else None,
            "run_rc": daq_res["run_rc"],
        }, indent=2))
        if daq_res["stdout"]:
            print(daq_res["stdout"].strip())
        if daq_res["stderr"]:
            print(daq_res["stderr"].strip(), file=sys.stderr)
        return 0 if (sanity_res["ok"] and daq_res["ok"]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
