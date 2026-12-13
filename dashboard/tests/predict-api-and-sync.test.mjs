import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import test from "node:test";
import { fileURLToPath, pathToFileURL } from "node:url";
import ts from "typescript";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const DASHBOARD_DIR = path.resolve(__dirname, "..");
const REPO_ROOT = path.resolve(DASHBOARD_DIR, "..");

async function loadTranspiledRoute() {
  const buildTmp = fs.mkdtempSync(path.join(os.tmpdir(), "aichd-route-test-"));
  const files = [
    { src: "lib/design-review.ts", out: "lib/design-review.mjs" },
    { src: "lib/predict-contract.ts", out: "lib/predict-contract.mjs" },
    { src: "lib/python-runner.ts", out: "lib/python-runner.mjs" },
    { src: "lib/run-history.ts", out: "lib/run-history.mjs" },
    { src: "lib/predict-handler.ts", out: "lib/predict-handler.mjs" },
  ];

  for (const f of files) {
    const raw = fs.readFileSync(path.join(DASHBOARD_DIR, f.src), "utf-8");
    const rewritten = raw
      .replaceAll('from "@/lib/design-review"', 'from "./design-review.mjs"')
      .replaceAll('from "@/lib/predict-contract"', 'from "./predict-contract.mjs"')
      .replaceAll('from "@/lib/python-runner"', 'from "./python-runner.mjs"')
      .replaceAll('from "@/lib/run-history"', 'from "./run-history.mjs"')
      .replaceAll('from "next/server"', `from "${pathToFileURL(path.join(DASHBOARD_DIR, "tests", "mock-next-server.mjs")).href}"`);
    const result = ts.transpileModule(rewritten, {
      compilerOptions: {
        module: ts.ModuleKind.ESNext,
        target: ts.ScriptTarget.ES2022,
      },
    });
    const outPath = path.join(buildTmp, f.out);
    fs.mkdirSync(path.dirname(outPath), { recursive: true });
    fs.writeFileSync(outPath, result.outputText, "utf-8");
  }

  const handlerMod = await import(pathToFileURL(path.join(buildTmp, "lib/predict-handler.mjs")).href);
  const historyMod = await import(pathToFileURL(path.join(buildTmp, "lib/run-history.mjs")).href);
  return { ...handlerMod, ...historyMod };
}

function make32Features() {
  return {
    struct_num_inputs: 1,
    struct_num_outputs: 1,
    struct_num_wires: 0,
    struct_num_instances: 0,
    struct_generate_iters: 1,
    complex_and_gates: 0,
    complex_or_gates: 0,
    complex_xor_gates: 0,
    complex_not_gates: 0,
    complex_nand_gates: 0,
    complex_nor_gates: 0,
    complex_add_ops: 0,
    complex_sub_ops: 0,
    complex_mul_ops: 0,
    complex_compare_ops: 0,
    complex_shift_ops: 0,
    complex_mux_ops: 0,
    complex_concat_ops: 0,
    complex_always_blocks: 0,
    complex_proc_assigns: 0,
    complex_case_branches: 0,
    complex_lines: 3,
    complex_chars: 60,
    bitwidth_avg: 1,
    bitwidth_max: 1,
    mem_array_count: 0,
    mem_total_bits: 0,
    mem_mux_tree_bits: 0,
    est_mul_bit_area: 0,
    est_add_sub_bit_work: 0,
    est_var_shift_work: 0,
    est_seq_ff_bits: 0,
    module_id: "should_be_stripped",
  };
}

