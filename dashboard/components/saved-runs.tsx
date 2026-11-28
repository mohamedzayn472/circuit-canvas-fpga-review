"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { ClipboardList, GitCompareArrows } from "lucide-react";
import DashboardPageLayout from "@/components/dashboard/layout";
import { readReviewHistory, type ReviewHistoryEntry } from "@/lib/design-review";
import { canCompareSynthesis, describeDelta, formatMeasurement, readHistory, runLabel, type HistoryEntry } from "@/lib/run-history";

function SourceChanges({ baseline, candidate }: { baseline: string; candidate: string }) {
  if (baseline === candidate) return <p>Source text is identical.</p>;
  const left = baseline.split("\n");
  const right = candidate.split("\n");
  let start = 0;
  while (start < Math.min(left.length, right.length) && left[start] === right[start]) start++;
  let leftEnd = left.length;
  let rightEnd = right.length;
  while (leftEnd > start && rightEnd > start && left[leftEnd - 1] === right[rightEnd - 1]) {
    leftEnd--;
    rightEnd--;
  }
  const leftCount = leftEnd - start;
  const rightCount = rightEnd - start;
  if ((leftCount + 1) * (rightCount + 1) > 800_000) {
    return <>
      <p>Large edit range. Review the affected source on each side.</p>
      <div className="rtl-diff">
        <section><h3>Baseline from line {start + 1}</h3><pre tabIndex={0}>{left.slice(start, leftEnd).join("\n")}</pre></section>
        <section><h3>Candidate from line {start + 1}</h3><pre tabIndex={0}>{right.slice(start, rightEnd).join("\n")}</pre></section>
      </div>
    </>;
  }

  const stride = rightCount + 1;
  const shared = new Uint16Array((leftCount + 1) * stride);
  for (let a = leftCount - 1; a >= 0; a--) {
    for (let b = rightCount - 1; b >= 0; b--) {
      const pos = a * stride + b;
      shared[pos] = left[start + a] === right[start + b]
        ? 1 + shared[pos + stride + 1]
        : Math.max(shared[pos + stride], shared[pos + 1]);
    }
  }
  const removed: string[] = [];
  const added: string[] = [];
  let a = 0;
  let b = 0;
  while (a < leftCount || b < rightCount) {
    if (a < leftCount && b < rightCount && left[start + a] === right[start + b]) {
      a++;
      b++;
    } else if (a < leftCount && (b === rightCount || shared[(a + 1) * stride + b] >= shared[a * stride + b + 1])) {
      removed.push(`− ${start + a + 1}  ${left[start + a]}`);
      a++;
    } else {
      added.push(`+ ${start + b + 1}  ${right[start + b]}`);
      b++;
    }
  }
  return <div className="rtl-diff">
    <section><h3>Baseline · removed lines</h3><pre tabIndex={0}>{removed.join("\n") || "No removed lines"}</pre></section>
    <section><h3>Candidate · added lines</h3><pre tabIndex={0}>{added.join("\n") || "No added lines"}</pre></section>
  </div>;
}

