"""Workstation RTL pair acceptance using the actual ECP5 tools when installed."""
import json
import sys
import zipfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.local_review import build_pair, validate, resolve_fpga_tool
from fpga_review.comparator import compare_builds


def counter(width):
    return [
        {"name": "stepper.v", "code": f"""
module stepper(input [{width-1}:0] x, output [{width-1}:0] n);
  assign n = x + 1'b1;
endmodule"""},
        {"name": "counter.sv", "code": f"""
module counter(input clk, input rst, output reg [{width-1}:0] value);
  wire [{width-1}:0] next_value;
  stepper step_i(.x(value), .n(next_value));
  always @(posedge clk) if(rst) value <= 0; else value <= next_value;
endmodule"""},
    ]


def options():
    return dict(top="counter", clock="clk", mhz=100, base=counter(8), candidate=counter(16))


@pytest.mark.parametrize("patch", [
    {"top": "counter; quit"}, {"clock": "a b"}, {"mhz": 0}, {"mhz": float("nan")},
    {"base": []}, {"candidate": [{"name": "../counter.sv", "code": "text"}]},
    {"base": counter(8) * 2}, {"base": [{"name":"x.v", "code":"x" * (8 * 1024**2 + 1)}]},
    {"base": [{"name":"a.v", "code":'`include "file.v"'}]},
    {"limits": {"TRELLIS_FF": -1}}, {"limits": {"DP16KD": True}}, {"limits": {"unknown": 0}},
])
def test_invalid_inputs_never_start_build(patch):
    with pytest.raises(ValueError):
        validate({**options(), **patch})


@pytest.fixture
def native(tmp_path):
    if not resolve_fpga_tool("yosys") or not resolve_fpga_tool("nextpnr-ecp5"):
        pytest.skip("Requires OSS CAD Suite with ECP5 support")
    return tmp_path


@pytest.mark.parametrize("patch,verdict", [
    ({"limits":{"TRELLIS_FF":16, "DP16KD":0}}, "PASS"),
    ({"limits":{"TRELLIS_FF":12}}, "FAIL"),
    ({"mhz":1500}, "FAIL"),
    ({"candidate":[{"name":"idle.v","code":"module counter(input clk, input rst, output y); assign y=rst; endmodule"}]}, "INCOMPLETE"),
])
def test_native_pair(native, patch, verdict):
    r = build_pair({**options(), **patch}, native)
    assert r["decision"]["verdict"] == verdict, r["checks"]
    assert r["decision"]["revision_verified"] is False
    assert r["builds"]["base"]["provenance"]["git_commit_sha"] is None
    assert not list(native.rglob("*.bit"))
    if verdict != "INCOMPLETE":
        ff = next(x for x in r["resources"] if x["resource_id"] == "TRELLIS_FF")
        assert (ff["base_used"], ff["candidate_used"]) == (8, 16)
        assert r["clocks"][0]["status"] == ("FAIL" if "mhz" in patch else "PASS")
    for filename in ("review.json", "summary.md", "report.html"):
        assert (native / "review" / filename).stat().st_size > 0
    assert json.loads((native/"review"/"review.json").read_text(encoding="utf-8")) == r
    restored = native / "restored"
    with zipfile.ZipFile(native/"evidence.zip") as archive:
        assert all(name.endswith((".json", ".md", ".html", ".lpf")) for name in archive.namelist())
        assert all(f"{side}/nextpnr_report.json" in archive.namelist() for side in ("base","candidate"))
        archive.extractall(restored)
    # Only the source workflow enforces a single routed domain on both sides.
    replay = compare_builds(restored/"base", restored/"candidate",
                            json.loads((restored/"local.json").read_text(encoding="utf-8")))
    assert replay["decision"]["verdict"] == verdict


def test_invalid_syntax_names_revision(native):
    with pytest.raises(ValueError, match="candidate synthesis:.*broken.v"):
        build_pair({**options(), "candidate":[{"name":"broken.v", "code":"module counter(input clk, ;"}]}, native)
    assert not (native/"review"/"review.json").exists()