test("unknown target returns 400 before spawning any Python process", async () => {
  const { handlePredictPost } = await loadTranspiledRoute();
  let spawnCount = 0;

  for (const badTarget of ["altera", "asic; echo pwned", "", 123]) {
    const req = new Request("http://localhost/api/predict", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        code: "module m(input a, output y); assign y = a; endmodule",
        target: badTarget,
      }),
    });
    const res = await handlePredictPost(req, {
      rootDir: REPO_ROOT,
      resolvePython: async () => {
        spawnCount++;
        return "python";
      },
      runPython: async () => {
        spawnCount++;
        return { stdout: "{}", stderr: "" };
      },
    });
    assert.equal(res.status, 400);
    const json = await res.json();
    assert.equal(json.success, false);
    assert.equal(json.error_code, "invalid_target");
  }
  assert.equal(spawnCount, 0);
});

test("enforces UTF-8 byte limit (including multi-byte characters below JS length limit)", async () => {
  const { handlePredictPost } = await loadTranspiledRoute();
  let spawnCount = 0;

  // 200,000 3-byte UTF-8 chars -> length=200,000 (< 500k) but byteLength=600,000 (> 500k)
  const multiByteComment = "// " + "✓".repeat(200_000) + "\n";
  const overLimitCode = `${multiByteComment}module m(input a, output y); assign y = a; endmodule\n`;
  assert.ok(overLimitCode.length < 500_000);
  assert.ok(Buffer.byteLength(overLimitCode, "utf-8") > 500_000);

  const req = new Request("http://localhost/api/predict", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ code: overLimitCode, target: "asic" }),
  });
  const res = await handlePredictPost(req, {
    rootDir: REPO_ROOT,
    resolvePython: async () => {
      spawnCount++;
      return "python";
    },
    runPython: async () => {
      spawnCount++;
      return { stdout: "{}", stderr: "" };
    },
  });
  assert.equal(res.status, 413);
  const json = await res.json();
  assert.equal(json.error_code, "payload_too_large");
  assert.equal(spawnCount, 0);
});