function RunComparison({ baseline, candidate }: { baseline: HistoryEntry; candidate: HistoryEntry }) {
  const sameBundle = Boolean(baseline.modelSha256 && baseline.modelSha256 !== "unknown" && baseline.modelSha256 === candidate.modelSha256 &&
    baseline.runId && baseline.runId !== "unknown" && baseline.runId === candidate.runId);
  const sameFlow = canCompareSynthesis(baseline, candidate);
  const baseAsic = baseline.target === "asic";
  const candAsic = candidate.target === "asic";
  const metrics = [
    {
      label: "Structural estimate",
      a: baseAsic ? baseline.preAbcGenericCellEstimate : null,
      b: candAsic ? candidate.preAbcGenericCellEstimate : null,
      left: baseAsic ? "generic synthesized cells" : undefined,
      right: candAsic ? "generic synthesized cells" : undefined,
      same: sameFlow && baseAsic && candAsic,
    },
    { label: "ML estimate", a: baseline.predictedCells, b: candidate.predictedCells, left: baseline.estimateUnit, right: candidate.estimateUnit, same: Boolean(sameBundle && baseline.estimateUnit && baseline.estimateUnit === candidate.estimateUnit) },
    { label: "Synthesis result", a: baseline.synthesizedCells, b: candidate.synthesizedCells, left: baseline.synthesisUnit, right: candidate.synthesisUnit, same: sameFlow },
    { label: "Logic depth", a: baseline.logicLevels, b: candidate.logicLevels, left: "levels", right: "levels", same: sameFlow },
  ];
  const provenance = [
    ["Submitted file", baseline.name, candidate.name],
    ["Top module", baseline.topModule, candidate.topModule],
    ["Completed", baseline.timestamp, candidate.timestamp],
    ["Target", baseline.targetLabel, candidate.targetLabel],
    ["Synthesis family", baseline.deviceFamily, candidate.deviceFamily],
    ["Synthesis flow", baseline.synthesisFlow, candidate.synthesisFlow],
    ["Yosys version", baseline.yosysVersion, candidate.yosysVersion],
    ["Source SHA-256", baseline.sourceDigest, candidate.sourceDigest],
    ["Model SHA-256", baseline.modelSha256, candidate.modelSha256],
    ["Model bundle", baseline.runId, candidate.runId],
  ];
  return <>
    <div className="rtl-table-scroll"><table className="rtl-run-table">
      <thead><tr><th scope="col">Evidence</th><th scope="col">Baseline</th><th scope="col">Candidate</th><th scope="col">Change</th></tr></thead>
      <tbody>
        {provenance.map(([label, left, right]) => <tr key={label}><th scope="row">{label}</th><td>{left || "Unavailable"}</td><td>{right || "Unavailable"}</td><td>—</td></tr>)}
        {metrics.map(metric => <tr key={metric.label}><th scope="row">{metric.label}</th><td>{formatMeasurement(metric.a, metric.left)}</td><td>{formatMeasurement(metric.b, metric.right)}</td><td>{describeDelta(metric.a, metric.b, metric.same)}</td></tr>)}
        <tr><th scope="row">FPGA resources</th>{[baseline, candidate].map((run, i) => <td key={i}>{Object.entries(run.resources ?? {}).map(([key, value]) => `${key}: ${value}`).join(", ") || "Unavailable"}</td>)}<td>—</td></tr>
        <tr><th scope="row">Rewrite equivalence</th>{[baseline, candidate].map((run, i) => <td key={i}>{run.equivalence ?? "Unavailable"}<small>{run.proofScope}</small></td>)}<td>—</td></tr>
      </tbody>
    </table></div>
    <section className="rtl-panel rtl-detail"><h2>Source differences</h2><SourceChanges baseline={baseline.code} candidate={candidate.code} /></section>
  </>;
}

