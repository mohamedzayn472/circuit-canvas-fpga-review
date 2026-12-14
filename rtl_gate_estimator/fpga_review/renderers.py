"""Shared Markdown, standalone HTML, and JSON bundle renderers."""

from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any, Dict, List


def _fmt_num(val: Any, suffix: str = "") -> str:
    if val is None or isinstance(val, bool) or not isinstance(val, (int, float)):
        return "Unavailable"
    if isinstance(val, int):
        return f"{val:,}{suffix}"
    return f"{val:.2f}{suffix}"


def _badge_text(status: str) -> str:
    icons = {
        "PASS": "[PASS]",
        "FAIL": "[FAIL]",
        "INCOMPLETE": "[INCOMPLETE]",
        "NOT_COMPARABLE": "[NOT COMPARABLE]",
        "UNAVAILABLE": "[UNAVAILABLE]",
    }
    return icons.get(status, f"[{status}]")


def render_markdown(review: Dict[str, Any]) -> str:
    proj = review.get("project") or {}
    dec = review.get("decision") or {}
    builds = review.get("builds") or {}
    base = builds.get("base") or {}
    cand = builds.get("candidate") or {}
    base_prov = base.get("provenance") or {}
    cand_prov = cand.get("provenance") or {}

    review_mode = str(dec.get("review_mode") or "local_unverified")
    exec_mode = str(dec.get("execution_mode") or "enforcing")
    is_demo = bool(dec.get("is_demo_example"))
    mode_labels = {
        "revision_verified": "Revision-Verified (Exact Git Commit Match)",
        "partial_revision_check": "Partial Revision Verification",
        "local_unverified": "Local Unverified Comparison (No Expected Commit SHA)",
        "example_demo": "Bundled Example Demonstration (Non-PR Reference)",
        "error": "Review Error / Discovery Incomplete",
    }

    lines: List[str] = [
        f"# FPGA Design-Change Review: {proj.get('name', 'Project')}",
        "",
        f"**Engineering Verdict:** {_badge_text(str(dec.get('verdict', 'INCOMPLETE')))} — {dec.get('headline', '')}",
        f"**Review Mode:** `{mode_labels.get(review_mode, review_mode)}` | **Execution Mode:** `{exec_mode}`",
        f"**Target Device:** `{proj.get('target_part', 'unknown')}` | **Required Stage:** `{proj.get('required_stage', '')}` | **Policy File:** `{proj.get('config_file', '')}` (SHA-256 `{str(proj.get('policy_sha256') or 'unrecorded')[:12]}`) | **Schema:** `v{review.get('schema_version', '1.0.0')}`",
        f"**Generated (UTC):** `{review.get('generated_at_utc', '')}`",
    ]
    if proj.get("policy_modified_in_pr"):
        lines.extend(["", "> **[POLICY CHANGED IN PR]** Active clock or resource reserve rules changed in this pull request."])
    if proj.get("build_spec_changed"):
        exp_b_spec = str(proj.get("expected_base_build_spec_sha256") or "unrecorded")[:12]
        exp_c_spec = str(proj.get("expected_candidate_build_spec_sha256") or "unrecorded")[:12]
        lines.extend(["", f"> **[BUILD SPEC CHANGED]** Intentionally comparing distinct approved build specs (`{exp_b_spec}` -> `{exp_c_spec}`)."])
    if is_demo:
        lines.extend(["", "> **[DEMO EXAMPLE ONLY]** Uses bundled reference artifacts from `examples/streaming_daq`; not pull-request revision evidence."])
    if exec_mode == "report_only_advisory" and str(dec.get("verdict")) != "PASS":
        lines.extend([
            "",
            f"> **[ADVISORY CI MODE]** Process exited `0` because `--report-only` is active, **NOT** because engineering checks passed. Actual verdict: **`{dec.get('verdict')}`**.",
        ])

    lines.extend([
        "",
        "## 1. Revisions & Build Stages Compared",
        "",
        "| Attribute | Base Build | Candidate Build |",
        "| --- | --- | --- |",
        f"| Directory / Label | `{base.get('label', 'Unavailable')}` | `{cand.get('label', 'Unavailable')}` |",
        f"| Target ID | `{base_prov.get('target_id') or 'unrecorded'}` | `{cand_prov.get('target_id') or 'unrecorded'}` |",
        f"| Git Commit SHA | `{base_prov.get('git_commit_sha') or 'unrecorded / unverified'}` | `{cand_prov.get('git_commit_sha') or 'unrecorded / unverified'}` |",
        f"| Build Spec SHA-256 | `{str(base_prov.get('build_spec_sha256') or 'unrecorded')[:12]}` | `{str(cand_prov.get('build_spec_sha256') or 'unrecorded')[:12]}` |",
        f"| Revision Label | `{base_prov.get('revision_label') or base_prov.get('revision', 'unrecorded')}` | `{cand_prov.get('revision_label') or cand_prov.get('revision', 'unrecorded')}` |",
        f"| Top Module | `{base_prov.get('top_module', 'unrecorded')}` | `{cand_prov.get('top_module', 'unrecorded')}` |",
        f"| Device | `{(base.get('device') or {}).get('part', 'unknown')}` | `{(cand.get('device') or {}).get('part', 'unknown')}` |",
        f"| Build Stage | {base.get('stage_label', 'Unavailable')} | {cand.get('stage_label', 'Unavailable')} |",
        f"| Toolchain | `{(base.get('toolchain') or {}).get('nextpnr_version', 'unknown')}` | `{(cand.get('toolchain') or {}).get('nextpnr_version', 'unknown')}` |",
        f"| Parameters | `{json.dumps(base_prov.get('parameters') or {})}` | `{json.dumps(cand_prov.get('parameters') or {})}` |",
        f"| Constraints SHA-256 | `{str(base_prov.get('constraints_sha256') or 'none')[:12]}` | `{str(cand_prov.get('constraints_sha256') or 'none')[:12]}` |",
        "",
        f"**Largest relevant change:** {dec.get('largest_relevant_change', 'Unavailable')}",
        "",
        "## 2. Requirement Checks",
        "",
        "| Check | Category | Status | Details |",
        "| --- | --- | --- | --- |",
    ])

    for chk in review.get("checks") or []:
        lines.append(
            f"| `{chk.get('id')}` | {chk.get('category')} | {_badge_text(str(chk.get('status')))} | {chk.get('message')} |"
        )

    lines.extend([
        "",
        "## 3. Separated FPGA Resource Utilization",
        "",
        "| Resource | Base Used | Candidate Used | Delta | Device Capacity | Project Reserve / Remaining | Status |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ])
    for r in review.get("resources") or []:
        avail = _fmt_num(r.get("candidate_available"))
        rem = _fmt_num(r.get("remaining"))
        res_req = ", ".join(f"{label} {r[key]:,}" for key, label in (
            ("project_min_reserve", "min reserve"), ("project_max_used", "max used")
        ) if r.get(key) is not None) or "device limit only"
        lines.append(
            f"| `{r.get('resource_id')}` | {_fmt_num(r.get('base_used'))} | {_fmt_num(r.get('candidate_used'))} | "
            f"{r.get('delta_display', 'Unavailable')} | {avail} | {rem} remaining ({res_req}) | {_badge_text(str(r.get('status')))} |"
        )

    lines.extend([
        "",
        "## 4. Per-Clock Routed Timing",
        "",
        "| Clock | Target (MHz) | Base Fmax | Candidate Fmax | Setup Slack | Delta | Status |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ])
    for c in review.get("clocks") or []:
        slack = f"{c['setup_slack_ns']:+.3f} ns" if isinstance(c.get("setup_slack_ns"), (int, float)) else "Unavailable"
        lines.append(
            f"| `{c.get('clock_name')}` | {_fmt_num(c.get('target_mhz'), ' MHz')} | "
            f"{_fmt_num(c.get('base_achieved_mhz'), ' MHz')} | {_fmt_num(c.get('candidate_achieved_mhz'), ' MHz')} | "
            f"{slack} | {c.get('delta_display', 'Unavailable')} | {_badge_text(str(c.get('status')))} |"
        )

    hier = review.get("hierarchy") or {}
    lines.extend(["", "## 5. Hierarchy Attribution", ""])
    if hier.get("available") and hier.get("modules"):
        lines.append(f"_{hier.get('note', '')}_")
        lines.append("")
        lines.extend([
            "| Module | LUT4 (Base -> Cand) | FFs (Base -> Cand) | DP16KD EBR (Base -> Cand) | CCU2C (Base -> Cand) |",
            "| --- | --- | --- | --- | --- |",
        ])
        for m in hier["modules"]:
            lines.append(
                f"| `{m['module']}` | {_fmt_num(m.get('lut4_base'))} -> {_fmt_num(m.get('lut4_candidate'))} | "
                f"{_fmt_num(m.get('ff_base'))} -> {_fmt_num(m.get('ff_candidate'))} | "
                f"{_fmt_num(m.get('dp16kd_base'))} -> {_fmt_num(m.get('dp16kd_candidate'))} | "
                f"{_fmt_num(m.get('ccu2c_base'))} -> {_fmt_num(m.get('ccu2c_candidate'))} |"
            )
    else:
        lines.append(f"Unavailable: {hier.get('note', 'Pre-flatten hierarchy stats absent.')}")

    advs = review.get("advisories") or []
    if advs:
        lines.extend(["", "## 6. Advisories & Comparability Notes", ""])
        for a in advs:
            lines.append(f"- **[{a.get('severity', 'INFO')}: {a.get('code')}]** {a.get('message')}")

    lines.extend([
        "",
        "## 7. Native Evidence Pointers",
        "",
        f"- **Base files:** {', '.join(base.get('provenance_files') or ['None'])}",
        f"- **Candidate files:** {', '.join(cand.get('provenance_files') or ['None'])}",
        f"- **Scope:** {review.get('verification_scope', '')}",
        "",
    ])
    return "\n".join(lines)


def render_html(review: Dict[str, Any]) -> str:
    esc = html.escape
    proj = review.get("project") or {}
    dec = review.get("decision") or {}
    builds = review.get("builds") or {}
    base = builds.get("base") or {}
    cand = builds.get("candidate") or {}
    verdict = str(dec.get("verdict") or "INCOMPLETE")

    def status_cls(st: str) -> str:
        if st == "PASS":
            return "badge-pass"
        if st == "FAIL":
            return "badge-fail"
        return "badge-warn"

    checks_html = "".join(
        f"<tr><td><code>{esc(str(c.get('id')))}</code></td>"
        f"<td>{esc(str(c.get('category')))}</td>"
        f"<td><span class='badge {status_cls(str(c.get('status')))}'>{esc(_badge_text(str(c.get('status'))))}</span></td>"
        f"<td>{esc(str(c.get('message')))}</td></tr>"
        for c in (review.get("checks") or [])
    )

    res_html = "".join(
        f"<tr><th scope='row'>{esc(str(r.get('resource_id')))}<small>{esc(str(r.get('label')))}</small></th>"
        f"<td>{esc(_fmt_num(r.get('base_used')))}</td>"
        f"<td>{esc(_fmt_num(r.get('candidate_used')))}</td>"
        f"<td>{esc(str(r.get('delta_display')))}</td>"
        f"<td>{esc(_fmt_num(r.get('candidate_available')))}</td>"
        f"<td>{esc(_fmt_num(r.get('remaining')))}</td>"
        f"<td><span class='badge {status_cls(str(r.get('status')))}'>{esc(_badge_text(str(r.get('status'))))}</span></td></tr>"
        for r in (review.get("resources") or [])
    )

    clk_rows_list: List[str] = []
    for c in (review.get("clocks") or []):
        slack_val = c.get("setup_slack_ns")
        slack_str = f"{slack_val:+.3f} ns" if isinstance(slack_val, (int, float)) else "Unavailable"
        clk_rows_list.append(
            f"<tr><th scope='row'><code>{esc(str(c.get('clock_name')))}</code></th>"
            f"<td>{esc(_fmt_num(c.get('target_mhz'), ' MHz'))}</td>"
            f"<td>{esc(_fmt_num(c.get('base_achieved_mhz'), ' MHz'))}</td>"
            f"<td>{esc(_fmt_num(c.get('candidate_achieved_mhz'), ' MHz'))}</td>"
            f"<td>{esc(slack_str)}</td>"
            f"<td>{esc(str(c.get('delta_display')))}</td>"
            f"<td><span class='badge {status_cls(str(c.get('status')))}'>{esc(_badge_text(str(c.get('status'))))}</span></td></tr>"
        )
    clk_html = "".join(clk_rows_list)

    hier = review.get("hierarchy") or {}
    if hier.get("available") and hier.get("modules"):
        hier_rows = "".join(
            f"<tr><td><code>{esc(str(m.get('module')))}</code></td>"
            f"<td>{esc(_fmt_num(m.get('lut4_base')))} &rarr; {esc(_fmt_num(m.get('lut4_candidate')))}</td>"
            f"<td>{esc(_fmt_num(m.get('ff_base')))} &rarr; {esc(_fmt_num(m.get('ff_candidate')))}</td>"
            f"<td>{esc(_fmt_num(m.get('dp16kd_base')))} &rarr; {esc(_fmt_num(m.get('dp16kd_candidate')))}</td>"
            f"<td>{esc(_fmt_num(m.get('ccu2c_base')))} &rarr; {esc(_fmt_num(m.get('ccu2c_candidate')))}</td></tr>"
            for m in hier["modules"]
        )
        hier_block = (
            f"<p class='note'>{esc(str(hier.get('note', '')))}</p>"
            "<table><thead><tr><th>Module</th><th>LUT4</th><th>FFs</th><th>DP16KD EBR</th><th>CCU2C</th></tr></thead>"
            f"<tbody>{hier_rows}</tbody></table>"
        )
    else:
        hier_block = f"<p class='note'>{esc(str(hier.get('note', 'Unavailable')))}</p>"

    adv_items = "".join(
        f"<li><strong>[{esc(str(a.get('severity')))}: {esc(str(a.get('code')))}]</strong> {esc(str(a.get('message')))}</li>"
        for a in (review.get("advisories") or [])
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>FPGA Design-Change Review - {esc(str(proj.get('name', 'Project')))}</title>
<style>
  body {{ font-family: "Segoe UI", system-ui, sans-serif; color: #172536; background: #f3f5f8; margin: 0; padding: 24px; line-height: 1.5; }}
  .wrap {{ max-width: 1120px; margin: 0 auto; display: grid; gap: 16px; }}
  .card {{ background: #fff; border: 1px solid #d8dfe8; border-radius: 6px; padding: 16px 20px; }}
  h1, h2 {{ margin: 0 0 8px; }}
  h1 {{ font-size: 22px; }}
  h2 {{ font-size: 16px; border-bottom: 1px solid #edf0f4; padding-bottom: 6px; }}
  .badge {{ display: inline-block; padding: 2px 8px; border-radius: 4px; font-weight: 700; font-size: 12px; border: 1px solid; }}
  .badge-pass {{ background: #e8f7f3; color: #126155; border-color: #16796c; }}
  .badge-fail {{ background: #fdeee9; color: #8c2319; border-color: #a52e24; }}
  .badge-warn {{ background: #fcf3de; color: #7a4c0a; border-color: #ac6b10; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 13px; font-variant-numeric: tabular-nums; }}
  th, td {{ border-bottom: 1px solid #d8dfe8; padding: 8px 10px; text-align: left; vertical-align: top; }}
  thead th {{ background: #edf2f8; font-weight: 650; }}
  th small {{ display: block; color: #4c5d71; font-weight: 400; font-size: 11px; }}
  code {{ font-family: "Cascadia Mono", Consolas, monospace; font-size: 12px; background: #f1f4f9; padding: 1px 4px; border-radius: 3px; }}
  .note {{ color: #4c5d71; font-size: 13px; }}
  @media print {{ body {{ background: #fff; padding: 0; }} .card {{ break-inside: avoid; }} }}
</style>
</head>
<body>
<div class="wrap">
  <header class="card">
    <span class="badge {status_cls(verdict)}">{esc(_badge_text(verdict))}</span>
    <span class="badge badge-warn">{esc(str(dec.get('review_mode') or 'local_unverified'))}</span>
    <h1>{esc(str(proj.get('name', 'Project')))} &mdash; FPGA Revision Review</h1>
    <p>{esc(str(dec.get('headline', '')))}</p>
    <p class="note">Base commit: <code>{esc(str((base.get('provenance') or {}).get('git_commit_sha') or 'unrecorded'))}</code> ({esc(str((base.get('provenance') or {}).get('revision_label') or 'unrecorded'))}, spec <code>{esc(str((base.get('provenance') or {}).get('build_spec_sha256') or 'unrecorded')[:12])}</code>) &rarr; Candidate commit: <code>{esc(str((cand.get('provenance') or {}).get('git_commit_sha') or 'unrecorded'))}</code> ({esc(str((cand.get('provenance') or {}).get('revision_label') or 'unrecorded'))}, spec <code>{esc(str((cand.get('provenance') or {}).get('build_spec_sha256') or 'unrecorded')[:12])}</code>)</p>
    <p class="note">Device: <code>{esc(str(proj.get('target_part')))}</code> &middot; Target ID: <code>{esc(str(proj.get('target_id') or (cand.get('provenance') or {}).get('target_id') or 'unrecorded'))}</code> &middot; Required stage: <code>{esc(str(proj.get('required_stage')))}</code> &middot; Execution mode: <code>{esc(str(dec.get('execution_mode') or 'enforcing'))}</code> &middot; Largest change: <strong>{esc(str(dec.get('largest_relevant_change')))}</strong></p>
  </header>

  <section class="card">
    <h2>1. Requirement Checks</h2>
    <table><thead><tr><th>Check</th><th>Category</th><th>Status</th><th>Details</th></tr></thead><tbody>{checks_html}</tbody></table>
  </section>

  <section class="card">
    <h2>2. Separated FPGA Resource Utilization</h2>
    <table><thead><tr><th>Resource</th><th>Base</th><th>Candidate</th><th>Delta</th><th>Device Capacity</th><th>Remaining</th><th>Status</th></tr></thead><tbody>{res_html}</tbody></table>
  </section>

  <section class="card">
    <h2>3. Per-Clock Routed Timing</h2>
    <table><thead><tr><th>Clock</th><th>Target</th><th>Base Fmax</th><th>Candidate Fmax</th><th>Setup Slack</th><th>Delta</th><th>Status</th></tr></thead><tbody>{clk_html}</tbody></table>
  </section>

  <section class="card">
    <h2>4. Hierarchy Attribution</h2>
    {hier_block}
  </section>

  {f"<section class='card'><h2>5. Advisories</h2><ul>{adv_items}</ul></section>" if adv_items else ""}

  <footer class="card">
    <h2>Native Evidence &amp; Verification Scope</h2>
    <p class="note"><strong>Base artifacts:</strong> {esc(', '.join(base.get('provenance_files') or ['None']))}<br>
    <strong>Candidate artifacts:</strong> {esc(', '.join(cand.get('provenance_files') or ['None']))}<br>
    <strong>Scope:</strong> {esc(str(review.get('verification_scope', '')))}</p>
  </footer>
</div>
</body>
</html>
"""


def write_review_bundle(review: Dict[str, Any], out_dir: str | Path) -> Dict[str, Path]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    json_path = out / "review.json"
    md_path = out / "summary.md"
    html_path = out / "report.html"
    json_path.write_text(json.dumps(review, indent=2) + "\n", encoding="utf-8")
    md_path.write_text(render_markdown(review) + "\n", encoding="utf-8")
    html_path.write_text(render_html(review), encoding="utf-8")
    return {"json": json_path, "markdown": md_path, "html": html_path}
