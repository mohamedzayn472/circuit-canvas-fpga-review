"""
Feature Extractor - Extracts RTL features from Verilog code.
Usage: python extract_features.py --input data/rtl --output data/features
"""
import argparse
import ast
import logging
import math
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import pandas as pd

import sys
sys.path.append(str(Path(__file__).parent.parent))
from scripts.utils import ConfigLoader, FileManager, setup_logging

logger = logging.getLogger(__name__)

_PORT_KEYWORDS = frozenset({
    'wire', 'reg', 'logic', 'tri', 'wand', 'wor', 'signed', 'unsigned',
    'supply0', 'supply1', 'input', 'output', 'inout', 'parameter', 'localparam',
    'integer', 'genvar',
})


class RTLFeatureExtractor:
    """Extract features from RTL modules."""

    @staticmethod
    def _strip_comments(verilog_content: str) -> str:
        """Remove line and block comments before applying structural regexes."""
        normalized = verilog_content[1:] if verilog_content.startswith('\ufeff') else verilog_content
        content = re.sub(r'//[^\n]*', '', normalized)
        return re.sub(r'/\*.*?\*/', '', content, flags=re.DOTALL)

    @staticmethod
    def validate_verilog(verilog_content: str) -> tuple[bool, str]:
        """Perform lightweight structural validation for uploaded RTL."""
        stripped = RTLFeatureExtractor._strip_comments(verilog_content.strip())
        if not stripped:
            return False, 'Empty Verilog content'

        module_count = len(re.findall(r'\bmodule\s+[a-zA-Z_]\w*', stripped))
        endmodule_count = len(re.findall(r'\bendmodule\b', stripped))
        if module_count == 0:
            return False, 'No module declaration found — expected "module <name> (...)"'
        if endmodule_count == 0:
            return False, 'No endmodule found — module appears incomplete'
        if module_count != endmodule_count:
            return False, 'Mismatched module/endmodule declarations'

        module_header = re.compile(
            r'\bmodule\s+[a-zA-Z_]\w*\s*'
            r'(?:#\s*\([^;]*?\)\s*)?'
            r'(?:\([^;]*?\)\s*)?;',
            flags=re.DOTALL,
        )
        if not module_header.search(stripped):
            return False, 'Malformed module declaration'

        pairs = {')': '(', ']': '[', '}': '{'}
        openings = set(pairs.values())
        stack = []
        for ch in stripped:
            if ch in openings:
                stack.append(ch)
            elif ch in pairs:
                if not stack or stack.pop() != pairs[ch]:
                    return False, 'Unbalanced Verilog delimiters'
        if stack:
            return False, 'Unbalanced Verilog delimiters'

        return True, ''

    @staticmethod
    def _eval_int_expr(expr: str, params: Dict[str, int]) -> Optional[int]:
        """Safely evaluate integer width expressions like WIDTH-1 or $clog2(N)."""
        cleaned = expr.strip()
        if not cleaned:
            return None

        # Replace Verilog integer literals like 8'd16, 4'hF, 'd8
        cleaned = re.sub(r"\d*'[dD](\d+)", r'\1', cleaned)
        cleaned = re.sub(r"\d*'[hH]([0-9a-fA-F]+)", lambda m: str(int(m.group(1), 16)), cleaned)
        cleaned = re.sub(r"\d*'[bB]([01]+)", lambda m: str(int(m.group(1), 2)), cleaned)
        cleaned = cleaned.replace('$clog2', 'clog2')

        # Substitute known parameters (longest names first)
        for name in sorted(params.keys(), key=len, reverse=True):
            cleaned = re.sub(rf'\b{re.escape(name)}\b', str(params[name]), cleaned)

        try:
            node = ast.parse(cleaned, mode='eval').body
        except SyntaxError:
            return None

        def _eval_node(n: ast.AST) -> int:
            if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
                return int(n.value)
            if isinstance(n, ast.UnaryOp):
                v = _eval_node(n.operand)
                if isinstance(n.op, ast.USub):
                    return -v
                if isinstance(n.op, ast.UAdd):
                    return +v
            if isinstance(n, ast.BinOp):
                left = _eval_node(n.left)
                right = _eval_node(n.right)
                if isinstance(n.op, ast.Add):
                    return left + right
                if isinstance(n.op, ast.Sub):
                    return left - right
                if isinstance(n.op, ast.Mult):
                    return left * right
                if isinstance(n.op, (ast.FloorDiv, ast.Div)):
                    if right == 0:
                        raise ValueError('division by zero')
                    return left // right
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == 'clog2' and len(n.args) == 1:
                val = _eval_node(n.args[0])
                if val <= 1:
                    return 1
                return int(math.ceil(math.log2(val)))
            raise ValueError('unsupported expression')

        try:
            return _eval_node(node)
        except Exception:
            return None

    def _extract_parameters(self, content: str) -> Dict[str, int]:
        """Collect integer parameter/localparam defaults for width evaluation."""
        params: Dict[str, int] = {}
        pattern = re.compile(
            r'\b(?:parameter|localparam)\s+(?:integer\s+|int\s+|logic\s+(?:\[[^\]]*\]\s+)?)?'
            r'([a-zA-Z_]\w*)\s*=\s*([^,;)]+)',
        )
        for match in pattern.finditer(content):
            name = match.group(1)
            val = self._eval_int_expr(match.group(2), params)
            if val is not None:
                params[name] = val
        return params

    @staticmethod
    def _strip_module_headers(content: str) -> str:
        """Remove `module name #(...) (...);` headers so ANSI ports aren't double-counted as wires."""
        return re.sub(
            r'\bmodule\s+[a-zA-Z_]\w*\s*(?:#\s*\([^;]*?\)\s*)?(?:\([^;]*?\)\s*)?;',
            ' ',
            content,
            flags=re.DOTALL,
        )

    def _extract_port_widths(self, verilog_content: str, direction: str, params: Dict[str, int]) -> List[int]:
        """Return width of every port matching `direction` (scalar ports = 1 bit)."""
        widths: List[int] = []
        pattern = rf'\b{direction}\s+(?:wire\s+|reg\s+|logic\s+|tri\s+|signed\s+|unsigned\s+)*'
        boundary = re.compile(r'\b(input|output|inout)\b')

        for match in re.finditer(pattern, verilog_content):
            start = match.end()
            segment = []
            paren_depth = 0
            i = start
            while i < len(verilog_content):
                ch = verilog_content[i]
                if ch == '(':
                    paren_depth += 1
                elif ch == ')':
                    if paren_depth == 0:
                        break
                    paren_depth -= 1
                elif ch == ';' and paren_depth == 0:
                    break
                elif paren_depth == 0 and boundary.match(verilog_content, i):
                    break
                segment.append(ch)
                i += 1

            declaration = ''.join(segment)
            range_match = re.search(r'\[\s*([^:\]]+)\s*:\s*([^\]]+)\s*\]', declaration)
            width = 1
            if range_match:
                msb = self._eval_int_expr(range_match.group(1), params)
                lsb = self._eval_int_expr(range_match.group(2), params)
                if msb is not None and lsb is not None:
                    width = max(1, abs(msb - lsb) + 1)

            cleaned = re.sub(r'\[[^\]]*\]', ' ', declaration)
            cleaned = re.sub(r'=\s*[^,]+', '', cleaned)
            names = re.findall(r'\b([a-zA-Z_]\w*)\b', cleaned)
            for name in names:
                if name not in _PORT_KEYWORDS:
                    widths.append(width)
        return widths

    def _count_direction_ports(self, verilog_content: str, direction: str) -> int:
        return len(self._extract_port_widths(verilog_content, direction, {}))

    def _count_structural_ports(self, verilog_content: str, direction: str) -> int:
        return self._count_direction_ports(verilog_content, direction)

    @staticmethod
    def _count_net_declarations(verilog_content: str) -> int:
        """Count internal scalar and vector net identifiers, excluding ANSI/non-ANSI ports."""
        body = RTLFeatureExtractor._strip_module_headers(verilog_content)
        # Also remove non-ANSI port lines (`input wire a;`, `output reg [3:0] q;`)
        body = re.sub(r'\b(?:input|output|inout)\b[^;]*;', ' ', body, flags=re.DOTALL)
        count = 0
        pattern = r'\b(?:wire|reg|logic|tri|wand|wor)\b([^;]*);'
        for match in re.finditer(pattern, body, flags=re.DOTALL):
            declaration = re.sub(r'\[[^\]]*\]', ' ', match.group(1))
            declaration = re.sub(r'=\s*[^,]+', '', declaration)
            identifiers = re.findall(r'\b[a-zA-Z_]\w*\b', declaration)
            count += sum(1 for name in identifiers if name not in _PORT_KEYWORDS)
        return count

    @staticmethod
    def _count_module_instances(verilog_content: str) -> int:
        """Count simple and parameterized submodule instances (excluding primitive gates)."""
        keywords = {
            'module', 'assign', 'always', 'always_comb', 'always_ff', 'always_latch',
            'if', 'else', 'for', 'case', 'casex', 'casez', 'function', 'task',
            'generate', 'begin', 'end', 'initial',
        }
        parameterized = re.findall(
            r'\b([a-zA-Z_]\w*)\s*#\s*\([^;]*?\)\s+[a-zA-Z_]\w*\s*\(',
            verilog_content,
            flags=re.DOTALL,
        )
        simple = re.findall(r'\b([a-zA-Z_]\w*)\s+[a-zA-Z_]\w*\s*\(', verilog_content)
        return sum(1 for name in parameterized + simple if name not in keywords)

    def __init__(self, config: dict):
        """Initialize extractor from config/config.yaml."""
        self.config = config
        self.extract_structural = config['feature_extraction']['extract_structural']
        self.extract_complexity = config['feature_extraction']['extract_complexity']
        self.extract_bitwidth = config['feature_extraction']['extract_bitwidth']

    @staticmethod
    def _extract_procedural_blocks(content: str) -> List[str]:
        """Extract bodies of always/always_comb/always_ff/always_latch/initial blocks."""
        blocks: List[str] = []
        pattern = re.compile(
            r'\b(?:always_comb|always_ff|always_latch|always|initial)\b'
            r'(?:\s*@\s*(?:\([^)]*\)|\*))?'
        )
        n = len(content)
        pos = 0
        while pos < n:
            m = pattern.search(content, pos)
            if not m:
                break
            idx = m.end()
            while idx < n and content[idx].isspace():
                idx += 1
            if idx >= n:
                break
            if content[idx:idx + 5] == 'begin' and (idx + 5 == n or not (content[idx + 5].isalnum() or content[idx + 5] == '_')):
                depth = 1
                j = idx + 5
                body_start = j
                while j < n and depth > 0:
                    if re.match(r'\bbegin\b', content[j:]):
                        depth += 1
                        j += 5
                    elif re.match(r'\bend\b', content[j:]):
                        depth -= 1
                        if depth == 0:
                            blocks.append(content[body_start:j])
                            j += 3
                            break
                        j += 3
                    else:
                        j += 1
                pos = j
            else:
                semi = content.find(';', idx)
                if semi == -1:
                    blocks.append(content[idx:])
                    break
                blocks.append(content[idx:semi + 1])
                pos = semi + 1
        return blocks

    def _count_gates(self, verilog_content: str) -> Dict[str, int]:
        """Count boolean operators across assign and procedural assignment RHS expressions."""
        counts: Dict[str, int] = {
            'and': 0, 'or': 0, 'xor': 0, 'not': 0, 'nand': 0, 'nor': 0,
        }
        for match in re.finditer(r'\bassign\s+[^;=]+=\s*(.*?);', verilog_content, flags=re.DOTALL):
            rhs = self._normalize_logical_ops(match.group(1).strip())
            self._scan_expr(rhs, counts)

        for block in self._extract_procedural_blocks(verilog_content):
            for match in re.finditer(r'(?<![!<>=])(?:<=|=)(?!=)\s*([^;]+);', block):
                rhs = self._normalize_logical_ops(match.group(1).strip())
                self._scan_expr(rhs, counts)
        return counts

    @staticmethod
    def _normalize_logical_ops(expr: str) -> str:
        expr = expr.replace('&&', '&').replace('||', '|')
        return re.sub(r'!(?!=)', '~', expr)

    def _scan_expr(self, expr: str, counts: Dict[str, int]) -> Dict[str, int]:
        """Walk one expression string, updating counts in place."""
        i, n = 0, len(expr)
        while i < n:
            ch = expr[i]
            if ch == '~':
                j = i + 1
                while j < n and expr[j].isspace():
                    j += 1
                if j < n and expr[j] == '(':
                    depth, k = 1, j + 1
                    while k < n and depth > 0:
                        if expr[k] == '(':
                            depth += 1
                        elif expr[k] == ')':
                            depth -= 1
                        k += 1
                    inner = expr[j + 1:k - 1] if depth == 0 else expr[j + 1:]
                    top_idx, top_op = self._top_level_op(inner)
                    if top_op in ('&', '|'):
                        counts['nand' if top_op == '&' else 'nor'] += 1
                        self._scan_expr(inner[:top_idx], counts)
                        self._scan_expr(inner[top_idx + 1:], counts)
                    else:
                        counts['not'] += 1
                        self._scan_expr(inner, counts)
                    i = k
                    continue
                counts['not'] += 1
            elif ch == '&':
                counts['and'] += 1
            elif ch == '|':
                counts['or'] += 1
            elif ch == '^':
                counts['xor'] += 1
            i += 1
        return counts

    @staticmethod
    def _top_level_op(expr: str):
        depth = 0
        for idx, ch in enumerate(expr):
            if ch == '(':
                depth += 1
            elif ch == ')':
                depth -= 1
            elif depth == 0 and ch in '&|':
                return idx, ch
        return -1, ''

    @staticmethod
    def _mask_nonblocking_assigns(content: str) -> str:
        """Replace statement-level non-blocking assignment `<=` inside procedural blocks so it isn't counted as comparison."""
        masked = content
        # Statement-level `<lhs> <= <rhs>;` begins at block start, newline, `;`, `begin`, `else`, or `)` of `if (...)` / `@(...)`
        pattern = re.compile(
            r'(^|[;\n]|\bbegin\b|\belse\b|\))\s*([a-zA-Z_\{][a-zA-Z0-9_\[\]:,\s\{\}]*?)\s*<=(?!=)',
            flags=re.MULTILINE,
        )
        return pattern.sub(r'\1 \2 __NBA__ ', masked)

    @staticmethod
    def _count_extended_operators(content: str) -> Dict[str, int]:
        """Count arithmetic, comparison, shift, mux, and concat operators."""
        counts: Dict[str, int] = {
            'add_ops': 0,
            'sub_ops': 0,
            'mul_ops': 0,
            'compare_ops': 0,
            'shift_ops': 0,
            'mux_ops': 0,
            'concat_ops': 0,
        }

        body = RTLFeatureExtractor._strip_module_headers(content)
        # Strip range brackets [MSB:LSB] before counting arithmetic +/- so [WIDTH-1:0] isn't miscounted as sub_ops
        body_no_ranges = re.sub(r'\[[^\]]*\]', ' ', body)

        counts['add_ops'] = len(re.findall(r'(?<![a-zA-Z_0-9])\+(?![a-zA-Z_0-9])', body_no_ranges))
        counts['sub_ops'] = len(re.findall(r'(?<=[)\]a-zA-Z_0-9])\s*-\s*(?=[a-zA-Z_(0-9])', body_no_ranges))
        counts['mul_ops'] = len(re.findall(r'(?<!\*)\*(?!\*)', re.sub(r'@\s*\(\s*\*\s*\)', '@()', body_no_ranges)))

        # Mask statement-level non-blocking `<=` inside procedural blocks before counting comparisons
        cmp_body = RTLFeatureExtractor._mask_nonblocking_assigns(body)
        counts['compare_ops'] = (
            len(re.findall(r'[!=]=', cmp_body))
            + len(re.findall(r'(?<!<)<=(?!=)', cmp_body))
            + len(re.findall(r'(?<!>)>=(?!=)', cmp_body))
            + len(re.findall(r'(?<!<)<(?![=<])', cmp_body))
            + len(re.findall(r'(?<!>)>(?![=>])', cmp_body))
        )

        counts['shift_ops'] = len(re.findall(r'<<|>>', body))
        counts['mux_ops'] = len(re.findall(r'\?', body))
        counts['concat_ops'] = len(re.findall(r'\{', body))
        return counts

    @staticmethod
    def _count_always_blocks(content: str) -> int:
        return len(re.findall(
            r'\b(?:always|always_comb|always_ff|always_latch|initial)\b', content
        ))

    @staticmethod
    def _count_procedural_assignments(content: str) -> int:
        """Count blocking (=) and non-blocking (<=) assignments across all procedural blocks."""
        count = 0
        for body in RTLFeatureExtractor._extract_procedural_blocks(content):
            count += len(re.findall(r'<=', body))
            count += len(re.findall(r'(?<![!<>=])=(?!=)', body))
        return count

    @staticmethod
    def _count_case_branches(content: str) -> int:
        branch_count = 0
        for match in re.finditer(r'\b(?:case|casex|casez)\b.*?\bendcase\b', content, flags=re.DOTALL):
            branch_count += len(re.findall(r':', match.group(0)))
        return branch_count

    @staticmethod
    def _extract_generate_iters(content: str, params: Dict[str, int], eval_fn) -> int:
        """Estimate static generate-for trip counts; defaults to 1 when no generate loop exists."""
        total = 0
        for block_match in re.finditer(r'\bgenerate\b(.*?)\bendgenerate\b', content, flags=re.DOTALL):
            gbody = block_match.group(1)
            for loop_match in re.finditer(
                r'\bfor\s*\(\s*(?:genvar\s+|integer\s+)?([A-Za-z_]\w*)\s*=\s*([^;]+);\s*\1\s*(<=|<|>=|>)\s*([^;]+);',
                gbody,
            ):
                start_v = eval_fn(loop_match.group(2), params)
                cmp_op = loop_match.group(3)
                end_v = eval_fn(loop_match.group(4), params)
                if start_v is not None and end_v is not None:
                    if cmp_op == '<':
                        trips = max(0, end_v - start_v)
                    elif cmp_op == '<=':
                        trips = max(0, end_v - start_v + 1)
                    elif cmp_op == '>':
                        trips = max(0, start_v - end_v)
                    else:
                        trips = max(0, start_v - end_v + 1)
                    total += trips
        return max(1, total)

    def _collect_signal_widths_and_memories(
        self, content: str, params: Dict[str, int]
    ) -> Tuple[Dict[str, int], Dict[str, int], int, int, int]:
        """Collect per-signal declared bitwidths and unpacked memory array geometry."""
        sig_widths: Dict[str, int] = {}
        mem_widths: Dict[str, int] = {}
        mem_array_count = 0
        mem_total_bits = 0
        mem_mux_tree_bits = 0

        # Port widths by name
        port_pat = re.compile(r'\b(?:input|output|inout)\s+(?:wire\s+|reg\s+|logic\s+|tri\s+|signed\s+|unsigned\s+)*')
        boundary = re.compile(r'\b(input|output|inout)\b')
        for match in port_pat.finditer(content):
            start = match.end()
            seg = []
            pdepth = 0
            i = start
            while i < len(content):
                ch = content[i]
                if ch == '(':
                    pdepth += 1
                elif ch == ')':
                    if pdepth == 0:
                        break
                    pdepth -= 1
                elif ch == ';' and pdepth == 0:
                    break
                elif pdepth == 0 and boundary.match(content, i):
                    break
                seg.append(ch)
                i += 1
            decl = ''.join(seg)
            rm = re.search(r'\[\s*([^:\]]+)\s*:\s*([^\]]+)\s*\]', decl)
            w = 1
            if rm:
                msb = self._eval_int_expr(rm.group(1), params)
                lsb = self._eval_int_expr(rm.group(2), params)
                if msb is not None and lsb is not None:
                    w = max(1, abs(msb - lsb) + 1)
            cleaned = re.sub(r'\[[^\]]*\]', ' ', decl)
            cleaned = re.sub(r'=\s*[^,]+', '', cleaned)
            for name in re.findall(r'\b([a-zA-Z_]\w*)\b', cleaned):
                if name not in _PORT_KEYWORDS:
                    sig_widths[name] = w

        # Internal wire/reg/logic declarations + unpacked memories
        body = self._strip_module_headers(content)
        body_no_ports = re.sub(r'\b(?:input|output|inout)\b[^;]*;', ' ', body, flags=re.DOTALL)
        for match in re.finditer(
            r'\b(?:wire|reg|logic|tri|wand|wor)\b(?:\s+(?:signed|unsigned))?\s*([^;]*);',
            body_no_ports,
            flags=re.DOTALL,
        ):
            stmt = match.group(1).strip()
            # Packed bit range comes before identifiers
            first_id = re.search(r'\b([a-zA-Z_]\w*)\b', re.sub(r'\[[^\]]*\]', ' ', stmt))
            packed_rm = None
            if first_id:
                prefix = stmt[:stmt.find(first_id.group(1))] if first_id.group(1) in stmt else stmt
                packed_rm = re.search(r'\[\s*([^:\]]+)\s*:\s*([^\]]+)\s*\]', prefix)
            w = 1
            if packed_rm:
                msb = self._eval_int_expr(packed_rm.group(1), params)
                lsb = self._eval_int_expr(packed_rm.group(2), params)
                if msb is not None and lsb is not None:
                    w = max(1, abs(msb - lsb) + 1)

            # Check each comma-separated declarator for unpacked [A:B] memory depth
            rest = stmt
            if packed_rm and first_id:
                rest = stmt[packed_rm.end():]
            for item in rest.split(','):
                unpacked_m = re.search(r'^\s*([a-zA-Z_]\w*)\s*\[\s*([^:\]]+)\s*:\s*([^\]]+)\s*\]', item.strip())
                if unpacked_m:
                    mname = unpacked_m.group(1)
                    dm1 = self._eval_int_expr(unpacked_m.group(2), params)
                    dm2 = self._eval_int_expr(unpacked_m.group(3), params)
                    depth = max(1, abs(dm1 - dm2) + 1) if (dm1 is not None and dm2 is not None) else 1
                    mem_array_count += 1
                    bits = depth * w
                    mem_total_bits += bits
                    mem_mux_tree_bits += max(0, depth - 1) * w
                    mem_widths[mname] = w
                else:
                    cleaned_item = re.sub(r'=\s*.*$', '', item.strip())
                    cleaned_item = re.sub(r'\[[^\]]*\]', ' ', cleaned_item)
                    for ident in re.findall(r'\b([a-zA-Z_]\w*)\b', cleaned_item):
                        if ident not in _PORT_KEYWORDS:
                            sig_widths.setdefault(ident, w)

        return sig_widths, mem_widths, mem_array_count, mem_total_bits, mem_mux_tree_bits

    def _estimate_datapath_and_seq_work(
        self,
        content: str,
        sig_widths: Dict[str, int],
        mem_widths: Dict[str, int],
        avg_bw: float,
        max_bw: int,
        generate_iters: int,
    ) -> Tuple[float, float, float, int]:
        """Estimate width-scaled mul, add/sub, variable shift work, and clocked FF bits."""
        mul_area = 0.0
        add_sub_work = 0.0
        var_shift_work = 0.0

        def _lhs_width(lhs: str) -> float:
            # Handle concatenation {a, b} or slice x[3:0] or identifier
            stripped_lhs = lhs.strip()
            names = [n for n in re.findall(r'\b([a-zA-Z_]\w*)\b', re.sub(r'\[[^\]]*\]', '', stripped_lhs)) if n not in _PORT_KEYWORDS]
            total_w = 0
            for n in names:
                if n in sig_widths:
                    total_w += sig_widths[n]
            if total_w > 0:
                return float(total_w)
            return float(max_bw or avg_bw or 1)

        def _scan_stmt(lhs: str, rhs: str) -> None:
            nonlocal mul_area, add_sub_work, var_shift_work
            w_eff = _lhs_width(lhs)
            rhs_no_idx = re.sub(r'\[[^\]]*\]', ' ', rhs)
            n_mul = len(re.findall(r'(?<!\*)\*(?!\*)', rhs_no_idx))
            n_add = len(re.findall(r'(?<![a-zA-Z_0-9])\+(?![a-zA-Z_0-9])', rhs_no_idx))
            n_sub = len(re.findall(r'(?<=[)\]a-zA-Z_0-9])\s*-\s*(?=[a-zA-Z_(0-9])', rhs_no_idx))
            if n_mul:
                mul_area += float(n_mul) * min(w_eff * w_eff, 1_000_000.0)
            if n_add or n_sub:
                add_sub_work += float(n_add + n_sub) * w_eff
            for sh_match in re.finditer(r'(?:<<<|>>>|<<|>>)\s*([a-zA-Z_]\w*|\d+\'[bBoOdDhH][0-9a-fA-F_]+|\d+|\()', rhs):
                amt = sh_match.group(1)
                if not (amt.isdigit() or "'" in amt):
                    var_shift_work += w_eff * math.ceil(math.log2(max(2.0, w_eff)))

        body = self._strip_module_headers(content)
        # Continuous assignments
        for match in re.finditer(r'\bassign\s+([^;=]+?)\s*=\s*(.*?);', body, flags=re.DOTALL):
            _scan_stmt(match.group(1), match.group(2))

        # Procedural assignments and clocked FF target bits
        seq_targets: set[str] = set()
        clocked_pat = re.compile(
            r'\b(?:always_ff\b(?:\s*@\s*\([^)]*\))?|always\s*@\s*\([^)]*\b(?:posedge|negedge)\b[^)]*\))',
            flags=re.IGNORECASE,
        )
        all_blocks = self._extract_procedural_blocks(body)
        # Collect procedural datapath statements across all procedural blocks
        for blk in all_blocks:
            for m in re.finditer(r'([A-Za-z_\{][A-Za-z0-9_\[\]:,\s\{\}]*?)\s*(?<![!<>=])(?:<=|=)(?!=)\s*([^;]+);', blk):
                _scan_stmt(m.group(1), m.group(2))

        # Collect clocked flip-flop targets from posedge/negedge or always_ff headers
        n = len(body)
        pos = 0
        while pos < n:
            cm = clocked_pat.search(body, pos)
            if not cm:
                break
            blk_list = self._extract_procedural_blocks(body[cm.start():])
            if blk_list:
                blk = blk_list[0]
                for m in re.finditer(r'([A-Za-z_\{][A-Za-z0-9_\[\]:,\s\{\}]*?)\s*<=(?!=)\s*([^;]+);', blk):
                    lhs_clean = re.sub(r'\[[^\]]*\]', ' ', m.group(1))
                    for ident in re.findall(r'\b([a-zA-Z_]\w*)\b', lhs_clean):
                        if ident not in _PORT_KEYWORDS and ident not in mem_widths:
                            seq_targets.add(ident)
            pos = cm.end()

        seq_ff_bits = sum(sig_widths.get(t, 1) for t in seq_targets)
        if generate_iters > 1:
            # Generate blocks replicate enclosed assignments/operators
            gen_mul = 0.0
            gen_add = 0.0
            for gm in re.finditer(r'\bgenerate\b(.*?)\bendgenerate\b', content, flags=re.DOTALL):
                gb = gm.group(1)
                if re.search(r'(?<!\*)\*(?!\*)', gb):
                    gen_mul += float(max_bw * max_bw) * (generate_iters - 1)
                if re.search(r'[+\-]', gb):
                    gen_add += float(max_bw) * (generate_iters - 1)
            mul_area += gen_mul
            add_sub_work += gen_add

        return float(mul_area), float(add_sub_work), float(var_shift_work), int(seq_ff_bits)

    def parse_verilog(self, verilog_content: str) -> Dict[str, int | float]:
        """Parse Verilog content and extract structural, operator, complexity, memory, and bitwidth metrics."""
        content = self._strip_comments(verilog_content)
        params = self._extract_parameters(content)
        in_widths = self._extract_port_widths(content, 'input', params)
        out_widths = self._extract_port_widths(content, 'output', params)
        inout_widths = self._extract_port_widths(content, 'inout', params)
        inputs = len(in_widths)
        outputs = len(out_widths)
        wires = self._count_net_declarations(content)
        instances = self._count_module_instances(content)
        generate_iters = self._extract_generate_iters(content, params, self._eval_int_expr)

        # Collect declared widths from ports + internal nets (resolving parameters & scalar 1-bit defaults)
        body = self._strip_module_headers(content)
        body_no_ports = re.sub(r'\b(?:input|output|inout)\b[^;]*;', ' ', body, flags=re.DOTALL)
        net_widths: List[int] = []
        for match in re.finditer(r'\b(?:wire|reg|logic|tri|wand|wor)\b([^;]*);', body_no_ports, flags=re.DOTALL):
            decl = match.group(1)
            rm = re.search(r'\[\s*([^:\]]+)\s*:\s*([^\]]+)\s*\]', decl)
            w = 1
            if rm:
                msb = self._eval_int_expr(rm.group(1), params)
                lsb = self._eval_int_expr(rm.group(2), params)
                if msb is not None and lsb is not None:
                    w = max(1, abs(msb - lsb) + 1)
            cleaned = re.sub(r'\[[^\]]*\]', ' ', decl)
            cleaned = re.sub(r'=\s*[^,]+', '', cleaned)
            ids = [n for n in re.findall(r'\b([a-zA-Z_]\w*)\b', cleaned) if n not in _PORT_KEYWORDS]
            net_widths.extend([w] * len(ids))

        all_widths = in_widths + out_widths + inout_widths + net_widths
        avg_bitwidth = float(sum(all_widths) / len(all_widths)) if all_widths else 1.0
        max_bitwidth = int(max(all_widths, default=1))

        sig_widths, mem_widths, mem_array_count, mem_total_bits, mem_mux_tree_bits = (
            self._collect_signal_widths_and_memories(content, params)
        )
        mul_area, add_sub_work, var_shift_work, seq_ff_bits = self._estimate_datapath_and_seq_work(
            content, sig_widths, mem_widths, avg_bitwidth, max_bitwidth, generate_iters
        )

        gate_counts = self._count_gates(content)
        ext_ops = self._count_extended_operators(content)
        num_always = self._count_always_blocks(content)
        num_proc_assigns = self._count_procedural_assignments(content)
        num_case_branches = self._count_case_branches(content)

        return {
            'num_inputs': inputs,
            'num_outputs': outputs,
            'num_wires': wires,
            'num_instances': instances,
            'generate_iters': generate_iters,
            'avg_bitwidth': avg_bitwidth,
            'max_bitwidth': max_bitwidth,
            'num_assignments': len(re.findall(r'\bassign\s+', content)),
            'num_lines': len(content.split('\n')),
            'num_chars': len(content),
            'num_always_blocks': num_always,
            'num_proc_assigns': num_proc_assigns,
            'num_case_branches': num_case_branches,
            'mem_array_count': mem_array_count,
            'mem_total_bits': mem_total_bits,
            'mem_mux_tree_bits': mem_mux_tree_bits,
            'est_mul_bit_area': mul_area,
            'est_add_sub_bit_work': add_sub_work,
            'est_var_shift_work': var_shift_work,
            'est_seq_ff_bits': seq_ff_bits,
            **gate_counts,
            **ext_ops,
        }

    def extract_features_from_content(
        self,
        verilog_content: str,
        module_name: str = 'uploaded_module',
    ) -> Optional[Dict[str, float]]:
        """Extract model features directly from Verilog source text."""
        is_valid, error = self.validate_verilog(verilog_content)
        if not is_valid:
            logger.error('Invalid Verilog in %s: %s', module_name, error)
            return None

        basic_info = self.parse_verilog(verilog_content)
        features: Dict[str, float] = {}

        if self.extract_structural:
            features.update({
                'struct_num_inputs': basic_info['num_inputs'],
                'struct_num_outputs': basic_info['num_outputs'],
                'struct_num_wires': basic_info['num_wires'],
                'struct_num_instances': basic_info['num_instances'],
                'struct_generate_iters': basic_info['generate_iters'],
            })

        if self.extract_complexity:
            features.update({
                'complex_and_gates': basic_info['and'],
                'complex_or_gates': basic_info['or'],
                'complex_xor_gates': basic_info['xor'],
                'complex_not_gates': basic_info['not'],
                'complex_nand_gates': basic_info['nand'],
                'complex_nor_gates': basic_info['nor'],
                'complex_add_ops': basic_info['add_ops'],
                'complex_sub_ops': basic_info['sub_ops'],
                'complex_mul_ops': basic_info['mul_ops'],
                'complex_compare_ops': basic_info['compare_ops'],
                'complex_shift_ops': basic_info['shift_ops'],
                'complex_mux_ops': basic_info['mux_ops'],
                'complex_concat_ops': basic_info['concat_ops'],
                'complex_always_blocks': basic_info['num_always_blocks'],
                'complex_proc_assigns': basic_info['num_proc_assigns'],
                'complex_case_branches': basic_info['num_case_branches'],
                'complex_lines': basic_info['num_lines'],
                'complex_chars': basic_info['num_chars'],
            })

        if self.extract_bitwidth:
            features.update({
                'bitwidth_avg': basic_info['avg_bitwidth'],
                'bitwidth_max': basic_info['max_bitwidth'],
                'mem_array_count': basic_info['mem_array_count'],
                'mem_total_bits': basic_info['mem_total_bits'],
                'mem_mux_tree_bits': basic_info['mem_mux_tree_bits'],
                'est_mul_bit_area': basic_info['est_mul_bit_area'],
                'est_add_sub_bit_work': basic_info['est_add_sub_bit_work'],
                'est_var_shift_work': basic_info['est_var_shift_work'],
                'est_seq_ff_bits': basic_info['est_seq_ff_bits'],
            })

        features['module_id'] = Path(module_name).stem
        return features

    def extract_features(self, rtl_file: Path) -> Optional[Dict[str, float]]:
        """Extract features from one Verilog file."""
        with open(rtl_file, 'r', encoding='utf-8-sig') as f:
            return self.extract_features_from_content(f.read(), str(rtl_file))


def main():
    parser = argparse.ArgumentParser(description='Extract RTL features')
    parser.add_argument('--input', type=str, required=True, help='Input RTL directory')
    parser.add_argument('--output', type=str, default='data/features', help='Output directory')
    parser.add_argument('--format', type=str, default='csv', choices=['csv', 'parquet'])
    parser.add_argument('--config', type=str, default='config/config.yaml', help='Config file path')
    args = parser.parse_args()

    config = ConfigLoader.load_config(args.config)
    log_file = Path(config['paths']['results_dir']) / 'pipeline.log'
    setup_logging(log_file=str(log_file), level=config['logging']['level'])
    extractor = RTLFeatureExtractor(config)
    input_dir = Path(args.input)
    rtl_files = sorted(input_dir.glob('*.v'))
    all_features = [extractor.extract_features(rtl_file) for rtl_file in rtl_files]
    df = pd.DataFrame([row for row in all_features if row is not None])
    output_path = Path(args.output) / f'features.{args.format}'
    FileManager.save_dataframe(df, str(output_path), format=args.format)
    logger.info('[OK] Extracted features for %s modules', len(df))
    logger.info('Feature columns: %s', list(df.columns))


if __name__ == '__main__':
    main()
