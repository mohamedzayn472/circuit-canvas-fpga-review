import type { PredictApiSuccessResponse, TargetId } from "./predict-contract";
import { compareEstimateToMeasured } from "./run-history";

export type CompletedRunRecord = {
  id: string;
  requestId: string;
  sourceDigest: string;
  submittedFilename: string;
  submittedCode: string;
  topModule: string;
  availableModules: string[];
  target: TargetId;
  targetLabel: string;
  deviceFamily: string;
  modelSha256: string;
  runId: string;
  completedAtIso: string;
  completedAtDisplay: string;
  response: PredictApiSuccessResponse;
};

type OptimizationAssessment = {
  status: "awaiting" | "rewrite-available" | "no-measurable-improvement" | "failed-optimization-proof" | "synthesis-attention";
  title: string;
  summary: string;
  changes: string[];
  optimizedCode?: string;
};

export function getExplanation(feature: string, importance?: number, expectedValue?: number | null) {
  if (typeof importance !== "number") {
    return {
      title: "No feature contributions available",
      summary: "This run did not return TreeSHAP contributions.",
      action: "Use the extracted features and synthesis result to review this run.",
    };
  }
  const direction = importance < 0 ? "below" : "above";
  const baselineText =
    typeof expectedValue === "number"
      ? `the SHAP baseline of ${expectedValue.toFixed(1)} generic cells`
      : "the SHAP baseline";
  const contribution = importance === 0
    ? `Feature "${feature}" contributed zero to the estimate relative to ${baselineText}.`
    : `Feature "${feature}" contributed ${Math.abs(importance).toFixed(3)} generic cells ${direction} ${baselineText}.`;
  const normalized = feature.toLowerCase();
  if (normalized.includes("chars") || normalized.includes("lines")) {
    return {
      title: "Source complexity signal leads the TreeSHAP breakdown",
      summary: contribution,
      action:
        "Source length correlates with module size in the synthetic training set, but does not measure logic redundancy. Use the Yosys synthesis panel for measured cell count and depth.",
    };
  }
  if (normalized.includes("nand") || normalized.includes("nor") || normalized.includes("xor") || normalized.includes("and") || normalized.includes("or")) {
    return {
      title: "Boolean operator composition drives the ML estimate",
      summary: contribution,
      action:
        "A negative SHAP value means this feature pushed the ML prediction lower than the training mean, not that a source line is inefficient. Confirm area or depth changes with Yosys synthesis.",
    };
  }
  if (normalized.includes("bitwidth")) {
    return {
      title: "Signal bitwidth drives the ML estimate",
      summary: contribution,
      action:
        "Wider datapaths scale synthesized cell counts rapidly. Verify parameterized widths against the measured Yosys cell count and applicability indicator.",
    };
  }
  return {
    title: "Structural profile drives the ML estimate",
    summary: contribution,
    action:
      "Inspect the extracted 24-feature vector alongside the measured Yosys synthesis output for the selected target.",
  };
}

