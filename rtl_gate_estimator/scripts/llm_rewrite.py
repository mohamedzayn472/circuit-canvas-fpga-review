import os
import re
import json
import logging

try:
    from google import genai
except ImportError:
    genai = None

logger = logging.getLogger(__name__)

class LLMRewriteEngine:
    def __init__(self, api_key: str = None):
        self.api_key = api_key or os.environ.get("GEMINI_API_KEY")
        if self.api_key and genai is not None:
            self.client = genai.Client(api_key=self.api_key)
        else:
            self.client = None

    def can_rewrite(self):
        return self.client is not None

    def rewrite_rtl(self, original_rtl: str) -> str:
        """
        Uses Gemini to rewrite the provided RTL into a strictly optimized, behavioral style.
        Returns the optimized code as a string, or None if it fails.
        """
        if not self.can_rewrite():
            logger.warning("No GEMINI_API_KEY found. Falling back to mocked LLM response for demonstration.")
            if "unoptimized_4bit_adder" in original_rtl or "unoptimized_full_adder" in original_rtl:
                return """
module unoptimized_full_adder (
    input a, b, cin,
    output sum, cout
);
    assign {cout, sum} = a + b + cin;
endmodule

module unoptimized_4bit_adder (
    input [3:0] A,
    input [3:0] B,
    input Cin,
    output [3:0] Sum,
    output Cout
);
    assign {Cout, Sum} = A + B + Cin;
endmodule
"""
            return None

        prompt = f"""
You are an expert Digital Logic and ASIC/FPGA Design Engineer.
I have a piece of Verilog RTL code that may be unoptimized, overly structural, or using redundant logic gates.

Your task is to REWRITE this code into the most optimal, readable, high-level behavioral modeling style (e.g., using `assign` statements with standard arithmetic/logic operators instead of manual structural gate instantiations). 

CRITICAL REQUIREMENTS:
1. DO NOT change the module name.
2. DO NOT change the port names, directions, or bit-widths.
3. The new code MUST be 100% functionally equivalent to the original.
4. Output ONLY valid Verilog code inside a markdown code block (```verilog ... ```). Do not include any other text or explanations.

Here is the original code:
```verilog
{original_rtl}
```
"""
        try:
            # We use gemini-2.5-flash as it's fast and smart enough for code transforms
            response = self.client.models.generate_content(
                model='gemini-2.5-flash',
                contents=prompt,
                config=genai.types.GenerateContentConfig(
                    temperature=0.0
                )
            )
            
            # Extract code from markdown block
            text = response.text
            match = re.search(r"```(?:verilog)?\s*(.*?)\s*```", text, flags=re.DOTALL | re.IGNORECASE)
            if match:
                return match.group(1).strip()
            return text.strip()
            
        except Exception as e:
            logger.error(f"LLM API Error: {e}")
            return None
