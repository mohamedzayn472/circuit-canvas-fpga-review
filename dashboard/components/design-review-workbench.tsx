"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  CheckCircle2,
  Download,
  FileJson,
  FolderGit2,
  GitCompareArrows,
  HelpCircle,
  Play,
  Upload,
  XCircle,
} from "lucide-react";
import DashboardPageLayout from "@/components/dashboard/layout";
import SavedRuns from "@/components/saved-runs";
import {
  parseDesignReviewJson,
  readReviewHistory,
  renderReviewMarkdownClient,
  saveReviewToHistory,
  type DesignReviewDocument,
  type ReviewHistoryEntry,
  type ReviewStatus,
} from "@/lib/design-review";

type ExampleCaseItem = {
  id: string;
  label: string;
  description: string;
  review: DesignReviewDocument;
};

function StatusBadge({ status }: { status: ReviewStatus | string }) {
  if (status === "PASS") {
    return (
      <span className="rtl-badge rtl-badge-pass">
        <CheckCircle2 size={13} aria-hidden="true" /> [PASS]
      </span>
    );
  }
  if (status === "FAIL") {
    return (
      <span className="rtl-badge rtl-badge-fail">
        <XCircle size={13} aria-hidden="true" /> [FAIL]
      </span>
    );
  }
  if (status === "INCOMPLETE" || status === "NOT_COMPARABLE") {
    return (
      <span className="rtl-badge rtl-badge-warn">
        <AlertTriangle size={13} aria-hidden="true" /> [{status === "NOT_COMPARABLE" ? "NOT COMPARABLE" : status}]
      </span>
    );
  }
  return (
    <span className="rtl-badge rtl-badge-muted">
      <HelpCircle size={13} aria-hidden="true" /> [{status}]
    </span>
  );
}

function fmtNum(val: number | null | undefined, suffix = ""): string {
  if (typeof val !== "number" || !Number.isFinite(val)) return "Unavailable";
  return `${Number.isInteger(val) ? val.toLocaleString() : val.toFixed(2)}${suffix}`;
}

