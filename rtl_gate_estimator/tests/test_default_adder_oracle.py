"""Exhaustive 512-vector Icarus Verilog oracle for the UI's default 4-bit ripple-carry adder."""

import re
import shutil
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
PREDICT_PAGE = REPO_ROOT / "dashboard" / "lib" / "demo-rtl.ts"


def _extract_demo_verilog() -> str:
    text = PREDICT_PAGE.read_text(encoding="utf-8")
    match = re.search(r"export const DEMO_VERILOG = `([\s\S]*?)`;", text)
    assert match, "DEMO_VERILOG constant not found in dashboard/lib/demo-rtl.ts"
    return match.group(1)


def _find_tool(name: str) -> str | None:
    found = shutil.which(name)
    if found:
        return found
    ext = ".exe" if Path("C:/Windows").exists() else ""
    candidate = Path.home() / "oss-cad-suite" / "bin" / f"{name}{ext}"
    return str(candidate) if candidate.exists() else None


def test_default_ripple_adder_4bit_passes_all_512_vectors_with_zero_unknowns(tmp_path):
    iverilog = _find_tool("iverilog")
    vvp = _find_tool("vvp")
    if not iverilog or not vvp:
        pytest.skip("Icarus Verilog is unavailable")

    adder_src = _extract_demo_verilog()
    dut_path = tmp_path / "ripple_adder_4bit.v"
    tb_path = tmp_path / "tb_ripple_adder_4bit.v"
    sim_path = tmp_path / "adder_sim"

    dut_path.write_text(adder_src, encoding="utf-8")
    tb_path.write_text(
        """module tb_ripple_adder_4bit;
  reg  [3:0] a;
  reg  [3:0] b;
  reg        cin;
  wire [3:0] sum;
  wire       cout;
  integer vec;
  integer pass_count;
  integer fail_count;
  integer unknown_count;
  reg [4:0] expected;
  reg [4:0] observed;

  ripple_adder_4bit dut (
    .a(a),
    .b(b),
    .cin(cin),
    .sum(sum),
    .cout(cout)
  );

  initial begin
    pass_count = 0;
    fail_count = 0;
    unknown_count = 0;
    for (vec = 0; vec < 512; vec = vec + 1) begin
      {a, b, cin} = vec[8:0];
      #1;
      expected = {1'b0, a} + {1'b0, b} + {4'b0, cin};
      observed = {cout, sum};
      if (^observed === 1'bx) begin
        unknown_count = unknown_count + 1;
        fail_count = fail_count + 1;
      end else if (observed !== expected) begin
        fail_count = fail_count + 1;
      end else begin
        pass_count = pass_count + 1;
      end
    end
    $display("ORACLE_PASS=%0d;ORACLE_FAIL=%0d;ORACLE_UNKNOWN=%0d", pass_count, fail_count, unknown_count);
    $finish;
  end
endmodule
""",
        encoding="utf-8",
    )

    comp = subprocess.run(
        [iverilog, "-g2012", "-s", "tb_ripple_adder_4bit", "-o", str(sim_path), str(dut_path), str(tb_path)],
        input="",
        capture_output=True,
        text=True,
        timeout=30,
        shell=False,
    )
    assert comp.returncode == 0, f"iverilog compile failed: {comp.stderr}"

    run = subprocess.run([vvp, str(sim_path)], capture_output=True, text=True, timeout=30, shell=False)
    assert run.returncode == 0, f"vvp failed: {run.stderr}"
    assert "ORACLE_PASS=512;ORACLE_FAIL=0;ORACLE_UNKNOWN=0" in run.stdout, run.stdout
