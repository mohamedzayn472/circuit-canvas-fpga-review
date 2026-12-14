import fs from "node:fs/promises";
import path from "node:path";
import { isPublicDemoMode, parseDesignReviewJson } from "@/lib/design-review";
import { resolveReviewPython, runPythonModule } from "@/lib/python-runner";

export const dynamic = "force-dynamic";
const maxBytes = 24 * 1024 * 1024;
let busy = false;

function error(message: string, status: number) {
  return Response.json({ok:false, error:message}, {status});
}

async function readInput(request: Request) {
  if (Number(request.headers.get("content-length")) > maxBytes) return null;
  const reader = request.body?.getReader();
  if (!reader) return null;
  const chunks: Uint8Array[] = [];
  let total = 0;
  try {
    while (true) {
      const {done, value} = await reader.read();
      if (done) break;
      total += value.length;
      if (total > maxBytes) {
        void reader.cancel().catch(() => {});
        return null;
      }
      chunks.push(value);
    }
    return Buffer.concat(chunks);
  } finally {
    reader.releaseLock();
  }
}

export async function POST(req: Request) {
  const host = req.headers.get("host") ?? "";
  const origin = req.headers.get("origin");
  if (isPublicDemoMode() || !/^(127\.0\.0\.1|localhost|\[::1\])(:\d+)?$/i.test(host) ||
      (origin !== "http://" + host && origin !== "https://" + host)) {
    return error("Builds require the local dashboard on localhost or 127.0.0.1.", 403);
  }
  if (req.headers.get("content-type")?.split(";")[0].trim() !== "application/json") {
    return error("Expected JSON.", 415);
  }
  if (busy) return error("A local build is already running. Wait for it to finish.", 409);
  busy = true;
  let work: string | undefined;
  try {
    const body = await readInput(req);
    if (!body) return error("Request exceeds 24 MiB or is empty.", 413);
    const root = path.resolve(process.cwd(), "..");
    const backend = path.join(root, "rtl_gate_estimator");
    const py = await resolveReviewPython(root);
    const scratch = path.join(backend, "temp");
    await fs.mkdir(scratch, {recursive:true});
    work = await fs.mkdtemp(path.join(scratch, "pair-"));
    await fs.writeFile(path.join(work, "request.json"), body);
    await runPythonModule(py, ["-m", "scripts.local_review", work], backend, 1_050_000);
    const problem = await fs.readFile(path.join(work, "error.json"), "utf8").catch(() => null);
    if (problem) return error(JSON.parse(problem).error, 422);
    const reportDir = path.join(work, "review");
    const archive = path.join(work, "evidence.zip");
    const evidence = (await fs.stat(archive)).size <= 8 * 1024 * 1024
      ? await fs.readFile(archive, "base64") : null;
    const single = await fs.readFile(path.join(reportDir, "analysis.json"), "utf8").catch(() => null);
    if (single) return Response.json({ok:true, analysis:JSON.parse(single), evidence});
    const [json, markdown, html] = await Promise.all(["review.json", "summary.md", "report.html"]
      .map(file => fs.readFile(path.join(reportDir, file), "utf8")));
    const parsed = parseDesignReviewJson(json);
    if (!parsed.ok) return error(parsed.error, 500);
    return Response.json({ok:true, review:parsed.review, markdown, html, evidence});
  } catch (e) {
    return error(e instanceof Error ? e.message.slice(0, 1200) : "Local build failed.", 500);
  } finally {
    try {
      if (work) await fs.rm(work, {recursive:true, force:true, maxRetries:3});
    } finally {
      busy = false;
    }
  }
}
