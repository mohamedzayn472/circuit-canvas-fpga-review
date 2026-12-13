import assert from "node:assert/strict";

const origin = "http://127.0.0.1:3300";
async function request(path, status, body) {
  const response = await fetch(origin + path, body === undefined ? {} : {
    method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body),
  });
  console.log(path, response.status);
  assert.equal(response.status, status);
  return response;
}
const health = await (await request("/api/health", 200)).json();
assert.equal(health.ok, true);
assert.equal(health.publicDemoMode, true);
const data = await (await request("/api/reviews/examples", 200)).json();
assert.equal(data.localDirCompareEnabled, false);
assert.deepEqual(data.examples.map(x => x.review.decision.verdict), ["PASS", "FAIL"]);
const path = "/api/reviews/compare";
for (const {review} of data.examples) {
  const imported = await (await request(path, 200, {mode:"validate_review", reviewJson:JSON.stringify(review)})).json();
  assert.deepEqual(imported.review, review);
}
for (const reviewJson of ["{", {}, {...data.examples[0].review, checks:[null]}]) {
  await request(path, 400, {mode:"validate_review", reviewJson});
}
await request(path, 403, {mode:"compare_dirs"});
await request("/api/predict", 403, {code:"module demo; endmodule"});
for (const route of ["/", "/compare", "/compare", "/docs", "/dashboard", "/predict", "/runs", "/validation", "/latency", "/model-comparison", "/faithfulness", "/learning-curve"]) {
  await request(route, 200);
}
