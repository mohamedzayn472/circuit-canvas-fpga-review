export const ALLOWED_TARGETS = ["asic", "xilinx", "intel"] as const;
export type TargetId = (typeof ALLOWED_TARGETS)[number];

export const MAX_SOURCE_BYTES = 500_000;

export const TARGET_INFO: Record<
  TargetId,
  { id: TargetId; label: string; deviceFamily: string; unitDisplay: string }
> = {
  asic: {
    id: "asic",
    label: "Generic ASIC",
    deviceFamily: "Technology-independent Yosys generic cells (no Liberty .lib mapping)",
    unitDisplay: "generic synthesized cells",
  },
  xilinx: {
    id: "xilinx",
    label: "Xilinx FPGA",
    deviceFamily: "Xilinx 7-Series (xc7)",
    unitDisplay: "Xilinx xc7 cells",
  },
  intel: {
    id: "intel",
    label: "Intel FPGA",
    deviceFamily: "Intel MAX 10 (fiftyfivenm)",
    unitDisplay: "Intel MAX 10 cells",
  },
};

export const ALLOWED_FEATURE_KEYS = [
  "struct_num_inputs",
  "struct_num_outputs",
  "struct_num_wires",
  "struct_num_instances",
  "struct_generate_iters",
  "complex_and_gates",
  "complex_or_gates",
  "complex_xor_gates",
  "complex_not_gates",
  "complex_nand_gates",
  "complex_nor_gates",
  "complex_add_ops",
  "complex_sub_ops",
  "complex_mul_ops",
  "complex_compare_ops",
  "complex_shift_ops",
  "complex_mux_ops",
  "complex_concat_ops",
  "complex_always_blocks",
  "complex_proc_assigns",
  "complex_case_branches",
  "complex_lines",
  "complex_chars",
  "bitwidth_avg",
  "bitwidth_max",
  "mem_array_count",
  "mem_total_bits",
  "mem_mux_tree_bits",
  "est_mul_bit_area",
  "est_add_sub_bit_work",
  "est_var_shift_work",
  "est_seq_ff_bits",
] as const;

export type FeatureKey = (typeof ALLOWED_FEATURE_KEYS)[number];

export const FEATURE_CATEGORIES: Record<FeatureKey, string> = {
  struct_num_inputs: "Structural",
  struct_num_outputs: "Structural",
  struct_num_wires: "Structural",
  struct_num_instances: "Structural",
  struct_generate_iters: "Structural",
  complex_and_gates: "Logic Gate",
  complex_or_gates: "Logic Gate",
  complex_xor_gates: "Logic Gate",
  complex_not_gates: "Logic Gate",
  complex_nand_gates: "Logic Gate",
  complex_nor_gates: "Logic Gate",
  complex_add_ops: "Arithmetic & Datapath",
  complex_sub_ops: "Arithmetic & Datapath",
  complex_mul_ops: "Arithmetic & Datapath",
  complex_compare_ops: "Arithmetic & Datapath",
  complex_shift_ops: "Arithmetic & Datapath",
  complex_mux_ops: "Arithmetic & Datapath",
  complex_concat_ops: "Arithmetic & Datapath",
  complex_always_blocks: "Behavioral Control",
  complex_proc_assigns: "Behavioral Control",
  complex_case_branches: "Behavioral Control",
  complex_lines: "Source Complexity",
  complex_chars: "Source Complexity",
  bitwidth_avg: "Bitwidth",
  bitwidth_max: "Bitwidth",
  mem_array_count: "Memory Geometry",
  mem_total_bits: "Memory Geometry",
  mem_mux_tree_bits: "Memory Geometry",
  est_mul_bit_area: "Arithmetic & Datapath",
  est_add_sub_bit_work: "Arithmetic & Datapath",
  est_var_shift_work: "Arithmetic & Datapath",
  est_seq_ff_bits: "Behavioral Control",
};

export type ApiErrorCode =
  | "public_demo_disabled"
  | "invalid_target"
  | "invalid_rtl"
  | "payload_too_large"
  | "ambiguous_top"
  | "unresolved_dependency"
  | "unsupported_construct"
  | "unavailable_tooling"
  | "synthesis_timeout"
  | "invalid_model_output"
  | "internal_error";

export type ShapContribution = {
  feature: string;
  importance: number;
  raw_value: number;
};

export type PredictApiSuccessResponse = {
  success: true;
  metadata: {
    requestId: string;
    sourceDigest: string;
    submittedFilename: string;
    topModule: string;
    availableModules: string[];
    target: TargetId;
    targetLabel: string;
    deviceFamily: string;
    modelSha256: string;
    runId: string;
    completedAt: string;
  };
  mlEstimate: {
    predictedCells: number;
    rawPrediction: number;
    expectedValue: number | null;
    treeStd: number;
    intervalP10: number;
    intervalP90: number;
    unit: string;
    unitDisplay: string;
    targetIndependent: true;
    applicability: {
      status: "in_domain" | "out_of_domain";
      inDomain: boolean;
      reasons: string[];
    };
  };
  preAbcGenericCellEstimate?: number;
  structuralEstimate?: {
    available: boolean;
    estimatedCells: number | null;
    rawEstimate?: number | null;
    rawPreAbcCells: number | null;
    unit: string | null;
    unitDisplay: string | null;
    method: string | null;
    breakdown: {
      sequentialCells: number;
      muxDualVarCells: number;
      muxConstCells: number;
      logic2InCells: number;
    } | null;
    runtimeMs: number | null;
    reason: string | null;
  };
  measuredSynthesis: {
    target: TargetId;
    targetLabel: string;
    deviceFamily: string;
    unit: string;
    unitDisplay: string;
    cellCount: number;
    yosysVersion?: string;
    flow?: string;
    countingRule?: string;
    hierarchyPolicy?: string;
    blackboxCells?: Record<string, number>;
    blackboxCount?: number;
    retainedMemories?: number;
    retainedMemoryBits?: number;
    logicLevels: number | null;
    cellTypes: Record<string, number>;
    resources: Record<string, number>;
  };
  features: Record<FeatureKey, number>;
  shapValues: ShapContribution[];
  optimization: {
    status: "rewrite_available" | "no_measurable_improvement" | "failed_optimization_proof" | "synthesis_attention";
    optimizable: boolean;
    optimizedCode: string | null;
    diff: string;
    functionalEquivalence: string;
    impact: {
      area?: { cell_count?: { baseline: number; optimized: number; delta_pct: number } };
      timing?: { logic_levels?: { baseline: number | null; optimized: number | null; delta_pct: number } };
    } | null;
    transformationsApplied: Array<{ rule: string; location: string; rationale: string }>;
    warnings: string[];
    synthesisDiagnostics?: { baseline?: string; optimized?: string };
    boundedVerification?: {
      status?: "PASS" | "FAIL" | "SKIPPED" | "UNVERIFIED";
      method?: string;
      reason?: string;
      input_bits?: number;
      vector_count?: number;
    };
  };
};

export type PredictApiErrorResponse = {
  success: false;
  error_code: ApiErrorCode;
  error: string;
  candidateTops?: string[];
  availableModules?: string[];
  diagnostics?: Record<string, string>;
};

export function isAllowedTarget(value: unknown): value is TargetId {
  return typeof value === "string" && (ALLOWED_TARGETS as readonly string[]).includes(value);
}
