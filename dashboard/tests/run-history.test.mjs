import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import ts from "typescript";

const source = readFileSync(new URL("../lib/run-history.ts", import.meta.url), "utf8");
const { outputText } = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.ESNext } });
const { canCompareSynthesis, describeDelta, formatMeasurement, readHistory } =
  await import(`data:text/javascript;base64,${Buffer.from(outputText).toString("base64")}`);

test("real zero counts and zero baselines remain distinct from missing measurements", () => {
  assert.equal(formatMeasurement(0, "cells"), "0 cells");
  assert.equal(formatMeasurement(null, "cells"), "Unavailable");
  assert.equal(describeDelta(0, 4, true), "+4 (zero baseline)");
  assert.equal(describeDelta(4, 0, true), "-4 (-100%)");
  assert.equal(describeDelta(undefined, 0, true), "Missing measurement");
});

test("synthesis deltas require matching units, target, flow, and tool version", () => {
  const baseline = { target: "asic", deviceFamily: "generic", synthesisUnit: "cells", synthesisFlow: "synth", yosysVersion: "Yosys 0.67" };
  assert.equal(canCompareSynthesis(baseline, { ...baseline }), true);
  for (const override of [{ target: "xilinx" }, { synthesisUnit: "LUTs" }, { yosysVersion: undefined }, { synthesisFlow: "synth -flatten" }]) {
    assert.equal(canCompareSynthesis(baseline, { ...baseline, ...override }), false);
  }
  assert.equal(describeDelta(4, 1, false), "Different or unrecorded measurement conditions");
});

test("legacy history keeps the source and count without assigning a unit", () => {
  globalThis.window = { localStorage: { getItem: () => JSON.stringify([{ id: "old", code: "module sample; endmodule", gateCount: 12 }]) } };
  try {
    const [run] = readHistory();
    assert.equal(run.key, "legacy:old");
    assert.match(run.code, /sample/);
    assert.equal(formatMeasurement(run.predictedCells, run.estimateUnit), "12 (unit unavailable)");
  } finally {
    delete globalThis.window;
  }
});
