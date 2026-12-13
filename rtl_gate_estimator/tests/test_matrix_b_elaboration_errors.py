"""Matrix B: Elaboration, top-module resolution, hierarchy order-invariance, and error classification."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from scripts.elaborate_rtl import elaborate_and_synthesize
from scripts.manifest_utils import find_yosys_binary_strict


def _run_optimize(tmp_path: Path, code: str, *, name: str = "test.v", top: str = "", env_override: dict | None = None):
    import os
    fpath = tmp_path / name
    fpath.write_text(code, encoding="utf-8")
    args = [sys.executable, "-m", "scripts.optimize_rtl", "--input", str(fpath), "--target", "asic", "--display-name", name, "--no-shap"]
    if top:
        args.extend(["--top", top])
    env = os.environ.copy()
    if env_override:
        env.update(env_override)
    proc = subprocess.run(args, cwd=str(PROJECT_ROOT), capture_output=True, text=True, timeout=60, env=env, shell=False)
    return proc.returncode, json.loads(proc.stdout)


def test_matrix_b_empty_whitespace_and_syntax_errors(tmp_path):
    if not find_yosys_binary_strict():
        pytest.skip("Yosys unavailable")

    for label, bad_code in [
        ("empty", ""),
        ("whitespace", "   \n\t\n  "),
        ("malformed_assign", "module bad(input wire a, output wire y); assign y = ; endmodule\n"),
        ("missing_endmodule", "module incomplete(input wire a, output wire y); assign y = a;\n"),
    ]:
        rc, payload = _run_optimize(tmp_path, bad_code, name=f"{label}.v")
        assert rc != 0
        assert payload["status"] == "error"
        assert payload["error_code"] == "invalid_rtl"
        assert "ml_prediction" not in payload


def test_matrix_b_unresolved_dependency_and_unsupported_construct(tmp_path):
    if not find_yosys_binary_strict():
        pytest.skip("Yosys unavailable")

    rc_unres, p_unres = _run_optimize(
        tmp_path,
        "module top_mod(input wire a, output wire y); missing_sub u0(.a(a), .y(y)); endmodule\n",
        name="unresolved.v",
    )
    assert rc_unres != 0
    assert p_unres["error_code"] == "unresolved_dependency"
    assert "missing_sub" in p_unres["error"]

    rc_unsup, p_unsup = _run_optimize(
        tmp_path,
        "module unsup(input wire a, output reg y); initial begin #5 y = a; end endmodule\n",
        name="unsup.v",
    )
    assert rc_unsup != 0
    assert p_unsup["error_code"] == "unsupported_construct"


def test_matrix_b_child_first_vs_top_first_hierarchy_order_invariant(tmp_path):
    if not find_yosys_binary_strict():
        pytest.skip("Yosys unavailable")

    child = "module leaf_and(input wire a, input wire b, output wire y); assign y = a & b; endmodule\n"
    parent = (
        "// module comment_decoy should be ignored\n"
        "module parent_top(input wire x, input wire y, output wire z);\n"
        "  leaf_and u_leaf(.a(x), .b(y), .y(z));\n"
        "endmodule\n"
    )

    rc1, res_child_first = _run_optimize(tmp_path, child + "\n" + parent, name="child_first.v")
    rc2, res_top_first = _run_optimize(tmp_path, parent + "\n" + child, name="top_first.v")

    assert rc1 == 0 and rc2 == 0
    assert res_child_first["top_module"] == "parent_top"
    assert res_top_first["top_module"] == "parent_top"
    assert res_child_first["measured_synthesis"]["cell_count"] == res_top_first["measured_synthesis"]["cell_count"]
    assert res_child_first["ml_prediction"]["gate_count"] == res_top_first["ml_prediction"]["gate_count"]
    assert res_child_first["ml_prediction"]["features"] == res_top_first["ml_prediction"]["features"]


def test_matrix_b_ambiguous_top_and_explicit_selection(tmp_path):
    if not find_yosys_binary_strict():
        pytest.skip("Yosys unavailable")

    two_roots = (
        "module mod_alpha(input wire a, output wire y); assign y = ~a; endmodule\n"
        "module mod_beta(input wire a, input wire b, output wire y); assign y = a & b; endmodule\n"
    )
    rc_amb, p_amb = _run_optimize(tmp_path, two_roots, name="two_roots.v")
    assert rc_amb != 0
    assert p_amb["error_code"] == "ambiguous_top"
    assert set(p_amb["candidate_tops"]) == {"mod_alpha", "mod_beta"}

    rc_sel, p_sel = _run_optimize(tmp_path, two_roots, name="two_roots.v", top="mod_beta")
    assert rc_sel == 0
    assert p_sel["top_module"] == "mod_beta"
    assert p_sel["measured_synthesis"]["cell_count"] == 1


def test_matrix_b_unavailable_synthesis_tool(tmp_path):
    rc, payload = _run_optimize(
        tmp_path,
        "module simple(input wire a, output wire y); assign y = a; endmodule\n",
        name="simple.v",
        env_override={"AICHD_YOSYS_BIN": str(tmp_path / "nonexistent_yosys_bin")},
    )
    assert rc != 0
    assert payload["error_code"] == "unavailable_tooling"
    assert "ml_prediction" not in payload


def test_yosys_stat_and_abc_in_spaced_temp_dir(tmp_path, monkeypatch):
    import tempfile

    if not find_yosys_binary_strict():
        pytest.skip("Yosys unavailable")
    scratch = tmp_path / "job with spaces"
    scratch.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(scratch))
    monkeypatch.setenv("TMPDIR", str(scratch))
    result = elaborate_and_synthesize(
        "module readiness_and(input wire a, input wire b, output wire y); assign y = a & b; endmodule\n",
        target="asic", display_name="readiness_and.v",
    )
    assert result["ok"], result
    assert result["synthesis"]["cell_count"] == 1
