"""Local CLI entry point (`rtl-review`) for FPGA build execution and revision review."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from fpga_review.builder import run_ecp5_build
from fpga_review.comparator import _build_fatal_incomplete_review, compare_builds, load_project_config
from fpga_review.renderers import write_review_bundle


def _parse_kv_params(pairs: List[str]) -> Dict[str, Any]:
    parsed: Dict[str, Any] = {}
    for item in pairs:
        if "=" not in item:
            raise ValueError(f"Invalid --param '{item}'. Expected NAME=VALUE.")
        k, v = item.split("=", 1)
        k = k.strip()
        v = v.strip()
        try:
            parsed[k] = int(v, 0)
        except ValueError:
            parsed[k] = v
    return parsed


def _cmd_compare(args: argparse.Namespace) -> int:
    try:
        config = load_project_config(args.config)
    except Exception as exc:
        err_review = _build_fatal_incomplete_review(str(exc), config={}, config_name=str(args.config))
        if args.out:
            write_review_bundle(err_review, args.out)
        print(json.dumps({"verdict": "INCOMPLETE", "error": str(exc)}, indent=2), file=sys.stderr)
        return 3

    exec_mode = "report_only_advisory" if args.report_only else "enforcing"

    review = compare_builds(
        args.base,
        args.candidate,
        config,
        base_report=args.base_report,
        candidate_report=args.candidate_report,
        top_module=args.top,
        expected_base_git_sha=args.expected_base_sha,
        expected_candidate_git_sha=args.expected_candidate_sha,
        expected_target_id=args.expected_target_id,
        expected_build_spec_sha256=args.expected_build_spec_sha256,
        expected_base_build_spec_sha256=args.expected_base_build_spec_sha256,
        expected_candidate_build_spec_sha256=args.expected_candidate_build_spec_sha256,
        config_name=str(args.config),
        execution_mode=exec_mode,
        is_demo_example=bool(args.demo_example),
    )

    if args.out:
        paths = write_review_bundle(review, args.out)
        review_paths = {k: str(v) for k, v in paths.items()}
    else:
        review_paths = {}

    if args.stdout_json:
        print(json.dumps(review, indent=2))
    else:
        dec = review["decision"]
        print(f"VERDICT: {dec['verdict']} (exit_code={dec['exit_code']})")
        print(f"REVIEW MODE: {dec.get('review_mode')} | EXECUTION MODE: {dec.get('execution_mode')}")
        print(f"HEADLINE: {dec['headline']}")
        print(f"LARGEST CHANGE: {dec['largest_relevant_change']}")
        if review_paths:
            print(f"OUTPUTS: json={review_paths['json']} md={review_paths['markdown']} html={review_paths['html']}")
        if args.report_only and dec["verdict"] != "PASS":
            print(f"PROCESS EXIT: 0 (advisory --report-only mode; engineering verdict remains {dec['verdict']})")

    if args.report_only:
        return 0
    return int(review["decision"]["exit_code"])


def _cmd_build(args: argparse.Namespace) -> int:
    params = _parse_kv_params(args.param or [])
    meta = run_ecp5_build(
        rtl_files=args.rtl,
        top_module=args.top,
        lpf_file=args.lpf,
        out_dir=args.out,
        device_part=args.device,
        package=args.package,
        speed_grade=args.speed,
        parameters=params,
        defines=args.define or [],
        seed=args.seed,
        revision=args.revision,
        pack_bitstream=not args.no_bitstream,
        stop_after_synth=args.synth_only,
    )
    print(json.dumps(meta, indent=2))
    return 0 if (meta.get("build_completed") or args.synth_only and not meta.get("failed_stage")) else 2


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="rtl-review",
        description="AICHD Circuit Canvas FPGA build & revision-change review CLI",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    cmp_p = sub.add_parser("compare", help="Compare baseline and candidate FPGA build directories")
    cmp_p.add_argument("--base", required=True, help="Baseline build directory or report file")
    cmp_p.add_argument("--candidate", required=True, help="Candidate build directory or report file")
    cmp_p.add_argument("--config", required=True, help="Project YAML or JSON requirements/budget config")
    cmp_p.add_argument("--out", help="Output directory for review.json, summary.md, report.html")
    cmp_p.add_argument("--base-report", help="Explicit baseline PnR report JSON path (when multiple exist)")
    cmp_p.add_argument("--candidate-report", help="Explicit candidate PnR report JSON path (when multiple exist)")
    cmp_p.add_argument("--top", help="Explicit top module name override")
    cmp_p.add_argument("--expected-base-sha", help="Expected git commit SHA for baseline artifact freshness check")
    cmp_p.add_argument("--expected-candidate-sha", help="Expected git commit SHA for candidate artifact freshness check")
    cmp_p.add_argument("--expected-target-id", help="Require both artifacts to record this exact target_id and valid build_spec_sha256")
    cmp_p.add_argument("--expected-build-spec-sha256", help="Trusted 64-hex SHA-256 build spec digest required for both sides")
    cmp_p.add_argument("--expected-base-build-spec-sha256", help="Explicit trusted 64-hex SHA-256 build spec digest for baseline")
    cmp_p.add_argument("--expected-candidate-build-spec-sha256", help="Explicit trusted 64-hex SHA-256 build spec digest for candidate")
    cmp_p.add_argument("--report-only", action="store_true", help="Write review bundle and exit 0 even on FAIL/INCOMPLETE")
    cmp_p.add_argument("--demo-example", action="store_true", help="Mark output explicitly as an example demonstration")
    cmp_p.add_argument("--stdout-json", action="store_true", help="Print full review.json to stdout")
    cmp_p.set_defaults(func=_cmd_compare)

    bld_p = sub.add_parser("build", help="Run reproducible Yosys synth_ecp5 + nextpnr-ecp5 + ecppack build")
    bld_p.add_argument("--rtl", nargs="+", required=True, help="Verilog/SystemVerilog source files")
    bld_p.add_argument("--top", required=True, help="Top module name")
    bld_p.add_argument("--lpf", help="Lattice .lpf constraints file")
    bld_p.add_argument("--out", required=True, help="Output build directory")
    bld_p.add_argument("--device", default="LFE5U-25F-6BG381C", help="ECP5 target part (default: LFE5U-25F-6BG381C)")
    bld_p.add_argument("--package", help="Optional package override (e.g. CABGA381)")
    bld_p.add_argument("--speed", help="Optional speed grade override (6, 7, 8)")
    bld_p.add_argument("--param", action="append", help="Parameter override NAME=VALUE (repeatable)")
    bld_p.add_argument("--define", action="append", help="Verilog `define macro NAME or NAME=VALUE (repeatable)")
    bld_p.add_argument("--seed", type=int, default=1, help="nextpnr-ecp5 placement seed")
    bld_p.add_argument("--revision", help="Revision label or git SHA override")
    bld_p.add_argument("--no-bitstream", action="store_true", help="Skip ecppack bitstream generation")
    bld_p.add_argument("--synth-only", action="store_true", help="Stop after Yosys synthesis (for incomplete-stage testing)")
    bld_p.set_defaults(func=_cmd_build)

    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
