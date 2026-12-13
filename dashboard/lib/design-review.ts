export const REVIEW_SCHEMA_VERSION = "1.0.0";
export const REVIEW_HISTORY_KEY = "aichd-fpga-review-history";

export function isPublicDemoMode(env: Record<string, string | undefined> = process.env): boolean {
  return env.AICHD_PUBLIC_DEMO === "1" || env.RENDER === "true";
}

export type ReviewStatus = "PASS" | "FAIL" | "INCOMPLETE" | "NOT_COMPARABLE" | "UNAVAILABLE";

export type ReviewCheck = {
  id: string;
  category: string;
  status: ReviewStatus;
  code: string;
  message: string;
};

export type ReviewAdvisory = {
  severity: string;
  code: string;
  message: string;
};

export type ResourceComparisonRow = {
  resource_id: string;
  label: string;
  unit: string;
  base_used: number | null;
  base_available: number | null;
  candidate_used: number | null;
  candidate_available: number | null;
  remaining: number | null;
  candidate_util_pct: number | null;
  project_max_used: number | null;
  project_min_reserve: number | null;
  delta_abs: number | null;
  delta_pct: number | null;
  delta_display: string;
  comparable: boolean;
  status: ReviewStatus;
  note: string;
  report_source: string;
};

export type ClockComparisonRow = {
  clock_name: string;
  required: boolean;
  target_mhz: number | null;
  base_achieved_mhz: number | null;
  candidate_achieved_mhz: number | null;
  candidate_lpf_mhz: number | null;
  setup_slack_ns: number | null;
  delta_mhz: number | null;
  delta_pct: number | null;
  delta_display: string;
  comparable: boolean;
  status: ReviewStatus;
  hold_check_scope: string;
  note: string;
  report_source: string;
};

export type HierarchyModuleRow = {
  module: string;
  in_base: boolean;
  in_candidate: boolean;
  lut4_base: number | null;
  lut4_candidate: number | null;
  lut4_delta: number | null;
  ff_base: number | null;
  ff_candidate: number | null;
  ff_delta: number | null;
  dp16kd_base: number | null;
  dp16kd_candidate: number | null;
  dp16kd_delta: number | null;
  dsp_base: number | null;
  dsp_candidate: number | null;
  ccu2c_base: number | null;
  ccu2c_candidate: number | null;
};

export type BuildSideSummary = {
  role?: string;
  exists?: boolean;
  label?: string;
  stage?: string;
  stage_label?: string;
  build_completed?: boolean;
  report_valid?: boolean;
  device?: {
    family?: string;
    part?: string;
    base_device?: string;
    speed_grade?: string | null;
    package?: string | null;
  };
  toolchain?: {
    tool?: string;
    yosys_version?: string;
    nextpnr_version?: string;
    ecp5_flag?: string | null;
  };
  provenance?: {
    target_id?: string | null;
    build_spec_sha256?: string | null;
    revision?: string;
    git_commit_sha?: string | null;
    revision_label?: string;
    git_dirty_inputs?: boolean;
    git_branch?: string | null;
    top_module?: string;
    parameters?: Record<string, unknown>;
    source_digest?: string;
    constraints_sha256?: string | null;
    flow_strategy?: string;
    placement_seed?: number | null;
    elapsed_seconds?: number | null;
    build_timestamp_utc?: string | null;
    bitstream_file?: string | null;
    config_file?: string | null;
  };
  provenance_files?: string[];
  parse_errors?: string[];
  warnings?: string[];
};

export type DesignReviewDocument = {
  schema_version: string;
  generated_at_utc: string;
  project: {
    name: string;
    target_id?: string | null;
    expected_base_build_spec_sha256?: string | null;
    expected_candidate_build_spec_sha256?: string | null;
    build_spec_changed?: boolean;
    config_file: string;
    config_version: string;
    target_part: string;
    required_stage: string;
  };
  decision: {
    verdict: "PASS" | "FAIL" | "INCOMPLETE";
    exit_code: number;
    headline: string;
    review_mode?: string;
    execution_mode?: string;
    is_demo_example?: boolean;
    revision_verified?: boolean;
    expected_base_commit?: string | null;
    expected_candidate_commit?: string | null;
    summary_counts: {
      pass: number;
      fail: number;
      incomplete_or_uncomparable: number;
      advisories: number;
    };
    largest_relevant_change: string;
    comparability_issues: string[];
    resources_comparable: boolean;
    timing_comparable: boolean;
  };
  checks: ReviewCheck[];
  advisories: ReviewAdvisory[];
  builds: {
    base: BuildSideSummary;
    candidate: BuildSideSummary;
  };
  resources: ResourceComparisonRow[];
  clocks: ClockComparisonRow[];
  hierarchy: {
    available: boolean;
    note?: string;
    modules: HierarchyModuleRow[];
  };
  critical_paths: {
    base: Array<{
      index: number;
      from_domain: string;
      to_domain: string;
      hop_count: number;
      total_delay_ns: number;
      source_locations: string[];
    }>;
    candidate: Array<{
      index: number;
      from_domain: string;
      to_domain: string;
      hop_count: number;
      total_delay_ns: number;
      source_locations: string[];
    }>;
  };
  verification_scope: string;
};

