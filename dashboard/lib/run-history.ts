import type { TargetId } from "./predict-contract";

export const HISTORY_KEY = "aichd-observatory-history";

export type HistoryEntry = {
  key: string;
  id?: string;
  name?: string;
  topModule?: string;
  target?: TargetId;
  targetLabel?: string;
  sourceDigest?: string;
  modelSha256?: string;
  runId?: string;
  timestamp?: string;
  predictedCells?: number;
  preAbcGenericCellEstimate?: number;
  synthesizedCells?: number;
  topFeature?: string;
  code: string;
  estimateUnit?: string;
  synthesisUnit?: string;
  deviceFamily?: string;
  yosysVersion?: string;
  synthesisFlow?: string;
  logicLevels?: number | null;
  resources?: Record<string, number>;
  equivalence?: string;
  proofScope?: string;
};

export function readHistory(): HistoryEntry[] {
  try {
    const data: unknown = JSON.parse(window.localStorage.getItem(HISTORY_KEY) ?? "[]");
    if (!Array.isArray(data)) return [];
    return data.flatMap((entry, index) => {
      if (!entry || typeof entry.code !== "string") return [];
      const key = typeof entry.key === "string" ? entry.key : `legacy:${entry.id ?? index}`;
      return [{ ...entry, key, predictedCells: entry.predictedCells ?? entry.gateCount }];
    });
  } catch {
    return [];
  }
}

export function runLabel(run: HistoryEntry) {
  return [run.name ?? "Unnamed source", run.topModule, run.targetLabel, run.timestamp].filter(Boolean).join(" · ");
}

export function formatMeasurement(value: number | null | undefined, unit?: string) {
  if (typeof value !== "number" || !Number.isFinite(value)) return "Unavailable";
  return `${value.toLocaleString()} ${unit ?? "(unit unavailable)"}`;
}

export function describeDelta(left: number | null | undefined, right: number | null | undefined, comparable: boolean) {
  if (typeof left !== "number" || typeof right !== "number" || !Number.isFinite(left) || !Number.isFinite(right)) return "Missing measurement";
  if (!comparable) return "Different or unrecorded measurement conditions";
  const difference = right - left;
  const signed = (n: number) => `${n > 0 ? "+" : ""}${n.toLocaleString(undefined, { maximumFractionDigits: 2 })}`;
  return `${signed(difference)} ${left ? `(${signed(difference * 100 / left)}%)` : "(zero baseline)"}`;
}

export type EstimateComparison = {
  comparable: boolean;
  absError: number | null;
  signedError: number | null;
  pctError: number | null;
  isExactZero: boolean;
  summary: string;
};

export function compareEstimateToMeasured(
  estimate: number | null | undefined,
  measured: number | null | undefined,
  comparable: boolean
): EstimateComparison {
  if (
    !comparable ||
    typeof estimate !== "number" ||
    typeof measured !== "number" ||
    !Number.isFinite(estimate) ||
    !Number.isFinite(measured)
  ) {
    return {
      comparable: false,
      absError: null,
      signedError: null,
      pctError: null,
      isExactZero: false,
      summary: "Comparable estimate unavailable",
    };
  }

  const absError = Math.abs(estimate - measured);
  const signedError = estimate - measured;

  if (estimate === 0 && measured === 0) {
    return {
      comparable: true,
      absError: 0,
      signedError: 0,
      pctError: null,
      isExactZero: true,
      summary: "Exact match · 0 cells",
    };
  }

  const formattedAbs = Number.isInteger(absError)
    ? absError.toLocaleString()
    : absError.toLocaleString(undefined, { maximumFractionDigits: 2 });

  if (measured === 0 && estimate > 0) {
    return {
      comparable: true,
      absError,
      signedError,
      pctError: null,
      isExactZero: false,
      summary: `+${formattedAbs} cells · percentage error unavailable (measured = 0)`,
    };
  }

  if (measured > 0) {
    const pctError = (absError / measured) * 100;
    return {
      comparable: true,
      absError,
      signedError,
      pctError,
      isExactZero: false,
      summary: `${formattedAbs} cells (${pctError.toFixed(1)}%)`,
    };
  }

  return {
    comparable: false,
    absError: null,
    signedError: null,
    pctError: null,
    isExactZero: false,
    summary: "Comparable estimate unavailable",
  };
}

export function canCompareSynthesis(baseline: HistoryEntry, candidate: HistoryEntry) {
  return Boolean(baseline.target && baseline.target === candidate.target &&
    baseline.deviceFamily && baseline.deviceFamily === candidate.deviceFamily &&
    baseline.synthesisUnit && baseline.synthesisUnit === candidate.synthesisUnit &&
    baseline.yosysVersion && baseline.yosysVersion === candidate.yosysVersion &&
    baseline.synthesisFlow && baseline.synthesisFlow === candidate.synthesisFlow);
}
