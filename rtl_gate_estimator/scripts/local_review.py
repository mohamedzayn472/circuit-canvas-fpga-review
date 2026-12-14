"""Build trusted local projects for standalone analysis or comparison."""
import json
import subprocess
import sys
import zipfile
from pathlib import Path

from fpga_review.builder import resolve_fpga_tool, run_ecp5_build
from fpga_review.comparator import compare_builds
from fpga_review.parser import parse_build_artifact
from fpga_review.renderers import write_review_bundle
from fpga_review.sources import IDENT, prepare, project_files

PART = "LFE5U-25F-6BG381C"
PARTS = {f"LFE5U-{size}F-6BG381C" for size in (25, 45, 85)}
RESOURCES = {"TRELLIS_COMB", "TRELLIS_FF", "DP16KD", "MULT18X18D"}
SIDES = ("base", "candidate")


def _frequency(n):
    return type(n) in (float, int) and 1 <= n <= 2000


def _targets(data):
    if "clocks" in data:
        return data["clocks"]
    return {data["clock"]: data["mhz"]} if data.get("clock") else {}


def validate(data):
    if not isinstance(data, dict) or data.get("mode", "pair") not in ("single", "pair"):
        raise ValueError("Expected a single project or a pair of revisions.")
    for key in ("top", "clock"):
        value = data.get(key, "")
        if not isinstance(value, str) or (value and not IDENT.fullmatch(value)):
            raise ValueError(f"Use a simple RTL identifier for {key}.")
    if not _frequency(data.get("mhz")):
        raise ValueError("Enter a clock target between 1 and 2000 MHz.")
    clocks = _targets(data)
    if not isinstance(clocks, dict) or len(clocks) > 32 or any(
        not IDENT.fullmatch(k) or not _frequency(v) for k,v in clocks.items()
    ):
        raise ValueError("Use up to 32 unique clock ports with targets between 1 and 2000 MHz.")
    if data.get("part", PART) not in sorted(PARTS) or data.get("frontend","auto") not in ("auto", "slang", "yosys"):
        raise ValueError("Unknown ECP5 part or frontend.")
    if type(data.get("block", False)) is not bool:
        raise ValueError("Invalid block routing option.")
    budgets = data.get("limits", {})
    if not isinstance(budgets, dict) or any(key not in RESOURCES or type(n) is not int or
                                           not 0 <= n <= 100000 for key, n in budgets.items()):
        raise ValueError("Resource limits must be nonnegative whole counts up to 100000.")
    for key in ("defines", "baseParameters", "candidateParameters"):
        items = data.get(key, {})
        if not isinstance(items, dict) or len(items) > 128 or any(
            not IDENT.fullmatch(k) or type(n) is not int or not -(2**31) <= n < 2**31 for k,n in items.items()
        ):
            raise ValueError(f"{key} must contain valid names and 32-bit integer values.")
    for side in (("candidate",) if data.get("mode") == "single" else SIDES):
        project_files(data.get(side), side)