export function getOptimizationAssessmentFromRun(run: CompletedRunRecord | null): OptimizationAssessment {
  if (!run) {
    return {
      status: "awaiting",
      title: "Awaiting analysis",
      summary: "Run elaboration and inference to receive a proof-gated optimization assessment.",
      changes: [],
    };
  }

  const opt = run.response.optimization;
  const synthesisDiagnostic = opt.synthesisDiagnostics
    ? Object.values(opt.synthesisDiagnostics).filter(Boolean).join(" ")
    : "";
  const changes = [
    ...(opt.transformationsApplied?.map((t) => `${t.rule}: ${t.rationale} (${t.location})`) || []),
    ...(opt.warnings || []),
  ];
  const area = opt.impact?.area?.cell_count;
  const timing = opt.impact?.timing?.logic_levels;
  const bv = opt.boundedVerification;

  if (area) {
    changes.push(
      `Measured ${run.targetLabel} cell count: ${area.baseline} → ${area.optimized} cells (${area.delta_pct > 0 ? "+" : ""}${area.delta_pct}%).`
    );
  }
  if (timing && timing.baseline !== null && timing.optimized !== null) {
    changes.push(
      `Measured logic depth: ${timing.baseline} → ${timing.optimized} levels (${timing.delta_pct > 0 ? "+" : ""}${timing.delta_pct}%).`
    );
  }
  if (bv?.status === "PASS") {
    changes.push(
      `Independent exhaustive simulation: PASS across ${bv.vector_count ?? 0}/${bv.vector_count ?? 0} input vectors${
        bv.input_bits !== undefined ? ` (${bv.input_bits} input bits)` : ""
      }.`
    );
  } else if (bv?.status === "SKIPPED") {
    changes.push(
      `Independent exhaustive simulation: SKIPPED (${bv.reason ?? "outside bounded combinational domain"}). Formal equivalence remains required.`
    );
  } else if (bv?.status === "FAIL" || bv?.status === "UNVERIFIED") {
    changes.push(`Independent exhaustive simulation: ${bv.status} (${bv.reason ?? "candidate withheld"}).`);
  }

  if (opt.optimizable && opt.optimizedCode) {
    return {
      status: "rewrite-available",
      title: "A verified RTL rewrite is available",
      summary: `AICHD generated a candidate for “${run.topModule}”, proved formal equivalence (${opt.functionalEquivalence}), and retained it because it reduced measured synthesis cells or logic depth on ${run.targetLabel}.`,
      changes,
      optimizedCode: opt.optimizedCode,
    };
  }

  if (opt.status === "failed_optimization_proof") {
    return {
      status: "failed-optimization-proof",
      title: "Candidate withheld — verification gate failed or incomplete",
      summary:
        "AICHD generated a structural candidate but withheld it because required formal or bounded equivalence verification did not pass. Your submitted RTL remains unchanged.",
      changes: changes.length ? changes : ["No automatic source change was applied."],
    };
  }

  if (synthesisDiagnostic || opt.status === "synthesis_attention") {
    return {
      status: "synthesis-attention",
      title: "Candidate synthesis requires attention",
      summary:
        "Baseline elaboration succeeded, but candidate rewrite synthesis could not complete. Review diagnostics before applying changes.",
      changes: [...changes, ...(synthesisDiagnostic ? [`Synthesis diagnostic: ${synthesisDiagnostic}`] : [])],
    };
  }

  return {
    status: "no-measurable-improvement",
    title: "No measurable safe improvement found",
    summary: `No candidate reduced cell count or logic depth for “${run.topModule}” on ${run.targetLabel}. This is a measured result for this target, not a proof of global optimality.`,
    changes: changes.length ? changes : ["No verified candidate rewrite was applied."],
  };
}

