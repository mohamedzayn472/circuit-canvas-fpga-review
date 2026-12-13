import assert from "node:assert/strict";

const [mode, expectedCommit, ...extra] = process.argv.slice(2);
if (mode !== undefined) {
  assert.ok(["--local", "--render"].includes(mode) && !extra.length &&
    /^[0-9a-f]{40}$/.test(expectedCommit ?? ""),
    "Usage: node scripts/demo-smoke.mjs [--local|--render <full lowercase Git SHA>]");
}
const origin = mode === "--render"
  ? "https://aichd-rtl-gate-dashboard.onrender.com"
  : "http://127.0.0.1:3300";
async function request(path, status, body) {
  const started = performance.now();
  const response = await fetch(origin + path, {
    redirect: "error",
    signal: AbortSignal.timeout(path === "/api/health" ? 90000 : 20000),
    ...(body === undefined ? {} : {
      method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body),
    }),
  });
  console.log(path, response.status, Math.round(performance.now() - started), "ms");
  assert.equal(response.status, status);
  return response;
}
const health = await (await request("/api/health", 200)).json();
assert.equal(health.ok, true);
assert.equal(health.publicDemoMode, true);
if (expectedCommit) {
  assert.equal(health.gitCommit, expectedCommit, "Running revision does not match the requested commit");
  console.log("Verified service revision", health.gitCommit);
}
const data = await (await request("/api/reviews/examples", 200)).json();
assert.equal(data.publicDemoMode, true);
assert.equal(data.localDirCompareEnabled, false);
assert.deepEqual(data.examples.map(x => x.review.decision.verdict), ["PASS", "FAIL"]);
const path = "/api/reviews/compare";
for (const [index, {review}] of data.examples.entries()) {
  const ram = review.resources.find(row => row.resource_id === "DP16KD");
  assert.equal(ram.remaining, [55, 40][index]);
  assert.equal(ram.project_min_reserve, 44);
  assert.equal(review.checks.some(row => row.code === "PROJECT_RESERVE_VIOLATION"), index === 1);
  const imported = await (await request(path, 200, {mode:"validate_review", reviewJson:JSON.stringify(review)})).json();
  assert.deepEqual(imported.review, review);
}
for (const reviewJson of ["{", {}, {...data.examples[0].review, checks:[null]}]) {
  await request(path, 400, {mode:"validate_review", reviewJson});
}
await request(path, 403, {mode:"compare_dirs"});
await request("/api/predict", 403, {code:"module demo; endmodule"});
for (const route of ["/", "/compare", "/compare", "/docs", "/dashboard", "/predict", "/runs", "/validation", "/latency", "/model-comparison", "/faithfulness", "/learning-curve"]) {
  const page = await request(route, 200);
  assert.match(page.headers.get("content-type") ?? "", /^text\/html/);
  await page.body?.cancel();
}
