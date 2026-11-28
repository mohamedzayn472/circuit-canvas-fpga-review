import fs from "fs";
import path from "path";
import os from "os";
import { NextResponse } from "next/server";
import { isPublicDemoMode, parseDesignReviewJson } from "@/lib/design-review";
import { resolveWorkingPythonInterpreter, runPythonModule } from "@/lib/python-runner";

export const dynamic = "force-dynamic";

function resolveRepoRelativePath(repoRoot: string, rawPath: string): { ok: true; fullPath: string } | { ok: false; error: string } {
  const trimmed = rawPath.trim();
  if (!trimmed) {
    return { ok: false, error: "Build or config path must be non-empty." };
  }
  const candidate = path.isAbsolute(trimmed) ? path.resolve(trimmed) : path.resolve(repoRoot, trimmed);
  const normalizedRoot = repoRoot.toLowerCase();
  const normalizedCandidate = candidate.toLowerCase();
  const insideRepo =
    normalizedCandidate === normalizedRoot || normalizedCandidate.startsWith(normalizedRoot + path.sep);
  if (!insideRepo && process.env.AICHD_ALLOW_EXTERNAL_REVIEW_PATHS !== "1") {
    return {
      ok: false,
      error: "Path must stay inside the workspace root (or set AICHD_ALLOW_EXTERNAL_REVIEW_PATHS=1 on your local workstation).",
    };
  }
  if (!fs.existsSync(candidate)) {
    return { ok: false, error: `Path does not exist inside workspace: ${trimmed}` };
  }
  return { ok: true, fullPath: candidate };
}

export async function POST(req: Request) {
  let body: Record<string, unknown>;
  try {
    const parsed = await req.json();
    if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) {
      return NextResponse.json({ ok: false, error: "Request body must be a JSON object." }, { status: 400 });
    }
    body = parsed as Record<string, unknown>;
  } catch {
    return NextResponse.json({ ok: false, error: "Malformed JSON request body." }, { status: 400 });
  }

  if (body.mode === "validate_review") {
    const validated = parseDesignReviewJson(body.reviewJson);
    if (!validated.ok) {
      return NextResponse.json({ ok: false, error: validated.error }, { status: 400 });
    }
    return NextResponse.json({ ok: true, review: validated.review });
  }

  if (body.mode === "compare_dirs") {
    if (isPublicDemoMode()) {
      return NextResponse.json(
        {
          ok: false,
          code: "PUBLIC_DEMO_LOCAL_COMPARE_DISABLED",
          error:
            "Server-side filesystem directory comparison is disabled in public demo mode. Import a review.json bundle or run rtl-review locally.",
        },
        { status: 403 }
      );
    }
    const repoRoot = path.resolve(process.cwd(), "..");
    const backendDir = path.join(repoRoot, "rtl_gate_estimator");
    const baseRes = resolveRepoRelativePath(repoRoot, String(body.baseDir ?? ""));
    const candRes = resolveRepoRelativePath(repoRoot, String(body.candidateDir ?? ""));
    const cfgRes = resolveRepoRelativePath(repoRoot, String(body.configPath ?? ""));

    if (!baseRes.ok) return NextResponse.json({ ok: false, error: `Base: ${baseRes.error}` }, { status: 400 });
    if (!candRes.ok) return NextResponse.json({ ok: false, error: `Candidate: ${candRes.error}` }, { status: 400 });
    if (!cfgRes.ok) return NextResponse.json({ ok: false, error: `Config: ${cfgRes.error}` }, { status: 400 });

    const tmpOut = fs.mkdtempSync(path.join(os.tmpdir(), "aichd-review-"));
    try {
      const py = await resolveWorkingPythonInterpreter(repoRoot);
      const args = [
        "scripts/rtl_review.py",
        "compare",
        "--base",
        baseRes.fullPath,
        "--candidate",
        candRes.fullPath,
        "--config",
        cfgRes.fullPath,
        "--out",
        tmpOut,
        "--report-only",
      ];
      if (typeof body.topModule === "string" && body.topModule.trim()) {
        args.push("--top", body.topModule.trim());
      }
      await runPythonModule(py, args, backendDir, 30_000);
      const reviewPath = path.join(tmpOut, "review.json");
      const rawJson = fs.readFileSync(reviewPath, "utf-8");
      const validated = parseDesignReviewJson(rawJson);
      if (!validated.ok) {
        return NextResponse.json({ ok: false, error: validated.error }, { status: 500 });
      }
      const markdown = fs.readFileSync(path.join(tmpOut, "summary.md"), "utf-8");
      const html = fs.readFileSync(path.join(tmpOut, "report.html"), "utf-8");
      return NextResponse.json({
        ok: true,
        review: validated.review,
        markdown,
        html,
      });
    } catch (err) {
      return NextResponse.json(
        {
          ok: false,
          error: err instanceof Error ? err.message : "Failed to run local FPGA revision comparison.",
        },
        { status: 500 }
      );
    } finally {
      try {
        fs.rmSync(tmpOut, { recursive: true, force: true });
      } catch {
        // Ignore cleanup failure
      }
    }
  }

  return NextResponse.json(
    { ok: false, error: "Unsupported mode. Expected 'validate_review' or 'compare_dirs'." },
    { status: 400 }
  );
}
