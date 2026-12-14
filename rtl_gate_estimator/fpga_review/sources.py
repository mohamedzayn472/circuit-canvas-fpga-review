"""Elaborate trusted local project snapshots. No source paths become shell arguments."""
import hashlib
import json
import posixpath
import re
import subprocess
from pathlib import Path

from .builder import _oss_cad_env, resolve_fpga_tool

IDENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,127}")
RTL = {".v", ".sv"}
HEADERS = {".vh", ".svh", ".inc"}
MEMORY = {".hex", ".mem", ".bin", ".dat", ".mif", ".txt"}
# Match comments and strings first so examples in comments do not affect file resolution.
TOKENS = re.compile(
    r'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\])*"|'
    r'(?P<directive>\x60\s*include\b|\$readmem[hb]\s*\(|\$(?:fopen|fread|writemem[hb])\s*\()'
    r'\s*(?P<path>"[^"\r\n]*")?', re.S
)


def _valid_name(name):
    if not isinstance(name, str) or len(name) > 240:
        return False
    return all(re.fullmatch(r"[a-zA-Z0-9_.-][a-zA-Z0-9_. -]{0,119}", part)
               and not part.endswith((" ", "."))
               and not re.fullmatch(r"con|aux|prn|nul|com\d|lpt\d", part.split(".")[0], re.I)
               for part in name.split("/"))


def project_files(files, side):
    if not isinstance(files, list) or not 1 <= len(files) <= 256:
        raise ValueError(f"Select 1 to 256 files for {side}.")
    aliases, contents, seen = {}, {}, set()
    size = 0
    for item in files:
        if not isinstance(item, dict):
            raise ValueError(f"Invalid {side} file.")
        name, code = item.get("name"), item.get("code")
        if not _valid_name(name) or Path(name).suffix.lower() not in RTL | HEADERS | MEMORY:
            raise ValueError(f"Invalid filename in {side}. Use relative RTL, header or memory filenames.")
        if name.lower() in seen:
            raise ValueError(f"Duplicate filename in {side}: {name}")
        seen.add(name.lower())
        if not isinstance(code, str) or "\0" in code or "\ufffd" in code:
            raise ValueError(f"{side}/{name} must be UTF-8 text.")
        size += len(code.encode("utf-8"))
        if size > 8 * 1024 * 1024:
            raise ValueError(f"{side} exceeds 8 MiB.")
        aliases[name] = f"file{len(aliases):03d}{Path(name).suffix.lower()}"
        contents[name] = code.removeprefix("\ufeff")

    referenced = set()
    def rewrite(match):
        directive = match["directive"]
        if not directive:
            return match[0]
        if not match["path"] or not directive.startswith(("\x60", "$readmem")):
            raise ValueError(f"{side}/{name}: only literal includes and memory reads from selected files are supported.")
        path = match["path"][1:-1]
        if not path or path.startswith("/") or "\\" in path or ":" in path:
            raise ValueError(f"{side}/{name}: use project-relative file references.")
        local = posixpath.normpath(posixpath.join(posixpath.dirname(name), path))
        root = posixpath.normpath(path)
        ref = local if local in aliases else root
        if ref not in aliases and "/" not in path:
            candidates = [k for k in aliases if posixpath.basename(k) == path]
            if len(candidates) == 1:
                ref = candidates[0]
        if ref not in aliases:
            raise ValueError(f"{side}/{name}: missing or ambiguous dependency '{path}'. Select it with the project.")
        if directive.startswith("\x60"):
            if Path(ref).suffix.lower() not in RTL | HEADERS:
                raise ValueError(f"{side}/{name}: expected an RTL header.")
            referenced.add(ref)
        elif Path(ref).suffix.lower() not in MEMORY:
            raise ValueError(f"{side}/{name}: select a text memory image.")
        return directive + ' "' + aliases[ref] + '"'

    rewritten = {}
    for name, text in contents.items():
        rewritten[aliases[name]] = (TOKENS.sub(rewrite, text)
                                    if Path(name).suffix.lower() not in MEMORY else text)
    units = [k for k in aliases if k not in referenced and Path(k).suffix.lower() in RTL]
    if not units or not any(contents[k].strip() for k in units):
        raise ValueError(f"{side}: select at least one nonempty .v or .sv compilation unit.")
    # Compile packages before consumers. Preserve user order within each group.
    units.sort(key=lambda k: not re.search(r"(?m)^\s*package\s+\w+", contents[k]))
    return aliases, rewritten, [aliases[k] for k in units]