export default function SavedRuns({ compare = false, embedded = false }: { compare?: boolean; embedded?: boolean }) {
  const [runs, setRuns] = useState<HistoryEntry[] | null>(null);
  const [reviewHistory, setReviewHistory] = useState<ReviewHistoryEntry[]>([]);
  const [selection, setSelection] = useState<[string, string]>(["", ""]);
  useEffect(() => {
    const entries = readHistory();
    setReviewHistory(readReviewHistory());
    const params = new URLSearchParams(window.location.search);
    const available = (key: string | null) => entries.find(run => run.key === key)?.key;
    setRuns(entries);
    setSelection([available(params.get("baseline")) ?? entries[1]?.key ?? "", available(params.get("candidate")) ?? entries[0]?.key ?? ""]);
  }, []);
  const baseline = runs?.find(run => run.key === selection[0]);
  const candidate = runs?.find(run => run.key === selection[1]);
  function choose(next: [string, string]) {
    setSelection(next);
    const url = new URL(window.location.href);
    url.searchParams.set("baseline", next[0]);
    url.searchParams.set("candidate", next[1]);
    window.history.replaceState(null, "", url);
  }
  const inner = (
    <>
      {!compare && reviewHistory.length > 0 && (
        <section className="rtl-panel rtl-detail">
          <h2>Saved FPGA Design Reviews</h2>
          <p className="rtl-muted-note">Authoritative revision comparisons imported or executed from /compare.</p>
          <div className="rtl-table-scroll" style={{ marginTop: 10 }}>
            <table className="rtl-run-table">
              <thead>
                <tr>
                  <th scope="col">Project / Label</th>
                  <th scope="col">Device</th>
                  <th scope="col">Verdict</th>
                  <th scope="col">Largest Change</th>
                  <th scope="col">Actions</th>
                </tr>
              </thead>
              <tbody>
                {reviewHistory.map(item => (
                  <tr key={item.id}>
                    <th scope="row">{item.sourceLabel}<small>{item.savedAtIso}</small></th>
                    <td>{item.review.project.target_part}</td>
                    <td><strong>[{item.review.decision.verdict}]</strong></td>
                    <td>{item.review.decision.largest_relevant_change}</td>
                    <td><Link href={{ pathname: "/compare", query: { reviewId: item.id } }}>Open review</Link></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
      {runs === null ? <p role="status">Loading saved runs…</p> : runs.length < (compare ? 2 : 1) ?
        <div className="rtl-panel rtl-detail"><p>{compare ? "Run analysis on two designs or configurations in /predict to compare single-RTL exploration runs." : "No saved /predict exploration runs yet."}</p><Link className="rtl-primary" href="/predict">Open Paste RTL &amp; estimate</Link></div> :
        compare ? <>
          <div className="rtl-panel rtl-compare-toolbar">
            {(["Baseline", "Candidate"] as const).map((label, i) => <label key={label}>{label}<select value={selection[i]} onChange={e => choose(i === 0 ? [e.target.value, selection[1]] : [selection[0], e.target.value])}>
              <option value="">Choose a saved run</option>
              {runs.map(run => <option key={run.key} value={run.key}>{runLabel(run)}</option>)}
            </select></label>)}
            <button type="button" onClick={() => choose([selection[1], selection[0]])}>Swap runs</button>
          </div>
          {baseline && candidate && (baseline.key === candidate.key ? <p>Choose two different runs.</p> : <RunComparison baseline={baseline} candidate={candidate} />)}
        </> : <section className="rtl-panel rtl-detail">
          <h2>Legacy Single-RTL Exploration Runs (/predict)</h2>
          <div className="rtl-table-scroll" style={{ marginTop: 10 }}><table className="rtl-run-table">
            <thead><tr><th scope="col">Submitted design</th><th scope="col">Structural estimate</th><th scope="col">ML estimate</th><th scope="col">Synthesis result</th><th scope="col">Actions</th></tr></thead>
            <tbody>{runs.map(run => <tr key={run.key}><th scope="row">{run.name ?? "Unnamed source"}<small>{[run.topModule, run.targetLabel, run.timestamp].filter(Boolean).join(" · ") || "Provenance unavailable"}</small></th>
              <td>{run.target === "asic" ? formatMeasurement(run.preAbcGenericCellEstimate, "generic cells") : (run.target ? "Comparable estimate unavailable" : formatMeasurement(run.preAbcGenericCellEstimate, "generic cells"))}</td><td>{formatMeasurement(run.predictedCells, run.estimateUnit)}</td><td>{formatMeasurement(run.synthesizedCells, run.synthesisUnit)}</td>
              <td><Link href={{ pathname: "/predict", query: { draft: run.key } }}>Load source</Link>{runs.length > 1 && <> · <Link href={{ pathname: "/compare", query: { baseline: run.key, candidate: runs.find(entry => entry.key !== run.key)?.key } }}>Compare</Link></>}</td>
            </tr>)}</tbody>
          </table></div>
        </section>}
    </>
  );
  if (embedded) return inner;
  return <DashboardPageLayout header={{ title: compare ? "Compare runs" : "Run history", icon: compare ? GitCompareArrows : ClipboardList,
    description: compare ? "Compare submitted designs and the measurements recorded for each run." : "Saved FPGA design reviews and legacy /predict exploration runs stored in this browser." }}>
    {inner}
  </DashboardPageLayout>;
}
