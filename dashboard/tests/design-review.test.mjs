import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import test from "node:test";
import { fileURLToPath, pathToFileURL } from "node:url";
import ts from "typescript";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const repoRoot = path.resolve(__dirname, "..", "..");

function loadTsModule(relPath) {
  const fullPath = path.join(repoRoot, "dashboard", relPath);
  const src = fs.readFileSync(fullPath, "utf-8");
  const out = ts.transpileModule(src, {
    compilerOptions: {
      module: ts.ModuleKind.ESNext,
      target: ts.ScriptTarget.ES2022,
    },
  });
  const tmpFile = path.join(os.tmpdir(), `aichd-test-${Date.now()}-${Math.random().toString(16).slice(2)}.mjs`);
  fs.writeFileSync(tmpFile, out.outputText, "utf-8");
  return import(pathToFileURL(tmpFile).href);
}

test("Reject contradictory and malformed review artifacts before rendering", async () => {
  const mod = await loadTsModule("lib/design-review.ts");
  const sample = JSON.parse(fs.readFileSync(path.join(repoRoot, "examples/streaming_daq/reviews/fifo16_to_fifo512_pass/review.json"), "utf8"));
  assert.equal(mod.parseDesignReviewJson(sample).ok, true);
  for (const mutate of [
    d => { delete d.decision.summary_counts; },
    d => { d.decision.summary_counts.fail = 1; },
    d => { d.decision.exit_code = 2; },
    d => { d.checks = []; },
    d => { d.checks[0].status = "FAIL"; },
    d => { d.resources[0] = null; },
    d => { d.resources[0].remaining = 0; },
    d => { d.resources.push(d.resources[0]); },
    d => { d.resources = d.resources.filter(r => r.resource_id !== "DP16KD"); },
    d => { d.clocks = []; },
    d => { d.builds.candidate.build_completed = false; },
    d => { d.decision.revision_verified = true; },
    d => { d.clocks[0].candidate_achieved_mhz = 50; },
    d => { d.builds.base.provenance_files = {}; },
    d => { d.hierarchy.modules = [null]; },
    d => { d.advisories = [null]; },
  ]) {
    const changed = structuredClone(sample);
    mutate(changed);
    assert.equal(mod.parseDesignReviewJson(changed).ok, false, String(mutate));
  }
});

test("Sequence Row J: PASS -> reserve FAIL -> INCOMPLETE missing SHA -> invalid JSON clears green verdict", async () => {
  const mod = await loadTsModule("lib/design-review.ts");

  const passJsonPath = path.join(repoRoot, "examples", "streaming_daq", "reviews", "fifo16_to_fifo512_pass", "review.json");
  const failJsonPath = path.join(repoRoot, "examples", "streaming_daq", "reviews", "fifo16_to_oversized_reserve_fail", "review.json");
  const nativeCandRptPath = path.join(repoRoot, "examples", "streaming_daq", "builds", "rev_b_fifo512", "nextpnr_report.json");

  let activeReview = null;
  let errorMsg = null;
  function simulateImport(rawText) {
    activeReview = null;
    errorMsg = null;
    const res = mod.parseDesignReviewJson(rawText);
    if (res.ok) {
      activeReview = res.review;
    } else {
      errorMsg = res.error;
    }
    return res;
  }

  // 1. PASS import
  const passRaw = fs.readFileSync(passJsonPath, "utf-8");
  assert.equal(simulateImport(passRaw).ok, true);
  assert.equal(activeReview.decision.verdict, "PASS");
  const nativeCand = JSON.parse(fs.readFileSync(nativeCandRptPath, "utf-8"));
  const ebrPass = activeReview.resources.find((r) => r.resource_id === "DP16KD");
  assert.equal(ebrPass.candidate_used, nativeCand.utilization.DP16KD.used);

  // 2. Reserve FAIL import (40 remaining vs 44 required)
  const failRaw = fs.readFileSync(failJsonPath, "utf-8");
  assert.equal(simulateImport(failRaw).ok, true);
  assert.equal(activeReview.decision.verdict, "FAIL");
  const ebrFail = activeReview.resources.find((r) => r.resource_id === "DP16KD");
  assert.equal(ebrFail.remaining, 40);
  assert.equal(ebrFail.project_min_reserve, 44);
  assert.equal(ebrFail.status, "FAIL");

  // 3. INCOMPLETE review missing required candidate revision provenance
  const incDoc = structuredClone(activeReview);
  incDoc.decision.verdict = "INCOMPLETE";
  incDoc.decision.exit_code = 3;
  incDoc.decision.review_mode = "revision_verified";
  incDoc.decision.revision_verified = false;
  incDoc.decision.headline = "INCOMPLETE — 1 check(s) missing required build or constraint evidence";
  incDoc.decision.summary_counts = {pass:0, fail:0, incomplete_or_uncomparable:1, advisories:incDoc.advisories.length};
  incDoc.checks = [
    {
      id: "revision_provenance:candidate",
      category: "provenance",
      status: "INCOMPLETE",
      code: "MISSING_OR_INVALID_CANDIDATE_COMMIT",
      message: "Candidate build artifact lacks a valid full Git commit SHA.",
    },
  ];
  assert.equal(simulateImport(JSON.stringify(incDoc)).ok, true);
  assert.equal(activeReview.decision.verdict, "INCOMPLETE");
  assert.equal(activeReview.checks[0].id, "revision_provenance:candidate");

  // 4. Reload PASS then import malformed & wrong-version JSON -> clears stale PASS cleanly
  assert.equal(simulateImport(passRaw).ok, true);
  assert.equal(activeReview.decision.verdict, "PASS");

  assert.equal(simulateImport("{corrupt").ok, false);
  assert.equal(activeReview, null);
  assert.ok(errorMsg.length > 0);

  assert.equal(simulateImport(JSON.stringify({ schema_version: "0.0.1", decision: { verdict: "PASS" } })).ok, false);
  assert.equal(activeReview, null);

  // Export agreement with CLI summary fields
  const exportedMd = mod.renderReviewMarkdownClient(JSON.parse(passRaw));
  assert.match(exportedMd, /Streaming DAQ Subsystem/);
  assert.match(exportedMd, /DP16KD/);
  assert.match(exportedMd, /Review Mode/);
});

