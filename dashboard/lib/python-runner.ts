import { execFile } from "child_process";
import fs from "fs";
import path from "path";
import util from "util";

const execFilePromise = util.promisify(execFile);

let cachedPythonExecutable: string | null = null;

export type ExecFileFn = typeof execFilePromise;

const PROBE_CODE = "import numpy, pandas, sklearn, shap, yaml; print('AICHD_PY_READY')";

export function getPythonCandidates(rootDir: string): string[] {
  const candidates: string[] = [];
  if (process.env.AICHD_PYTHON_BIN && process.env.AICHD_PYTHON_BIN.trim()) {
    candidates.push(process.env.AICHD_PYTHON_BIN.trim());
  }
  candidates.push(
    path.join(rootDir, ".venv", "Scripts", "python.exe"),
    path.join(rootDir, ".venv", "portable", "python.exe"),
    path.join(rootDir, ".venv", "bin", "python"),
    path.join(rootDir, "venv", "Scripts", "python.exe"),
    path.join(rootDir, "venv", "bin", "python"),
    path.join(rootDir, "rtl_gate_estimator", ".venv", "Scripts", "python.exe"),
    path.join(rootDir, "rtl_gate_estimator", ".venv", "bin", "python"),
    "/opt/venv/bin/python",
    "python3",
    "python",
  );
  return candidates;
}

export async function probePythonExecutable(
  executable: string,
  execFn: ExecFileFn = execFilePromise,
): Promise<boolean> {
  if (path.isAbsolute(executable) && !fs.existsSync(executable)) {
    return false;
  }
  try {
    const { stdout } = await execFn(executable, ["-c", PROBE_CODE], {
      timeout: 12_000,
      windowsHide: true,
      maxBuffer: 1024 * 1024,
    });
    return stdout.includes("AICHD_PY_READY");
  } catch {
    return false;
  }
}

export async function resolveWorkingPythonInterpreter(
  rootDir: string,
  execFn: ExecFileFn = execFilePromise,
  forceRefresh = false,
): Promise<string> {
  if (!forceRefresh && cachedPythonExecutable) {
    if (!path.isAbsolute(cachedPythonExecutable) || fs.existsSync(cachedPythonExecutable)) {
      return cachedPythonExecutable;
    }
    cachedPythonExecutable = null;
  }

  for (const candidate of getPythonCandidates(rootDir)) {
    if (await probePythonExecutable(candidate, execFn)) {
      cachedPythonExecutable = candidate;
      return candidate;
    }
  }

  throw new Error(
    "No working Python runtime with numpy, pandas, scikit-learn, shap, and pyyaml was found."
  );
}

export async function runPythonModule(
  pythonExecutable: string,
  args: string[],
  cwd: string,
  timeoutMs = 120_000,
  execFn: ExecFileFn = execFilePromise,
): Promise<{ stdout: string; stderr: string }> {
  return execFn(pythonExecutable, args, {
    cwd,
    timeout: timeoutMs,
    windowsHide: true,
    maxBuffer: 10 * 1024 * 1024,
  });
}

export function resetCachedPythonInterpreter() {
  cachedPythonExecutable = null;
}

// The FPGA workflow needs PyYAML but does not depend on the estimator's ML stack.
export async function resolveReviewPython(rootDir: string): Promise<string> {
  for (const executable of getPythonCandidates(rootDir)) {
    if (path.isAbsolute(executable) && !fs.existsSync(executable)) continue;
    try {
      const { stdout } = await execFilePromise(executable, ["-c", "import yaml; print('FPGA_READY')"], {
        windowsHide: true, timeout: 5000,
      });
      if (stdout.includes("FPGA_READY")) return executable;
    } catch { /* Try the next installed interpreter. */ }
  }
  throw new Error("FPGA review requires a Python interpreter with PyYAML. Set AICHD_PYTHON_BIN.");
}