export type ReviewHistoryEntry = {
  id: string;
  savedAtIso: string;
  sourceLabel: string;
  review: DesignReviewDocument;
};

export function parseDesignReviewJson(raw: unknown): { ok: true; review: DesignReviewDocument } | { ok: false; error: string } {
  let obj: unknown = raw;
  if (typeof raw === "string") {
    try {
      obj = JSON.parse(raw);
    } catch (err) {
      return {
        ok: false,
        error: `Invalid JSON syntax: ${err instanceof Error ? err.message : "could not parse file"}`,
      };
    }
  }
  if (!obj || typeof obj !== "object" || Array.isArray(obj)) {
    return { ok: false, error: "Review artifact must be a JSON object." };
  }
  const rec = obj as Record<string, unknown>;
  if (rec.schema_version !== REVIEW_SCHEMA_VERSION) {
    return {
      ok: false,
      error: `Unsupported or missing schema_version (expected "${REVIEW_SCHEMA_VERSION}", got ${JSON.stringify(rec.schema_version ?? null)}).`,
    };
  }
  const dec = rec.decision as Record<string, unknown> | undefined;
  const proj = rec.project as Record<string, unknown> | undefined;
  if (!dec || typeof dec !== "object" || typeof dec.verdict !== "string" || !["PASS", "FAIL", "INCOMPLETE"].includes(dec.verdict)) {
    return { ok: false, error: "Review artifact is missing a valid decision.verdict (PASS, FAIL, or INCOMPLETE)." };
  }
  if (!proj || typeof proj !== "object" || typeof proj.target_part !== "string") {
    return { ok: false, error: "Review artifact is missing project metadata (project.target_part)." };
  }
  if (!Array.isArray(rec.checks) || !Array.isArray(rec.resources) || !Array.isArray(rec.clocks)) {
    return { ok: false, error: "Review artifact must contain arrays for checks, resources, and clocks." };
  }
  // Validate the fields used by the workbench and Markdown exporter before saving history.
  const record = (v: unknown): v is Record<string, unknown> =>
    !!v && typeof v === "object" && !Array.isArray(v);
  const strings = (v: unknown, keys: string[]) =>
    record(v) && keys.every(k => typeof v[k] === "string");
  const rows = (v: unknown, keys: string[]) =>
    Array.isArray(v) && v.every(row => strings(row, keys));
  const counts = dec.summary_counts;
  if (!record(counts) || !["pass", "fail", "incomplete_or_uncomparable"].every(k =>
      Number.isSafeInteger(counts[k]) && Number(counts[k]) >= 0) ||
      !strings(dec, ["headline", "largest_relevant_change"]) ||
      typeof proj.name !== "string" || typeof rec.generated_at_utc !== "string" ||
      typeof rec.verification_scope !== "string" ||
      !rows(rec.checks, ["id", "category", "status", "message", "code"]) ||
      !rows(rec.advisories, ["severity", "code", "message"]) ||
      !rows(rec.resources, ["resource_id", "label", "report_source", "delta_display", "status"]) ||
      !rec.resources.every(r => r.project_min_reserve === null || Number.isFinite(r.project_min_reserve)) ||
      !rows(rec.clocks, ["clock_name", "status", "delta_display", "report_source"]) ||
      !record(rec.hierarchy) || !rows(rec.hierarchy.modules, ["module"]) ||
      !record(rec.builds)) {
    return { ok: false, error: "Missing or malformed review summary, evidence rows or build metadata." };
  }
  for (const side of [rec.builds.base, rec.builds.candidate]) {
    if (!record(side) || (side.provenance_files != null &&
        (!Array.isArray(side.provenance_files) || !side.provenance_files.every(f => typeof f === "string"))) ||
        (record(side.provenance) && side.provenance.build_spec_sha256 != null &&
         typeof side.provenance.build_spec_sha256 !== "string")) {
      return { ok: false, error: "Malformed build provenance." };
    }
  }
  if (dec.verdict === "PASS" && (dec.exit_code !== 0 || !rec.checks.length ||
      counts.fail !== 0 || counts.incomplete_or_uncomparable !== 0 || counts.pass !== rec.checks.length ||
      rec.checks.some(c => c.status !== "PASS"))) {
    return { ok: false, error: "PASS conflicts with the supplied requirement checks." };
  }
  return { ok: true, review: obj as DesignReviewDocument };
}

