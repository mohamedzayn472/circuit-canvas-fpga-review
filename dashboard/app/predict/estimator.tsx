"use client";
/* Circuit Canvas: immutable run binding, elaboration-first inference, and verified proof evidence. */
import { useEffect, useMemo, useRef, useState, type KeyboardEvent } from "react";
import Link from "next/link";
import DashboardPageLayout from "@/components/dashboard/layout";
import { DEMO_VERILOG } from "@/lib/demo-rtl";
import { buildMarkdownReport, getExplanation, getOptimizationAssessmentFromRun, type CompletedRunRecord } from "@/lib/run-report";
import ProcessorIcon from "@/components/icons/proccesor";
import { AlertCircle, Download, FileCode2, Play, RotateCcw, Upload } from "lucide-react";
import { compareEstimateToMeasured, formatMeasurement, HISTORY_KEY, readHistory, type HistoryEntry } from "@/lib/run-history";
import {
  ALLOWED_TARGETS,
  MAX_SOURCE_BYTES,
  TARGET_INFO,
  type PredictApiErrorResponse,
  type PredictApiSuccessResponse,
  type ShapContribution,
  type TargetId,
} from "@/lib/predict-contract";

const LEGACY_BROKEN_ADDER_FRAGMENT = "assign {cout, sum[0]} = a[0] + b[0] + cin;";

function isValidVerilogFile(name: string) {
  const lower = name.toLowerCase();
  return lower.endsWith(".v") || lower.endsWith(".sv");
}

function utf8ByteLength(text: string): number {
  return new TextEncoder().encode(text).length;
}

