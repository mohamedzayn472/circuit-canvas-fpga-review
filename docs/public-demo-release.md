# Public demo release checklist

Use the existing Render service. The Blueprint lists a paid starter plan. Do not create a second service or change the existing plan for verification.

## Before release

1. Verify the service URL, connected repository and selected branch in Render. Confirm the root Dockerfile, health path `/api/health` and public flag `AICHD_PUBLIC_DEMO=1`. Render provides `RENDER_GIT_COMMIT` automatically. Do not set it manually in production.
2. Record the previous successful deploy ID, commit, health response and rollback availability. Keep credentials out of logs. Check whether a push to the configured branch automatically deploys before merging.
3. Select the reviewed release commit. The validation branch contains deliberately broken revisions. Do not deploy it. Require passing dashboard, simulation, Windows and Docker jobs. Inspect the FPGA review JSON separately for PASS, expected revisions and policy changes.
4. Use the approved deployment mechanism for the existing service. Record the actual deployed Git SHA, including the merge commit if applicable. Watch build and runtime logs for readiness errors.

## Verify the live revision

From the repository root with Node 22 or later, use the full lowercase SHA from the intended GitHub revision. The branch may advance, so record the SHA before deploying.

```sh
node scripts/demo-smoke.mjs --render <expected-40-character-commit>
```

The check targets https://aichd-rtl-gate-dashboard.onrender.com and refuses redirects. It requires public mode and an exact commit match before submitting any POST requests. It checks the two archived FIFO reserve outcomes, JSON round trips, malformed input, directory and synthesis restrictions, and page responses. The first health request allows 90 seconds for a cold start. A request time measures the response headers, not full page rendering.

Open /compare on desktop and mobile. Switch between examples, refresh, import a review, download JSON and Markdown, and confirm a malformed import clears the previous verdict. Check the console and service logs. Record the deploy ID, commit, status codes, observed memory and timing. Do not infer board behavior from this check.

For a local public-mode instance listening on 127.0.0.1:3300, run `node scripts/demo-smoke.mjs`. Use `--local <sha>` only when the container was started with a known test commit. CI injects the checked-out SHA to test propagation. A passing CI container does not identify the live release.

## Recovery

If the commit differs, first check deployment status and routing. If the intended release is serving broken pages or public operations are unrestricted, roll back to the recorded working deployment in Render, verify its original health and routes and confirm auto-deploy settings. Preserve logs for diagnosis. An older estimator-only release may lack the new health API and cannot pass the current demo check.