export function readReviewHistory(): ReviewHistoryEntry[] {
  if (typeof window === "undefined") return [];
  try {
    const raw = JSON.parse(window.localStorage.getItem(REVIEW_HISTORY_KEY) ?? "[]");
    if (!Array.isArray(raw)) return [];
    const valid: ReviewHistoryEntry[] = [];
    for (const item of raw) {
      if (!item || typeof item !== "object") continue;
      const parsed = parseDesignReviewJson((item as ReviewHistoryEntry).review);
      if (parsed.ok) {
        valid.push({
          id: String((item as ReviewHistoryEntry).id || `${parsed.review.generated_at_utc}`),
          savedAtIso: String((item as ReviewHistoryEntry).savedAtIso || parsed.review.generated_at_utc),
          sourceLabel: String((item as ReviewHistoryEntry).sourceLabel || parsed.review.project.name),
          review: parsed.review,
        });
      }
    }
    return valid;
  } catch {
    return [];
  }
}

export function saveReviewToHistory(entry: ReviewHistoryEntry): ReviewHistoryEntry[] {
  const existing = readReviewHistory().filter((x) => x.id !== entry.id);
  const next = [entry, ...existing].slice(0, 20);
  if (typeof window !== "undefined") {
    try {
      window.localStorage.setItem(REVIEW_HISTORY_KEY, JSON.stringify(next));
    } catch {
      // Ignore storage quota / disabled storage
    }
  }
  return next;
}

export function renderReviewMarkdownClient(review: DesignReviewDocument): string {
  const base = review.builds?.base ?? {};
  const cand = review.builds?.candidate ?? {};
  const reviewMode = review.decision.review_mode ?? "local_unverified";
  const execMode = review.decision.execution_mode ?? "enforcing";
  const lines = [
    `# FPGA Design-Change Review: ${review.project.name}`,
    ``,
    `**Engineering Verdict:** [${review.decision.verdict}] — ${review.decision.headline}`,
    `**Review Mode:** \`${reviewMode}\` | **Execution Mode:** \`${execMode}\``,
    `**Target Device:** \`${review.project.target_part}\` | **Required Stage:** \`${review.project.required_stage}\``,
    `**Generated (UTC):** \`${review.generated_at_utc}\``,
    `**Largest relevant change:** ${review.decision.largest_relevant_change}`,
    ``,
    `## Revisions Compared`,
    `- Base commit SHA: \`${base.provenance?.git_commit_sha ?? "unrecorded / unverified"}\` | target: \`${base.provenance?.target_id ?? "unrecorded"}\` | spec: \`${base.provenance?.build_spec_sha256 ? base.provenance.build_spec_sha256.slice(0, 12) : "unrecorded"}\` | label: \`${base.provenance?.revision_label ?? base.provenance?.revision ?? "unrecorded"}\` (${base.stage_label ?? "Unavailable"})`,
    `- Candidate commit SHA: \`${cand.provenance?.git_commit_sha ?? "unrecorded / unverified"}\` | target: \`${cand.provenance?.target_id ?? "unrecorded"}\` | spec: \`${cand.provenance?.build_spec_sha256 ? cand.provenance.build_spec_sha256.slice(0, 12) : "unrecorded"}\` | label: \`${cand.provenance?.revision_label ?? cand.provenance?.revision ?? "unrecorded"}\` (${cand.stage_label ?? "Unavailable"})`,
    ``,
    `## Requirement Checks`,
    ...review.checks.map((c) => `- **[${c.status}]** \`${c.id}\` (${c.category}): ${c.message}`),
    ``,
    `## Separated FPGA Resource Utilization`,
    ...review.resources.map(
      (r) =>
        `- \`${r.resource_id}\`: base=${r.base_used ?? "Unavailable"}, candidate=${r.candidate_used ?? "Unavailable"}, delta=${r.delta_display}, capacity=${r.candidate_available ?? "Unavailable"}, remaining=${r.remaining ?? "Unavailable"} [${r.status}]`
    ),
    ``,
    `## Per-Clock Routed Timing`,
    ...review.clocks.map(
      (c) =>
        `- \`${c.clock_name}\`: target=${c.target_mhz ?? "?"} MHz, base=${c.base_achieved_mhz ?? "Unavailable"} MHz, candidate=${c.candidate_achieved_mhz ?? "Unavailable"} MHz, slack=${c.setup_slack_ns !== null ? `${c.setup_slack_ns} ns` : "Unavailable"} [${c.status}]`
    ),
  ];
  return lines.join("\n");
}