def _build(data, side, work, project, lpf):
    out = work / side
    meta = run_ecp5_build(
        rtl_files=project["files"], top_module=project["top"], lpf_file=lpf, out_dir=out,
        device_part=data.get("part", PART), seed=1, pack_bitstream=False,
        stage_timeout=120, source_snapshot=True, prepared_rtlil=project["prepared"],
        frequency_mhz=data["mhz"], out_of_context=data.get("block",False),
        parameters=data.get(side+"Parameters", {}),
        defines=[f"{k}={v}" for k,v in data.get("defines", {}).items()],
    )
    meta.update(source_files=list(project["aliases"]), source_digest=project["digest"],
                revision="src-"+project["digest"][:12], revision_label="src-"+project["digest"][:12],
                frontend=project["frontend"], file_aliases=project["aliases"],
                has_storage=project["sequential"], default_mhz=data["mhz"])
    (out/"build_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    if not meta["build_completed"]:
        stage = meta.get("failed_stage") or "place_and_route"
        log = out / ("yosys.log" if stage == "synthesis" else "nextpnr.log")
        lines = log.read_text(encoding="utf-8", errors="replace").splitlines() if log.exists() else []
        diagnostic = " ".join(([s for s in lines if "error" in s.lower()] or lines[-4:])[:3])
        for folder in (out, work):
            diagnostic = diagnostic.replace(str(folder) + "\\", "").replace(folder.as_posix() + "/", "")
        if stage == "synthesis":
            raise ValueError(f"{side} synthesis: {diagnostic[:850] or 'No netlist generated.'}")
        if not resolve_fpga_tool("nextpnr-ecp5", "AICHD_NEXTPNR_ECP5_BIN"):
            diagnostic = "Install nextpnr-ecp5 to measure routed timing and utilization."
        project["routing_error"] = diagnostic[:850] or "No routed report. Try block routing for a wide internal module."
    return parse_build_artifact(out, role_label=side, top_module=project["top"])


def _archive(work, config, sides):
    with zipfile.ZipFile(work / "evidence.zip", "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("local.json", json.dumps(config, indent=2))
        for side in sides:
            for name in ("build_meta.json", "nextpnr_report.json", "yosys_stat_flat.json",
                         "yosys_stat_hier.json", "timing.lpf"):
                file = work / side / name
                if file.is_file():
                    archive.write(file, f"{side}/{name}")
        for name in ("review.json", "summary.md", "report.html", "analysis.json"):
            file = work / "review" / name
            if file.is_file():
                archive.write(file, f"review/{name}")


def build_pair(data, work):
    validate(data)
    single = data.get("mode") == "single"
    sides = ("candidate",) if single else SIDES
    work = Path(work).resolve()
    projects, builds, issues = {}, {}, {}
    explicit = _targets(data)
    lpf = work / "timing.lpf"
    lpf.write_text("".join(f'FREQUENCY PORT "{clock}" {mhz} MHz;\nFREQUENCY NET "{clock}" {mhz} MHz;\n'
                           for clock,mhz in explicit.items()), encoding="utf-8")
    for side in sides:
        try:
            project = projects[side] = prepare(data, side, work)
            builds[side] = _build(data, side, work, project, lpf)
        except subprocess.TimeoutExpired as exc:
            raise ValueError(f"{side}: {exc.timeout} second tool limit exceeded. Try a smaller module.") from exc
        if "routing_error" in project:
            issues[side] = f"{side}: " + project["routing_error"]
    top = projects["candidate"]["top"]
    observed = set().union(*(b["clocks"] for b in builds.values()))
    targets = explicit or {k:data["mhz"] for k in sorted(observed)}
    resource_only = not observed and not explicit and all(
        not projects[s]["sequential"] and builds[s]["build_completed"] for s in sides)
    config = {
        "schema_version":"1.0", "project_name":f"{top} - local RTL " + ("analysis" if single else "comparison"),
        "required_stage":"placed_and_routed",
        "device":{"family":"ECP5","part":data.get("part", PART),"package":"CABGA381","speed_grade":"6"},
        "clocks":{k:{"target_mhz":v,"required":True} for k,v in targets.items()},
        "resource_budgets":{k:{"max_used":v} for k,v in data.get("limits",{}).items()},
        "comparability":{"require_same_tool_version":True,"allow_constraint_changes":False},
        "resource_only":resource_only,
        "strict_routed_domains":True,
    }
    # Use the same candidate policy for a standalone run. Only candidate evidence is
    # exported, without invented baseline measurements, comparisons or deltas.
    review = compare_builds(work / sides[0], work / "candidate", config,
                            config_name="local.json", execution_mode="report_only_advisory",
                            evidence_errors=issues)
    scope = ("Internal block routing without physical I/O." if data.get("block") else "Automatic I/O placement.")
    scope += " Seed 1. No functional, clock-domain crossing or board validation."
    if resource_only:
        scope += " Combinational logic: resources only. No clock or delay requirement checked."
    if issues:
        scope += " Check incomplete evidence before using these results."
    for side in sides:
        scope += f" {side.capitalize()} frontend: {projects[side]['frontend']}."
    review["verification_scope"] = scope
    if single:
        result = _single(review, builds["candidate"], projects["candidate"])
        (work/"review").mkdir()
        (work/"review"/"analysis.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    else:
        result = review
        write_review_bundle(review, work/"review")
    _archive(work, config, sides)
    return result


def _single(review, build, project):
    checks = [c for c in review["checks"] if c["id"] not in (
        "build_readiness:base", "domain_coverage:base", "comparability:baseline_vs_candidate")]
    verdict = "FAIL" if any(c["status"] == "FAIL" for c in checks) else (
        "INCOMPLETE" if any(c["status"] != "PASS" for c in checks) else "PASS")
    def project_fields(rows, fields):
        return [{k:r[k] for k in fields.split()} for r in rows]
    return {
        "mode":"single", "top":project["top"], "frontend":project["frontend"],
        "target":review["project"]["target_part"], "verdict":verdict, "checks":checks,
        "stage":build["stage_label"], "routed":build["build_completed"],
        "scope":review["verification_scope"], "provenance":build["provenance"],
        "tools":build["toolchain"], "paths":build["critical_paths"][:20],
        "resources":project_fields(review["resources"], "resource_id candidate_used candidate_available project_max_used status"),
        "clocks":project_fields(review["clocks"], "clock_name candidate_achieved_mhz target_mhz setup_slack_ns status"),
    }


if __name__ == "__main__":
    folder = Path(sys.argv[1]).resolve()
    try:
        build_pair(json.loads((folder / "request.json").read_text(encoding="utf-8")), folder)
    except (ValueError, OSError) as error:
        (folder / "error.json").write_text(json.dumps({"error": str(error)}), encoding="utf-8")
