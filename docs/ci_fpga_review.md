# CI Workflow Architecture: `.github/workflows/fpga-design-review.yml`

## 1. Commit Semantics: Why `merge_base -> pr_head`
Four Git references exist around a pull request:
1. **`pr_base_tip`** (`github.event.pull_request.base.sha`): current tip of the target branch (which may advance after branching).
2. **`pr_head`** (`github.event.pull_request.head.sha`): exact candidate commit authored by the PR.
3. **`merge_base`** (`git merge-base pr_base_tip pr_head`): common ancestor before the PR's changes.
4. **Trial merge commit** (`refs/pull/<n>/merge`): synthetic GitHub merge commit (not used unless explicitly built).

`fpga-design-review.yml` builds and compares **`merge_base` (baseline) -> `pr_head` (candidate)** and records `pr_base_tip` in `review.json` (`ci_context`). This isolates changes introduced by the PR and lets any builder check out exact immutable SHAs; evaluating a post-merge result requires explicitly building the trial merge commit.

## 2. Two Supported Producer Paths (No Secrets on Untrusted PRs)
1. **Same-Workflow OSS CAD Suite Producer (`build-fpga-revisions` -> `fpga-pr-review`):**
   - Runs on GitHub-hosted `ubuntu-24.04` with `permissions: contents: read` and zero repository secrets.
   - Provisions a pinned OSS CAD Suite release (`2026-03-02`), verifies `yosys -V`, `nextpnr-ecp5 --version`, and `ecppack --version`, builds both `merge_base` and `pr_head` from clean detached `git worktree` checkouts using `examples/streaming_daq/fpga_build_spec.yaml` (or `vars.FPGA_CI_BUILD_SPEC`), asserts `git_commit_sha` and `git_dirty_inputs: false`, and passes explicit job dependencies/outputs (`base_sha`, `head_sha`, `target_id`, `base_outcome`, `head_outcome`) to `fpga-pr-review`.
2. **External Same-Repo Producer Run (`FPGA_USE_EXTERNAL_PRODUCER=true` + `producer_run_id` / `FPGA_PRODUCER_RUN_ID`):**
   - Retrieves `fpga-build-<target_id>-<sha>` specifically from `--repository ${{ github.repository }}` and `--run-id ${{ env.PRODUCER_RUN_ID }}` (an artifact name alone is never used across unrelated runs).

## 3. Target & Policy Binding + Missing-Evidence Handling
- Artifacts bind `target_id`, full 40-char `git_commit_sha`, clean input state (`git_dirty_inputs: false`), and build-spec digest.
- `review.json` and `summary.md` surface the active policy file SHA-256 (`policy_sha256`), target clocks, budgets, and `POLICY_MODIFIED_IN_PR` warnings if a PR alters policy thresholds.
- If a producer job fails or an artifact is missing, `fpga-pr-review` runs with `if: always()`, records `producer_status.json` diagnostics, emits an `INCOMPLETE` verdict naming the affected side, and **never** falls back to `examples/streaming_daq/builds/*`.
- Advisory mode is the default (`--report-only`, exiting `0` cleanly while keeping `INCOMPLETE`/`FAIL` in all outputs). Set `FPGA_REVIEW_ENFORCE=true` to block merges on exit `2` (`FAIL`) / `3` (`INCOMPLETE`). Bundled demo comparisons run only via manual `workflow_dispatch` (`demo_bundled_example`).
