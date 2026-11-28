"""
Rules Engine for RTL Code Optimization Pipeline.
Applies static analysis and safe source-level transformations to unoptimized RTL.
"""
import re
from typing import Dict, Any, List, Tuple

class Rule:
    def __init__(self, name: str, pattern: str, replacement: str, rationale: str):
        self.name = name
        self.pattern = re.compile(pattern, re.MULTILINE)
        self.replacement = replacement
        self.rationale = rationale

    def apply(self, code: str) -> Tuple[str, List[Dict[str, str]]]:
        transformations = []
        
        # Simple match tracking
        def repl_func(match):
            original = match.group(0)
            # Some replacements might use group references
            replaced = match.expand(self.replacement)
            if original != replaced:
                # Find line number (approximate)
                idx = match.start()
                line_no = code.count('\n', 0, idx) + 1
                transformations.append({
                    "rule": self.name,
                    "location": f"line {line_no}",
                    "rationale": f"Replaced '{original.strip()}' with '{replaced.strip()}': {self.rationale}"
                })
            return replaced

        optimized_code = self.pattern.sub(repl_func, code)
        return optimized_code, transformations

class RulesEngine:
    def __init__(self, use_llm: bool = True):
        # Define a basic catalog of rules
        self.rules = [
            # Constant Folding
            Rule("Constant Folding (AND 0)", r'(\w+)\s*&\s*1\'b0', r"1'b0", "ANDing with 0 is always 0."),
            Rule("Constant Folding (0 AND)", r'1\'b0\s*&\s*(\w+)', r"1'b0", "ANDing with 0 is always 0."),
            Rule("Constant Folding (OR 1)", r'(\w+)\s*\|\s*1\'b1', r"1'b1", "ORing with 1 is always 1."),
            Rule("Constant Folding (1 OR)", r'1\'b1\s*\|\s*(\w+)', r"1'b1", "ORing with 1 is always 1."),
            
            # Identity Rules
            Rule("Identity (XOR Self)", r'(\w+)\s*\^\s*\1(?!\w)', r"1'b0", "XORing a signal with itself is always 0."),
            Rule("Identity (ADD 0)", r'(\w+)\s*\+\s*0(?!\d)', r"\1", "Adding 0 is a no-op."),
            Rule("Identity (SUB 0)", r'(\w+)\s*-\s*0(?!\d)', r"\1", "Subtracting 0 is a no-op.")
        ]
        self.use_llm = use_llm

    def optimize(self, code: str, top_module: str = "", target: str = "asic") -> Tuple[str, List[Dict[str, str]]]:
        current_code = code
        all_transformations = []
        
        # 1. Try AI-Assisted Semantic Rewrite First
        if self.use_llm:
            try:
                from .llm_rewrite import LLMRewriteEngine
                llm_engine = LLMRewriteEngine()
                if llm_engine.can_rewrite() or "No GEMINI_API_KEY found" in str(llm_engine.rewrite_rtl): 
                    # Force run for mock
                    import logging
                    logger = logging.getLogger(__name__)
                    logger.info("Attempting LLM-assisted semantic rewrite...")
                    llm_opt_code = llm_engine.rewrite_rtl(current_code)
                    if llm_opt_code and llm_opt_code != current_code:
                        current_code = llm_opt_code
                        all_transformations.append({
                            "rule": "Generative AI Semantic Rewrite",
                            "location": "Whole Module",
                            "rationale": "Rewrote structural/redundant logic into an optimized, high-level behavioral modeling style."
                        })
            except Exception as e:
                import logging
                logging.getLogger(__name__).warning(f"LLM rewrite failed or not available: {e}")
        
        # 2. Iteratively apply static rules until fixpoint (or max passes)
        for _ in range(5):
            changed_in_pass = False
            for rule in self.rules:
                new_code, transformations = rule.apply(current_code)
                if new_code != current_code:
                    current_code = new_code
                    all_transformations.extend(transformations)
                    changed_in_pass = True
            
            if not changed_in_pass:
                break

        # 3. If no transformations applied and not using LLM, try Yosys Structural Rewrite
        if not all_transformations and top_module:
            try:
                import os, tempfile, subprocess, re
                from pathlib import Path
                from scripts.yosys_synthesis import YosysSynthesizer
                yosys_bin = YosysSynthesizer.get_yosys_binary()
                if yosys_bin:
                    with tempfile.TemporaryDirectory() as temp_dir:
                        temp_dir = Path(temp_dir)
                        in_file = temp_dir / "in.v"
                        out_file = temp_dir / "out.v"
                        in_file.write_text(current_code, encoding="utf-8")
                        script_path = temp_dir / "script.ys"
                        
                        script = f'''read_verilog -sv "{in_file.as_posix()}"
hierarchy -top {top_module}
flatten
synth
opt
techmap
opt
abc
opt
write_verilog "{out_file.as_posix()}"
'''
                        script_path.write_text(script, encoding="utf-8")
                        res = subprocess.run([yosys_bin, "-s", str(script_path)], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                        
                        if res.returncode == 0 and out_file.exists():
                            yosys_code = out_file.read_text(encoding="utf-8")
                            # Clean up yosys attributes and empty lines
                            yosys_code = re.sub(r'\(\*.*?\*\)\n?', '', yosys_code)
                            yosys_code = re.sub(r'/\*.*?\*/\n?', '', yosys_code)
                            yosys_code = '\n'.join([line for line in yosys_code.split('\n') if line.strip() != ''])
                            if yosys_code.strip() and yosys_code != current_code:
                                current_code = yosys_code
                                all_transformations.append({
                                    "rule": "Yosys Structural Rewrite",
                                    "location": "Whole Module",
                                    "rationale": f"Decompiled structural logic into an optimized gate-level netlist for target: {target}."
                                })
                        else:
                            import logging
                            stderr_str = res.stderr.decode('utf-8', errors='ignore')
                            logging.getLogger(__name__).warning(f"Yosys structural rewrite failed. returncode={res.returncode}, stderr={stderr_str}")
            except Exception as e:
                import logging
                logging.getLogger(__name__).warning(f"Yosys structural rewrite failed: {e}")
                
        return current_code, all_transformations
