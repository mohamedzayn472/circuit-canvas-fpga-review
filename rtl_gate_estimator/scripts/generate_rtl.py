"""
RTL Dataset Generator - Generates clean, synthesizable single-driver RTL modules
across 6 structural/behavioral families for Yosys ground-truth synthesis.
"""
import argparse
import csv
import logging
import random
import sys
from pathlib import Path
from typing import Dict, List, Tuple

sys.path.append(str(Path(__file__).parent.parent))
from scripts.utils import ConfigLoader, FileManager

logger = logging.getLogger(__name__)


class RTLGenerator:
    """Generate diverse, synthesizable single-driver Verilog RTL modules."""

    def __init__(self, config: dict):
        self.config = config
        self.gates = config['rtl_generation']['supported_gates']
        self.max_inputs = config['rtl_generation']['max_inputs']
        self.max_outputs = config['rtl_generation']['max_outputs']
        self.max_internal = config['rtl_generation']['max_internal_signals']
        self.logic_density = config['rtl_generation']['logic_density_range']
        self.depth_range = config['rtl_generation']['module_depth_range']

    def _generate_expr(self, avail_signals: List[str], depth: int) -> Tuple[str, Dict[str, int]]:
        gate_counts: Dict[str, int] = {'and': 0, 'or': 0, 'xor': 0, 'not': 0, 'nand': 0, 'nor': 0}
        if depth <= 0 or not avail_signals:
            return random.choice(avail_signals), gate_counts

        gate = random.choice(self.gates)
        if gate == "NOT":
            operand, sub = self._generate_expr(avail_signals, depth - 1)
            for k in gate_counts:
                gate_counts[k] += sub[k]
            gate_counts['not'] += 1
            return f"(~{operand})", gate_counts

        nested, sub = self._generate_expr(avail_signals, depth - 1)
        leaf = random.choice(avail_signals)
        left, right = (nested, leaf) if random.random() < 0.5 else (leaf, nested)
        for k in gate_counts:
            gate_counts[k] += sub[k]

        if gate == "AND":
            gate_counts['and'] += 1
            return f"({left} & {right})", gate_counts
        if gate == "OR":
            gate_counts['or'] += 1
            return f"({left} | {right})", gate_counts
        if gate == "XOR":
            gate_counts['xor'] += 1
            return f"({left} ^ {right})", gate_counts
        if gate == "NAND":
            gate_counts['nand'] += 1
            return f"(~({left} & {right}))", gate_counts
        if gate == "NOR":
            gate_counts['nor'] += 1
            return f"(~({left} | {right}))", gate_counts
        return left, gate_counts

    def _gen_connectivity_constants(self, module_id: int) -> Tuple[str, Dict[str, int]]:
        """Family 1: Direct wires, bus slices, concatenations, and constant ties (0 cells)."""
        bw = random.choice([1, 2, 4, 8, 16])
        num_inputs = random.randint(1, 3)
        num_outputs = random.randint(1, 3)
        port_w = "" if bw == 1 else f"[{bw - 1}:0] "
        in_ports = [f"input wire {port_w}in_{i}" for i in range(num_inputs)]
        out_ports = [f"output wire {port_w}out_{o}" for o in range(num_outputs)]
        lines = [f"module rtl_module_{module_id} (", "    " + ",\n    ".join(in_ports + out_ports), ");"]
        for o in range(num_outputs):
            mode = random.choice(["wire", "const0", "const1", "concat"]) if bw > 1 else random.choice(["wire", "const0", "const1"])
            src = f"in_{o % num_inputs}"
            if mode == "const0":
                lines.append(f"    assign out_{o} = {bw}'b0;")
            elif mode == "const1":
                lines.append(f"    assign out_{o} = {{{bw}{{1'b1}}}};")
            elif mode == "concat" and bw >= 2:
                half = bw // 2
                other = f"in_{(o + 1) % num_inputs}"
                lines.append(f"    assign out_{o} = {{{src}[{bw - 1}:{half}], {other}[{half - 1}:0]}};")
            else:
                lines.append(f"    assign out_{o} = {src};")
        lines.append("endmodule\n")
        return "\n".join(lines), {'and': 0, 'or': 0, 'xor': 0, 'not': 0, 'nand': 0, 'nor': 0}

    def _gen_scalar_narrow_primitives(self, module_id: int) -> Tuple[str, Dict[str, int]]:
        """Family 2: 1-bit and narrow (1..4 bit) primitives, muxes, and tiny adders."""
        bw = random.choice([1, 1, 2, 4])
        port_w = "" if bw == 1 else f"[{bw - 1}:0] "
        kind = random.choice(["unary_not", "bin_gate", "mux2", "half_adder", "tiny_chain"])
        counts = {'and': 0, 'or': 0, 'xor': 0, 'not': 0, 'nand': 0, 'nor': 0}

        if kind == "unary_not":
            code = f"module rtl_module_{module_id} (\n    input wire {port_w}in_0,\n    output wire {port_w}out_0\n);\n    assign out_0 = ~in_0;\nendmodule\n"
            counts['not'] = bw
            return code, counts
        if kind == "bin_gate":
            op_choice = random.choice(["&", "|", "^", "nand", "nor"])
            expr = "in_0 & in_1" if op_choice == "&" else "in_0 | in_1" if op_choice == "|" else "in_0 ^ in_1" if op_choice == "^" else "~(in_0 & in_1)" if op_choice == "nand" else "~(in_0 | in_1)"
            code = f"module rtl_module_{module_id} (\n    input wire {port_w}in_0,\n    input wire {port_w}in_1,\n    output wire {port_w}out_0\n);\n    assign out_0 = {expr};\nendmodule\n"
            counts['and' if op_choice == '&' else 'or' if op_choice == '|' else 'xor' if op_choice == '^' else op_choice] = bw
            return code, counts
        if kind == "mux2":
            code = (
                f"module rtl_module_{module_id} (\n"
                f"    input wire {port_w}in_0,\n    input wire {port_w}in_1,\n    input wire sel,\n"
                f"    output wire {port_w}out_0\n);\n"
                f"    assign out_0 = sel ? in_1 : in_0;\nendmodule\n"
            )
            counts['and'] = 2 * bw
            counts['or'] = bw
            return code, counts
        if kind == "half_adder":
            code = (
                f"module rtl_module_{module_id} (\n"
                f"    input wire {port_w}a,\n    input wire {port_w}b,\n"
                f"    output wire {port_w}sum,\n    output wire {port_w}carry\n);\n"
                f"    assign sum = a ^ b;\n    assign carry = a & b;\nendmodule\n"
            )
            counts['xor'] = bw
            counts['and'] = bw
            return code, counts

        # tiny_chain: 2-4 gates on scalar/narrow ports
        n_in = random.randint(2, 4)
        in_ports = [f"input wire {port_w}in_{i}" for i in range(n_in)]
        n_wires = random.randint(1, 3)
        lines = [f"module rtl_module_{module_id} (", "    " + ",\n    ".join(in_ports + [f"output wire {port_w}out_0"]), ");"]
        avail = [f"in_{i}" for i in range(n_in)]
        for w in range(n_wires):
            lines.append(f"    wire {port_w}w_{w};")
        for w in range(n_wires):
            expr, sub = self._generate_expr(avail, random.randint(1, 2))
            for k in counts:
                counts[k] += sub[k] * bw
            lines.append(f"    assign w_{w} = {expr};")
            avail.append(f"w_{w}")
        expr, sub = self._generate_expr(avail, 1)
        for k in counts:
            counts[k] += sub[k] * bw
        lines.append(f"    assign out_0 = {expr};")
        lines.append("endmodule\n")
        return "\n".join(lines), counts

    def _generate_module_impl(self, module_id: int) -> Tuple[str, Dict[str, int]]:
        """Family 3: Clean topological single-driver combinational boolean DAG."""
        num_inputs = random.randint(2, self.max_inputs)
        num_outputs = random.randint(1, min(4, self.max_outputs))
        num_internal = random.randint(2, min(14, self.max_internal))
        bw = random.choice([1, 2, 4, 8])
        port_w = "" if bw == 1 else f"[{bw - 1}:0] "

        inputs = [f"input wire {port_w}in_{i}" for i in range(num_inputs)]
        outputs = [f"output wire {port_w}out_{o}" for o in range(num_outputs)]
        lines = [f"module rtl_module_{module_id} (", "    " + ",\n    ".join(inputs + outputs), ");", ""]
        for s in range(num_internal):
            lines.append(f"    wire {port_w}sig_{s};")
        lines.append("")

        avail = [f"in_{i}" for i in range(num_inputs)]
        counts = {'and': 0, 'or': 0, 'xor': 0, 'not': 0, 'nand': 0, 'nor': 0}

        for s in range(num_internal):
            depth = min(random.randint(*self.depth_range), 6)
            expr, sub = self._generate_expr(avail, depth)
            for k in counts:
                counts[k] += sub[k] * bw
            lines.append(f"    assign sig_{s} = {expr};")
            avail.append(f"sig_{s}")

        # Ensure internal signals feed outputs so Yosys doesn't DCE everything
        for o in range(num_outputs):
            pool = avail[-min(len(avail), num_internal + 2):]
            expr, sub = self._generate_expr(pool, random.randint(1, 3))
            for k in counts:
                counts[k] += sub[k] * bw
            lines.append(f"    assign out_{o} = {expr};")

        lines.append("endmodule\n")
        return "\n".join(lines), counts

    def _generate_arithmetic_module(self, module_id: int) -> Tuple[str, Dict[str, int]]:
        """Family 4: Parameterized/fixed-width adders, subtractors, comparators, shifters, multipliers."""
        bitwidth = random.choice([2, 4, 8, 16, 32])
        num_inputs = random.randint(2, min(4, self.max_inputs))
        num_outputs = random.randint(1, min(2, self.max_outputs))
        use_param = random.random() < 0.35

        bw_expr = "WIDTH" if use_param else str(bitwidth)
        header = f"module rtl_module_{module_id} "
        if use_param:
            header += f"#(parameter WIDTH = {bitwidth}) (\n"
        else:
            header += "(\n"

        in_ports = [f"input wire [{bw_expr}-1:0] in_{i}" for i in range(num_inputs)]
        out_ports = [f"output wire [{bw_expr}-1:0] out_{o}" for o in range(num_outputs)]
        lines = [header + "    " + ",\n    ".join(in_ports + out_ports), ");", ""]

        arith_ops = ['+', '-', '<', '>>'] if bitwidth > 16 else ['+', '-', '*', '<', '<<']
        num_intermediates = random.randint(1, 3)
        for s in range(num_intermediates):
            lines.append(f"    wire [{bw_expr}-1:0] tmp_{s};")
        lines.append("")

        avail = [f"in_{i}" for i in range(num_inputs)]
        gate_est = 0
        for s in range(num_intermediates):
            op = random.choice(arith_ops)
            a, b = random.sample(avail, 2) if len(avail) >= 2 else (avail[0], avail[0])
            if op == '*':
                gate_est += bitwidth * bitwidth
                lines.append(f"    assign tmp_{s} = {a} * {b};")
            elif op == '<':
                gate_est += 2 * bitwidth
                lines.append(f"    assign tmp_{s} = ({a} < {b}) ? {a} : {b};")
            elif op in ('<<', '>>'):
                gate_est += bitwidth
                lines.append(f"    assign tmp_{s} = {a} {op} 1;")
            else:
                gate_est += 5 * bitwidth
                lines.append(f"    assign tmp_{s} = {a} {op} {b};")
            avail.append(f"tmp_{s}")

        for o in range(num_outputs):
            op = random.choice(['+', '-', '^'])
            a = avail[-(1 + (o % len(avail)))]
            b = avail[o % len(avail)]
            gate_est += (5 * bitwidth if op in ('+', '-') else bitwidth)
            lines.append(f"    assign out_{o} = {a} {op} {b};")

        lines.append("endmodule\n")
        return "\n".join(lines), {'and': gate_est // 3, 'or': gate_est // 4, 'xor': gate_est // 4, 'not': gate_est // 6, 'nand': 0, 'nor': 0}

    def _generate_behavioral_module(self, module_id: int) -> Tuple[str, Dict[str, int]]:
        """Family 5: Behavioral combinational always blocks with case/if-else muxes."""
        bitwidth = random.choice([1, 4, 8, 16])
        num_data_inputs = random.randint(2, 4)
        sel_width = random.randint(1, 3)
        num_outputs = random.randint(1, 2)
        num_branches = min(2 ** sel_width, random.randint(2, 6))
        port_w = "" if bitwidth == 1 else f"[{bitwidth - 1}:0] "
        sel_w = "" if sel_width == 1 else f"[{sel_width - 1}:0] "

        in_ports = [f"input wire {port_w}in_{i}" for i in range(num_data_inputs)] + [f"input wire {sel_w}sel"]
        out_ports = [f"output reg {port_w}out_{o}" for o in range(num_outputs)]
        lines = [f"module rtl_module_{module_id} (", "    " + ",\n    ".join(in_ports + out_ports), ");", ""]
        arith_ops = ['&', '|', '^'] if bitwidth == 1 else ['+', '-', '&', '|', '^']
        gate_est = num_branches * bitwidth * 3

        lines.append("    always @(*) begin")
        if random.random() < 0.6:
            lines.append("        case (sel)")
            for b in range(num_branches):
                lines.append(f"            {sel_width}'d{b}: begin")
                for o in range(num_outputs):
                    op = random.choice(arith_ops)
                    a, b_sig = random.sample([f"in_{i}" for i in range(num_data_inputs)], 2)
                    gate_est += (5 * bitwidth if op in ('+', '-') else bitwidth)
                    lines.append(f"                out_{o} = {a} {op} {b_sig};")
                lines.append("            end")
            lines.append("            default: begin")
            for o in range(num_outputs):
                lines.append(f"                out_{o} = {bitwidth}'b0;")
            lines.append("            end")
            lines.append("        endcase")
        else:
            for b in range(num_branches):
                prefix = "if" if b == 0 else "else if"
                lines.append(f"        {prefix} (sel == {sel_width}'d{b}) begin")
                for o in range(num_outputs):
                    op = random.choice(arith_ops)
                    a, b_sig = random.sample([f"in_{i}" for i in range(num_data_inputs)], 2)
                    gate_est += (5 * bitwidth if op in ('+', '-') else bitwidth)
                    lines.append(f"            out_{o} = {a} {op} {b_sig};")
                lines.append("        end")
            lines.append("        else begin")
            for o in range(num_outputs):
                lines.append(f"            out_{o} = {bitwidth}'b0;")
            lines.append("        end")
        lines.append("    end")
        lines.append("endmodule\n")
        return "\n".join(lines), {'and': gate_est // 3, 'or': gate_est // 4, 'xor': gate_est // 5, 'not': gate_est // 6, 'nand': 0, 'nor': 0}

    def _gen_sequential_module(self, module_id: int) -> Tuple[str, Dict[str, int]]:
        """Family 6: Sequential DFFs, enable/reset registers, up/down counters, shift registers."""
        bw = random.choice([1, 1, 4, 8, 16])
        port_w = "" if bw == 1 else f"[{bw - 1}:0] "
        variant = random.choice(["dff", "en_rst_reg", "counter", "shift_reg"])

        if variant == "dff":
            code = (
                f"module rtl_module_{module_id} (\n"
                f"    input wire clk,\n    input wire {port_w}d,\n    output reg {port_w}q\n);\n"
                f"    always @(posedge clk) q <= d;\nendmodule\n"
            )
            return code, {'and': 0, 'or': 0, 'xor': 0, 'not': 0, 'nand': 0, 'nor': 0}
        if variant == "en_rst_reg":
            code = (
                f"module rtl_module_{module_id} (\n"
                f"    input wire clk,\n    input wire rst,\n    input wire en,\n    input wire {port_w}d,\n"
                f"    output reg {port_w}q\n);\n"
                f"    always @(posedge clk) begin\n"
                f"        if (rst) q <= {bw}'b0;\n"
                f"        else if (en) q <= d;\n"
                f"    end\nendmodule\n"
            )
            return code, {'and': bw, 'or': bw, 'xor': 0, 'not': 0, 'nand': 0, 'nor': 0}
        if variant == "counter":
            cnt_bw = max(2, bw)
            cnt_w = f"[{cnt_bw - 1}:0] "
            code = (
                f"module rtl_module_{module_id} (\n"
                f"    input wire clk,\n    input wire rst,\n    input wire en,\n"
                f"    output reg {cnt_w}count\n);\n"
                f"    always @(posedge clk) begin\n"
                f"        if (rst) count <= {cnt_bw}'b0;\n"
                f"        else if (en) count <= count + {cnt_bw}'d1;\n"
                f"    end\nendmodule\n"
            )
            return code, {'and': 2 * cnt_bw, 'or': cnt_bw, 'xor': cnt_bw, 'not': 0, 'nand': 0, 'nor': 0}

        # shift_reg
        sh_bw = max(4, bw)
        sh_w = f"[{sh_bw - 1}:0] "
        code = (
            f"module rtl_module_{module_id} (\n"
            f"    input wire clk,\n    input wire rst,\n    input wire din,\n"
            f"    output reg {sh_w}q\n);\n"
            f"    always @(posedge clk) begin\n"
            f"        if (rst) q <= {sh_bw}'b0;\n"
            f"        else q <= {{q[{sh_bw - 2}:0], din}};\n"
            f"    end\nendmodule\n"
        )
        return code, {'and': sh_bw, 'or': 0, 'xor': 0, 'not': 0, 'nand': 0, 'nor': 0}

    def _gen_multiplier_module(self, module_id: int) -> Tuple[str, Dict[str, int]]:
        """Family 7 (Dev): Full-width signed/unsigned multipliers & multiply-add datapaths."""
        bw = random.choice([2, 3, 4, 6, 8, 10, 12, 16])
        is_signed = random.random() < 0.35
        has_add = random.random() < 0.30
        out_bw = 2 * bw
        use_param = random.random() < 0.35
        bw_expr = "WIDTH" if use_param else str(bw)
        out_expr = "2*WIDTH-1" if use_param else str(out_bw - 1)
        signed_kw = "signed " if is_signed else ""
        header = f"module rtl_module_{module_id} "
        if use_param:
            header += f"#(parameter WIDTH = {bw}) (\n"
        else:
            header += "(\n"

        ports = [
            f"    input wire {signed_kw}[{bw_expr}-1:0] a",
            f"    input wire {signed_kw}[{bw_expr}-1:0] b",
        ]
        if has_add:
            ports.append(f"    input wire {signed_kw}[{out_expr}:0] c")
        ports.append(f"    output wire {signed_kw}[{out_expr}:0] p")
        body = "    assign p = (a * b) + c;" if has_add else "    assign p = a * b;"
        code = "\n".join([header + ",\n".join(ports), ");", body, "endmodule\n"])
        est = bw * bw
        return code, {'and': est // 2, 'or': est // 6, 'xor': est // 3, 'not': 0, 'nand': 0, 'nor': 0}

    def _gen_sync_ram_module(self, module_id: int) -> Tuple[str, Dict[str, int]]:
        """Family 8 (Dev): Single-port synchronous RAM arrays."""
        depth = random.choice([4, 8, 12, 16, 24, 32])
        bw = random.choice([4, 8, 12, 16])
        addr_bw = max(2, (depth - 1).bit_length())
        include_rst = random.random() < 0.25
        ports = [
            "    input wire clk",
            *(["    input wire rst"] if include_rst else []),
            "    input wire we",
            f"    input wire [{addr_bw - 1}:0] addr",
            f"    input wire [{bw - 1}:0] din",
            f"    output reg [{bw - 1}:0] dout",
        ]
        lines = [f"module rtl_module_{module_id} (", ",\n".join(ports), ");"]
        lines.append(f"    reg [{bw - 1}:0] mem [0:{depth - 1}];")
        lines.append("    always @(posedge clk) begin")
        if include_rst:
            lines.append("        if (rst) begin")
            lines.append(f"            dout <= {bw}'b0;")
            lines.append("        end else begin")
            lines.append("            if (we) mem[addr] <= din;")
            lines.append("            dout <= mem[addr];")
            lines.append("        end")
        else:
            lines.append("        if (we) mem[addr] <= din;")
            lines.append("        dout <= mem[addr];")
        lines.append("    end")
        lines.append("endmodule\n")
        return "\n".join(lines), {'and': depth * bw, 'or': bw, 'xor': 0, 'not': 0, 'nand': 0, 'nor': 0}

    def _gen_val_barrel_shifter(self, module_id: int) -> Tuple[str, Dict[str, int]]:
        """Validation-only Family A: Logical/arithmetic/bidirectional barrel shifters."""
        bw = random.choice([4, 8, 16, 32])
        sh_bw = max(2, (bw - 1).bit_length())
        mode = random.choice(["bidir", "arith_r", "left_only"])
        if mode == "bidir":
            code = (
                f"module rtl_module_{module_id} (\n"
                f"    input wire [{bw - 1}:0] din,\n"
                f"    input wire [{sh_bw - 1}:0] shamt,\n"
                f"    input wire dir_r,\n"
                f"    output wire [{bw - 1}:0] dout\n);\n"
                f"    assign dout = dir_r ? (din >> shamt) : (din << shamt);\nendmodule\n"
            )
        elif mode == "arith_r":
            code = (
                f"module rtl_module_{module_id} (\n"
                f"    input wire signed [{bw - 1}:0] din,\n"
                f"    input wire [{sh_bw - 1}:0] shamt,\n"
                f"    output wire signed [{bw - 1}:0] dout\n);\n"
                f"    assign dout = din >>> shamt;\nendmodule\n"
            )
        else:
            code = (
                f"module rtl_module_{module_id} (\n"
                f"    input wire [{bw - 1}:0] din,\n"
                f"    input wire [{sh_bw - 1}:0] shamt,\n"
                f"    output wire [{bw - 1}:0] dout\n);\n"
                f"    assign dout = din << shamt;\nendmodule\n"
            )
        return code, {'and': bw * sh_bw, 'or': bw * sh_bw, 'xor': 0, 'not': 0, 'nand': 0, 'nor': 0}

    def _gen_val_decoder_or_regfile(self, module_id: int) -> Tuple[str, Dict[str, int]]:
        """Validation-only Family B: Decoders, priority encoders, and small 2R1W register files."""
        variant = random.choice(["decoder", "priority_enc", "regfile_2r1w"])
        if variant == "decoder":
            sel_bw = random.choice([2, 3, 4])
            out_bw = 1 << sel_bw
            code = (
                f"module rtl_module_{module_id} (\n"
                f"    input wire en,\n"
                f"    input wire [{sel_bw - 1}:0] sel,\n"
                f"    output wire [{out_bw - 1}:0] y\n);\n"
                f"    assign y = en ? ({out_bw}'b1 << sel) : {out_bw}'b0;\nendmodule\n"
            )
            return code, {'and': out_bw, 'or': 0, 'xor': 0, 'not': sel_bw, 'nand': 0, 'nor': 0}
        if variant == "priority_enc":
            in_bw = random.choice([4, 8, 16])
            out_bw = (in_bw - 1).bit_length()
            lines = [
                f"module rtl_module_{module_id} (",
                f"    input wire [{in_bw - 1}:0] req,",
                f"    output reg [{out_bw - 1}:0] grant,",
                "    output reg valid",
                ");",
                "    always @(*) begin",
                "        valid = 1'b1;",
            ]
            for idx in range(in_bw - 1, -1, -1):
                kw = "if" if idx == in_bw - 1 else "else if"
                lines.append(f"        {kw} (req[{idx}]) grant = {out_bw}'d{idx};")
            lines.extend(["        else begin", f"            grant = {out_bw}'d0;", "            valid = 1'b0;", "        end", "    end", "endmodule\n"])
            return "\n".join(lines), {'and': in_bw, 'or': in_bw, 'xor': 0, 'not': 0, 'nand': 0, 'nor': 0}

        depth = random.choice([4, 8])
        bw = random.choice([4, 8])
        addr_bw = (depth - 1).bit_length()
        code = (
            f"module rtl_module_{module_id} (\n"
            f"    input wire clk,\n    input wire we,\n"
            f"    input wire [{addr_bw - 1}:0] waddr,\n"
            f"    input wire [{addr_bw - 1}:0] raddr_a,\n"
            f"    input wire [{addr_bw - 1}:0] raddr_b,\n"
            f"    input wire [{bw - 1}:0] wdata,\n"
            f"    output wire [{bw - 1}:0] rdata_a,\n"
            f"    output wire [{bw - 1}:0] rdata_b\n);\n"
            f"    reg [{bw - 1}:0] regs [0:{depth - 1}];\n"
            f"    always @(posedge clk) begin\n"
            f"        if (we) regs[waddr] <= wdata;\n"
            f"    end\n"
            f"    assign rdata_a = regs[raddr_a];\n"
            f"    assign rdata_b = regs[raddr_b];\nendmodule\n"
        )
        return code, {'and': depth * bw, 'or': bw, 'xor': 0, 'not': 0, 'nand': 0, 'nor': 0}

    def generate_module(self, module_id: int) -> str:
        verilog_code, _ = self.generate_module_with_counts(module_id)
        return verilog_code

    def generate_module_with_family(self, module_id: int) -> Tuple[str, Dict[str, int], str]:
        """Generate RTL, heuristic count dict, and template family tag across 8 Dev families."""
        r = random.random()
        if r < 0.08:
            code, counts = self._gen_connectivity_constants(module_id)
            return code, counts, "connectivity_and_constants"
        if r < 0.21:
            code, counts = self._gen_scalar_narrow_primitives(module_id)
            return code, counts, "scalar_and_narrow_primitives"
        if r < 0.39:
            code, counts = self._generate_module_impl(module_id)
            return code, counts, "combinational_boolean_dag"
        if r < 0.54:
            code, counts = self._generate_arithmetic_module(module_id)
            return code, counts, "arithmetic_datapath"
        if r < 0.65:
            code, counts = self._gen_multiplier_module(module_id)
            return code, counts, "datapath_multipliers"
        if r < 0.77:
            code, counts = self._generate_behavioral_module(module_id)
            return code, counts, "behavioral_control_mux"
        if r < 0.89:
            code, counts = self._gen_sequential_module(module_id)
            return code, counts, "sequential_registers_counters"
        code, counts = self._gen_sync_ram_module(module_id)
        return code, counts, "memory_sync_ram"

    def generate_validation_module_with_family(self, module_id: int) -> Tuple[str, Dict[str, int], str]:
        """Generate unseen validation-family RTL modules strictly separated from Dev."""
        if module_id % 2 == 0:
            code, counts = self._gen_val_barrel_shifter(module_id)
            return code, counts, "val_barrel_shifters"
        code, counts = self._gen_val_decoder_or_regfile(module_id)
        return code, counts, "val_decoders_and_regfiles"

    def generate_module_with_counts(self, module_id: int) -> Tuple[str, Dict[str, int]]:
        code, counts, _family = self.generate_module_with_family(module_id)
        return code, counts


def main():
    parser = argparse.ArgumentParser(description='Generate RTL dataset')
    parser.add_argument('--num-samples', type=int, default=500, help='Number of samples')
    parser.add_argument('--seed', type=int, default=42, help='Random seed')
    parser.add_argument('--output', type=str, default='data/rtl', help='Output directory')
    parser.add_argument('--config', type=str, default='config/config.yaml', help='Config file path')
    args = parser.parse_args()

    config = ConfigLoader.load_config(args.config)
    random.seed(args.seed)

    from scripts.utils import setup_logging
    log_file = Path(config['paths']['results_dir']) / 'pipeline.log'
    setup_logging(log_file=str(log_file), level=config['logging']['level'])

    output_dir = Path(args.output)
    FileManager.ensure_directory(output_dir)
    generator = RTLGenerator(config)

    ground_truth_rows = []
    catalog_rows = []
    for i in range(args.num_samples):
        verilog_code, gate_counts, family = generator.generate_module_with_family(i)
        output_file = output_dir / f"rtl_module_{i}.v"
        output_file.write_text(verilog_code, encoding='utf-8')

        row = {'module_id': i, 'gate_count': sum(gate_counts.values())}
        for g in ('and', 'or', 'xor', 'not', 'nand', 'nor'):
            row[f'{g}_gates'] = gate_counts[g]
        ground_truth_rows.append(row)
        catalog_rows.append({'module_id': i, 'filename': output_file.name, 'template_family': family})

    gt_path = output_dir / 'ground_truth_gates.csv'
    with open(gt_path, 'w', newline='', encoding='utf-8') as f:
        fields = ['module_id', 'gate_count', 'and_gates', 'or_gates', 'xor_gates', 'not_gates', 'nand_gates', 'nor_gates']
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(ground_truth_rows)

    cat_path = output_dir / 'synthetic_catalog.csv'
    with open(cat_path, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=['module_id', 'filename', 'template_family'])
        writer.writeheader()
        writer.writerows(catalog_rows)

    logger.info(f"[OK] Generated {args.num_samples} RTL modules in {output_dir}")


if __name__ == '__main__':
    main()
