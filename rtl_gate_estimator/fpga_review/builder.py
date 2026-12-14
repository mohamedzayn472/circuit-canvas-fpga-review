"""Reproducible native Yosys (synth_ecp5) + nextpnr-ecp5 + ecppack build runner."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from .schema import (
    canonical_part_to_device_flag,
    parse_ecp5_part_descriptor,
    sanitize_path_text,
)


def _oss_cad_env(temp_dir: Optional[Path] = None) -> Dict[str, str]:
    env = os.environ.copy()
    oss_bin = Path.home() / "oss-cad-suite" / "bin"
    oss_lib = Path.home() / "oss-cad-suite" / "lib"
    prefix_parts = [str(p) for p in (oss_bin, oss_lib) if p.exists()]
    if prefix_parts:
        env["PATH"] = os.pathsep.join(prefix_parts + [env.get("PATH", "")])
    if temp_dir is not None:
        temp_str = str(temp_dir)
        env["TMP"] = temp_str
        env["TEMP"] = temp_str
    return env


def run_iverilog_simulation(
    *,
    verilog_files: List[str | Path],
    work_dir: str | Path,
    vvp_filename: str = "sim.vvp",
    top_module: Optional[str] = None,
    timeout: int = 60,
) -> Dict[str, Any]:
    """Compile RTL + testbench freshly into work_dir and execute with vvp using complete OSS CAD env."""
    work = Path(work_dir).resolve()
    work.mkdir(parents=True, exist_ok=True)
    tmp_dir = work / "_ivl_tmp"
    tmp_dir.mkdir(parents=True, exist_ok=True)

    iverilog_bin = resolve_fpga_tool("iverilog", "AICHD_IVERILOG_BIN")
    vvp_bin = resolve_fpga_tool("vvp", "AICHD_VVP_BIN")
    if not iverilog_bin or not vvp_bin:
        raise FileNotFoundError("Icarus Verilog (iverilog / vvp) not found in PATH or oss-cad-suite.")

    src_paths = [Path(p).resolve() for p in verilog_files]
    for sp in src_paths:
        if not sp.exists():
            raise FileNotFoundError(f"Verilog source not found: {sp}")

    env = _oss_cad_env(temp_dir=tmp_dir)
    ver_proc = subprocess.run(
        [iverilog_bin, "-V"], capture_output=True, text=True, env=env,
        shell=False, input="", timeout=timeout,
    )
    iverilog_version = (ver_proc.stdout or ver_proc.stderr or "").strip().splitlines()[0] if (ver_proc.stdout or ver_proc.stderr) else "unknown"

    vvp_out = work / vvp_filename
    compile_cmd = [iverilog_bin, "-g2012"]
    if top_module:
        compile_cmd.extend(["-s", top_module])
    compile_cmd.extend(["-o", str(vvp_out), *[str(sp) for sp in src_paths]])

    c_proc = subprocess.run(
        compile_cmd,
        # Compile from files only. Give Windows Icarus a real pipe at EOF
        # instead of inheriting a test runner's redirected stdin.
        input="",
        cwd=work,
        capture_output=True,
        text=True,
        env=env,
        timeout=timeout,
        shell=False,
    )
    if c_proc.returncode != 0:
        return {
            "ok": False,
            "stage": "compile",
            "iverilog_version": iverilog_version,
            "compile_cmd": compile_cmd,
            "compile_rc": c_proc.returncode,
            "run_cmd": None,
            "run_rc": None,
            "stdout": c_proc.stdout,
            "stderr": c_proc.stderr,
            "vvp_path": None,
        }

    run_cmd = [vvp_bin, str(vvp_out)]
    r_proc = subprocess.run(
        run_cmd,
        cwd=work,
        capture_output=True,
        text=True,
        env=env,
        timeout=timeout,
        shell=False,
    )
    return {
        "ok": r_proc.returncode == 0,
        "stage": "complete" if r_proc.returncode == 0 else "simulate",
        "iverilog_version": iverilog_version,
        "compile_cmd": compile_cmd,
        "compile_rc": c_proc.returncode,
        "run_cmd": run_cmd,
        "run_rc": r_proc.returncode,
        "stdout": r_proc.stdout,
        "stderr": r_proc.stderr,
        "vvp_path": str(vvp_out),
    }


def resolve_fpga_tool(name: str, env_override: Optional[str] = None) -> Optional[str]:
    if env_override and os.environ.get(env_override, "").strip():
        cand = Path(os.environ[env_override].strip())
        return str(cand) if cand.exists() else None
    exe = f"{name}.exe" if os.name == "nt" else name
    oss_cand = Path.home() / "oss-cad-suite" / "bin" / exe
    if oss_cand.exists():
        return str(oss_cand)
    return shutil.which(name)


def _get_git_meta(input_paths: List[Path]) -> Dict[str, Any]:
    """Capture full commit SHA and cleanliness strictly from the source checkout containing input_paths."""
    def _run(args: List[str], cwd: Path) -> Optional[str]:
        try:
            res = subprocess.run(args, cwd=cwd, capture_output=True, text=True, timeout=5, shell=False)
            return res.stdout.strip() if res.returncode == 0 else None
        except Exception:
            return None

    anchor = input_paths[0].parent
    repo_root_raw = _run(["git", "rev-parse", "--show-toplevel"], anchor)
    if not repo_root_raw:
        return {"git_commit_sha": None, "git_branch": None, "git_dirty_inputs": None, "in_git_repo": False}

    repo_root = Path(repo_root_raw).resolve()
    # Ensure every RTL/LPF input actually lives inside that same git checkout
    for p in input_paths:
        try:
            p.resolve().relative_to(repo_root)
        except ValueError:
            return {"git_commit_sha": None, "git_branch": None, "git_dirty_inputs": None, "in_git_repo": False}

    commit_sha = _run(["git", "rev-parse", "--verify", "HEAD"], repo_root)
    branch = _run(["git", "rev-parse", "--abbrev-ref", "HEAD"], repo_root)

    rel_args = [p.resolve().relative_to(repo_root).as_posix() for p in input_paths]
    tracked = _run(["git", "--literal-pathspecs", "ls-files", "--error-unmatch", "--", *rel_args], repo_root)
    dirty_out = _run(
        ["git", "--literal-pathspecs", "status", "--porcelain", "--untracked-files=all", "--", *rel_args],
        repo_root,
    )
    dirty_inputs = None
    if dirty_out:
        dirty_inputs = True
    elif tracked and dirty_out == "":
        dirty_inputs = False
    return {
        "git_commit_sha": commit_sha,
        "git_branch": branch,
        "git_dirty_inputs": dirty_inputs,
        "in_git_repo": True,
    }


def run_ecp5_build(
    *,
    rtl_files: List[str | Path],
    top_module: str,
    lpf_file: Optional[str | Path],
    out_dir: str | Path,
    device_part: str = "LFE5U-25F-6BG381C",
    package: Optional[str] = None,
    speed_grade: Optional[str] = None,
    parameters: Optional[Dict[str, Any]] = None,
    defines: Optional[List[str]] = None,
    seed: int = 1,
    revision: Optional[str] = None,
    target_id: Optional[str] = None,
    build_spec_sha256: Optional[str] = None,
    allow_unconstrained_io: bool = True,
    pack_bitstream: bool = True,
    stop_after_synth: bool = False,
    stage_timeout: Optional[int] = None,
    source_snapshot: bool = False,
    prepared_rtlil: Optional[Path] = None,
    frequency_mhz: Optional[float] = None,
    out_of_context: bool = False,
) -> Dict[str, Any]:
    """Run Yosys + nextpnr-ecp5 + ecppack into out_dir and write build_meta.json."""
    out = Path(out_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    rtl_paths = [Path(f).resolve() for f in rtl_files]
    for rp in rtl_paths:
        if not rp.exists():
            raise FileNotFoundError(f"RTL file not found: {rp}")

    lpf_src = Path(lpf_file).resolve() if lpf_file else None
    if lpf_src and not lpf_src.exists():
        raise FileNotFoundError(f"LPF constraints file not found: {lpf_src}")

    env = _oss_cad_env()
    if source_snapshot:
        # ABC cannot reliably parse special characters in Windows' system temp path.
        # Each local build already owns its cwd, including its scratch files.
        env.update(TMP=".", TEMP=".", TMPDIR=".")
    yosys_bin = resolve_fpga_tool("yosys", "AICHD_YOSYS_BIN")
    nextpnr_bin = resolve_fpga_tool("nextpnr-ecp5", "AICHD_NEXTPNR_ECP5_BIN")
    ecppack_bin = resolve_fpga_tool("ecppack", "AICHD_ECPPACK_BIN")
    if not yosys_bin:
        raise FileNotFoundError("yosys binary not found in PATH or oss-cad-suite.")

    desc = parse_ecp5_part_descriptor(device_part)
    dev_flag = canonical_part_to_device_flag(desc["base_device"])
    if not dev_flag:
        raise ValueError(f"Unsupported ECP5 device part: {device_part}")
    eff_pkg = str(package or desc.get("package") or "CABGA381").upper()
    eff_spd = str(speed_grade or desc.get("speed_grade") or "6")

    # Compute source digest across sorted RTL inputs
    src_hasher = hashlib.sha256()
    for rp in sorted(rtl_paths, key=lambda p: p.name):
        src_hasher.update(rp.name.encode("utf-8"))
        src_hasher.update(rp.read_bytes())
    source_digest = src_hasher.hexdigest()

    # Copy LPF locally so build directory is self-contained for portable comparisons
    local_lpf: Optional[Path] = None
    lpf_sha = None
    if lpf_src:
        local_lpf = out / lpf_src.name
        shutil.copy2(lpf_src, local_lpf)
        lpf_sha = hashlib.sha256(local_lpf.read_bytes()).hexdigest()

    tracked_inputs = [*rtl_paths, *([lpf_src] if lpf_src else [])]
    # A browser snapshot has no verified connection to the checkout hosting the app.
    git_info = ({"git_commit_sha": None, "git_branch": None, "git_dirty_inputs": None}
                if source_snapshot else _get_git_meta(tracked_inputs))
    git_commit_sha = git_info["git_commit_sha"]
    revision_label = revision or git_commit_sha or f"src-{source_digest[:12]}"
    eff_rev = git_commit_sha or revision_label

    synth_json = out / "synth.json"
    stat_hier = out / "yosys_stat_hier.json"
    stat_flat = out / "yosys_stat_flat.json"
    yosys_log = out / "yosys.log"
    pnr_report = out / "nextpnr_report.json"
    pnr_log = out / "nextpnr.log"
    cfg_file = out / f"{top_module}.config"
    bit_file = out / f"{top_module}.bit"

    yosys_ver_res = subprocess.run([yosys_bin, "-V"], capture_output=True, text=True, env=env, shell=False, timeout=stage_timeout)
    yosys_version = yosys_ver_res.stdout.strip().splitlines()[0] if yosys_ver_res.stdout else "unknown"
    nextpnr_version = "unknown"
    if nextpnr_bin:
        nv = subprocess.run([nextpnr_bin, "--version"], capture_output=True, text=True, env=env, shell=False, timeout=stage_timeout)
        nv_txt = (nv.stdout or nv.stderr or "").strip()
        nextpnr_version = nv_txt.splitlines()[0] if nv_txt else "unknown"
    ecppack_version = "unavailable"
    if pack_bitstream and ecppack_bin:
        ev = subprocess.run([ecppack_bin, "--version"], capture_output=True, text=True, env=env, shell=False)
        ev_txt = (ev.stdout or ev.stderr or "").strip()
        ecppack_version = ev_txt.splitlines()[0] if ev_txt else "unknown"

    start_time = time.perf_counter()
    meta: Dict[str, Any] = {
        "schema_version": "1.0",
        "target_id": target_id,
        "build_spec_sha256": build_spec_sha256,
        "revision": eff_rev,
        "git_commit_sha": git_commit_sha,
        "revision_label": revision_label,
        "git_dirty_inputs": git_info["git_dirty_inputs"],
        "git_branch": git_info["git_branch"],
        "top_module": top_module,
        "parameters": parameters or {},
        "defines": defines or [],
        "source_digest": source_digest,
        "source_files": [sanitize_path_text(p.name) for p in rtl_paths],
        "constraints_sha256": lpf_sha,
        "device_part": device_part,
        "package": eff_pkg,
        "speed_grade": eff_spd,
        "flow_strategy": "yosys synth_ecp5 + nextpnr-ecp5 --timing-allow-fail",
        "yosys_version": yosys_version,
        "nextpnr_version": nextpnr_version,
        "ecppack_version": ecppack_version,
        "seed": int(seed),
        "timing_allow_fail": True,
        "build_completed": False,
        "failed_stage": None,
        "bitstream_generated": False,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
    }

    # Build Yosys script cleanly (separate clean design load for -noflatten stats vs flattened nextpnr JSON)
    def _q(p: Path) -> str:
        if source_snapshot:
            return Path(os.path.relpath(p, out)).as_posix()
        return p.resolve().as_posix().replace('"', '\\"')

    def_flags = " ".join(f"-D{d}" for d in (defines or []))
    read_cmds = "; ".join(f'read_verilog -sv {def_flags} "{_q(rp)}"' for rp in rtl_paths)
    chparam_parts = []
    for k, v in (parameters or {}).items():
        if isinstance(v, bool):
            chparam_parts.append(f"-set {k} {1 if v else 0}")
        elif isinstance(v, int):
            chparam_parts.append(f"-set {k} {v}")
        else:
            chparam_parts.append(f'-set {k} "{v}"')
    chparam_cmd = f"chparam {' '.join(chparam_parts)} {top_module}; " if chparam_parts else ""

    if prepared_rtlil:
        # The local project front end has already resolved sources and parameters.
        read_cmds = f'read_rtlil "{_q(prepared_rtlil)}"'
        chparam_cmd = ""
    yosys_script = (
        f"{read_cmds}; "
        f"{chparam_cmd}"
        f"hierarchy -check -top {top_module}; "
        f"design -save raw_rtl; "
        f'synth_ecp5 -noflatten -top {top_module}; '
        f'tee -q -o {stat_hier.name} stat -json; '
        f"design -load raw_rtl; "
        f'synth_ecp5 -top {top_module} -json "{_q(synth_json)}"; '
        f'tee -q -o {stat_flat.name} stat -json'
    )

    y_proc = subprocess.run(
        [yosys_bin, "-p", yosys_script],
        input="",
        timeout=stage_timeout,
        cwd=out,
        capture_output=True,
        text=True,
        env=env,
        shell=False,
    )
    yosys_log.write_text((y_proc.stdout or "") + "\n" + (y_proc.stderr or ""), encoding="utf-8")
    if y_proc.returncode != 0 or not synth_json.exists():
        meta["failed_stage"] = "synthesis"
        meta["elapsed_seconds"] = round(time.perf_counter() - start_time, 3)
        (out / "build_meta.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
        return meta

    if stop_after_synth or not nextpnr_bin:
        meta["elapsed_seconds"] = round(time.perf_counter() - start_time, 3)
        (out / "build_meta.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
        return meta

    npnr_cmd = [
        nextpnr_bin,
        dev_flag,
        "--package",
        eff_pkg,
        "--speed",
        eff_spd,
        "--json",
        str(synth_json),
        "--textcfg",
        str(cfg_file),
        "--report",
        str(pnr_report),
        "--seed",
        str(int(seed)),
        "--timing-allow-fail",
    ]
    if frequency_mhz is not None:
        npnr_cmd.extend(["--freq", str(float(frequency_mhz))])
    if out_of_context:
        # nextpnr rejects --textcfg when the design has no physical IO.
        idx = npnr_cmd.index("--textcfg")
        npnr_cmd[idx:idx+2] = ["--write", str(out / "block_routed.json")]
        npnr_cmd.append("--out-of-context")
        meta["flow_strategy"] += " --out-of-context"
    if local_lpf:
        npnr_cmd.extend(["--lpf", str(local_lpf)])
        if allow_unconstrained_io:
            npnr_cmd.append("--lpf-allow-unconstrained")

    p_proc = subprocess.run(
        npnr_cmd,
        input="",
        timeout=stage_timeout,
        cwd=out,
        capture_output=True,
        text=True,
        env=env,
        shell=False,
    )
    pnr_log.write_text((p_proc.stdout or "") + "\n" + (p_proc.stderr or ""), encoding="utf-8")
    if p_proc.returncode != 0 or not pnr_report.exists():
        meta["failed_stage"] = "place_and_route"
        meta["elapsed_seconds"] = round(time.perf_counter() - start_time, 3)
        (out / "build_meta.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
        return meta

    meta["build_completed"] = True

    if pack_bitstream and ecppack_bin and cfg_file.exists():
        b_proc = subprocess.run(
            [ecppack_bin, "--compress", str(cfg_file), str(bit_file)],
            cwd=out,
            capture_output=True,
            text=True,
            env=env,
            shell=False,
        )
        if b_proc.returncode == 0 and bit_file.exists():
            meta["bitstream_generated"] = True

    meta["elapsed_seconds"] = round(time.perf_counter() - start_time, 3)
    (out / "build_meta.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    return meta
