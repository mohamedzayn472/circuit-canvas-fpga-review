import os
import sys
import json
import time
import random
from pathlib import Path
from tqdm import tqdm
from concurrent.futures import ThreadPoolExecutor, as_completed
import subprocess

from scripts.predict import predict_single

def generate_random_adder(bits: int) -> str:
    lines = [f"module random_adder_{bits}bit ("]
    lines.append(f"  input [{bits-1}:0] A,")
    lines.append(f"  input [{bits-1}:0] B,")
    lines.append(f"  input Cin,")
    lines.append(f"  output [{bits-1}:0] Sum,")
    lines.append(f"  output Cout")
    lines.append(f");")
    
    # Generate unoptimized ripple carry using primitives
    for i in range(bits):
        lines.append(f"  wire sum_half_{i}, carry_half1_{i}, carry_half2_{i};")
        a = f"A[{i}]"
        b = f"B[{i}]"
        cin = "Cin" if i == 0 else f"carry_{i-1}"
        if i < bits - 1:
            lines.append(f"  wire carry_{i};")
            
        # XOR gates
        lines.append(f"  xor (sum_half_{i}, {a}, {b});")
        lines.append(f"  xor (Sum[{i}], sum_half_{i}, {cin});")
        
        # AND/OR gates for carry
        lines.append(f"  and (carry_half1_{i}, {a}, {b});")
        lines.append(f"  and (carry_half2_{i}, sum_half_{i}, {cin});")
        cout_target = "Cout" if i == bits - 1 else f"carry_{i}"
        lines.append(f"  or ({cout_target}, carry_half1_{i}, carry_half2_{i});")
        
    lines.append("endmodule")
    return "\n".join(lines)

def generate_random_comparator(bits: int) -> str:
    lines = [f"module random_comp_{bits}bit ("]
    lines.append(f"  input [{bits-1}:0] a,")
    lines.append(f"  input [{bits-1}:0] b,")
    lines.append(f"  output eq,")
    lines.append(f"  output gt,")
    lines.append(f"  output lt")
    lines.append(f");")
    
    lines.append("  wire [" + str(bits-1) + ":0] eq_bits;")
    lines.append("  wire [" + str(bits-1) + ":0] gt_bits;")
    lines.append("  wire [" + str(bits-1) + ":0] lt_bits;")
    
    for i in range(bits):
        lines.append(f"  xnor (eq_bits[{i}], a[{i}], b[{i}]);")
        lines.append(f"  wire not_b_{i}, not_a_{i};")
        lines.append(f"  not (not_b_{i}, b[{i}]);")
        lines.append(f"  not (not_a_{i}, a[{i}]);")
        lines.append(f"  and (gt_bits[{i}], a[{i}], not_b_{i});")
        lines.append(f"  and (lt_bits[{i}], not_a_{i}, b[{i}]);")
    
    # Tree reduction
    eq_expr = " & ".join([f"eq_bits[{i}]" for i in range(bits)])
    lines.append(f"  assign eq = {eq_expr};")
    
    gt_terms = []
    for i in range(bits):
        term = [f"gt_bits[{i}]"]
        for j in range(i+1, bits):
            term.append(f"eq_bits[{j}]")
        gt_terms.append("(" + " & ".join(term) + ")")
    lines.append(f"  assign gt = {' | '.join(gt_terms)};")
    
    lt_terms = []
    for i in range(bits):
        term = [f"lt_bits[{i}]"]
        for j in range(i+1, bits):
            term.append(f"eq_bits[{j}]")
        lt_terms.append("(" + " & ".join(term) + ")")
    lines.append(f"  assign lt = {' | '.join(lt_terms)};")

    lines.append("endmodule")
    return "\n".join(lines)


def run_test(idx: int, target: str):
    bits = random.choice([4, 8, 16, 32])
    test_type = random.choice(["adder", "comparator"])
    if test_type == "adder":
        rtl = generate_random_adder(bits)
    else:
        rtl = generate_random_comparator(bits)
        
    temp_dir = Path("temp/robustness")
    temp_dir.mkdir(parents=True, exist_ok=True)
    rtl_path = temp_dir / f"test_{idx}.v"
    
    with open(rtl_path, "w", encoding="utf-8") as f:
        f.write(rtl)
        
    try:
        # We run the pipeline as a subprocess to accurately simulate the frontend calling it
        cmd = [
            sys.executable, "-m", "scripts.optimize_rtl",
            "--input", str(rtl_path),
            "--target", target,
            "--no-shap",
            "--json"
        ]
        result = subprocess.run(cmd, capture_output=True, text=True, check=False)
        
        # Robust multi-line JSON extraction from stdout
        stdout_str = result.stdout.strip()
        output_json = None
        start_idx = stdout_str.find("{")
        end_idx = stdout_str.rfind("}")
        if start_idx != -1 and end_idx != -1 and end_idx >= start_idx:
            try:
                output_json = json.loads(stdout_str[start_idx:end_idx+1])
            except Exception as parse_err:
                pass
                
        if output_json is None:
            return False, "Failed to parse output JSON", result.stderr + "\nSTDOUT:\n" + result.stdout
            
        if "syntax_error" in output_json:
            return False, output_json["syntax_error"], result.stderr
            
        if "optimizable" not in output_json:
            return False, "Missing optimizable in output", result.stderr
            
        return True, "Success", ""
        
    except Exception as e:
        return False, str(e), ""
    finally:
        if rtl_path.exists():
            try:
                rtl_path.unlink()
            except PermissionError:
                pass

def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--count", type=int, default=50, help="Number of tests to run")
    args = parser.parse_args()
    
    NUM_TESTS = args.count
    print(f"Running robustness test on {NUM_TESTS} randomly generated unoptimized RTL circuits...")
    
    targets = ["asic", "xilinx", "intel"]
    success_count = 0
    failures = []
    
    start_time = time.time()
    
    # Run tests in parallel
    with ThreadPoolExecutor(max_workers=4) as executor:
        futures = {executor.submit(run_test, i, random.choice(targets)): i for i in range(NUM_TESTS)}
        
        for future in tqdm(as_completed(futures), total=NUM_TESTS):
            idx = futures[future]
            success, msg, stderr = future.result()
            if success:
                success_count += 1
            else:
                failures.append({"idx": idx, "msg": msg, "stderr": stderr})
                
    elapsed = time.time() - start_time
    
    print("\n" + "="*50)
    print("ROBUSTNESS TEST RESULTS")
    print("="*50)
    print(f"Total Tests Run: {NUM_TESTS}")
    print(f"Successful Executions: {success_count} ({(success_count/NUM_TESTS)*100:.1f}%)")
    print(f"Failed Executions: {NUM_TESTS - success_count}")
    print(f"Total Time: {elapsed:.2f} seconds")
    
    if failures:
        print("\nSample Failures:")
        for fail in failures[:5]:
            print(f"Test {fail['idx']}: {fail['msg']}")
            
    # Save a report
    report_path = "robustness_report.json"
    with open(report_path, "w") as f:
        json.dump({
            "total": NUM_TESTS,
            "success": success_count,
            "failed": NUM_TESTS - success_count,
            "time_seconds": elapsed,
            "sample_failures": failures[:10]
        }, f, indent=2)
    print(f"\nDetailed report saved to {report_path}")

if __name__ == "__main__":
    main()