function extractModuleNamesFromDraft(code: string): string[] {
  const stripped = code.replace(/\/\/[^\n]*/g, "").replace(/\/\*[\s\S]*?\*\//g, "");
  const matches = Array.from(stripped.matchAll(/\bmodule\s+([A-Za-z_][A-Za-z0-9_$]*)/g));
  return Array.from(new Set(matches.map((m) => m[1])));
}

function deriveDraftDisplayName(code: string, uploadedFileName: string | null): string {
  if (uploadedFileName) return uploadedFileName;
  const names = extractModuleNamesFromDraft(code);
  return names[0] ? `${names[0]}.v` : "untitled_module.v";
}

function safeStorageGet(key: string): string | null {
  try {
    return window.localStorage.getItem(key);
  } catch {
    return null;
  }
}

function safeStorageSet(key: string, value: string): boolean {
  try {
    window.localStorage.setItem(key, value);
    return true;
  } catch {
    return false;
  }
}

function safeStorageRemove(key: string): void {
  try {
    window.localStorage.removeItem(key);
  } catch {
    // Ignore when browser storage is disabled
  }
}

export default function PredictTool({publicDemo}: {publicDemo: boolean}) {
  const [code, setCode] = useState(DEMO_VERILOG);
  const [target, setTarget] = useState<TargetId>("asic");
  const [selectedTopModule, setSelectedTopModule] = useState<string>("");
  const [detectedModules, setDetectedModules] = useState<string[]>(["ripple_adder_4bit"]);
  const [uploadedFileName, setUploadedFileName] = useState<string | null>(null);
  const [isDragging, setIsDragging] = useState(false);
  const [isRunning, setIsRunning] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [errorCode, setErrorCode] = useState<string | null>(null);
  const [compilerDetails, setCompilerDetails] = useState<Record<string, string>>({});
  const [completedRun, setCompletedRun] = useState<CompletedRunRecord | null>(null);
  const [history, setHistory] = useState<HistoryEntry[]>([]);
  const [reportAction, setReportAction] = useState<"idle" | "copied" | "downloaded" | "copy_error">("idle");
  const [optimizationAction, setOptimizationAction] = useState<"idle" | "copied" | "copy_error">("idle");
  const [storageNotice, setStorageNotice] = useState<string | null>(null);

  const fileInputRef = useRef<HTMLInputElement>(null);
  const abortControllerRef = useRef<AbortController | null>(null);
  const activeRequestTokenRef = useRef(0);
  const editorRef = useRef<HTMLTextAreaElement>(null);
  const lineNumbersRef = useRef<HTMLDivElement>(null);
  const syntaxRef = useRef<HTMLPreElement>(null);
  const diagnosticRef = useRef<HTMLDetailsElement>(null);
  const [storageLoaded, setStorageLoaded] = useState(false);

  useEffect(() => {
    const savedDraft = safeStorageGet("aichd-observatory-draft");
    const savedHistory = readHistory();
    const savedTarget = safeStorageGet("aichd-observatory-target");

    if (!publicDemo && savedDraft) {
      if (savedDraft.includes(LEGACY_BROKEN_ADDER_FRAGMENT)) {
        setCode(DEMO_VERILOG);
        safeStorageSet("aichd-observatory-draft", DEMO_VERILOG);
      } else {
        setCode(savedDraft);
        setDetectedModules(extractModuleNamesFromDraft(savedDraft));
      }
    }
    if (!publicDemo && savedTarget && (ALLOWED_TARGETS as readonly string[]).includes(savedTarget)) {
      setTarget(savedTarget as TargetId);
    }
    const draftKey = new URLSearchParams(window.location.search).get("draft");
    const savedRun = savedHistory.find(run => run.key === draftKey);
    if (!publicDemo && savedRun) {
      setCode(savedRun.code);
      setUploadedFileName(savedRun.name ?? null);
      setDetectedModules(extractModuleNamesFromDraft(savedRun.code));
      setSelectedTopModule(savedRun.topModule ?? "");
      if (savedRun.target && ALLOWED_TARGETS.includes(savedRun.target)) setTarget(savedRun.target);
    }
    setHistory(savedHistory);
    setStorageLoaded(true);
    return () => {
      activeRequestTokenRef.current += 1;
      abortControllerRef.current?.abort();
    };
  }, [publicDemo]);

  useEffect(() => {
    if (!publicDemo && storageLoaded && !safeStorageSet("aichd-observatory-draft", code)) {
      setStorageNotice("Browser storage is unavailable or full. Draft changes will not persist.");
    }
  }, [publicDemo, code, storageLoaded]);

  useEffect(() => {
    if (!publicDemo && storageLoaded) safeStorageSet("aichd-observatory-target", target);
  }, [publicDemo, target, storageLoaded]);

  useEffect(() => {
    if (storageLoaded && !safeStorageSet(HISTORY_KEY, JSON.stringify(history))) {
      setStorageNotice("Browser storage is unavailable or full. Saved runs will not persist.");
    }
  }, [history, storageLoaded]);

  useEffect(() => {
    if (errorMsg && diagnosticRef.current) diagnosticRef.current.open = true;
  }, [errorMsg]);

  const cancelPendingRequest = () => {
    activeRequestTokenRef.current += 1;
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
      abortControllerRef.current = null;
    }
    setIsRunning(false);
  };

  const handleCodeChange = (nextCode: string) => {
    cancelPendingRequest();
    setCode(nextCode);
    setSelectedTopModule("");
    setDetectedModules(extractModuleNamesFromDraft(nextCode));
    setErrorMsg(null);
    setErrorCode(null);
  };

  const handleTargetChange = (nextTarget: TargetId) => {
    cancelPendingRequest();
    setTarget(nextTarget);
    setErrorMsg(null);
    setErrorCode(null);
  };

  const handleTopModuleChange = (nextTop: string) => {
    cancelPendingRequest();
    setSelectedTopModule(nextTop);
    setErrorMsg(null);
    setErrorCode(null);
  };

  const loadFile = async (file: File) => {
    cancelPendingRequest();
    const loadToken = activeRequestTokenRef.current;
    if (!isValidVerilogFile(file.name)) {
      setErrorMsg(`Unsupported source “${file.name}”. Choose a .v or .sv file.`);
      setErrorCode("invalid_rtl");
      return;
    }
    if (file.size > MAX_SOURCE_BYTES) {
      setErrorMsg(`File “${file.name}” (${file.size.toLocaleString()} bytes) exceeds the ${MAX_SOURCE_BYTES.toLocaleString()}-byte limit.`);
      setErrorCode("payload_too_large");
      return;
    }
    try {
      const text = await file.text();
      if (loadToken !== activeRequestTokenRef.current) return;
      if (utf8ByteLength(text) > MAX_SOURCE_BYTES) {
        setErrorMsg(`File “${file.name}” exceeds the ${MAX_SOURCE_BYTES.toLocaleString()}-byte limit.`);
        setErrorCode("payload_too_large");
        return;
      }
      setCode(text);
      setUploadedFileName(file.name);
      setSelectedTopModule("");
      setDetectedModules(extractModuleNamesFromDraft(text));
      setErrorMsg(null);
      setErrorCode(null);
    } catch {
      if (loadToken !== activeRequestTokenRef.current) return;
      setErrorMsg(`The source file “${file.name}” could not be read.`);
      setErrorCode("invalid_rtl");
    }
  };

  const runInference = async () => {
    if (!code.trim()) {
      setErrorMsg("Enter or open Verilog before running analysis.");
      setErrorCode("invalid_rtl");
      return;
    }
    const byteCount = utf8ByteLength(code);
    if (byteCount > MAX_SOURCE_BYTES) {
      setErrorMsg(`Source size (${byteCount.toLocaleString()} bytes) exceeds the ${MAX_SOURCE_BYTES.toLocaleString()}-byte limit.`);
      setErrorCode("payload_too_large");
      return;
    }

    cancelPendingRequest();
    const requestToken = activeRequestTokenRef.current + 1;
    activeRequestTokenRef.current = requestToken;
    const controller = new AbortController();
    abortControllerRef.current = controller;

    const submittedCode = code;
    const submittedTarget = target;
    const submittedFilename = deriveDraftDisplayName(submittedCode, uploadedFileName);
    const submittedTop = selectedTopModule;

    setIsRunning(true);
    setErrorMsg(null);
    setErrorCode(null);
    setCompilerDetails({});
    setReportAction("idle");
    setOptimizationAction("idle");

    try {
      const response = await fetch("/api/predict", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        signal: controller.signal,
        body: JSON.stringify({
          code: submittedCode,
          target: submittedTarget,
          filename: submittedFilename,
          ...(submittedTop ? { topModule: submittedTop } : {}),
        }),
      });
      const payload = (await response.json()) as PredictApiSuccessResponse | PredictApiErrorResponse;
      if (requestToken !== activeRequestTokenRef.current) return;

      if (!response.ok || !payload.success) {
        const errPayload = payload as PredictApiErrorResponse;
        if (errPayload.availableModules?.length) {
          setDetectedModules(errPayload.availableModules);
        } else if (errPayload.candidateTops?.length) {
          setDetectedModules(errPayload.candidateTops);
        }
        setCompletedRun(null);
        setErrorCode(errPayload.error_code ?? "internal_error");
        setErrorMsg(errPayload.error ?? "Inference could not complete.");
        setCompilerDetails(errPayload.diagnostics ?? {});
        return;
      }

      const now = new Date();
      const record: CompletedRunRecord = {
        id: payload.metadata.requestId,
        requestId: payload.metadata.requestId,
        sourceDigest: payload.metadata.sourceDigest,
        submittedFilename: payload.metadata.submittedFilename,
        submittedCode,
        topModule: payload.metadata.topModule,
        availableModules: payload.metadata.availableModules,
        target: payload.metadata.target,
        targetLabel: payload.metadata.targetLabel,
        deviceFamily: payload.metadata.deviceFamily,
        modelSha256: payload.metadata.modelSha256,
        runId: payload.metadata.runId,
        completedAtIso: payload.metadata.completedAt,
        completedAtDisplay: (Number.isFinite(Date.parse(payload.metadata.completedAt)) ? new Date(payload.metadata.completedAt) : now).toLocaleString([], {
          year: "numeric",
          month: "short",
          day: "2-digit",
          hour: "2-digit",
          minute: "2-digit",
        }),
        response: payload,
      };

      setCompletedRun(record);
      setDetectedModules(payload.metadata.availableModules);
      setSelectedTopModule(payload.metadata.topModule);

      const historyKey = `${record.sourceDigest}:${record.topModule}:${record.target}:${record.modelSha256}`;
      const topFeat = payload.shapValues[0]?.feature ?? "structural evidence";
      const entry: HistoryEntry = {
        key: historyKey,
        id: record.id,
        name: record.submittedFilename,
        topModule: record.topModule,
        target: record.target,
        targetLabel: record.targetLabel,
        sourceDigest: record.sourceDigest,
        modelSha256: record.modelSha256,
        timestamp: record.completedAtDisplay,
        predictedCells: payload.mlEstimate.predictedCells,
        preAbcGenericCellEstimate: payload.preAbcGenericCellEstimate,
        synthesizedCells: payload.measuredSynthesis.cellCount,
        topFeature: topFeat,
        runId: record.runId,
        deviceFamily: record.deviceFamily,
        estimateUnit: payload.mlEstimate.unitDisplay,
        synthesisUnit: payload.measuredSynthesis.unitDisplay,
        yosysVersion: payload.measuredSynthesis.yosysVersion,
        synthesisFlow: payload.measuredSynthesis.flow,
        logicLevels: payload.measuredSynthesis.logicLevels,
        resources: payload.measuredSynthesis.resources,
        equivalence: payload.optimization.functionalEquivalence,
        proofScope: payload.optimization.boundedVerification?.status
          ? 'Independent simulation: ' + payload.optimization.boundedVerification.status
          : undefined,
        code: submittedCode,
      };
      setHistory((prev) => [entry, ...prev.filter((item) => item.key !== historyKey)].slice(0, 8));
    } catch (err) {
      if (err instanceof DOMException && err.name === "AbortError") return;
      if (requestToken !== activeRequestTokenRef.current) return;
      setCompletedRun(null);
      setErrorCode("internal_error");
      setErrorMsg(err instanceof Error ? err.message : "The inference request could not be completed.");
    } finally {
      if (requestToken === activeRequestTokenRef.current) {
        abortControllerRef.current = null;
        setIsRunning(false);
      }
    }
  };

  const resetDraft = () => {
    cancelPendingRequest();
    setCode(DEMO_VERILOG);
    setUploadedFileName(null);
    setSelectedTopModule("");
    setDetectedModules(["ripple_adder_4bit"]);
    setErrorMsg(null);
    setErrorCode(null);
    setReportAction("idle");
    setOptimizationAction("idle");
  };

  const clearLocalData = () => {
    cancelPendingRequest();
    setHistory([]);
    safeStorageRemove("aichd-observatory-history");
    safeStorageRemove("aichd-observatory-draft");
    safeStorageRemove("aichd-observatory-target");
    setCompletedRun(null);
    setCode(DEMO_VERILOG);
    setUploadedFileName(null);
    setTarget("asic");
    setSelectedTopModule("");
    setDetectedModules(["ripple_adder_4bit"]);
    setErrorMsg(null);
    setErrorCode(null);
    setStorageNotice("Cleared retained RTL draft and local observation history from browser storage.");
  };

  const isDraftDirty = useMemo(() => {
    if (!completedRun) return false;
    if (code !== completedRun.submittedCode || deriveDraftDisplayName(code, uploadedFileName) !== completedRun.submittedFilename) return true;
    if (target !== completedRun.target) return true;
    if (selectedTopModule && selectedTopModule !== completedRun.topModule) return true;
    return false;
  }, [completedRun, code, target, selectedTopModule, uploadedFileName]);

  const draftBytes = useMemo(() => utf8ByteLength(code), [code]);
  const lineCount = useMemo(() => (code ? code.split("\n").length : 0), [code]);
  const draftDisplayName = deriveDraftDisplayName(code, uploadedFileName);

  const runMl = completedRun?.response.mlEstimate ?? null;
  const structuralInfo = completedRun?.response.structuralEstimate;
  const structuralEstimate = structuralInfo?.available
    ? (structuralInfo.estimatedCells ?? completedRun?.response.preAbcGenericCellEstimate)
    : completedRun?.target === "asic"
      ? completedRun?.response.preAbcGenericCellEstimate
      : undefined;
  const runSynth = completedRun?.response.measuredSynthesis ?? null;
  const runFeatures = completedRun?.response.features ?? null;
  const runShap: ShapContribution[] = completedRun?.response.shapValues ?? [];
  const topFeature = runShap[0]?.feature ?? "Awaiting analysis";
  const topImpact = runShap[0]?.importance;
  const explanation = getExplanation(topFeature, topImpact, runMl?.expectedValue);
  const optimization = getOptimizationAssessmentFromRun(completedRun);
  const isAsicRun = completedRun?.target === "asic";
  const structuralGap = compareEstimateToMeasured(structuralEstimate, runSynth?.cellCount, Boolean(completedRun && isAsicRun));
  const mlGap = compareEstimateToMeasured(runMl?.rawPrediction, runSynth?.cellCount, Boolean(completedRun && isAsicRun));

  const reportText = useMemo(() => (completedRun ? buildMarkdownReport(completedRun) : ""), [completedRun]);

  const downloadReport = () => {
    if (!completedRun || !reportText) return;
    const baseName = completedRun.submittedFilename.replace(/\.(v|sv)$/i, "");
    const url = URL.createObjectURL(new Blob([reportText], { type: "text/markdown;charset=utf-8" }));
    const link = document.createElement("a");
    link.href = url;
    link.download = `${baseName}-${completedRun.target}-aichd-report.md`;
    link.click();
    window.setTimeout(() => URL.revokeObjectURL(url), 1000);
    setReportAction("downloaded");
  };

  const copyReport = async () => {
    if (!reportText) return;
    try {
      await navigator.clipboard.writeText(reportText);
      setReportAction("copied");
    } catch {
      setReportAction("copy_error");
    }
  };

  const copyOptimizedCode = async () => {
    if (!optimization.optimizedCode) return;
    try {
      await navigator.clipboard.writeText(optimization.optimizedCode);
      setOptimizationAction("copied");
    } catch {
      setOptimizationAction("copy_error");
    }
  };

  const loadOptimizedDraft = () => {
    if (!optimization.optimizedCode) return;
    cancelPendingRequest();
    setCode(optimization.optimizedCode);
    setDetectedModules(extractModuleNamesFromDraft(optimization.optimizedCode));
    setUploadedFileName(null);
    setSelectedTopModule(completedRun?.topModule ?? "");
    setErrorMsg(null);
    setErrorCode(null);
    setOptimizationAction("idle");
  };

  const topModuleOptions = Array.from(new Set([selectedTopModule, ...detectedModules])).filter(Boolean);
  const formal = completedRun?.response.optimization.functionalEquivalence;
  const bounded = completedRun?.response.optimization.boundedVerification;
  const diagnostics = completedRun?.response.optimization.synthesisDiagnostics;
  const diagnosticEntries = Object.entries(diagnostics ?? {}).filter(([, message]) => Boolean(message));
  const [captureTab, setCaptureTab] = useState(false);
  const syntaxTokens = useMemo(() => code.length > 100_000 ? null : highlightVerilog(code), [code]);

  function handleEditorKeys(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Escape") setCaptureTab(false);
    if (event.key !== "Tab" || event.shiftKey || !captureTab) return;
    event.preventDefault();
    const editor = event.currentTarget;
    const start = editor.selectionStart;
    handleCodeChange(code.slice(0, start) + "  " + code.slice(editor.selectionEnd));
    requestAnimationFrame(() => editor.setSelectionRange(start + 2, start + 2));
  }

  return (
    <DashboardPageLayout header={{ title: "RTL workbench", description: "Estimate generic cells, inspect Yosys synthesis, and review rewrite verification.", icon: ProcessorIcon }}>
      {storageNotice && <p className="rtl-notice" role="status">{storageNotice}</p>}
      <div className="rtl-workspace">
        <section className="rtl-panel rtl-source" aria-label="RTL source">
          <div className="rtl-panel-title">
            <FileCode2 size={17} aria-hidden="true" />
            <strong title={draftDisplayName}>{draftDisplayName}</strong>
            {isDraftDirty && <span className="rtl-state">Modified since run</span>}
          </div>
          <div className="rtl-source-controls">
            <label>Top module<select disabled={publicDemo} value={selectedTopModule} onChange={e => handleTopModuleChange(e.target.value)}>
              <option value="">Auto-detect</option>
              {topModuleOptions.map(module => <option key={module}>{module}</option>)}
            </select></label>
            <label>Synthesis target<select disabled={publicDemo} value={target} onChange={e => handleTargetChange(e.target.value as TargetId)}>
              {ALLOWED_TARGETS.map(value => <option key={value} value={value}>{TARGET_INFO[value].label}{value === "xilinx" ? " (xc7)" : value === "intel" ? " (MAX 10)" : ""}</option>)}
            </select></label>
            <button className="rtl-primary" id="btn-predict-run" type="button" onClick={runInference} disabled={isRunning}>
              <Play size={14} aria-hidden="true" />{isRunning ? "Analyzing…" : "Run analysis"}
            </button>
          </div>
          <div className={`rtl-editor${isDragging ? " rtl-dragging" : ""}`}
            onDragOver={event => { event.preventDefault(); setIsDragging(true); }}
            onDragLeave={() => setIsDragging(false)}
            onDrop={event => {
              event.preventDefault();
              setIsDragging(false);
              const file = event.dataTransfer.files[0];
              if (!publicDemo && file) void loadFile(file);
            }}>
            <div ref={lineNumbersRef} className="rtl-line-numbers" aria-hidden="true">
              {Array.from({ length: Math.min(Math.max(1, lineCount), 3000) }, (_, i) => i + 1).join("\n")}
            </div>
            <div className={`rtl-editor-text${syntaxTokens ? " rtl-highlighted" : ""}`}>
            {syntaxTokens && <pre ref={syntaxRef} aria-hidden="true">{syntaxTokens}{"\n"}</pre>}
            <textarea readOnly={publicDemo} ref={editorRef} aria-label="Verilog source code" aria-describedby="rtl-editor-help"
              value={code} onChange={event => handleCodeChange(event.target.value)} spellCheck={false} wrap="off"
              onKeyDown={publicDemo ? undefined : handleEditorKeys} onScroll={event => {
                if (lineNumbersRef.current) lineNumbersRef.current.scrollTop = event.currentTarget.scrollTop;
                if (syntaxRef.current) {
                  syntaxRef.current.scrollTop = event.currentTarget.scrollTop;
                  syntaxRef.current.scrollLeft = event.currentTarget.scrollLeft;
                }
              }} />
            </div>
          </div>
          <div className="rtl-file-actions">
            {publicDemo ? <span id="rtl-editor-help">Public demo · Run the bundled 4-bit adder. Open the local workspace to analyze your own RTL.</span> : <>
            <input ref={fileInputRef} type="file" accept=".v,.sv" hidden onChange={event => {
              const file = event.target.files?.[0];
              if (!publicDemo && file) void loadFile(file);
              event.target.value = "";
            }} />
            <button type="button" onClick={() => fileInputRef.current?.click()}><Upload size={14} aria-hidden="true" /> Open file</button>
            <button type="button" onClick={resetDraft}><RotateCcw size={14} aria-hidden="true" /> Restore example</button>
            <label id="rtl-editor-help"><input type="checkbox" checked={captureTab} onChange={e => setCaptureTab(e.target.checked)} /> Tab indents (Esc to exit)</label></>}
            <small>{lineCount.toLocaleString()} {lineCount === 1 ? "line" : "lines"} · {draftBytes.toLocaleString()} bytes</small>
          </div>
          <details className={`rtl-diagnostics${errorMsg ? " rtl-diagnostics-error" : ""}`} ref={diagnosticRef}>
            <summary><AlertCircle size={15} aria-hidden="true" /> Diagnostics <small>{errorMsg ? "Analysis failed" : diagnosticEntries.length ? `${diagnosticEntries.length} from last run` : "No messages"}</small></summary>
            {errorMsg ? <div role="alert"><strong>{errorCode === "ambiguous_top" ? "Select a top module and rerun" :
              errorCode === "unavailable_tooling" ? "Synthesis tooling unavailable" : "Analysis could not complete"}</strong><pre>{errorMsg}</pre>
              {Object.entries(compilerDetails).map(([tool, message]) => message !== errorMsg &&
                <section key={tool}><strong>{tool}</strong><pre>{message}</pre></section>)}
            </div> :
              diagnosticEntries.length ? <div><p>{completedRun?.submittedFilename} · {completedRun?.targetLabel}</p>
                {diagnosticEntries.map(([phase, message]) => <section key={phase}><strong>Yosys · {phase}</strong><pre>{message}</pre></section>)}
              </div> : <p>No compiler or synthesis diagnostics to display.</p>}
          </details>
        </section>
        <aside className="rtl-panel rtl-inspector" aria-label="Run results">
          <div className="rtl-panel-title"><h2>Run results</h2>{completedRun && <button type="button" onClick={downloadReport} aria-label="Download report"><Download size={15} aria-hidden="true" /> Report</button>}</div>
          {isRunning && <p className="rtl-notice" role="status">Analyzing {draftDisplayName} · {TARGET_INFO[target].label}</p>}
          {completedRun ? <div className="rtl-run-meta">
            <strong>{completedRun.submittedFilename}</strong>
            <span>{completedRun.topModule} · {completedRun.targetLabel}</span>
            <small>{isDraftDirty || isRunning || errorMsg ? "Previous completed run" : completedRun.completedAtDisplay}</small>
          </div> : <p className="rtl-run-meta">{isRunning ? "Waiting for the tool response." : "Run the example or open your own .v or .sv file."}</p>}
          {errorMsg && !completedRun && !isRunning && (
            <p className="rtl-notice rtl-diagnostics-error" role="alert">
              Analysis failed — no estimate or synthesis measurement is available for {draftDisplayName}. See Diagnostics.
            </p>
          )}
          <dl className="rtl-result-list">
            <div>
              <dt>1. Pre-synthesis estimate</dt>
              {!completedRun ? (
                <dd>—</dd>
              ) : isAsicRun ? (
                <>
                  <dd>{formatMeasurement(structuralEstimate, "generic cells")}</dd>
                  <small>
                    Structural (`synth -noabc`, partial synthesis — not ML-only)
                    {structuralInfo?.breakdown ? ` · ${structuralInfo.breakdown.sequentialCells} seq, ${structuralInfo.breakdown.muxDualVarCells + structuralInfo.breakdown.muxConstCells} mux, ${structuralInfo.breakdown.logic2InCells} comb` : ""}
                    <br />
                    ML Random Forest (target-independent): {runMl ? formatMeasurement(runMl.predictedCells, runMl.unitDisplay) : "Unavailable"} (raw {runMl?.rawPrediction.toFixed(2)})
                  </small>
                </>
              ) : (
                <>
                  <dd>Comparable estimate unavailable</dd>
                  <small>
                    {structuralInfo?.reason ?? `Estimators predict generic ASIC cells rather than ${completedRun.targetLabel} resources.`}
                  </small>
                </>
              )}
            </div>
            <div>
              <dt>2. Measured Yosys synthesis</dt>
              <dd>{runSynth ? formatMeasurement(runSynth.cellCount, runSynth.unitDisplay) : "—"}</dd>
              {runSynth && (
                <small>
                  {runSynth.flow || completedRun?.deviceFamily}
                  {runSynth.logicLevels != null ? ` · ${runSynth.logicLevels} logic levels` : ""}
                  {completedRun?.target !== "asic" && Object.keys(runSynth.resources ?? {}).length > 0 && (
                    <>
                      <br />
                      {Object.entries(runSynth.resources)
                        .filter(([, val]) => val > 0)
                        .map(([k, val]) => `${k}: ${val}`)
                        .join(", ") || "No fabric primitives mapped"}
                    </>
                  )}
                  {(runSynth.blackboxCount ?? 0) > 0 && (
                    <>
                      <br />
                      Excluded blackbox instances: {runSynth.blackboxCount}
                    </>
                  )}
                  {(runSynth.retainedMemories ?? 0) > 0 && (
                    <>
                      <br />
                      Retained unmapped memories: {runSynth.retainedMemories} ({runSynth.retainedMemoryBits ?? 0} bits)
                    </>
                  )}
                </small>
              )}
            </div>
            <div>
              <dt>3. Estimate vs. measured gap</dt>
              {!completedRun ? (
                <dd>—</dd>
              ) : isAsicRun ? (
                <>
                  <dd>{structuralGap.summary}</dd>
                  <small>
                    Structural vs. measured ({structuralEstimate} vs. {runSynth?.cellCount})
                    <br />
                    ML vs. measured: {mlGap.summary} (unrounded {runMl?.rawPrediction.toFixed(2)} vs. {runSynth?.cellCount})
                  </small>
                </>
              ) : (
                <>
                  <dd>Comparable estimate unavailable</dd>
                  <small>Generic ASIC cell estimates cannot be subtracted from {runSynth?.unitDisplay ?? "FPGA resources"}.</small>
                </>
              )}
            </div>
            <div><dt>Rewrite equivalence</dt><dd>{formal && formal !== "N/A" ? formal : completedRun ? "No proof reported" : "—"}</dd>
              {bounded?.status && <small>Independent simulation: {bounded.status}</small>}</div>
          </dl>
          {completedRun && <>
            <details className="rtl-expando"><summary>Random Forest estimate and SHAP</summary><div>
              {runMl && <p><strong>{formatMeasurement(runMl.predictedCells, runMl.unitDisplay)}</strong><br />
                Generic-cell prediction from source features. {runMl.applicability.inDomain ? "Within evaluated feature ranges." : "Outside evaluated feature ranges."}
                {completedRun.target !== "asic" && " FPGA resources use a separate unit."}</p>}
              <p>{explanation.summary}</p>
              {runMl && <ul>{runMl.applicability.reasons.map(reason => <li key={reason}>{reason}</li>)}</ul>}
              {runShap.length ? <dl className="rtl-key-values">{runShap.map(item => <div key={item.feature}><dt>{item.feature}</dt><dd>{item.importance.toFixed(3)}</dd></div>)}</dl> : <p>No attributions returned.</p>}
              <h3>Extracted features</h3>
              <dl className="rtl-key-values">{Object.entries(runFeatures ?? {}).map(([key, value]) => <div key={key}><dt>{key}</dt><dd>{value}</dd></div>)}</dl>
            </div></details>
            <details className="rtl-expando"><summary>Synthesis and provenance</summary><div>
              <p>{completedRun.deviceFamily}</p>
              <dl className="rtl-key-values">
                <div><dt>Source SHA-256</dt><dd>{completedRun.sourceDigest}</dd></div>
                <div><dt>Model SHA-256</dt><dd>{completedRun.modelSha256}</dd></div>
                <div><dt>Model bundle</dt><dd>{completedRun.runId}</dd></div>
                <div><dt>Yosys version</dt><dd>{runSynth?.yosysVersion || "Unavailable"}</dd></div>
                <div><dt>Synthesis flow</dt><dd>{runSynth?.flow || "Unavailable"}</dd></div>
                {Object.entries(runSynth?.resources ?? {}).map(([key, value]) => <div key={key}><dt>{key}</dt><dd>{value}</dd></div>)}
              </dl>
            </div></details>
            <details className="rtl-expando"><summary>Optimization</summary><div>
              <h3>{optimization.title}</h3><p>{optimization.summary}</p>
              <ul>{optimization.changes.map((change, index) => <li key={index}>{change}</li>)}</ul>
              {optimization.optimizedCode && <>
                <pre>{optimization.optimizedCode}</pre>
                <button type="button" onClick={copyOptimizedCode}>Copy candidate</button>{" "}
                {!publicDemo && <button type="button" onClick={() => { loadOptimizedDraft(); editorRef.current?.focus(); }}>Load candidate as draft</button>}
                {optimizationAction !== "idle" && <p role="status">{optimizationAction === "copied" ? "Candidate copied." : "Clipboard access unavailable."}</p>}
              </>}
            </div></details>
            <details className="rtl-expando"><summary>Report and saved runs</summary><div>
              <button type="button" onClick={copyReport}>Copy report</button>
              <Link href="/runs">Run history ({history.length})</Link>
              {reportAction !== "idle" && <p role="status">{reportAction === "copied" ? "Report copied." : reportAction === "downloaded" ? "Report downloaded." : "Clipboard access unavailable. Download the report instead."}</p>}
            </div></details>
          </>}
        </aside>
      </div>
      <div className="rtl-workbench-footer"><button type="button" onClick={clearLocalData}>Clear local data</button></div>
    </DashboardPageLayout>
  );
}

const keywords = new Set("module endmodule input output inout wire reg logic assign always always_comb always_ff begin end if else case endcase default parameter localparam generate endgenerate for posedge negedge function endfunction integer signed unsigned".split(" "));

function highlightVerilog(source: string) {
  return source.split(/(\/\/[^\n]*|\/\*[\s\S]*?\*\/|"(?:\\.|[^"\\])*"|\b\d+(?:'[sS]?[bBoOdDhH][0-9a-fA-F_xXzZ?]+)?\b|\b[A-Za-z_]\w*\b)/g).map((token, i) => {
    if (i % 2 === 0) return token;
    const kind = token.startsWith("/") ? "comment" : token.startsWith('"') || /^\d/.test(token) ? "literal" : keywords.has(token) ? "keyword" : "";
    return kind ? <span key={i} className={`rtl-token-${kind}`}>{token}</span> : token;
  });
}
