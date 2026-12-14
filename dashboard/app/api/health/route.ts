import { createHash } from "crypto";
import fs from "fs";
import path from "path";
import { NextResponse } from "next/server";
import { resolveWorkingPythonInterpreter, runPythonModule } from "@/lib/python-runner";
import { isPublicDemoMode } from "@/lib/design-review";

export const dynamic = "force-dynamic";

async function checkTools(rootDir: string, backendDir: string) {
  const py = await resolveWorkingPythonInterpreter(rootDir);
  const { stdout } = await runPythonModule(
    py, ["scripts/verify_deployment_readiness.py"], backendDir, 60_000
  );
  return JSON.parse(stdout) as Record<string, unknown> & {ready: boolean};
}

// Collapse concurrent public probes into one Python process per worker.
let probe: ReturnType<typeof checkTools> | undefined;
let validUntil = 0;
function publicProbe(rootDir: string, backendDir: string) {
  if (!probe || Date.now() >= validUntil) {
    validUntil = Infinity;
    probe = checkTools(rootDir, backendDir).then(result => {
      validUntil = Date.now() + (result.ready ? 30_000 : 0);
      return result;
    }).catch(error => {
      validUntil = 0;
      throw error;
    });
  }
  return probe;
}

export async function GET(req: Request) {
  const url = new URL(req.url);
  const deep = url.searchParams.get("deep") === "1" || url.searchParams.get("deep") === "true";

  const rootDir = path.join(process.cwd(), "..");
  const backendDir = path.join(rootDir, "rtl_gate_estimator");
  const manifestPath = path.join(backendDir, "results", "manifest.json");
  const modelPath = path.join(backendDir, "models", "model.pkl");

  if (!fs.existsSync(manifestPath) || !fs.existsSync(modelPath)) {
    return NextResponse.json(
      { ok: false, error: "Manifest or model bundle is missing." },
      { status: 503 }
    );
  }

  let manifest: { run_id?: string; model?: { sha256?: string; num_features?: number } };
  try {
    manifest = JSON.parse(fs.readFileSync(manifestPath, "utf-8"));
  } catch {
    return NextResponse.json({ ok: false, error: "Manifest JSON is unreadable." }, { status: 503 });
  }

  const actualSha = createHash("sha256").update(fs.readFileSync(modelPath)).digest("hex");
  if (actualSha !== manifest.model?.sha256) {
    return NextResponse.json(
      { ok: false, error: "Model bundle SHA-256 does not match manifest.json." },
      { status: 503 }
    );
  }

  const buildIdPath = path.join(process.cwd(), ".next", "BUILD_ID");
  const buildId = fs.existsSync(buildIdPath) ? fs.readFileSync(buildIdPath, "utf-8").trim() : null;
  const workspaceNorm = path.resolve(rootDir).replace(/\\/g, "/").replace(/\/+$/, "").toLowerCase();
  const workspaceId = createHash("sha256").update(workspaceNorm).digest("hex").slice(0, 16);

  if (!deep) {
    return NextResponse.json({
      ok: true,
      app: "aichd-circuit-canvas",
      product: "FPGA Build Review",
      commit: process.env.RENDER_GIT_COMMIT ?? null,
      workspaceId,
      mode: "lightweight",
      runId: manifest.run_id,
      modelSha256: actualSha,
      numFeatures: manifest.model?.num_features,
      buildId,
    });
  }

  try {
    const readiness = await (isPublicDemoMode() ? publicProbe : checkTools)(rootDir, backendDir);
    return NextResponse.json({
      ok: Boolean(readiness.ready),
      mode: "deep",
      ...readiness,
    }, { status: readiness.ready ? 200 : 503 });
  } catch {
    return NextResponse.json(
      {
        ok: false,
        mode: "deep",
        error: "Deep readiness check failed.",
      },
      { status: 503 }
    );
  }
}
