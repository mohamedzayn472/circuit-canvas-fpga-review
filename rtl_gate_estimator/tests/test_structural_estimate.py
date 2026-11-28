"""Primitive estimates before ABC mapping, including zero and hierarchy."""

import pytest

from scripts.elaborate_rtl import estimate_generic_cells_before_abc
from scripts.manifest_utils import find_yosys_binary_strict


@pytest.mark.parametrize(
    "source, expected",
    [
        ("module top(input a, output y); assign y = a; endmodule", 0),
        ("module top(input a, b, output y); assign y = a & b; endmodule", 1),
        (
            "(* blackbox *) module bb_stub(input a, output y); endmodule\n"
            "module sub(input a, b, output y); assign y = a & b; endmodule\n"
            "module top(input a, b, c, d, output y, z, bb_o); sub u(a,b,y), v(c,d,z); bb_stub u_b(a, bb_o); endmodule",
            2,
        ),
        ("module top(input a, output y); assign y = ; endmodule", None),
    ],
)
def test_structural_estimate_counts_primitives_without_abc(tmp_path, source, expected):
    yosys = find_yosys_binary_strict()
    if not yosys:
        pytest.skip("Yosys unavailable")
    rtl = tmp_path / "input.sv"
    rtl.write_text(source, encoding="utf-8")
    assert estimate_generic_cells_before_abc(yosys, rtl, "top", 15) == expected