test("DesignReviewWorkbench clears previous activeReview synchronously on invalid file import", () => {
  const src = fs.readFileSync(path.join(repoRoot, "dashboard", "components", "design-review-workbench.tsx"), "utf-8");
  const importFnIdx = src.indexOf("async function handleFileImport");
  const clearIdx = src.indexOf("setActiveReview(null)", importFnIdx);
  const parseIdx = src.indexOf("parseDesignReviewJson", importFnIdx);
  assert.ok(importFnIdx !== -1 && clearIdx > importFnIdx && clearIdx < parseIdx);
});

test("History reader preserves legacy aichd-observatory-history records alongside FPGA reviews", async () => {
  const histMod = await loadTsModule("lib/run-history.ts");
  const storage = new Map([
    [
      histMod.HISTORY_KEY,
      JSON.stringify([{ id: "legacy-1", code: "module x; endmodule", gateCount: 42 }]),
    ],
  ]);
  globalThis.window = {
    localStorage: {
      getItem: (k) => storage.get(k) ?? null,
      setItem: (k, v) => storage.set(k, v),
    },
  };
  const entries = histMod.readHistory();
  assert.equal(entries.length, 1);
  assert.equal(entries[0].key, "legacy:legacy-1");
  assert.equal(entries[0].predictedCells, 42);
  delete globalThis.window;
});

test("Public demo boundary disables local dir compare while review history round-trips faithfully", async () => {
  const mod = await loadTsModule("lib/design-review.ts");
  assert.equal(mod.isPublicDemoMode({ AICHD_PUBLIC_DEMO: "1" }), true);
  assert.equal(mod.isPublicDemoMode({ RENDER: "true" }), true);
  assert.equal(mod.isPublicDemoMode({}), false);

  const storage = new Map();
  globalThis.window = {
    localStorage: {
      getItem: (k) => storage.get(k) ?? null,
      setItem: (k, v) => storage.set(k, v),
    },
  };
  const passJson = JSON.parse(
    fs.readFileSync(
      path.join(repoRoot, "examples", "streaming_daq", "reviews", "fifo16_to_fifo512_pass", "review.json"),
      "utf-8"
    )
  );
  const saved = mod.saveReviewToHistory({
    id: "roundtrip-1",
    savedAtIso: "2026-11-28T07:00:00Z",
    sourceLabel: "Depth 16 -> 512",
    review: passJson,
  });
  assert.equal(saved.length, 1);
  const reloaded = mod.readReviewHistory();
  assert.equal(reloaded[0].review.decision.verdict, "PASS");
  assert.equal(reloaded[0].review.clocks[0].candidate_achieved_mhz, passJson.clocks[0].candidate_achieved_mhz);
  assert.equal(reloaded[0].review.resources.find((r) => r.resource_id === "DP16KD").candidate_used, 1);

  const exportedMd = mod.renderReviewMarkdownClient(reloaded[0].review);
  assert.match(exportedMd, /123\.32 MHz/);
  assert.match(exportedMd, /`DP16KD`: base=0, candidate=1/);

  const incDoc = structuredClone(passJson);
  incDoc.decision.verdict = "INCOMPLETE";
  incDoc.decision.exit_code = 3;
  incDoc.decision.review_mode = "revision_verified";
  incDoc.decision.revision_verified = false;
  incDoc.decision.summary_counts = {pass:0, fail:0, incomplete_or_uncomparable:1, advisories:incDoc.advisories.length};
  incDoc.checks = [
    {
      id: "build_spec_provenance:candidate",
      category: "provenance",
      status: "INCOMPLETE",
      code: "MISSING_CANDIDATE_BUILD_SPEC_SHA256",
      message: "Candidate build artifact is missing required build_spec_sha256 digest.",
    },
  ];
  mod.saveReviewToHistory({
    id: "roundtrip-inc",
    savedAtIso: "2026-11-28T07:05:00Z",
    sourceLabel: "Incomplete Spec Proof",
    review: incDoc,
  });
  const afterBoth = mod.readReviewHistory();
  assert.equal(afterBoth.length, 2);
  assert.equal(afterBoth[0].review.decision.verdict, "INCOMPLETE");
  assert.equal(afterBoth[1].review.decision.verdict, "PASS");
  delete globalThis.window;
});