test("rejects missing/non-finite model output (502) while preserving genuine zero (200) and allowlisting fields", async () => {
  const { handlePredictPost } = await loadTranspiledRoute();

  // Case 1: missing gate_count -> 502 invalid_model_output
  const badReq = new Request("http://localhost/api/predict", {
    method: "POST",
    body: JSON.stringify({ code: "module w(input a, output y); assign y = a; endmodule", target: "asic" }),
  });
  const badRes = await handlePredictPost(badReq, {
    rootDir: REPO_ROOT,
    resolvePython: async () => "python",
    runPython: async () => ({
      stdout: JSON.stringify({
        status: "ok",
        top_module: "w",
        available_modules: ["w"],
        target: "asic",
        target_label: "Generic ASIC",
        device_family: "generic",
        measured_synthesis: { target: "asic", target_label: "Generic ASIC", device_family: "generic", unit: "generic_yosys_cells", unit_display: "generic synthesized cells", cell_count: 0, logic_levels: 0, cell_types: {}, resources: {} },
        ml_prediction: { gate_count: null, raw_prediction: "NaN", features: make32Features(), shap_values: [] },
      }),
      stderr: "",
    }),
  });
  assert.equal(badRes.status, 502);
  const badJson = await badRes.json();
  assert.equal(badJson.error_code, "invalid_model_output");

  // Case 2: genuine 0 -> 200 and strictly allowlisted response (no raw, no module_id)
  const zeroReq = new Request("http://localhost/api/predict", {
    method: "POST",
    body: JSON.stringify({ code: "module w(input a, output y); assign y = a; endmodule", target: "asic", filename: "wire.v" }),
  });
  const zeroRes = await handlePredictPost(zeroReq, {
    rootDir: REPO_ROOT,
    resolvePython: async () => "python",
    runPython: async () => ({
      stdout: JSON.stringify({
        status: "ok",
        top_module: "w",
        available_modules: ["w"],
        target: "asic",
        target_label: "Generic ASIC",
        device_family: "generic",
        pre_abc_generic_cell_estimate: 0,
        structural_estimate: {
          available: true,
          estimated_cells: 0,
          raw_pre_abc_cells: 0,
          unit: "generic_yosys_cells",
          unit_display: "generic synthesized cells",
          method: "synth -noabc",
          breakdown: { sequentialCells: 0, muxDualVarCells: 0, muxConstCells: 0, logic2InCells: 0 },
          runtime_ms: 42.5,
          reason: null,
        },
        measured_synthesis: { target: "asic", target_label: "Generic ASIC", device_family: "generic", unit: "generic_yosys_cells", unit_display: "generic synthesized cells", cell_count: 0, logic_levels: 0, cell_types: {}, resources: {}, yosys_version: "Yosys 0.67", flow: "synth" },
        ml_prediction: {
          gate_count: 0,
          raw_prediction: 0.0,
          expected_value: 20.0,
          tree_std: 0.0,
          interval_p10: 0.0,
          interval_p90: 0.0,
          unit: "generic_yosys_cells",
          unit_display: "generic synthesized cells",
          model_sha256: "abc",
          run_id: "run1",
          features: make32Features(),
          shap_values: [{ feature: "complex_chars", importance: -10.5, raw_value: 60 }],
          applicability: { status: "in_domain", in_domain: true, reasons: ["ok"] },
        },
        optimization_status: "no_measurable_improvement",
        optimizable: false,
        optimized_code: null,
        diff: "",
        functional_equivalence: "N/A",
        impact: null,
        transformations_applied: [],
        warnings: [],
      }),
      stderr: "",
    }),
  });
  assert.equal(zeroRes.status, 200);
  const okJson = await zeroRes.json();
  assert.equal(okJson.mlEstimate.predictedCells, 0);
  assert.equal(okJson.preAbcGenericCellEstimate, 0);
  assert.equal(okJson.structuralEstimate.available, true);
  assert.equal(okJson.structuralEstimate.estimatedCells, 0);
  assert.equal(okJson.measuredSynthesis.cellCount, 0);
  assert.equal(okJson.measuredSynthesis.yosysVersion, "Yosys 0.67");
  assert.equal(okJson.measuredSynthesis.flow, "synth");
  assert.equal("raw" in okJson, false);
  assert.equal("module_id" in okJson.features, false);
  assert.equal(Object.keys(okJson.features).length, 32);
  assert.equal(okJson.metadata.submittedFilename, "wire.v");
});

test("backend validation errors retain diagnostics and never become successful observations", async () => {
  const { handlePredictPost } = await loadTranspiledRoute();
  const cases = [["invalid_rtl", 400], ["ambiguous_top", 409], ["unresolved_dependency", 422], ["synthesis_timeout", 504]];
  for (const [code, expectedStatus] of cases) {
    const backend = {
      status: "error",
      error_code: code,
      error: "Elaboration rejected the source",
      candidate_tops: ["first", "second"],
      diagnostics: { parser: "example.v:2: ERROR: syntax error" },
    };
    const req = new Request("http://localhost/api/predict", {
      method: "POST",
      body: JSON.stringify({ code: "module example; endmodule", target: "asic", filename: "example.v" }),
    });
    const response = await handlePredictPost(req, {
      rootDir: REPO_ROOT,
      resolvePython: async () => "python",
      runPython: async () => { throw Object.assign(new Error("Elaboration failed"), { stdout: JSON.stringify(backend) }); },
    });
    assert.equal(response.status, expectedStatus);
    const result = await response.json();
    assert.equal(result.success, false);
    assert.equal(result.error_code, code);
    assert.deepEqual(result.candidateTops, backend.candidate_tops);
    assert.deepEqual(result.diagnostics, backend.diagnostics);
    assert.equal(result.mlEstimate, undefined);
  }
});

