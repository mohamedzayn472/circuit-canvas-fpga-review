import { isPublicDemoMode } from "@/lib/design-review";
import { createHash, randomUUID } from "crypto";
import fs from "fs";
import path from "path";
import { NextResponse } from "next/server";
import {
  ALLOWED_FEATURE_KEYS,
  isAllowedTarget,
  MAX_SOURCE_BYTES,
  type ApiErrorCode,
  type FeatureKey,
  type PredictApiErrorResponse,
  type PredictApiSuccessResponse,
  type ShapContribution,
} from "@/lib/predict-contract";
import { resolveWorkingPythonInterpreter, runPythonModule } from "@/lib/python-runner";

type BackendErrorPayload = {
  status?: string;
  error_code?: ApiErrorCode;
  error?: string;
  candidate_tops?: string[];
  available_modules?: string[];
  diagnostics?: Record<string, string>;
};

type BackendSuccessPayload = {
  status?: string;
  top_module?: string;
  available_modules?: string[];
  target?: string;
  target_label?: string;
  device_family?: string;
  pre_abc_generic_cell_estimate?: unknown;
  structural_estimate?: {
    available?: boolean;
    estimated_cells?: unknown;
    raw_estimate?: unknown;
    raw_pre_abc_cells?: unknown;
    unit?: string | null;
    unit_display?: string | null;
    method?: string | null;
    breakdown?: {
      sequentialCells?: number;
      muxDualVarCells?: number;
      muxConstCells?: number;
      logic2InCells?: number;
    } | null;
    runtime_ms?: number | null;
    reason?: string | null;
  };
  measured_synthesis?: {
    target?: string;
    target_label?: string;
    device_family?: string;
    unit?: string;
    unit_display?: string;
    yosys_version?: string;
    flow?: string;
    counting_rule?: string;
    hierarchy_policy?: string;
    blackbox_cells?: Record<string, number>;
    blackbox_count?: number;
    retained_memories?: number;
    retained_memory_bits?: number;
    cell_count?: number;
    logic_levels?: number | null;
    cell_types?: Record<string, number>;
    resources?: Record<string, number>;
  };
  ml_prediction?: {
    gate_count?: unknown;
    raw_prediction?: unknown;
    expected_value?: unknown;
    tree_std?: unknown;
    interval_p10?: unknown;
    interval_p90?: unknown;
    unit?: string;
    unit_display?: string;
    model_sha256?: string;
    run_id?: string;
    features?: Record<string, unknown>;
    shap_values?: Array<{ feature?: unknown; importance?: unknown; raw_value?: unknown }>;
    applicability?: {
      status?: string;
      in_domain?: boolean;
      reasons?: string[];
    };
  };
  optimization_status?: string;
  optimizable?: boolean;
  optimized_code?: string | null;
  diff?: string;
  functional_equivalence?: string;
  impact?: PredictApiSuccessResponse["optimization"]["impact"];
  transformations_applied?: Array<{ rule: string; location: string; rationale: string }>;
  warnings?: string[];
  synthesis_diagnostics?: { baseline?: string; optimized?: string };
  bounded_verification?: PredictApiSuccessResponse["optimization"]["boundedVerification"];
};

function parseJsonObject(text: string): Record<string, unknown> | null {
  const trimmed = text.trim();
  if (!trimmed) return null;
  const start = trimmed.indexOf("{");
  const end = trimmed.lastIndexOf("}");
  const candidates = start !== -1 && end > start ? [trimmed, trimmed.slice(start, end + 1)] : [trimmed];
  for (const candidate of candidates) {
    try {
      const parsed: unknown = JSON.parse(candidate);
      if (typeof parsed === "object" && parsed !== null && !Array.isArray(parsed)) {
        return parsed as Record<string, unknown>;
      }
    } catch {
      // Try next candidate
    }
  }
  return null;
}

function statusCodeForError(errorCode: ApiErrorCode): number {
  switch (errorCode) {
    case "invalid_target":
    case "invalid_rtl":
      return 400;
    case "payload_too_large":
      return 413;
    case "ambiguous_top":
      return 409;
    case "unresolved_dependency":
    case "unsupported_construct":
      return 422;
    case "unavailable_tooling":
      return 503;
    case "synthesis_timeout":
      return 504;
    case "invalid_model_output":
      return 502;
    default:
      return 500;
  }
}