function triggerDownload(filename: string, content: string, mime: string) {
  const blob = new Blob([content], { type: mime });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

export default function DesignReviewWorkbench() {
  const [examples, setExamples] = useState<ExampleCaseItem[]>([]);
  const [selectedExampleId, setSelectedExampleId] = useState<string>("");
  const [history, setHistory] = useState<ReviewHistoryEntry[]>([]);
  const [activeReview, setActiveReview] = useState<DesignReviewDocument | null>(null);
  const [activeSourceLabel, setActiveSourceLabel] = useState<string>("");
  const [activeMarkdown, setActiveMarkdown] = useState<string>("");
  const [activeHtml, setActiveHtml] = useState<string>("");
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [isBusy, setIsBusy] = useState<boolean>(false);
  const [localDirCompareEnabled, setLocalDirCompareEnabled] = useState<boolean>(false);
  const [publicDemoMode, setPublicDemoMode] = useState<boolean>(false);
  const [modeTab, setModeTab] = useState<"fpga" | "legacy-predict">("fpga");

  const [baseDirInput, setBaseDirInput] = useState("examples/streaming_daq/builds/rev_a_fifo16");
  const [candDirInput, setCandDirInput] = useState("examples/streaming_daq/builds/rev_b_fifo512");
  const [configPathInput, setConfigPathInput] = useState("examples/streaming_daq/daq_project.yaml");

  const fileInputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    const saved = readReviewHistory();
    setHistory(saved);
    const params = new URLSearchParams(window.location.search);
    const reviewIdParam = params.get("reviewId");
    const legacyCompare = params.get("baseline") || params.get("candidate");
    if (legacyCompare) {
      setModeTab("legacy-predict");
    }

    fetch("/api/reviews/examples")
      .then((res) => res.json())
      .then((data) => {
        if (typeof data?.publicDemoMode === "boolean") {
          setPublicDemoMode(data.publicDemoMode);
        }
        if (typeof data?.localDirCompareEnabled === "boolean") {
          setLocalDirCompareEnabled(data.localDirCompareEnabled);
        }
        if (data?.ok && Array.isArray(data.examples)) {
          setExamples(data.examples);
          if (reviewIdParam) {
            const match = saved.find((s) => s.id === reviewIdParam);
            if (match) {
              setActiveReview(match.review);
              setActiveSourceLabel(match.sourceLabel);
              return;
            }
          }
          if (saved.length > 0 && !reviewIdParam) {
            // Prefer bundled verified default first if history has stale items, or restore latest
            const firstEx = data.examples[0];
            if (firstEx) {
              setSelectedExampleId(firstEx.id);
              setActiveReview(firstEx.review);
              setActiveSourceLabel(firstEx.label);
              return;
            }
          }
          if (data.examples[0]) {
            setSelectedExampleId(data.examples[0].id);
            setActiveReview(data.examples[0].review);
            setActiveSourceLabel(data.examples[0].label);
          }
        }
      })
      .catch(() => {
        if (saved[0]) {
          setActiveReview(saved[0].review);
          setActiveSourceLabel(saved[0].sourceLabel);
        }
      });
  }, []);

  function commitReview(review: DesignReviewDocument, label: string, persistHistory = true, md?: string, htmlStr?: string) {
    setErrorMsg(null);
    setActiveReview(review);
    setActiveSourceLabel(label);
    setActiveMarkdown(md ?? renderReviewMarkdownClient(review));
    setActiveHtml(htmlStr ?? "");
    if (persistHistory) {
      const updated = saveReviewToHistory({
        id: `${review.project.name}:${review.generated_at_utc}`,
        savedAtIso: new Date().toISOString(),
        sourceLabel: label,
        review,
      });
      setHistory(updated);
    }
  }

  function handleSelectExample(id: string) {
    setSelectedExampleId(id);
    const ex = examples.find((item) => item.id === id);
    if (!ex) return;
    setErrorMsg(null);
    commitReview(ex.review, ex.label, false);
  }

  async function handleFileImport(file: File | undefined) {
    if (!file) return;
    // Clear any previous green/active review BEFORE validating new input so stale PASS never persists
    setActiveReview(null);
    setActiveSourceLabel("");
    setActiveMarkdown("");
    setActiveHtml("");
    setErrorMsg(null);

    try {
      const text = await file.text();
      const parsed = parseDesignReviewJson(text);
      if (!parsed.ok) {
        setErrorMsg(`Failed to import "${file.name}": ${parsed.error}`);
        return;
      }
      commitReview(parsed.review, `Imported: ${file.name}`, true);
    } catch (err) {
      setErrorMsg(`Failed to read "${file.name}": ${err instanceof Error ? err.message : "unknown read error"}`);
    }
  }

  async function handleCompareDirectories() {
    setIsBusy(true);
    setErrorMsg(null);
    setActiveReview(null);
    setActiveMarkdown("");
    setActiveHtml("");

    try {
      const res = await fetch("/api/reviews/compare", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          mode: "compare_dirs",
          baseDir: baseDirInput,
          candidateDir: candDirInput,
          configPath: configPathInput,
        }),
      });
      const data = await res.json();
      if (!res.ok || !data?.ok || !data.review) {
        setErrorMsg(data?.error || "Directory comparison failed.");
        return;
      }
      commitReview(
        data.review as DesignReviewDocument,
        `${candDirInput.split("/").pop()} vs ${baseDirInput.split("/").pop()}`,
        true,
        typeof data.markdown === "string" ? data.markdown : undefined,
        typeof data.html === "string" ? data.html : undefined
      );
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Network error while comparing build directories.");
    } finally {
      setIsBusy(false);
    }
  }

  const base = activeReview?.builds?.base;
  const cand = activeReview?.builds?.candidate;

  return (
    <DashboardPageLayout
      header={{
        title: "Compare revisions",
        description:
          "Authoritative FPGA design-change review using native Yosys + nextpnr-ecp5 build reports, clock targets, and project reserves.",
        icon: GitCompareArrows,
      }}
    >
      <div className="rtl-tab-strip" role="tablist" aria-label="Comparison workflows">
        <button
          type="button"
          role="tab"
          aria-selected={modeTab === "fpga"}
          className={modeTab === "fpga" ? "rtl-tab-active" : ""}
          onClick={() => setModeTab("fpga")}
        >
          FPGA Build Revision Review (Primary)
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={modeTab === "legacy-predict"}
          className={modeTab === "legacy-predict" ? "rtl-tab-active" : ""}
          onClick={() => setModeTab("legacy-predict")}
        >
          Single-RTL Exploration Runs (/predict)
        </button>
      </div>

      {modeTab === "legacy-predict" ? (
        <SavedRuns compare embedded />
      ) : (
        <>
          <section className="rtl-panel rtl-detail" aria-label="Load or compare FPGA builds">
            <div className="rtl-review-toolbar">
              <label>
                Bundled ECP5 case study
                <select
                  aria-label="Bundled ECP5 case study"
                  value={selectedExampleId}
                  onChange={(e) => handleSelectExample(e.target.value)}
                >
                  <option value="">Select a bundled review</option>
                  {examples.map((ex) => (
                    <option key={ex.id} value={ex.id}>
                      {ex.label}
                    </option>
                  ))}
                </select>
              </label>

              {history.length > 0 && (
                <label>
                  Reopen saved review ({history.length})
                  <select
                    aria-label="Reopen saved review"
                    value=""
                    onChange={(e) => {
                      const entry = history.find((item) => item.id === e.target.value);
                      if (entry) commitReview(entry.review, entry.sourceLabel, false);
                    }}
                  >
                    <option value="">Choose saved review…</option>
                    {history.map((entry) => (
                      <option key={entry.id} value={entry.id}>
                        [{entry.review.decision.verdict}] {entry.sourceLabel} ({entry.review.project.target_part})
                      </option>
                    ))}
                  </select>
                </label>
              )}

              <div className="rtl-toolbar-actions">
                <input
                  ref={fileInputRef}
                  type="file"
                  accept=".json,application/json"
                  className="sr-only"
                  aria-label="Import review.json file"
                  onChange={(e) => {
                    void handleFileImport(e.target.files?.[0]);
                    e.target.value = "";
                  }}
                />
                <button type="button" onClick={() => fileInputRef.current?.click()}>
                  <Upload size={14} aria-hidden="true" /> Import review.json
                </button>
                {activeReview && (
                  <>
                    <button
                      type="button"
                      onClick={() =>
                        triggerDownload(
                          "review.json",
                          JSON.stringify(activeReview, null, 2),
                          "application/json"
                        )
                      }
                    >
                      <FileJson size={14} aria-hidden="true" /> Export JSON
                    </button>
                    <button
                      type="button"
                      onClick={() =>
                        triggerDownload(
                          "summary.md",
                          activeMarkdown || renderReviewMarkdownClient(activeReview),
                          "text/markdown"
                        )
                      }
                    >
                      <Download size={14} aria-hidden="true" /> Export Markdown
                    </button>
                    {activeHtml && (
                      <button
                        type="button"
                        onClick={() => triggerDownload("report.html", activeHtml, "text/html")}
                      >
                        <Download size={14} aria-hidden="true" /> Export HTML
                      </button>
                    )}
                  </>
                )}
              </div>
            </div>

            {localDirCompareEnabled ? (
              <details className="rtl-expando" style={{ marginTop: 10 }}>
                <summary>
                  <FolderGit2 size={14} aria-hidden="true" style={{ display: "inline", marginRight: 6 }} />
                  Compare two local build directories directly (workstation mode)
                </summary>
                <div className="rtl-dir-compare-grid">
                  <label>
                    Base build directory
                    <input value={baseDirInput} onChange={(e) => setBaseDirInput(e.target.value)} />
                  </label>
                  <label>
                    Candidate build directory
                    <input value={candDirInput} onChange={(e) => setCandDirInput(e.target.value)} />
                  </label>
                  <label>
                    Project policy config (YAML/JSON)
                    <input value={configPathInput} onChange={(e) => setConfigPathInput(e.target.value)} />
                  </label>
                  <div>
                    <button
                      type="button"
                      className="rtl-primary"
                      disabled={isBusy}
                      onClick={() => void handleCompareDirectories()}
                    >
                      <Play size={14} aria-hidden="true" /> {isBusy ? "Comparing…" : "Run rtl-review compare"}
                    </button>
                  </div>
                </div>
              </details>
            ) : publicDemoMode ? (
              <p className="rtl-muted-note" style={{ marginTop: 10 }}>
                Public demo boundary: inspect curated ECP5 examples or import a local <code>review.json</code> bundle. Filesystem directory comparison runs on local developer workstations via <code>rtl-review</code>.
              </p>
            ) : null}
          </section>

          {errorMsg && (
            <section className="rtl-panel rtl-diagnostics-error rtl-detail" role="alert">
              <h2>Review Input Error — Previous Verdict Cleared</h2>
              <p>{errorMsg}</p>
            </section>
          )}

          {!activeReview && !errorMsg && (
            <section className="rtl-panel rtl-detail">
              <p>Import a generated <code>review.json</code> bundle or choose a bundled ECP5 case study above.</p>
            </section>
          )}

          {activeReview && (
            <>
              {/* First-screen engineering decision banner answering the 4 required questions */}
              <section
                className={`rtl-panel rtl-detail rtl-verdict-banner rtl-verdict-${activeReview.decision.verdict.toLowerCase()}`}
                aria-label="Engineering decision summary"
              >
                <div className="rtl-verdict-header">
                  <div>
                    <div style={{ display: "flex", flexWrap: "wrap", gap: 6, alignItems: "center" }}>
                      <StatusBadge status={activeReview.decision.verdict} />
                      <span className="rtl-badge rtl-badge-muted">
                        {activeSourceLabel.startsWith("Imported:")
                          ? "Imported report · provenance not independently checked"
                          : activeReview.decision.is_demo_example
                          ? "Bundled Example Demo"
                          : activeReview.decision.review_mode === "revision_verified"
                          ? activeReview.decision.revision_verified
                            ? "Revision-Verified Commits"
                            : "Revision Check Incomplete"
                          : "Local Comparison (Unverified Commit)"}
                      </span>
                      {activeReview.decision.execution_mode === "report_only_advisory" && (
                          <span className="rtl-badge rtl-badge-warn">Advisory Report-Only</span>
                        )}
                    </div>
                    <h2 style={{ marginTop: 6 }}>{activeReview.project.name}</h2>
                    <p>{activeReview.decision.headline}</p>
                    {activeSourceLabel && <small className="rtl-muted-note">Source: {activeSourceLabel}</small>}
                  </div>
                  <dl className="rtl-summary-pills">
                    <div>
                      <dt>Passed checks</dt>
                      <dd>{activeReview.decision.summary_counts.pass}</dd>
                    </div>
                    <div>
                      <dt>Failed checks</dt>
                      <dd>{activeReview.decision.summary_counts.fail}</dd>
                    </div>
                    <div>
                      <dt>Incomplete / Uncomparable</dt>
                      <dd>{activeReview.decision.summary_counts.incomplete_or_uncomparable}</dd>
                    </div>
                  </dl>
                </div>

                <div className="rtl-four-questions">
                  <div>
                    <strong>1. Revisions, device &amp; stages compared</strong>
                    <span>
                      Base: <code>{base?.provenance?.git_commit_sha ?? "unrecorded"}</code> ({base?.provenance?.revision_label ?? base?.provenance?.revision ?? "unrecorded"}, {base?.stage_label ?? "Unavailable"})
                      <br />
                      Candidate: <code>{cand?.provenance?.git_commit_sha ?? "unrecorded"}</code> ({cand?.provenance?.revision_label ?? cand?.provenance?.revision ?? "unrecorded"}, {cand?.stage_label ?? "Unavailable"})
                      <br />
                      Device: <code>{activeReview.project.target_part}</code>
                    </span>
                  </div>
                  <div>
                    <strong>2. Requirements &amp; evidence status</strong>
                    <span>
                      {activeReview.decision.summary_counts.pass} pass, {activeReview.decision.summary_counts.fail} fail,{" "}
                      {activeReview.decision.summary_counts.incomplete_or_uncomparable} incomplete/not comparable
                    </span>
                  </div>
                  <div>
                    <strong>3. Largest relevant change</strong>
                    <span>{activeReview.decision.largest_relevant_change}</span>
                  </div>
                  <div>
                    <strong>4. Native report verification pointers</strong>
                    <span>
                      <code>{(cand?.provenance_files ?? []).slice(0, 3).join(", ") || "Unavailable"}</code>
                    </span>
                  </div>
                </div>
              </section>

              {/* Requirement checks */}
              <section className="rtl-panel">
                <div className="rtl-panel-title">
                  <h2>Requirement Checks &amp; Evidence Gates</h2>
                </div>
                <div className="rtl-table-scroll" style={{ border: "none" }}>
                  <table className="rtl-run-table">
                    <thead>
                      <tr>
                        <th scope="col">Check ID</th>
                        <th scope="col">Category</th>
                        <th scope="col">Status</th>
                        <th scope="col">Assessment</th>
                      </tr>
                    </thead>
                    <tbody>
                      {activeReview.checks.map((chk) => (
                        <tr key={chk.id}>
                          <th scope="row"><code>{chk.id}</code></th>
                          <td>{chk.category}</td>
                          <td><StatusBadge status={chk.status} /></td>
                          <td>{chk.message}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </section>

              {/* Separated FPGA Resource Table */}
              <section className="rtl-panel">
                <div className="rtl-panel-title">
                  <h2>Separated FPGA Resource Utilization</h2>
                  <span className="rtl-state">Never summed across primitive types</span>
                </div>
                <div className="rtl-table-scroll" style={{ border: "none" }}>
                  <table className="rtl-run-table">
                    <thead>
                      <tr>
                        <th scope="col">Resource</th>
                        <th scope="col">Base Used</th>
                        <th scope="col">Candidate Used</th>
                        <th scope="col">Delta</th>
                        <th scope="col">Device Capacity</th>
                        <th scope="col">Remaining (Reserve Rule)</th>
                        <th scope="col">Status</th>
                      </tr>
                    </thead>
                    <tbody>
                      {activeReview.resources.filter((r) => r.base_used !== 0 || r.candidate_used !== 0 || r.project_min_reserve !== null || r.status !== "PASS").map((r) => (
                        <tr key={r.resource_id}>
                          <th scope="row">
                            {r.resource_id}
                            <small>{r.label} · source: {r.report_source}</small>
                          </th>
                          <td>{fmtNum(r.base_used)}</td>
                          <td>{fmtNum(r.candidate_used)}</td>
                          <td>{r.delta_display}</td>
                          <td>{fmtNum(r.candidate_available)}</td>
                          <td>
                            {fmtNum(r.remaining)}
                            {r.project_min_reserve !== null && <small>min reserve: {r.project_min_reserve.toLocaleString()}</small>}
                          </td>
                          <td><StatusBadge status={r.status} /></td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </section>

              {/* Per-Clock Timing Table */}
              <section className="rtl-panel">
                <div className="rtl-panel-title">
                  <h2>Per-Clock Routed Timing</h2>
                </div>
                <div className="rtl-table-scroll" style={{ border: "none" }}>
                  <table className="rtl-run-table">
                    <thead>
                      <tr>
                        <th scope="col">Clock</th>
                        <th scope="col">Target MHz</th>
                        <th scope="col">Base Fmax</th>
                        <th scope="col">Candidate Fmax</th>
                        <th scope="col">Setup Slack</th>
                        <th scope="col">Delta</th>
                        <th scope="col">Status</th>
                      </tr>
                    </thead>
                    <tbody>
                      {activeReview.clocks.length === 0 ? (
                        <tr>
                          <td colSpan={7}>No routed clock timing rows present in report (check Incomplete notices above).</td>
                        </tr>
                      ) : (
                        activeReview.clocks.map((clk) => (
                          <tr key={clk.clock_name}>
                            <th scope="row">
                              <code>{clk.clock_name}</code>
                              <small>{clk.hold_check_scope}</small>
                            </th>
                            <td>{fmtNum(clk.target_mhz, " MHz")}</td>
                            <td>{fmtNum(clk.base_achieved_mhz, " MHz")}</td>
                            <td>{fmtNum(clk.candidate_achieved_mhz, " MHz")}</td>
                            <td>{typeof clk.setup_slack_ns === "number" ? `${clk.setup_slack_ns >= 0 ? "+" : ""}${clk.setup_slack_ns.toFixed(3)} ns` : "Unavailable"}</td>
                            <td>{clk.delta_display}</td>
                            <td><StatusBadge status={clk.status} /></td>
                          </tr>
                        ))
                      )}
                    </tbody>
                  </table>
                </div>
              </section>

              {/* Hierarchy Attribution */}
              <section className="rtl-panel rtl-detail">
                <h2>Hierarchy Attribution</h2>
                <p className="rtl-muted-note">{activeReview.hierarchy?.note ?? "No pre-flatten hierarchy breakdown available."}</p>
                {activeReview.hierarchy?.available && activeReview.hierarchy.modules.length > 0 && (
                  <div className="rtl-table-scroll" style={{ marginTop: 10 }}>
                    <table className="rtl-run-table">
                      <thead>
                        <tr>
                          <th scope="col">Module</th>
                          <th scope="col">LUT4 (Base &rarr; Cand)</th>
                          <th scope="col">FFs (Base &rarr; Cand)</th>
                          <th scope="col">DP16KD EBR (Base &rarr; Cand)</th>
                          <th scope="col">CCU2C (Base &rarr; Cand)</th>
                        </tr>
                      </thead>
                      <tbody>
                        {activeReview.hierarchy.modules.map((m) => (
                          <tr key={m.module}>
                            <th scope="row"><code>{m.module}</code></th>
                            <td>{fmtNum(m.lut4_base)} &rarr; {fmtNum(m.lut4_candidate)}</td>
                            <td>{fmtNum(m.ff_base)} &rarr; {fmtNum(m.ff_candidate)}</td>
                            <td>{fmtNum(m.dp16kd_base)} &rarr; {fmtNum(m.dp16kd_candidate)}</td>
                            <td>{fmtNum(m.ccu2c_base)} &rarr; {fmtNum(m.ccu2c_candidate)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </section>

              {/* Advisories & Provenance */}
              <section className="rtl-panel rtl-detail">
                <h2>Advisories, Comparability &amp; Native Report Provenance</h2>
                {activeReview.advisories.length > 0 ? (
                  <ul className="rtl-advisory-list">
                    {activeReview.advisories.map((adv, idx) => (
                      <li key={idx}>
                        <strong>[{adv.severity}: {adv.code}]</strong> {adv.message}
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p>No extra comparability or margin advisories raised.</p>
                )}
                <p className="rtl-muted-note" style={{ marginTop: 10 }}>
                  {activeReview.verification_scope}{" "}
                  <Link href="/predict">Explore pre-synthesis ASIC estimates on /predict</Link>.
                </p>
              </section>
            </>
          )}
        </>
      )}
    </DashboardPageLayout>
  );
}