export function buildMarkdownReport(run: CompletedRunRecord): string {
  const { response } = run;
  const { mlEstimate, measuredSynthesis, features, shapValues } = response;
  const topShap = shapValues[0];
  const explanation = getExplanation(topShap?.feature ?? "structural evidence", topShap?.importance, mlEstimate.expectedValue);
  const optimization = getOptimizationAssessmentFromRun(run);

  const isAsic = run.target === "asic";
  const structVal = response.structuralEstimate?.estimatedCells ?? response.preAbcGenericCellEstimate;
  const structCmp = compareEstimateToMeasured(structVal, measuredSynthesis.cellCount, isAsic);
  const mlCmp = compareEstimateToMeasured(mlEstimate.rawPrediction, measuredSynthesis.cellCount, isAsic);

  const resourceLines = Object.entries(measuredSynthesis.resources || {}).map(
    ([k, v]) => `- ${k}: ${v}`
  );
  const blackboxCount = measuredSynthesis.blackboxCount ?? 0;

  return [
    "# AICHD RTL Estimation & Synthesis Report",
    `Generated: ${run.completedAtIso}`,
    `Request ID: ${run.requestId}`,
    `Source: ${run.submittedFilename}`,
    `Top Module: ${run.topModule}`,
    `Source SHA-256: ${run.sourceDigest}`,
    `Target: ${run.targetLabel} (${run.deviceFamily})`,
    `Model SHA-256: ${run.modelSha256}`,
    `Model Run ID: ${run.runId}`,
    "",
    "## Pre-Synthesis Estimates",
    ...(isAsic
      ? [
          `- Structural estimate (Yosys RTL lowering before ABC — partial synthesis, not ML-only): ${
            typeof structVal === "number" ? `${structVal} generic synthesized cells` : "Unavailable"
          }`,
          `- Structural vs. measured gap: ${structCmp.summary}`,
          `- ML source-feature estimate (Random Forest, target-independent): ${mlEstimate.predictedCells} ${mlEstimate.unitDisplay} (raw: ${mlEstimate.rawPrediction}, tree interval P10–P90: ${mlEstimate.intervalP10}–${mlEstimate.intervalP90})`,
          `- ML vs. measured gap: ${mlCmp.summary}`,
        ]
      : [
          `- Comparable pre-synthesis estimate: Unavailable for ${run.targetLabel} (estimators predict generic ASIC cells rather than target-specific FPGA fabric resources).`,
          `- Target-independent ML source score (not comparable to ${measuredSynthesis.unitDisplay}): ${mlEstimate.predictedCells} ${mlEstimate.unitDisplay} (raw: ${mlEstimate.rawPrediction})`,
        ]),
    `Model Applicability: ${mlEstimate.applicability.status} — ${mlEstimate.applicability.reasons.join("; ")}`,
    "",
    "## Measured Yosys Synthesis",
    `Yosys version: ${measuredSynthesis.yosysVersion || "Unavailable"}`,
    `Synthesis flow: ${measuredSynthesis.flow || "Unavailable"}`,
    `Counting rule: ${measuredSynthesis.countingRule || "Leaf hardware primitive count (metadata & wrapper instances excluded)"}`,
    `Cell count: ${measuredSynthesis.cellCount} ${measuredSynthesis.unitDisplay}`,
    `Longest topological path: ${measuredSynthesis.logicLevels !== null ? `${measuredSynthesis.logicLevels} logic levels` : "not available"}`,
    ...(blackboxCount > 0 ? [`Blackbox instances excluded from logic count: ${blackboxCount} (${JSON.stringify(measuredSynthesis.blackboxCells)})`] : []),
    ...(measuredSynthesis.retainedMemories ? [`Retained unmapped memories: ${measuredSynthesis.retainedMemories} (${measuredSynthesis.retainedMemoryBits} bits)`] : []),
    ...(resourceLines.length ? ["Resource summary:", ...resourceLines] : []),
    "",
    "## Detailed TreeSHAP Explanation",
    explanation.title,
    explanation.summary,
    `Guidance: ${explanation.action}`,
    "",
    "## RTL Optimization Assessment",
    `Formal rewrite equivalence: ${response.optimization.functionalEquivalence}`,
    `Independent simulation: ${response.optimization.boundedVerification?.status ?? "Unavailable"}`,
    optimization.title,
    optimization.summary,
    ...optimization.changes.map((c) => `- ${c}`),
    "",
    "## Extracted 32-Feature Vector",
    ...Object.entries(features).map(([k, v]) => `- ${k}: ${v}`),
    "",
    "## Top TreeSHAP Contributions",
    ...shapValues.map((item) => `- ${item.feature}: ${item.importance.toFixed(4)} (value=${item.raw_value})`),
    "",
    "## Interpretation Boundary",
    "This report belongs strictly to the source digest, top module, target, and model bundle identified above. Generic cell counts and FPGA cell counts are logical synthesis metrics without Liberty .lib physical timing or place-and-route.",
  ].join("\n");
}
