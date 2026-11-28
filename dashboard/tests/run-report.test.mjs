import assert from "node:assert/strict";
import { mkdtempSync, readFileSync, writeFileSync } from "node:fs";
import os from "node:os";
import path from "node:path";
import test from "node:test";
import { pathToFileURL } from "node:url";
import ts from "typescript";

const dir = mkdtempSync(path.join(os.tmpdir(), "aichd-report-test-"));
const historyTs = readFileSync(new URL("../lib/run-history.ts", import.meta.url), "utf8");
const reportTs = readFileSync(new URL("../lib/run-report.ts", import.meta.url), "utf8").replaceAll(
  'from "./run-history"',
  'from "./run-history.mjs"'
);
writeFileSync(
  path.join(dir, "run-history.mjs"),
  ts.transpileModule(historyTs, { compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 } }).outputText
);
writeFileSync(
  path.join(dir, "run-report.mjs"),
  ts.transpileModule(reportTs, { compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 } }).outputText
);
const { buildMarkdownReport } = await import(pathToFileURL(path.join(dir, "run-report.mjs")).href);

test("report records submitted provenance, measured zero, and both proof outcomes", () => {
  const result = buildMarkdownReport({
    requestId: "completed-request",
    submittedFilename: "wire.v",
    topModule: "wire_fixture",
    sourceDigest: "wire-source-hash",
    targetLabel: "Generic ASIC",
    target: "asic",
    deviceFamily: "generic",
    completedAtIso: "2026-11-27T12:00:00Z",
    modelSha256: "model-hash",
    runId: "model-run",
    response: {
      preAbcGenericCellEstimate: 0,
      mlEstimate: {
        predictedCells: 1, rawPrediction: 1, unitDisplay: "generic synthesized cells",
        intervalP10: 0, intervalP90: 2, expectedValue: 1,
        applicability: { status: "in_domain", reasons: [] },
      },
      measuredSynthesis: {
        yosysVersion: "Yosys 0.67", flow: "synth", cellCount: 0,
        unitDisplay: "generic synthesized cells", logicLevels: 0,
      },
      features: {},
      shapValues: [],
      optimization: {
        status: "no_measurable_improvement", functionalEquivalence: "PASS",
        boundedVerification: { status: "PASS", vector_count: 2, input_bits: 1 },
      },
    },
  });
  for (const entry of [
    "Source: wire.v", "Top Module: wire_fixture", "Source SHA-256: wire-source-hash",
    "Model Run ID: model-run", "Yosys version: Yosys 0.67", "Synthesis flow: synth",
    "Cell count: 0 generic synthesized cells", "Formal rewrite equivalence: PASS",
    "Structural vs. measured gap: Exact match · 0 cells",
    "ML vs. measured gap: +1 cells · percentage error unavailable (measured = 0)",
    "Independent simulation: PASS", "No feature contributions available",
  ]) {
    assert.ok(result.includes(entry), `Missing report field: ${entry}`);
  }
});