test("compareEstimateToMeasured and legacy readHistory handle zero, unrounded math, and FPGA non-comparability", async () => {
  const { compareEstimateToMeasured, readHistory, HISTORY_KEY } = await loadTranspiledRoute();

  const exactZero = compareEstimateToMeasured(0, 0, true);
  assert.equal(exactZero.isExactZero, true);
  assert.equal(exactZero.absError, 0);
  assert.equal(exactZero.pctError, null);
  assert.equal(exactZero.summary, "Exact match · 0 cells");

  const measZero = compareEstimateToMeasured(1, 0, true);
  assert.equal(measZero.absError, 1);
  assert.equal(measZero.pctError, null);
  assert.match(measZero.summary, /percentage error unavailable/);

  const floatGap = compareEstimateToMeasured(10.3277, 20, true);
  assert.ok(Math.abs(floatGap.absError - 9.6723) < 1e-6);
  assert.ok(Math.abs(floatGap.pctError - 48.3615) < 1e-3);

  const fpga = compareEstimateToMeasured(10, 6, false);
  assert.equal(fpga.comparable, false);
  assert.equal(fpga.absError, null);
  assert.equal(fpga.summary, "Comparable estimate unavailable");

  globalThis.window = {
    localStorage: {
      getItem: (k) => (k === HISTORY_KEY ? JSON.stringify([{ id: "old1", gateCount: 18, code: "module old_m; endmodule" }]) : null),
    },
  };
  const migrated = readHistory();
  assert.equal(migrated.length, 1);
  assert.equal(migrated[0].key, "legacy:old1");
  assert.equal(migrated[0].predictedCells, 18);
  assert.equal(migrated[0].preAbcGenericCellEstimate, undefined);
});

test("sync-data.js fails build when manifest is missing or mismatched", () => {
  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), "aichd-sync-test-"));
  const syncScript = path.join(DASHBOARD_DIR, "scripts", "sync-data.js");

  // Missing manifest -> exit code 1
  assert.throws(() => {
    execFileSync(process.execPath, [syncScript], {
      env: {
        ...process.env,
        AICHD_RESULTS_DIR: tmpDir,
        AICHD_DASHBOARD_DATA_DIR: path.join(tmpDir, "out_data"),
        AICHD_DASHBOARD_PUBLIC_DATA_DIR: path.join(tmpDir, "out_pub"),
      },
      stdio: "pipe",
    });
  });

  // Mismatched run_id -> exit code 1
  fs.writeFileSync(
    path.join(tmpDir, "manifest.json"),
    JSON.stringify({ run_id: "run-expected", model: { sha256: "sha-expected", num_features: 24 } })
  );
  fs.writeFileSync(path.join(tmpDir, "historical_reconciliation.json"), JSON.stringify({ ok: true }));
  fs.writeFileSync(
    path.join(tmpDir, "training_metrics.json"),
    JSON.stringify({ run_id: "run-STALE", model_sha256: "sha-expected", num_features: 24 })
  );
  assert.throws(() => {
    execFileSync(process.execPath, [syncScript], {
      env: {
        ...process.env,
        AICHD_RESULTS_DIR: tmpDir,
        AICHD_DASHBOARD_DATA_DIR: path.join(tmpDir, "out_data"),
        AICHD_DASHBOARD_PUBLIC_DATA_DIR: path.join(tmpDir, "out_pub"),
      },
      stdio: "pipe",
    });
  });
});


test("public mode rejects prediction before reading RTL or resolving Python", async () => {
  const { handlePredictPost } = await loadTranspiledRoute();
  for (const [key, value] of [["AICHD_PUBLIC_DEMO", "1"], ["RENDER", "true"]]) {
    const original = process.env[key];
    try {
      process.env[key] = value;
      const request = new Request("http://localhost/api/predict", { method: "POST", body: "{}" });
      const result = await handlePredictPost(request, { resolvePython: () => assert.fail("unexpected Python") });
      assert.equal(result.status, 403);
      assert.equal((await result.json()).error_code, "public_demo_disabled");
      assert.equal(request.bodyUsed, false);
    } finally {
      if (original === undefined) delete process.env[key];
      else process.env[key] = original;
    }
  }
});