function sanitizeDisplayFilename(raw: unknown, code: string): string {
  if (typeof raw === "string" && raw.trim()) {
    const base = path.basename(raw.trim()).replace(/[^A-Za-z0-9._-]/g, "_");
    if (/\.(v|sv)$/i.test(base)) {
      return base;
    }
  }
  const modMatch = code.match(/\bmodule\s+([A-Za-z_][A-Za-z0-9_$]*)/);
  return modMatch ? `${modMatch[1]}.v` : "untitled_module.v";
}

function buildAllowlistedFeatures(rawFeatures: Record<string, unknown> | undefined): Record<FeatureKey, number> | null {
  if (!rawFeatures || typeof rawFeatures !== "object") return null;
  const out = {} as Record<FeatureKey, number>;
  for (const key of ALLOWED_FEATURE_KEYS) {
    const val = rawFeatures[key];
    if (typeof val !== "number" || !Number.isFinite(val)) {
      return null;
    }
    out[key] = val;
  }
  return out;
}

export type PredictDependencies = {
  resolvePython?: (rootDir: string) => Promise<string>;
  runPython?: (pythonExecutable: string, args: string[], cwd: string, timeoutMs?: number) => Promise<{ stdout: string; stderr: string }>;
  rootDir?: string;
};

export async function handlePredictPost(req: Request, deps: PredictDependencies = {}): Promise<NextResponse> {
  if (isPublicDemoMode()) {
    return NextResponse.json<PredictApiErrorResponse>({
      success: false,
      error_code: "public_demo_disabled",
      error: "RTL synthesis is disabled in the public demo. Use the local application or open /compare.",
    }, { status: 403 });
  }
  let body: Record<string, unknown>;
  try {
    const parsed: unknown = await req.json();
    if (typeof parsed !== "object" || parsed === null || Array.isArray(parsed)) {
      return NextResponse.json<PredictApiErrorResponse>(
        { success: false, error_code: "invalid_rtl", error: "Request body must be a JSON object." },
        { status: 400 }
      );
    }
    body = parsed as Record<string, unknown>;
  } catch {
    return NextResponse.json<PredictApiErrorResponse>(
      { success: false, error_code: "invalid_rtl", error: "Malformed JSON request body." },
      { status: 400 }
    );
  }

  const target = body.target ?? "asic";
  if (!isAllowedTarget(target)) {
    return NextResponse.json<PredictApiErrorResponse>(
      {
        success: false,
        error_code: "invalid_target",
        error: `Unsupported target '${String(target)}'. Supported targets are: asic, xilinx, intel.`,
      },
      { status: 400 }
    );
  }

  const code = body.code;
  if (typeof code !== "string" || !code.trim()) {
    return NextResponse.json<PredictApiErrorResponse>(
      { success: false, error_code: "invalid_rtl", error: "No Verilog code provided." },
      { status: 400 }
    );
  }

  const rawBytes = Buffer.from(code, "utf-8");
  if (rawBytes.byteLength > MAX_SOURCE_BYTES) {
    return NextResponse.json<PredictApiErrorResponse>(
      {
        success: false,
        error_code: "payload_too_large",
        error: `Source size (${rawBytes.byteLength.toLocaleString()} bytes) exceeds the ${MAX_SOURCE_BYTES.toLocaleString()}-byte limit.`,
      },
      { status: 413 }
    );
  }

  const rawFilename = body.filename;
  if (typeof rawFilename === "string" && rawFilename.trim() && !/\.(v|sv)$/i.test(rawFilename.trim())) {
    return NextResponse.json<PredictApiErrorResponse>(
      {
        success: false,
        error_code: "invalid_rtl",
        error: `Unsupported source extension for '${path.basename(rawFilename.trim())}'. Upload a .v or .sv file.`,
      },
      { status: 400 }
    );
  }

  const topModuleRaw = body.topModule;
  let requestedTop = "";
  if (typeof topModuleRaw === "string" && topModuleRaw.trim()) {
    const trimmedTop = topModuleRaw.trim();
    if (!/^[A-Za-z_][A-Za-z0-9_$]*$/.test(trimmedTop)) {
      return NextResponse.json<PredictApiErrorResponse>(
        { success: false, error_code: "invalid_rtl", error: "Invalid top module identifier." },
        { status: 400 }
      );
    }
    requestedTop = trimmedTop;
  }

  const normalizedBytes =
    rawBytes[0] === 0xef && rawBytes[1] === 0xbb && rawBytes[2] === 0xbf
      ? rawBytes.subarray(3)
      : rawBytes;
  const sourceDigest = createHash("sha256").update(normalizedBytes).digest("hex");
  const displayFilename = sanitizeDisplayFilename(rawFilename, normalizedBytes.toString("utf-8"));
  const requestId = randomUUID();

  const rootDir = deps.rootDir ?? path.join(process.cwd(), "..");
  const backendDir = path.join(rootDir, "rtl_gate_estimator");
  const predictScript = path.join(backendDir, "scripts", "optimize_rtl.py");
  if (!fs.existsSync(predictScript)) {
    return NextResponse.json<PredictApiErrorResponse>(
      {
        success: false,
        error_code: "unavailable_tooling",
        error: "Backend inference script optimize_rtl.py is missing.",
      },
      { status: 503 }
    );
  }

  const resolvePy = deps.resolvePython ?? resolveWorkingPythonInterpreter;
  const runPy = deps.runPython ?? runPythonModule;

  let pythonExecutable: string;
  try {
    pythonExecutable = await resolvePy(rootDir);
  } catch (err) {
    return NextResponse.json<PredictApiErrorResponse>(
      {
        success: false,
        error_code: "unavailable_tooling",
        error: err instanceof Error ? err.message : "No working Python runtime found.",
      },
      { status: 503 }
    );
  }

  const tempDir = path.join(process.cwd(), "temp");
  fs.mkdirSync(tempDir, { recursive: true });
  const tempFile = path.join(tempDir, `input_${randomUUID()}.v`);

  try {
    fs.writeFileSync(tempFile, normalizedBytes);

    const args = [
      "-m",
      "scripts.optimize_rtl",
      "--input",
      tempFile,
      "--target",
      target,
      "--display-name",
      displayFilename,
      ...(requestedTop ? ["--top", requestedTop] : []),
    ];

    let stdout = "";
    let stderr = "";
    try {
      const out = await runPy(pythonExecutable, args, backendDir, 120_000);
      stdout = out.stdout;
      stderr = out.stderr;
    } catch (execErr: unknown) {
      const errObj = execErr as { stdout?: unknown; stderr?: unknown; message?: unknown };
      const errOut = typeof errObj?.stdout === "string" ? errObj.stdout : "";
      const errStderr = typeof errObj?.stderr === "string" ? errObj.stderr : "";
      const parsedErr = parseJsonObject(errOut) as BackendErrorPayload | null;
      if (parsedErr && parsedErr.error) {
        const errCode = parsedErr.error_code ?? "invalid_rtl";
        return NextResponse.json<PredictApiErrorResponse>(
          {
            success: false,
            error_code: errCode,
            error: String(parsedErr.error),
            candidateTops: parsedErr.candidate_tops,
            availableModules: parsedErr.available_modules,
            diagnostics: parsedErr.diagnostics,
          },
          { status: statusCodeForError(errCode) }
        );
      }
      return NextResponse.json<PredictApiErrorResponse>(
        {
          success: false,
          error_code: "unavailable_tooling",
          error: `Backend execution failed: ${(errStderr || String(errObj?.message ?? "Unknown error")).slice(0, 400)}`,
        },
        { status: 502 }
      );
    }

    const parsed = parseJsonObject(stdout) as (BackendSuccessPayload & BackendErrorPayload) | null;
    if (!parsed) {
      return NextResponse.json<PredictApiErrorResponse>(
        {
          success: false,
          error_code: "invalid_model_output",
          error: `Backend produced invalid JSON output. ${(stderr || stdout).slice(0, 300)}`,
        },
        { status: 502 }
      );
    }

    if (parsed.status === "error" || parsed.error) {
      const errCode = parsed.error_code ?? "invalid_rtl";
      return NextResponse.json<PredictApiErrorResponse>(
        {
          success: false,
          error_code: errCode,
          error: String(parsed.error ?? "HDL inference failed."),
          candidateTops: parsed.candidate_tops,
          availableModules: parsed.available_modules,
          diagnostics: parsed.diagnostics,
        },
        { status: statusCodeForError(errCode) }
      );
    }

    const ml = parsed.ml_prediction;
    const rawPrediction = ml?.raw_prediction;
    const gateCount = ml?.gate_count;
    if (
      typeof rawPrediction !== "number" ||
      !Number.isFinite(rawPrediction) ||
      typeof gateCount !== "number" ||
      !Number.isFinite(gateCount)
    ) {
      return NextResponse.json<PredictApiErrorResponse>(
        {
          success: false,
          error_code: "invalid_model_output",
          error: "Model output was missing or non-finite.",
        },
        { status: 502 }
      );
    }

    const allowlistedFeatures = buildAllowlistedFeatures(ml?.features);
    if (!allowlistedFeatures) {
      return NextResponse.json<PredictApiErrorResponse>(
        {
          success: false,
          error_code: "invalid_model_output",
          error: `Returned feature vector did not match the ${ALLOWED_FEATURE_KEYS.length}-feature manifest.`,
        },
        { status: 502 }
      );
    }

    const shapValues: ShapContribution[] = Array.isArray(ml?.shap_values)
      ? ml.shap_values
          .filter(
            (item): item is { feature: string; importance: number; raw_value: number } =>
              typeof item?.feature === "string" &&
              typeof item?.importance === "number" &&
              Number.isFinite(item.importance) &&
              typeof item?.raw_value === "number" &&
              Number.isFinite(item.raw_value)
          )
          .map((item) => ({
            feature: item.feature,
            importance: item.importance,
            raw_value: item.raw_value,
          }))
      : [];

    const synth = parsed.measured_synthesis;
    const cellCount = synth?.cell_count;
    if (typeof cellCount !== "number" || !Number.isFinite(cellCount)) {
      return NextResponse.json<PredictApiErrorResponse>(
        {
          success: false,
          error_code: "unavailable_tooling",
          error: "Synthesis cell count was unavailable after elaboration.",
        },
        { status: 502 }
      );
    }

    const optStatus = parsed.optimization_status;
    const normalizedOptStatus: PredictApiSuccessResponse["optimization"]["status"] =
      optStatus === "rewrite_available" ||
      optStatus === "no_measurable_improvement" ||
      optStatus === "failed_optimization_proof" ||
      optStatus === "synthesis_attention"
        ? optStatus
        : "no_measurable_improvement";

    const responsePayload: PredictApiSuccessResponse = {
      success: true,
      metadata: {
        requestId,
        sourceDigest,
        submittedFilename: displayFilename,
        topModule: String(parsed.top_module ?? "top"),
        availableModules: Array.isArray(parsed.available_modules)
          ? parsed.available_modules.filter((m): m is string => typeof m === "string")
          : [String(parsed.top_module ?? "top")],
        target,
        targetLabel: String(parsed.target_label ?? synth?.target_label ?? target),
        deviceFamily: String(parsed.device_family ?? synth?.device_family ?? "Unknown"),
        modelSha256: String(ml?.model_sha256 ?? "unknown"),
        runId: String(ml?.run_id ?? "unknown"),
        completedAt: new Date().toISOString(),
      },
      mlEstimate: {
        predictedCells: Math.max(0, Math.round(gateCount)),
        rawPrediction,
        expectedValue: typeof ml?.expected_value === "number" && Number.isFinite(ml.expected_value) ? ml.expected_value : null,
        treeStd: typeof ml?.tree_std === "number" && Number.isFinite(ml.tree_std) ? ml.tree_std : 0,
        intervalP10: typeof ml?.interval_p10 === "number" && Number.isFinite(ml.interval_p10) ? ml.interval_p10 : Math.max(0, Math.round(gateCount)),
        intervalP90: typeof ml?.interval_p90 === "number" && Number.isFinite(ml.interval_p90) ? ml.interval_p90 : Math.max(0, Math.round(gateCount)),
        unit: String(ml?.unit ?? "generic_yosys_cells"),
        unitDisplay: String(ml?.unit_display ?? "generic synthesized cells"),
        targetIndependent: true,
        applicability: {
          status: ml?.applicability?.status === "out_of_domain" ? "out_of_domain" : "in_domain",
          inDomain: ml?.applicability?.in_domain !== false,
          reasons: Array.isArray(ml?.applicability?.reasons) ? ml.applicability.reasons : [],
        },
      },
      preAbcGenericCellEstimate: target === "asic" &&
        typeof parsed.pre_abc_generic_cell_estimate === "number" &&
        Number.isSafeInteger(parsed.pre_abc_generic_cell_estimate) &&
        parsed.pre_abc_generic_cell_estimate >= 0
        ? parsed.pre_abc_generic_cell_estimate : undefined,
      structuralEstimate: {
        available: target === "asic" && Boolean(parsed.structural_estimate?.available),
        estimatedCells:
          target === "asic" &&
          typeof parsed.structural_estimate?.estimated_cells === "number" &&
          Number.isFinite(parsed.structural_estimate.estimated_cells)
            ? parsed.structural_estimate.estimated_cells
            : null,
        rawEstimate:
          target === "asic" &&
          typeof parsed.structural_estimate?.raw_estimate === "number" &&
          Number.isFinite(parsed.structural_estimate.raw_estimate)
            ? parsed.structural_estimate.raw_estimate
            : null,
        rawPreAbcCells:
          target === "asic" &&
          typeof parsed.structural_estimate?.raw_pre_abc_cells === "number" &&
          Number.isFinite(parsed.structural_estimate.raw_pre_abc_cells)
            ? parsed.structural_estimate.raw_pre_abc_cells
            : null,
        unit: typeof parsed.structural_estimate?.unit === "string" ? parsed.structural_estimate.unit : null,
        unitDisplay: typeof parsed.structural_estimate?.unit_display === "string" ? parsed.structural_estimate.unit_display : null,
        method: typeof parsed.structural_estimate?.method === "string" ? parsed.structural_estimate.method : null,
        breakdown: parsed.structural_estimate?.breakdown
          ? {
              sequentialCells: Number(parsed.structural_estimate.breakdown.sequentialCells ?? 0),
              muxDualVarCells: Number(parsed.structural_estimate.breakdown.muxDualVarCells ?? 0),
              muxConstCells: Number(parsed.structural_estimate.breakdown.muxConstCells ?? 0),
              logic2InCells: Number(parsed.structural_estimate.breakdown.logic2InCells ?? 0),
            }
          : null,
        runtimeMs:
          typeof parsed.structural_estimate?.runtime_ms === "number" && Number.isFinite(parsed.structural_estimate.runtime_ms)
            ? parsed.structural_estimate.runtime_ms
            : null,
        reason:
          typeof parsed.structural_estimate?.reason === "string"
            ? parsed.structural_estimate.reason
            : target === "asic"
              ? null
              : `Comparable pre-synthesis estimate unavailable for ${String(synth?.target_label ?? target)}: estimators predict generic ASIC cells rather than target-specific FPGA resources.`,
      },
      measuredSynthesis: {
        target,
        targetLabel: String(synth?.target_label ?? parsed.target_label ?? target),
        deviceFamily: String(synth?.device_family ?? parsed.device_family ?? "Unknown"),
        unit: String(synth?.unit ?? "generic_yosys_cells"),
        unitDisplay: String(synth?.unit_display ?? "generic synthesized cells"),
        yosysVersion: typeof synth?.yosys_version === "string" ? synth.yosys_version : undefined,
        flow: typeof synth?.flow === "string" ? synth.flow : undefined,
        countingRule: typeof synth?.counting_rule === "string" ? synth.counting_rule : undefined,
        hierarchyPolicy: typeof synth?.hierarchy_policy === "string" ? synth.hierarchy_policy : undefined,
        blackboxCells: synth?.blackbox_cells ?? {},
        blackboxCount: typeof synth?.blackbox_count === "number" ? synth.blackbox_count : 0,
        retainedMemories: typeof synth?.retained_memories === "number" ? synth.retained_memories : 0,
        retainedMemoryBits: typeof synth?.retained_memory_bits === "number" ? synth.retained_memory_bits : 0,
        cellCount,
        logicLevels: typeof synth?.logic_levels === "number" && Number.isFinite(synth.logic_levels) ? synth.logic_levels : null,
        cellTypes: synth?.cell_types ?? {},
        resources: synth?.resources ?? {},
      },
      features: allowlistedFeatures,
      shapValues,
      optimization: {
        status: normalizedOptStatus,
        optimizable: Boolean(parsed.optimizable && parsed.optimized_code),
        optimizedCode: parsed.optimizable && typeof parsed.optimized_code === "string" ? parsed.optimized_code : null,
        diff: typeof parsed.diff === "string" ? parsed.diff : "",
        functionalEquivalence: String(parsed.functional_equivalence ?? "N/A"),
        impact: parsed.impact ?? null,
        transformationsApplied: Array.isArray(parsed.transformations_applied) ? parsed.transformations_applied : [],
        warnings: Array.isArray(parsed.warnings) ? parsed.warnings : [],
        synthesisDiagnostics: parsed.synthesis_diagnostics,
        boundedVerification: parsed.bounded_verification,
      },
    };

    return NextResponse.json(responsePayload);
  } finally {
    try {
      if (fs.existsSync(tempFile)) {
        fs.unlinkSync(tempFile);
      }
    } catch {
      // Best-effort temp cleanup
    }
  }
}
