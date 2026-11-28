"""Release-blocker acceptance test matrix (Rows A-I): provenance, CI harness, Windows launchers, and simulation."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

BACKEND_ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = BACKEND_ROOT.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from fpga_review import builder
from fpga_review.builder import run_iverilog_simulation
from fpga_review.comparator import compare_builds, load_project_config
from fpga_review.renderers import write_review_bundle

DAQ_BASE = REPO_ROOT / "examples" / "streaming_daq" / "builds" / "rev_a_fifo16"
DAQ_PASS = REPO_ROOT / "examples" / "streaming_daq" / "builds" / "rev_b_fifo512"
DAQ_RESERVE_FAIL = REPO_ROOT / "examples" / "streaming_daq" / "builds" / "rev_c_oversized_reserve_fail"
DAQ_CFG_PATH = REPO_ROOT / "examples" / "streaming_daq" / "daq_project.yaml"
CLI_SCRIPT = REPO_ROOT / "rtl_gate_estimator" / "scripts" / "rtl_review.py"
CI_SCRIPT = REPO_ROOT / "rtl_gate_estimator" / "scripts" / "ci_fpga_review.py"

SHA_BASE = "a1b2c3d000000000000000000000000000000001"
SHA_CAND = "a1b2c3d999999999999999999999999999999999"  # Shares 7-char prefix a1b2c3d with SHA_BASE!
SHA_OTHER = "f00d000000000000000000000000000000000002"


def _copy_with_sha(src: Path, dst: Path, commit_sha: str | None, *, label: str | None = None) -> Path:
    shutil.copytree(src, dst)
    meta_p = dst / "build_meta.json"
    meta = json.loads(meta_p.read_text(encoding="utf-8"))
    if commit_sha is None:
        meta.pop("git_commit_sha", None)
        meta.pop("git_sha", None)
        meta.pop("git_dirty_inputs", None)
        if label is not None:
            meta["revision"] = label
            meta["revision_label"] = label
        else:
            meta.pop("revision", None)
    else:
        meta["git_commit_sha"] = commit_sha
        meta["git_dirty_inputs"] = False
        meta["revision"] = label or commit_sha
        meta["revision_label"] = label or commit_sha
    meta_p.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return dst


@pytest.mark.parametrize(("side", "sha"), [("base", SHA_BASE), ("candidate", SHA_CAND)])
def test_pr_review_requires_dedicated_commit_and_explicit_clean_inputs(tmp_path, side, sha):
    cfg = load_project_config(DAQ_CFG_PATH)
    base = _copy_with_sha(DAQ_BASE, tmp_path / "base", SHA_BASE)
    cand = _copy_with_sha(DAQ_PASS, tmp_path / "candidate", SHA_CAND)
    manifest = (base if side == "base" else cand) / "build_meta.json"
    valid_meta = json.loads(manifest.read_text(encoding="utf-8"))

    def verify():
        return compare_builds(base, cand, cfg, expected_base_git_sha=SHA_BASE, expected_candidate_git_sha=SHA_CAND)

    verified = verify()
    assert verified["decision"]["verdict"] == "PASS"
    assert verified["decision"]["revision_verified"] is True

    cases = [
        ({"revision": sha, "git_sha": sha, "git_dirty_inputs": False}, f"MISSING_OR_INVALID_{side.upper()}_COMMIT"),
        ({"git_commit_sha": sha}, f"UNKNOWN_{side.upper()}_SOURCE_TREE_STATUS"),
        ({"git_commit_sha": sha, "git_dirty_inputs": None}, f"UNKNOWN_{side.upper()}_SOURCE_TREE_STATUS"),
        ({"git_commit_sha": sha, "git_dirty_inputs": "false"}, f"UNKNOWN_{side.upper()}_SOURCE_TREE_STATUS"),
        ({"git_commit_sha": sha, "git_dirty_inputs": 0}, f"UNKNOWN_{side.upper()}_SOURCE_TREE_STATUS"),
        ({"git_commit_sha": sha, "git_dirty_inputs": True}, f"DIRTY_{side.upper()}_SOURCE_TREE"),
    ]
    valid_meta.pop("git_commit_sha")
    valid_meta.pop("git_dirty_inputs")
    for evidence, code in cases:
        manifest.write_text(json.dumps(valid_meta | evidence), encoding="utf-8")
        result = verify()
        assert result["decision"]["verdict"] == "INCOMPLETE"
        assert result["decision"]["exit_code"] == 3
        assert any(c["id"] == f"revision_provenance:{side}" and c["code"] == code for c in result["checks"])

    assert compare_builds(base, cand, cfg)["decision"]["verdict"] == "PASS"


@pytest.mark.parametrize(
    ("tracked_rc", "status_rc", "status_text", "expected"),
    [(0, 0, "", False), (0, 0, " M circuit.v", True), (0, 128, "", None), (1, 0, "", None)],
)
def test_builder_records_clean_inputs_only_after_successful_git_checks(
    tmp_path, monkeypatch, tracked_rc, status_rc, status_text, expected
):
    def run(args, **kwargs):
        if "--show-toplevel" in args:
            return subprocess.CompletedProcess(args, 0, str(tmp_path))
        if "rev-parse" in args:
            return subprocess.CompletedProcess(args, 0, SHA_CAND)
        if "ls-files" in args:
            return subprocess.CompletedProcess(args, tracked_rc, "circuit.v" if tracked_rc == 0 else "")
        assert "status" in args
        return subprocess.CompletedProcess(args, status_rc, status_text)

    monkeypatch.setattr(builder.subprocess, "run", run)
    assert builder._get_git_meta([tmp_path / "circuit.v"])["git_dirty_inputs"] is expected


def test_matrix_c_unrecorded_blank_and_example_label_never_pass(tmp_path):
    """Exact reproduction of Defect 1 + base/candidate symmetry."""
    cfg = load_project_config(DAQ_CFG_PATH)

    # Candidate with 'unrecorded', blank, or example label must return INCOMPLETE (exit 3)
    for bad_label in ("unrecorded", "", "rev-b-fifo512", "main", "src-4a2a044eb8cd", None):
        cand = _copy_with_sha(DAQ_PASS, tmp_path / f"cand_{str(bad_label)}", None, label=bad_label)
        base = _copy_with_sha(DAQ_BASE, tmp_path / f"base_{str(bad_label)}", SHA_BASE)
        res = compare_builds(
            base, cand, cfg,
            expected_base_git_sha=SHA_BASE,
            expected_candidate_git_sha=SHA_CAND,
        )
        assert res["decision"]["verdict"] == "INCOMPLETE"
        assert res["decision"]["exit_code"] == 3
        cand_chk = next(c for c in res["checks"] if c["id"] == "revision_provenance:candidate")
        assert cand_chk["code"] == "MISSING_OR_INVALID_CANDIDATE_COMMIT"

    # CLI check matching the audit reproduction
    cand_unrec = _copy_with_sha(DAQ_PASS, tmp_path / "cand_audit", None, label="unrecorded")
    proc = subprocess.run(
        [
            sys.executable, str(CLI_SCRIPT), "compare",
            "--base", str(DAQ_BASE),
            "--candidate", str(cand_unrec),
            "--config", str(DAQ_CFG_PATH),
            "--expected-candidate-sha", SHA_CAND,
        ],
        capture_output=True, text=True,
    )
    assert proc.returncode == 3
    assert "VERDICT: INCOMPLETE" in proc.stdout


def test_matrix_d_prefix_collision_abbreviated_swapped_and_fail_precedence(tmp_path):
    """Reject 7-char prefix collisions, abbreviated SHAs, swapped builds, and preserve FAIL+INCOMPLETE."""
    cfg = load_project_config(DAQ_CFG_PATH)
    base_ok = _copy_with_sha(DAQ_BASE, tmp_path / "base_ok", SHA_BASE)
    cand_prefix_trap = _copy_with_sha(DAQ_PASS, tmp_path / "cand_prefix", SHA_BASE)  # Same 7 chars as SHA_CAND!

    # Same 7-char prefix ('a1b2c3d') but different 40-char SHA -> MUST reject!
    res_prefix = compare_builds(
        base_ok, cand_prefix_trap, cfg,
        expected_base_git_sha=SHA_BASE,
        expected_candidate_git_sha=SHA_CAND,
    )
    assert res_prefix["decision"]["verdict"] == "INCOMPLETE"
    assert res_prefix["decision"]["exit_code"] == 3
    assert any(c["code"] == "MISMATCHED_CANDIDATE_COMMIT" for c in res_prefix["checks"])

    # Abbreviated expected SHA -> INCOMPLETE
    res_short = compare_builds(
        base_ok, _copy_with_sha(DAQ_PASS, tmp_path / "cand_ok", SHA_CAND), cfg,
        expected_base_git_sha=SHA_BASE[:7],
        expected_candidate_git_sha=SHA_CAND,
    )
    assert res_short["decision"]["verdict"] == "INCOMPLETE"
    assert any(c["code"] == "INVALID_EXPECTED_BASE_COMMIT" for c in res_short["checks"])

    # Swapped artifacts -> INCOMPLETE mentioning swapped commits
    res_swap = compare_builds(
        _copy_with_sha(DAQ_BASE, tmp_path / "swap_b", SHA_CAND),
        _copy_with_sha(DAQ_PASS, tmp_path / "swap_c", SHA_BASE),
        cfg,
        expected_base_git_sha=SHA_BASE,
        expected_candidate_git_sha=SHA_CAND,
    )
    assert res_swap["decision"]["verdict"] == "INCOMPLETE"
    assert any("swapped" in c["message"].lower() for c in res_swap["checks"])

    # Precedence: Engineering FAIL (reserve violation) + missing candidate SHA -> FAIL (exit 2) WITH incomplete surfaced
    cand_fail_bad_sha = _copy_with_sha(DAQ_RESERVE_FAIL, tmp_path / "cand_fail_unrec", None, label="unrecorded")
    res_prec = compare_builds(
        base_ok, cand_fail_bad_sha, cfg,
        expected_base_git_sha=SHA_BASE,
        expected_candidate_git_sha=SHA_CAND,
    )
    assert res_prec["decision"]["verdict"] == "FAIL"
    assert res_prec["decision"]["exit_code"] == 2
    assert res_prec["decision"]["summary_counts"]["incomplete_or_uncomparable"] >= 1
    assert any(c["code"] == "PROJECT_RESERVE_VIOLATION" and c["status"] == "FAIL" for c in res_prec["checks"])
    assert any(c["id"] == "revision_provenance:candidate" and c["status"] == "INCOMPLETE" for c in res_prec["checks"])


def test_matrix_b_missing_base_and_missing_candidate_separately(tmp_path):
    cfg = load_project_config(DAQ_CFG_PATH)
    base_ok = _copy_with_sha(DAQ_BASE, tmp_path / "b_ok", SHA_BASE)
    cand_ok = _copy_with_sha(DAQ_PASS, tmp_path / "c_ok", SHA_CAND)

    r_no_base = compare_builds(tmp_path / "does_not_exist_base", cand_ok, cfg, expected_base_git_sha=SHA_BASE, expected_candidate_git_sha=SHA_CAND)
    assert r_no_base["decision"]["verdict"] == "INCOMPLETE"
    assert any(c["code"] == "MISSING_BASE_ARTIFACT" for c in r_no_base["checks"])

    r_no_cand = compare_builds(base_ok, tmp_path / "does_not_exist_cand", cfg, expected_base_git_sha=SHA_BASE, expected_candidate_git_sha=SHA_CAND)
    assert r_no_cand["decision"]["verdict"] == "INCOMPLETE"
    assert any(c["code"] == "MISSING_CANDIDATE_ARTIFACT" for c in r_no_cand["checks"])


def test_matrix_a_e_f_g_end_to_end_local_ci_git_harness(tmp_path):
    """THE MOST IMPORTANT ACCEPTANCE TEST (both halves) + Reserve FAIL + Advisory/Enforce consistency."""
    repo = tmp_path / "fpga_repo"
    repo.mkdir()
    shutil.copytree(REPO_ROOT / "examples" / "streaming_daq" / "rtl", repo / "rtl")
    shutil.copytree(REPO_ROOT / "examples" / "streaming_daq" / "constraints", repo / "constraints")
    # Also include bundled example builds inside repo so we prove CI NEVER falls back to them!
    shutil.copytree(REPO_ROOT / "examples" / "streaming_daq" / "builds", repo / "examples" / "streaming_daq" / "builds")
    shutil.copy2(DAQ_CFG_PATH, repo / "daq_project.yaml")

    def _git(*args: str) -> str:
        env_git = os.environ.copy()
        env_git["GIT_CONFIG_NOSYSTEM"] = "1"
        res = subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True, env=env_git)
        if res.returncode != 0:
            raise AssertionError(f"git {' '.join(args)} failed (rc={res.returncode}):\nSTDOUT:{res.stdout}\nSTDERR:{res.stderr}")
        return res.stdout.strip()

    _git("init")
    _git("config", "user.email", "fpga-ci@example.local")
    _git("config", "user.name", "FPGA CI")

    spec_path = repo / "fpga_build_spec.yaml"
    spec_data = {
        "target_id": "streaming_daq_ecp5",
        "top_module": "streaming_daq_top",
        "device_part": "LFE5U-25F-6BG381C",
        "lpf_file": "constraints/ecp5_daq.lpf",
        "rtl_files": ["rtl/sample_gen.v", "rtl/sync_fifo.v", "rtl/daq_consumer.v", "rtl/streaming_daq_top.v"],
        "parameters": {},
        "no_bitstream": True,
    }
    spec_path.write_text(yaml.safe_dump(spec_data), encoding="utf-8")
    _git("add", ".")
    _git("commit", "-m", "Base revision FIFO depth 16")
    sha_base = _git("rev-parse", "HEAD")

    # Branch 1 (PASS): increase ADDR_WIDTH default in streaming_daq_top.v to 9 (depth 512)
    top_v = repo / "rtl" / "streaming_daq_top.v"
    orig_top = top_v.read_text(encoding="utf-8")
    top_v.write_text(orig_top.replace("ADDR_WIDTH = 4", "ADDR_WIDTH = 9"), encoding="utf-8")
    _git("add", "rtl/streaming_daq_top.v")
    _git("commit", "-m", "Candidate depth 512 EBR PASS")
    sha_pass = _git("rev-parse", "HEAD")

    # Branch 2 (RESERVE FAIL): reset to base, commit ADDR_WIDTH=14 (16/56 DP16KD -> reserve fail)
    _git("checkout", "-B", "pr_fail", sha_base)
    top_v.write_text(orig_top.replace("ADDR_WIDTH = 4", "ADDR_WIDTH = 14"), encoding="utf-8")
    _git("add", "rtl/streaming_daq_top.v")
    _git("commit", "-m", "Candidate depth 16384 reserve violation")
    sha_fail = _git("rev-parse", "HEAD")

    # Unrelated PR commit with NO build artifacts for sha_unrelated
    _git("checkout", "-B", "pr_unrelated", sha_base)
    top_v.write_text(orig_top.replace("ADDR_WIDTH = 4", "ADDR_WIDTH = 5"), encoding="utf-8")
    _git("add", "rtl/streaming_daq_top.v")
    _git("commit", "-m", "Unrelated RTL PR change")
    sha_unrelated = _git("rev-parse", "HEAD")

    art_root = tmp_path / ".ci_artifacts"

    # HALF 1 (Row A + Row G): No artifacts for sha_base or sha_unrelated (while examples/* exist in repo)
    out_missing_enf = tmp_path / "out_missing_enforce"
    p_enf = subprocess.run(
        [
            sys.executable, str(CI_SCRIPT), "--mode", "pr",
            "--repo-root", str(repo), "--artifacts-root", str(art_root),
            "--config", str(repo / "daq_project.yaml"),
            "--base-sha", sha_base, "--head-sha", sha_unrelated,
            "--out", str(out_missing_enf), "--enforce",
        ],
        capture_output=True, text=True,
    )
    assert p_enf.returncode == 3
    rev_missing = json.loads((out_missing_enf / "review.json").read_text(encoding="utf-8"))
    assert rev_missing["decision"]["verdict"] == "INCOMPLETE"
    assert any(c["code"] == "MISSING_BASE_ARTIFACT" for c in rev_missing["checks"])
    assert any(c["code"] == "MISSING_CANDIDATE_ARTIFACT" for c in rev_missing["checks"])

    # Advisory mode (--enforce omitted) returns exit 0 while keeping INCOMPLETE in JSON/MD/HTML
    out_missing_adv = tmp_path / "out_missing_advisory"
    p_adv = subprocess.run(
        [
            sys.executable, str(CI_SCRIPT), "--mode", "pr",
            "--repo-root", str(repo), "--artifacts-root", str(art_root),
            "--config", str(repo / "daq_project.yaml"),
            "--base-sha", sha_base, "--head-sha", sha_unrelated,
            "--out", str(out_missing_adv),
        ],
        capture_output=True, text=True,
    )
    assert p_adv.returncode == 0
    rev_adv = json.loads((out_missing_adv / "review.json").read_text(encoding="utf-8"))
    assert rev_adv["decision"]["verdict"] == "INCOMPLETE"
    assert "ADVISORY CI MODE" in (out_missing_adv / "summary.md").read_text(encoding="utf-8")

    # HALF 2 (Rows E & F): Produce genuine ECP5 builds from exact git commits via detached worktrees
    for sha in (sha_base, sha_pass, sha_fail):
        p_prod = subprocess.run(
            [
                sys.executable, str(CI_SCRIPT), "--mode", "produce",
                "--repo-root", str(repo), "--artifacts-root", str(art_root),
                "--git-ref", sha, "--build-spec", str(spec_path), "--no-bitstream",
            ],
            capture_output=True, text=True,
        )
        assert p_prod.returncode == 0, p_prod.stderr + p_prod.stdout

    # Row E: Genuine matched PASS PR review -> exit 0
    out_pass = tmp_path / "out_pr_pass"
    p_pr_pass = subprocess.run(
        [
            sys.executable, str(CI_SCRIPT), "--mode", "pr",
            "--repo-root", str(repo), "--artifacts-root", str(art_root),
            "--config", str(repo / "daq_project.yaml"),
            "--base-sha", sha_base, "--head-sha", sha_pass,
            "--out", str(out_pass), "--enforce",
        ],
        capture_output=True, text=True,
    )
    assert p_pr_pass.returncode == 0, p_pr_pass.stdout + p_pr_pass.stderr
    rev_pass = json.loads((out_pass / "review.json").read_text(encoding="utf-8"))
    assert rev_pass["decision"]["verdict"] == "PASS"
    assert rev_pass["decision"]["revision_verified"] is True

    # Row F: Genuine matched reserve violation PR review -> exit 2
    out_fail = tmp_path / "out_pr_fail"
    p_pr_fail = subprocess.run(
        [
            sys.executable, str(CI_SCRIPT), "--mode", "pr",
            "--repo-root", str(repo), "--artifacts-root", str(art_root),
            "--config", str(repo / "daq_project.yaml"),
            "--base-sha", sha_base, "--head-sha", sha_fail,
            "--out", str(out_fail), "--enforce",
        ],
        capture_output=True, text=True,
    )
    assert p_pr_fail.returncode == 2, p_pr_fail.stdout + p_pr_fail.stderr
    rev_fail = json.loads((out_fail / "review.json").read_text(encoding="utf-8"))
    assert rev_fail["decision"]["verdict"] == "FAIL"
    assert rev_fail["decision"]["revision_verified"] is True
    assert any(c["code"] == "PROJECT_RESERVE_VIOLATION" for c in rev_fail["checks"])


def test_matrix_h_windows_launchers_from_external_dir_with_spaces_and_bad_override(tmp_path):
    """Test rtl-review.ps1 and rtl-review.cmd from external directory with spaces and broken AICHD_PYTHON_BIN."""
    ext_dir = tmp_path / "external dir with spaces"
    ext_dir.mkdir()
    broken_stub = ext_dir / "broken_python.cmd"
    broken_stub.write_text("@echo off\r\nexit /b 9009\r\n", encoding="utf-8")

    unrec_cand = _copy_with_sha(DAQ_PASS, ext_dir / "cand unrec", None, label="unrecorded")
    ps1 = REPO_ROOT / "rtl-review.ps1"
    cmd = REPO_ROOT / "rtl-review.cmd"

    # Override AICHD_PYTHON_BIN with failing stub so launchers must probe and fall back to working venv/portable
    env = os.environ.copy()
    env["AICHD_PYTHON_BIN"] = str(broken_stub)

    cases = [
        ("PASS", DAQ_PASS, [], 0),
        ("FAIL", DAQ_RESERVE_FAIL, [], 2),
        ("INCOMPLETE", unrec_cand, ["--expected-candidate-sha", SHA_CAND], 3),
    ]

    for label, cand_path, extra_flags, expected_rc in cases:
        ps_proc = subprocess.run(
            [
                "powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ps1),
                "compare",
                "--base", str(DAQ_BASE),
                "--candidate", str(cand_path),
                "--config", str(DAQ_CFG_PATH),
                *extra_flags,
            ],
            cwd=ext_dir, env=env, capture_output=True, text=True,
        )
        assert ps_proc.returncode == expected_rc, f"PS1 {label}: {ps_proc.stdout}\n{ps_proc.stderr}"

        # Direct invocation matches typing .\rtl-review.cmd or invoking a .cmd wrapper on Windows
        cmd_proc = subprocess.run(
            [
                str(cmd),
                "compare",
                "--base", str(DAQ_BASE),
                "--candidate", str(cand_path),
                "--config", str(DAQ_CFG_PATH),
                *extra_flags,
            ],
            cwd=ext_dir, env=env, capture_output=True, text=True,
        )
        assert cmd_proc.returncode == expected_rc, f"CMD {label}: {cmd_proc.stdout}\n{cmd_proc.stderr}"


def test_ci_target_binding_policy_edit_producer_failure_and_docker_packaging(tmp_path):
    """Verify target_id mismatch, POLICY_MODIFIED_IN_PR, producer failure diagnostics, and Render packaging."""
    cfg = load_project_config(DAQ_CFG_PATH)
    base = _copy_with_sha(DAQ_BASE, tmp_path / "b_tid", SHA_BASE)
    cand = _copy_with_sha(DAQ_PASS, tmp_path / "c_tid", SHA_CAND)

    m = json.loads((cand / "build_meta.json").read_text(encoding="utf-8"))
    m["target_id"] = "other_board_target"
    (cand / "build_meta.json").write_text(json.dumps(m), encoding="utf-8")

    r_tid = compare_builds(
        base, cand, cfg,
        expected_base_git_sha=SHA_BASE,
        expected_candidate_git_sha=SHA_CAND,
        expected_target_id="streaming_daq_ecp5",
        policy_sha256="0" * 64,
        policy_modified_in_pr=True,
    )
    assert r_tid["decision"]["verdict"] == "INCOMPLETE"
    assert any(c["code"] == "MISMATCHED_CANDIDATE_TARGET_ID" for c in r_tid["checks"])
    assert any(a["code"] == "POLICY_MODIFIED_IN_PR" for a in r_tid["advisories"])

    # Missing target source at commit produces structured producer_status.json and clear INCOMPLETE diagnostics
    art_root = tmp_path / "art"
    out_pr = tmp_path / "out_prod_fail"
    cand_missing_dir = art_root / "streaming_daq_ecp5" / SHA_CAND
    cand_missing_dir.mkdir(parents=True)
    # Remove any build artifacts so only producer failure metadata exists (no false PASS!)
    (cand_missing_dir / "producer_status.json").write_text(
        json.dumps({"ok": False, "commit_sha": SHA_CAND, "reason": "Target RTL missing at commit"}), encoding="utf-8"
    )
    shutil.copytree(_copy_with_sha(DAQ_BASE, tmp_path / "tmp_b", SHA_BASE), art_root / "streaming_daq_ecp5" / SHA_BASE)
    p_fail_prod = subprocess.run(
        [
            sys.executable, str(CI_SCRIPT), "--mode", "pr",
            "--repo-root", str(REPO_ROOT),
            "--artifacts-root", str(art_root),
            "--target-id", "streaming_daq_ecp5",
            "--config", str(DAQ_CFG_PATH),
            "--base-sha", SHA_BASE, "--head-sha", SHA_CAND,
            "--head-producer-outcome", "failure",
            "--out", str(out_pr),
            "--enforce",
        ],
        capture_output=True, text=True,
    )
    assert p_fail_prod.returncode == 3
    rev_pf = json.loads((out_pr / "review.json").read_text(encoding="utf-8"))
    assert rev_pf["decision"]["verdict"] == "INCOMPLETE"
    assert any(a["code"] == "PRODUCER_STATUS_WARNING" for a in rev_pf["advisories"])

    # Dockerfile + .dockerignore packaging boundary check
    dockerfile_txt = (REPO_ROOT / "Dockerfile").read_text(encoding="utf-8")
    dockerignore_txt = (REPO_ROOT / ".dockerignore").read_text(encoding="utf-8")
    assert "AICHD_PUBLIC_DEMO=1" in dockerfile_txt
    assert "fifo16_to_fifo512_pass/review.json" in dockerfile_txt
    assert "fifo16_to_oversized_reserve_fail/review.json" in dockerfile_txt
    assert "examples/**/builds" in dockerignore_txt
    assert ".ci_fpga_artifacts" in dockerignore_txt


def test_launcher_rejects_failed_build_without_opening_stale_server(tmp_path):
    """Verify scripts/launch_dashboard.ps1 exits non-zero on failed build and never starts or reuses stale server."""
    fake_repo = tmp_path / "fake_dash_repo"
    (fake_repo / "dashboard" / "app").mkdir(parents=True)
    (fake_repo / "scripts").mkdir()
    shutil.copy2(REPO_ROOT / "scripts" / "launch_dashboard.ps1", fake_repo / "scripts" / "launch_dashboard.ps1")
    (fake_repo / "dashboard" / "next.config.ts").write_text("export default {};\n", encoding="utf-8")
    # Put an intentionally failing npm build script in an isolated temp repo
    (fake_repo / "dashboard" / "package.json").write_text(
        json.dumps({"name": "fake", "scripts": {"build": "node -e \"process.exit(2)\""}}),
        encoding="utf-8",
    )
    proc = subprocess.run(
        [
            "powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
            "-File", str(fake_repo / "scripts" / "launch_dashboard.ps1"),
            "-NoBrowser", "-Rebuild", "-RootOverride", str(fake_repo),
        ],
        capture_output=True, text=True,
    )
    assert proc.returncode != 0
    assert "Dashboard production build failed" in proc.stderr or "failed" in (proc.stdout + proc.stderr).lower()
    assert "AICHD_DASHBOARD_URL=" not in proc.stdout