def _run(folder, commands, frontend):
    script = folder / "elaborate.ys"
    script.write_text("\n".join(commands) + "\n", encoding="utf-8")
    yosys = resolve_fpga_tool("yosys", "AICHD_YOSYS_BIN")
    if not yosys:
        raise ValueError("Missing Yosys. Install OSS CAD Suite or set AICHD_YOSYS_BIN.")
    args = [yosys] + (["-m", "slang"] if frontend == "slang" else [])
    result = subprocess.run([*args, "-s", script.name], cwd=folder, env=_oss_cad_env(),
                            capture_output=True, input="", text=True, encoding="utf-8",
                            errors="replace", timeout=60, shell=False)
    if result.returncode:
        lines = (result.stderr + "\n" + result.stdout).splitlines()
        errors = [s for s in lines if re.search(r"error|syntax|not found|unknown module", s, re.I)]
        raise ValueError(" ".join((errors or lines[-4:])[:4])[:1200])
    return json.loads((folder / "logic.json").read_text(encoding="utf-8"))["modules"]


def _elaborate(folder, units, frontend, top, params, defines):
    defs = " ".join(f"-D{k}={v}" for k, v in defines.items())
    if frontend == "slang":
        opts = " ".join(f"-G {k}={v}" for k, v in params.items())
        cmd = f"read_slang --single-unit {defs} {opts} " + (f"--top {top} " if top else "") + " ".join(units)
        read = [cmd]
    else:
        read = [f"read_verilog -sv {defs} " + " ".join(units)]
    if not top:
        modules = _run(folder, [*read, "proc", "write_json logic.json"], frontend)
        instantiated = {cell["type"] for mod in modules.values() for cell in mod["cells"].values()}
        roots = [key for key, mod in modules.items() if key not in instantiated
                 and not key.startswith("$") and "blackbox" not in mod["attributes"]]
        if len(roots) != 1:
            raise ValueError("Choose a top module explicitly. Candidates: " + (", ".join(roots[:20]) or "none"))
        top = roots[0]
        if not IDENT.fullmatch(top):
            raise ValueError("Top must use a simple RTL identifier.")
        if frontend == "slang":
            read = [cmd.replace("read_slang ", f"read_slang --top {top} ", 1)]
    if frontend == "yosys" and params:
        read.append("chparam " + " ".join(f"-set {k} {v}" for k,v in params.items()) + " " + top)
    modules = _run(folder, [*read, f"hierarchy -check -top {top}", "proc", "opt_clean",
                            "check -assert", "write_rtlil design.il", "write_json logic.json"], frontend)
    if top not in modules or any("blackbox" in m["attributes"] for m in modules.values()):
        raise ValueError("A required module is missing or a black box. Include its synthesizable definition.")
    if not any(p["direction"] in ("output", "inout") for p in modules[top]["ports"].values()):
        raise ValueError(f"{top} has no observable outputs. Select the synthesizable design, not its testbench.")
    return top, modules


def prepare(data, side, work):
    folder = work / (side + "_src")
    folder.mkdir()
    aliases, rewritten, units = project_files(data[side], side)
    for filename, text in rewritten.items():
        (folder / filename).write_bytes(text.encode("utf-8"))
    backend = data.get("frontend", "auto")
    # A .v to .sv rename should not silently change the comparison frontend.
    sides = ("candidate",) if data.get("mode") == "single" else ("base", "candidate")
    use_sv = any(f["name"].lower().endswith((".sv", ".svh")) for s in sides for f in data[s])
    order = ["slang", "yosys"] if use_sv else ["yosys", "slang"]
    failures = []
    modules = None
    for frontend in order if backend == "auto" else [backend]:
        try:
            top, modules = _elaborate(folder, units, frontend, data.get("top", ""),
                                      data.get(side+"Parameters", {}), data.get("defines", {}))
            break
        except ValueError as exc:
            diagnostic = str(exc)
            for name, alias in aliases.items():
                diagnostic = diagnostic.replace(alias, name)
            failures.append(f"{frontend}: {diagnostic}")
            if diagnostic.startswith("Choose a top") or "no observable outputs" in diagnostic:
                break
    if modules is None:
        raise ValueError(f"{side} synthesis: " + " | ".join(failures))
    assert top
    cells = [c["type"] for mod in modules.values() for c in mod["cells"].values()]
    sequential = any(re.search(r"dff|latch|^\$(?:ff|sr|memwr)|^TRELLIS_FF", c, re.I)
                     and c not in modules for c in cells)
    digest = hashlib.sha256(json.dumps(data[side], sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    return dict(top=top, files=[folder / k for k in units], prepared=folder/"design.il",
                frontend=frontend, sequential=sequential, digest=digest, aliases=aliases)
