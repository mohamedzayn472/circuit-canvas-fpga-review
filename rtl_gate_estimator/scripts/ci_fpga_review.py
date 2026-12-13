"""CI orchestration script for revision-verified FPGA PR reviews, worktree artifact builds, and explicit demos."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List

import yaml

BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from fpga_review.builder import run_ecp5_build
from fpga_review.comparator import _build_fatal_incomplete_review, compare_builds, load_project_config
from fpga_review.renderers import write_review_bundle
from fpga_review.schema import normalize_git_sha, normalize_sha256


def _resolve_trusted_build_spec_sha256(repo_root: Path, base_sha: str, build_spec_arg: str) -> str | None:
    """Hash the trusted build specification committed at base_sha (or fallback to an explicit external path)."""
    if not build_spec_arg or not build_spec_arg.strip():
        return None
    spec_path = Path(build_spec_arg.strip())
    norm_base = normalize_git_sha(base_sha)
    if norm_base and not spec_path.is_absolute():
        rel_posix = spec_path.as_posix()
        git_show = subprocess.run(
            ["git", "show", f"{norm_base}:{rel_posix}"],
            cwd=repo_root,
            capture_output=True,
        )
        if git_show.returncode == 0 and git_show.stdout:
            return hashlib.sha256(git_show.stdout).hexdigest()
    if not spec_path.is_absolute():
        return None
    disk_path = spec_path
    if disk_path.exists() and disk_path.is_file():
        return hashlib.sha256(disk_path.read_bytes()).hexdigest()
    return None


def _artifact_dir(artifacts_root: Path, target_id: str, commit_sha: str | None) -> Path:
    safe_sha = normalize_git_sha(commit_sha) or "invalid_sha"
    return artifacts_root / target_id / safe_sha


def _check_policy_modified(repo_root: Path, base_sha: str, head_sha: str, config_path: Path) -> bool | None:
    norm_b = normalize_git_sha(base_sha)
    norm_h = normalize_git_sha(head_sha)
    if not norm_b or not norm_h:
        return None
    try:
        rel_cfg = config_path.resolve().relative_to(repo_root.resolve()).as_posix()
        res = subprocess.run(
            ["git", "diff", "--quiet", norm_b, norm_h, "--", rel_cfg],
            cwd=repo_root,
            capture_output=True,
            text=True,
            timeout=5,
        )
        if res.returncode in (0, 1):
            return res.returncode == 1
    except Exception:
        return None
    return None


def _read_producer_status(build_dir: Path) -> Dict[str, Any] | None:
    p = build_dir / "producer_status.json"
    if not p.exists():
        return None
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {"ok": False, "reason": "invalid producer status"}
    except (OSError, ValueError):
        return {"ok": False, "reason": "unreadable producer status"}


def _cmd_pr(args: argparse.Namespace) -> int:
    repo_root = Path(args.repo_root).resolve()
    config_path = Path(args.config)
    if not config_path.is_absolute():
        config_path = (repo_root / config_path).resolve()

    try:
        config = load_project_config(config_path)
        policy_sha256 = hashlib.sha256(config_path.read_bytes()).hexdigest()
    except Exception as exc:
        err_review = _build_fatal_incomplete_review(
            str(exc), config={}, config_name=str(config_path), execution_mode="enforcing" if args.enforce else "report_only_advisory"
        )
        if args.out:
            write_review_bundle(err_review, args.out)
        print(f"VERDICT: INCOMPLETE (error={exc})", file=sys.stderr)
        return 3 if args.enforce else 0

    artifacts_root = Path(args.artifacts_root)
    base_dir = _artifact_dir(artifacts_root, args.target_id, args.base_sha)
    cand_dir = _artifact_dir(artifacts_root, args.target_id, args.head_sha)
    exec_mode = "enforcing" if args.enforce else "report_only_advisory"
    policy_modified = _check_policy_modified(repo_root, args.base_sha, args.head_sha, config_path)

    trusted_spec_sha = _resolve_trusted_build_spec_sha256(repo_root, args.base_sha, args.build_spec)
    exp_base_spec = (
        args.expected_base_build_spec_sha256
        if args.expected_base_build_spec_sha256
        else (args.expected_build_spec_sha256 if args.expected_build_spec_sha256 else trusted_spec_sha)
    )
    exp_cand_spec = (
        args.expected_candidate_build_spec_sha256
        if args.expected_candidate_build_spec_sha256
        else (args.expected_build_spec_sha256 if args.expected_build_spec_sha256 else trusted_spec_sha)
    )

    base_prod_status = _read_producer_status(base_dir)
    cand_prod_status = _read_producer_status(cand_dir)
    producer_notes: List[str] = []
    for side, outcome, pstat in (
        ("base", args.base_producer_outcome, base_prod_status),
        ("candidate", args.head_producer_outcome, cand_prod_status),
    ):
        if pstat is not None and pstat.get("ok") is not True:
            producer_notes.append(f"{side} producer failed/skipped: {pstat.get('reason') or pstat.get('failed_stage') or 'unknown failure'}")
        elif outcome and outcome not in ("success", ""):
            producer_notes.append(f"{side} producer workflow step reported outcome '{outcome}'.")

    evidence_errors = {}
    if producer_notes:
        evidence_errors["producer_status"] = " ".join(producer_notes)
    if not exp_base_spec or not exp_cand_spec:
        evidence_errors["trusted_spec"] = "Could not verify both build specifications against the base revision or approved digests."

    review = compare_builds(
        base_dir,
        cand_dir,
        config,
        top_module=args.top,
        expected_base_git_sha=args.base_sha,
        expected_candidate_git_sha=args.head_sha,
        expected_target_id=args.target_id,
        expected_base_build_spec_sha256=exp_base_spec,
        expected_candidate_build_spec_sha256=exp_cand_spec,
        policy_sha256=policy_sha256,
        policy_modified_in_pr=policy_modified,
        config_name=str(config_path),
        execution_mode=exec_mode,
        is_demo_example=False,
        evidence_errors=evidence_errors,
    )

    review["ci_context"] = {
        "target_id": args.target_id,
        "comparison_semantics": "merge_base_to_pr_head (changes relative to common ancestor; trial merge not built)",
        "expected_base_sha": normalize_git_sha(args.base_sha) or args.base_sha,
        "expected_head_sha": normalize_git_sha(args.head_sha) or args.head_sha,
        "expected_base_build_spec_sha256": normalize_sha256(exp_base_spec) if exp_base_spec else None,
        "expected_candidate_build_spec_sha256": normalize_sha256(exp_cand_spec) if exp_cand_spec else None,
        "pr_base_tip_sha": normalize_git_sha(args.pr_base_tip_sha) or args.pr_base_tip_sha,
        "producer_run_id": args.producer_run_id or "same_workflow_run",
        "base_producer_outcome": args.base_producer_outcome or ("ok" if base_dir.exists() else "missing"),
        "head_producer_outcome": args.head_producer_outcome or ("ok" if cand_dir.exists() else "missing"),
        "producer_notes": producer_notes,
        "base_artifact_present": base_dir.exists(),
        "candidate_artifact_present": cand_dir.exists(),
        "enforcement": "enforcing" if args.enforce else "advisory_report_only",
    }

    if producer_notes:
        for note in producer_notes:
            review["advisories"].append({"severity": "WARNING", "code": "PRODUCER_STATUS_WARNING", "message": note})

    paths = write_review_bundle(review, args.out)
    verdict = review["decision"]["verdict"]
    advisory_line = (
        f"- **Job Mode:** `Advisory (--report-only)` — CI step exits `0` cleanly, **while the engineering verdict remains `{verdict}`.**\n"
        if not args.enforce and verdict != "PASS"
        else f"- **Job Mode:** `{'Enforcing' if args.enforce else 'Advisory (--report-only)'}`\n"
    )
    prod_line = (
        f"- **Producer Diagnostics:** {'; '.join(producer_notes)}\n" if producer_notes else ""
    )
    spec_line = (
        f"- **Trusted Build Spec SHA-256:** base=`{(exp_base_spec or 'unverified')[:12]}`, head=`{(exp_cand_spec or 'unverified')[:12]}`\n"
    )
    ci_header = (
        "## CI Revision Selection & Artifact Provenance\n\n"
        f"- **Target Configuration ID:** `{args.target_id}`\n"
        f"- **Comparison Semantics:** `merge_base -> pr_head` (`{args.base_sha}` -> `{args.head_sha}`; does not build post-merge trial merge)\n"
        + (f"- **PR Base Branch Tip:** `{args.pr_base_tip_sha}`\n" if args.pr_base_tip_sha else "")
        + f"- **Producer Run:** `{args.producer_run_id or 'same_workflow_run'}`\n"
        + spec_line
        + f"- **Policy Config:** `{config_path.name}` (`sha256:{policy_sha256[:12]}`, modified_in_pr={policy_modified})\n"
        + advisory_line
        + prod_line
        + "\n---\n\n"
    )
    md_path = paths["markdown"]
    md_path.write_text(ci_header + md_path.read_text(encoding="utf-8"), encoding="utf-8")

    dec = review["decision"]
    print(f"VERDICT: {dec['verdict']} (engineering_exit={dec['exit_code']}, mode={exec_mode})")
    print(f"HEADLINE: {dec['headline']}")
    if not args.enforce and dec["verdict"] != "PASS":
        print(f"PROCESS EXIT: 0 (advisory CI mode completed; engineering checks did NOT pass: {dec['verdict']})")
    return int(dec["exit_code"]) if args.enforce else 0


def _cmd_produce(args: argparse.Namespace) -> int:
    repo_root = Path(args.repo_root).resolve()
    res = subprocess.run(
        ["git", "rev-parse", "--verify", f"{args.git_ref}^{{commit}}"],
        cwd=repo_root,
        capture_output=True,
        text=True,
    )
    if res.returncode != 0:
        err_msg = (res.stderr or res.stdout or f"exit {res.returncode}").strip()
        print(f"git rev-parse failed for '{args.git_ref}': {err_msg}", file=sys.stderr)
        return 2
    commit_sha = res.stdout.strip().lower()
    if not normalize_git_sha(commit_sha):
        raise ValueError(f"Resolved ref is not a valid full commit SHA: {commit_sha}")

    spec_arg = Path(args.build_spec)
    tmp_wt_parent = Path(tempfile.mkdtemp(prefix="aichd_ci_wt_"))
    wt_dir = tmp_wt_parent / "src"

    out_dir_fallback = Path(args.artifacts_root).resolve() / (args.target_id or "default_fpga") / commit_sha
    try:
        wt_res = subprocess.run(
            ["git", "worktree", "add", "--detach", str(wt_dir), commit_sha],
            cwd=repo_root,
            capture_output=True,
            text=True,
        )
        if wt_res.returncode != 0:
            err_msg = (wt_res.stderr or wt_res.stdout or f"exit {wt_res.returncode}").strip()
            out_dir_fallback.mkdir(parents=True, exist_ok=True)
            status_payload = {
                "ok": False,
                "commit_sha": commit_sha,
                "target_id": args.target_id or "default_fpga",
                "reason": f"git worktree add failed for {commit_sha}: {err_msg}",
                "git_returncode": wt_res.returncode,
            }
            (out_dir_fallback / "producer_status.json").write_text(json.dumps(status_payload, indent=2), encoding="utf-8")
            print(f"git worktree add failed for {commit_sha}: {err_msg}", file=sys.stderr)
            return 2
        # Never substitute a file from a different revision for a missing build spec.
        effective_spec_path = spec_arg if spec_arg.is_absolute() else wt_dir / spec_arg
        if not effective_spec_path.exists():
            out_dir_fallback.mkdir(parents=True, exist_ok=True)
            status_payload = {
                "ok": False,
                "commit_sha": commit_sha,
                "reason": f"Build spec '{args.build_spec}' not found at commit {commit_sha}.",
            }
            (out_dir_fallback / "producer_status.json").write_text(json.dumps(status_payload, indent=2), encoding="utf-8")
            print(json.dumps(status_payload, indent=2))
            return 2

        spec = yaml.safe_load(effective_spec_path.read_text(encoding="utf-8"))
        if not isinstance(spec, dict):
            raise ValueError(f"Invalid build spec: {effective_spec_path}")

        target_id = str(args.target_id or spec.get("target_id") or "default_fpga")
        spec_sha = hashlib.sha256(effective_spec_path.read_bytes()).hexdigest()
        out_dir = Path(args.artifacts_root).resolve() / target_id / commit_sha
        if out_dir.exists():
            shutil.rmtree(out_dir)

        rtl_files = [wt_dir / p for p in (spec.get("rtl_files") or [])]
        lpf_rel = spec.get("lpf_file")
        lpf_file = (wt_dir / lpf_rel) if lpf_rel else None
        missing = [str(p.relative_to(wt_dir)) for p in [*rtl_files, *([lpf_file] if lpf_file else [])] if not p.exists()]
        if missing:
            out_dir.mkdir(parents=True, exist_ok=True)
            status_payload = {
                "ok": False,
                "commit_sha": commit_sha,
                "target_id": target_id,
                "reason": f"Target source/constraint files missing at commit {commit_sha}: {', '.join(missing)}",
            }
            (out_dir / "producer_status.json").write_text(json.dumps(status_payload, indent=2), encoding="utf-8")
            print(json.dumps(status_payload, indent=2))
            return 2

        meta = run_ecp5_build(
            rtl_files=rtl_files,
            top_module=str(spec["top_module"]),
            lpf_file=lpf_file,
            out_dir=out_dir,
            device_part=str(spec.get("device_part", "LFE5U-25F-6BG381C")),
            package=spec.get("package"),
            speed_grade=str(spec["speed_grade"]) if spec.get("speed_grade") is not None else None,
            parameters=spec.get("parameters") or {},
            defines=spec.get("defines") or [],
            seed=int(spec.get("seed", 1)),
            revision=commit_sha,
            target_id=target_id,
            build_spec_sha256=spec_sha,
            pack_bitstream=not bool(args.no_bitstream or spec.get("no_bitstream", False)),
        )
        if meta.get("git_commit_sha") != commit_sha:
            raise RuntimeError(
                f"Producer verification failed: expected commit '{commit_sha}', got '{meta.get('git_commit_sha')}'."
            )
        if meta.get("git_dirty_inputs") is not False:
            raise RuntimeError("Producer verification failed: FPGA inputs could not be verified as clean.")
        status_payload = {
            "ok": bool(meta.get("build_completed")),
            "commit_sha": commit_sha,
            "target_id": target_id,
            "build_spec_sha256": spec_sha,
            "out_dir": str(out_dir),
            "failed_stage": meta.get("failed_stage"),
        }
        (out_dir / "producer_status.json").write_text(json.dumps(status_payload, indent=2), encoding="utf-8")
        print(json.dumps(status_payload, indent=2))
        return 0 if meta.get("build_completed") else 2
    finally:
        subprocess.run(["git", "worktree", "remove", "--force", str(wt_dir)], cwd=repo_root, capture_output=True, text=True)
        shutil.rmtree(tmp_wt_parent, ignore_errors=True)


def _cmd_demo(args: argparse.Namespace) -> int:
    repo_root = Path(args.repo_root).resolve()
    ex_root = repo_root / "examples" / "streaming_daq"
    cfg_path = ex_root / "daq_project.yaml"
    cfg = load_project_config(cfg_path)
    policy_sha = hashlib.sha256(cfg_path.read_bytes()).hexdigest()
    review = compare_builds(
        ex_root / "builds" / "rev_a_fifo16",
        ex_root / "builds" / "rev_b_fifo512",
        cfg,
        policy_sha256=policy_sha,
        config_name="examples/streaming_daq/daq_project.yaml",
        execution_mode="report_only_advisory",
        is_demo_example=True,
    )
    write_review_bundle(review, args.out)
    print(f"DEMO VERDICT: {review['decision']['verdict']} (example_demo=True)")
    return 0


def main(argv: List[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="CI runner for revision-verified FPGA design reviews")
    p.add_argument("--mode", choices=["pr", "produce", "demo"], required=True)
    p.add_argument("--repo-root", default=".")
    p.add_argument("--artifacts-root", default=".ci_fpga_artifacts")
    p.add_argument("--target-id", default="streaming_daq_ecp5")
    p.add_argument("--config", default="examples/streaming_daq/daq_project.yaml")
    p.add_argument("--base-sha", default="")
    p.add_argument("--head-sha", default="")
    p.add_argument("--pr-base-tip-sha", default="")
    p.add_argument("--producer-run-id", default="")
    p.add_argument("--base-producer-outcome", default="")
    p.add_argument("--head-producer-outcome", default="")
    p.add_argument("--top", default=None)
    p.add_argument("--out", default="fpga_review_bundle")
    p.add_argument("--enforce", action="store_true")
    p.add_argument("--git-ref", default="")
    p.add_argument("--build-spec", default="")
    p.add_argument("--expected-build-spec-sha256", default="")
    p.add_argument("--expected-base-build-spec-sha256", default="")
    p.add_argument("--expected-candidate-build-spec-sha256", default="")
    p.add_argument("--no-bitstream", action="store_true")
    args = p.parse_args(argv)

    if args.mode == "pr":
        return _cmd_pr(args)
    if args.mode == "produce":
        return _cmd_produce(args)
    return _cmd_demo(args)


if __name__ == "__main__":
    raise SystemExit(main())
