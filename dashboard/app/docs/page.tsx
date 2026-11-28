import fs from "fs";
import path from "path";
import React from "react";
import DashboardPageLayout from "@/components/dashboard/layout";
import DashboardCard from "@/components/dashboard/card";
import { Badge } from "@/components/ui/badge";
import GearIcon from "@/components/icons/gear";
import manifest from "@/data/manifest.json";
import historicalRec from "@/data/historical_reconciliation.json";

function loadDocFile(filename: string): string {
  try {
    const filePath = path.join(process.cwd(), "data", filename);
    if (fs.existsSync(filePath)) {
      return fs.readFileSync(filePath, "utf-8");
    }
  } catch {
    // Fallback below
  }
  return `# ${filename}\nDocument unavailable.`;
}

function renderInline(text: string): React.ReactNode[] {
  const parts = text.split(/(`[^`]+`|\*\*[^*]+\*\*|\*[^*]+\*|\[[^\]]+\]\([^)]+\))/g);
  return parts.map((part, idx) => {
    if (part.startsWith("`") && part.endsWith("`")) {
      return (
        <code key={idx} className="px-1 py-0.5 rounded bg-accent/60 font-mono text-[11px]">
          {part.slice(1, -1)}
        </code>
      );
    }
    if (part.startsWith("**") && part.endsWith("**")) {
      return <strong key={idx}>{part.slice(2, -2)}</strong>;
    }
    if (part.startsWith("*") && part.endsWith("*")) {
      return <em key={idx}>{part.slice(1, -1)}</em>;
    }
    const linkMatch = part.match(/^\[([^\]]+)\]\(([^)]+)\)$/);
    if (linkMatch) {
      return (
        <a key={idx} href={linkMatch[2]} target="_blank" rel="noreferrer" className="text-primary underline">
          {linkMatch[1]}
        </a>
      );
    }
    return <React.Fragment key={idx}>{part}</React.Fragment>;
  });
}

function renderCellWithBreaks(cell: string): React.ReactNode[] {
  const segments = cell.split(/<br\s*\/?>/gi);
  return segments.map((seg, i) => (
    <React.Fragment key={i}>
      {renderInline(seg.trim())}
      {i < segments.length - 1 && <br />}
    </React.Fragment>
  ));
}

function MarkdownView({ markdown }: { markdown: string }) {
  const lines = markdown.replace(/\r\n/g, "\n").split("\n");
  const blocks: React.ReactNode[] = [];
  let i = 0;

  while (i < lines.length) {
    const line = lines[i].trimEnd();

    if (!line.trim() || line.trim() === "---") {
      i++;
      continue;
    }

    if (line.startsWith("```")) {
      const codeLines: string[] = [];
      i++;
      while (i < lines.length && !lines[i].startsWith("```")) {
        codeLines.push(lines[i]);
        i++;
      }
      i++;
      blocks.push(
        <pre key={`code-${i}`} className="p-3 rounded bg-accent/30 border border-border text-xs font-mono overflow-x-auto my-3">
          {codeLines.join("\n")}
        </pre>
      );
      continue;
    }

    // Markdown table
    if (line.startsWith("|") && i + 1 < lines.length && lines[i + 1].trim().startsWith("|") && lines[i + 1].includes("---")) {
      const parseRow = (row: string) =>
        row
          .trim()
          .replace(/^\|/, "")
          .replace(/\|$/, "")
          .split("|")
          .map((c) => c.trim());
      const headers = parseRow(line);
      i += 2;
      const rows: string[][] = [];
      while (i < lines.length && lines[i].trim().startsWith("|")) {
        rows.push(parseRow(lines[i]));
        i++;
      }
      blocks.push(
        <div key={`tbl-${i}`} className="overflow-x-auto my-3">
          <table className="w-full text-xs text-left border border-border">
            <thead className="bg-accent/50 text-muted-foreground uppercase border-b border-border">
              <tr>
                {headers.map((h, hi) => (
                  <th key={hi} className="px-3 py-2 font-semibold">
                    {renderCellWithBreaks(h)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {rows.map((r, ri) => (
                <tr key={ri} className="hover:bg-accent/20">
                  {r.map((cell, ci) => (
                    <td key={ci} className="px-3 py-2 align-top leading-relaxed">
                      {renderCellWithBreaks(cell)}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      );
      continue;
    }

    if (line.startsWith("### ")) {
      blocks.push(<h4 key={`h4-${i}`} className="text-sm font-bold mt-4 mb-1">{renderInline(line.slice(4))}</h4>);
      i++;
      continue;
    }
    if (line.startsWith("## ")) {
      blocks.push(<h3 key={`h3-${i}`} className="text-base font-bold mt-5 mb-2 border-b border-border pb-1">{renderInline(line.slice(3))}</h3>);
      i++;
      continue;
    }
    if (line.startsWith("# ")) {
      blocks.push(<h2 key={`h2-${i}`} className="text-lg font-bold mb-2">{renderInline(line.slice(2))}</h2>);
      i++;
      continue;
    }

    if (line.startsWith("- ") || /^\d+\.\s/.test(line)) {
      const items: string[] = [];
      while (i < lines.length && (lines[i].trim().startsWith("- ") || /^\d+\.\s/.test(lines[i].trim()))) {
        items.push(lines[i].trim().replace(/^(- |\d+\.\s)/, ""));
        i++;
      }
      blocks.push(
        <ul key={`ul-${i}`} className="list-disc pl-5 space-y-1 text-xs leading-relaxed text-muted-foreground my-2">
          {items.map((item, idx) => (
            <li key={idx}>{renderInline(item)}</li>
          ))}
        </ul>
      );
      continue;
    }

    blocks.push(
      <p key={`p-${i}`} className="text-xs leading-relaxed text-muted-foreground my-2">
        {renderInline(line)}
      </p>
    );
    i++;
  }

  return <div className="space-y-1">{blocks}</div>;
}

export default function DocsPage() {
  const systemArchMd = loadDocFile("system_architecture.md");
  const relatedWorkMd = loadDocFile("related_work_comparison.md");
  const summaryMd = loadDocFile("PROJECT_SUMMARY_FOR_REVIEW.md");

  return (
    <DashboardPageLayout
      header={{
        title: "Methods",
        description: "Synthesis flow, model provenance, and research references.",
        icon: GearIcon,
      }}
    >
      <nav className="rtl-methods-nav" aria-label="Methods sections">
        <a href="#flow">Synthesis flow</a>
        <a href="#history">Historical results</a>
        <a href="#architecture">System architecture</a>
        <a href="#literature">Related work</a>
        <a href="#summary">Engineering summary</a>
      </nav>
      <div className="space-y-6">
        <DashboardCard
          id="flow"
          title="Synthesis flow and serving bundle"
          addon={<Badge variant="outline-success">{manifest.run_id}</Badge>}
        >
          <p className="mb-4 text-sm text-muted-foreground">
            Generic ASIC runs report a structural estimate from Yosys RTL lowering before ABC mapping, alongside the full synthesis count.
            The source-feature Random Forest estimate has its own SHAP explanation. FPGA runs report target-specific synthesis resources.
          </p>
          <div className="overflow-x-auto mb-4">
            <svg viewBox="0 0 920 130" className="w-full min-w-[640px] h-auto" role="img" aria-label={`AICHD Circuit Canvas pipeline flow from Verilog upload to elaboration, target synthesis, ${manifest.model.num_features}-feature ML inference, and proof-gated optimization`}>
              <rect x="8" y="25" width="165" height="78" fill="#fbfaf5" stroke="#14233f" strokeWidth="1.5" />
              <text x="90" y="55" textAnchor="middle" fontSize="11" fontWeight="bold" fill="#14233f">1. Verilog / SV</text>
              <text x="90" y="75" textAnchor="middle" fontSize="9" fill="#526070">BOM-free + UTF-8</text>
              <text x="90" y="90" textAnchor="middle" fontSize="9" fill="#526070">500 KB limit</text>
              <line x1="173" y1="64" x2="205" y2="64" stroke="#f04b38" strokeWidth="2" />

              <rect x="205" y="25" width="185" height="78" fill="#fbfaf5" stroke="#14233f" strokeWidth="1.5" />
              <text x="297" y="52" textAnchor="middle" fontSize="11" fontWeight="bold" fill="#14233f">2. Yosys Elaboration</text>
              <text x="297" y="70" textAnchor="middle" fontSize="9" fill="#526070">Top resolution &amp; check</text>
              <text x="297" y="86" textAnchor="middle" fontSize="9" fill="#526070">ASIC / xc7 (-noiopad) / MAX 10</text>
              <line x1="390" y1="64" x2="422" y2="64" stroke="#f04b38" strokeWidth="2" />

              <rect x="422" y="25" width="210" height="78" fill="#fbfaf5" stroke="#14233f" strokeWidth="1.5" />
              <text x="527" y="52" textAnchor="middle" fontSize="11" fontWeight="bold" fill="#14233f">3. {manifest.model.num_features}-Feat RF + TreeSHAP</text>
              <text x="527" y="70" textAnchor="middle" fontSize="9" fill="#526070">Target-independent ML</text>
              <text x="527" y="86" textAnchor="middle" fontSize="9" fill="#526070">Applicability check</text>
              <line x1="632" y1="64" x2="664" y2="64" stroke="#f04b38" strokeWidth="2" />

              <rect x="664" y="25" width="244" height="78" fill="#e6f0ea" stroke="#14233f" strokeWidth="1.5" />
              <text x="786" y="52" textAnchor="middle" fontSize="11" fontWeight="bold" fill="#14233f">4. Proof-Gated Report</text>
              <text x="786" y="70" textAnchor="middle" fontSize="9" fill="#3e665e">equiv_status + Icarus 4-state</text>
              <text x="786" y="86" textAnchor="middle" fontSize="9" fill="#3e665e">Immutable run SHA-256 export</text>
            </svg>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs">
            <div className="p-3 rounded border border-border bg-accent/20">
              <div className="text-muted-foreground">Model SHA-256</div>
              <div className="font-mono font-semibold break-all">{manifest.model.sha256}</div>
            </div>
            <div className="p-3 rounded border border-border bg-accent/20">
              <div className="text-muted-foreground">Label Contract</div>
              <div className="font-semibold">{manifest.label_contract.unit_display}</div>
              <div className="text-muted-foreground">{manifest.label_contract.definition}</div>
            </div>
            <div className="p-3 rounded border border-border bg-accent/20">
              <div className="text-muted-foreground">Verified Toolchain</div>
              <div>Python {manifest.tool_versions.python} · sklearn {manifest.tool_versions.scikit_learn}</div>
              <div>{manifest.tool_versions.yosys.split("(")[0].trim()}</div>
            </div>
          </div>
        </DashboardCard>

        <DashboardCard id="history" title="Historical results · revision 1599672" addon={<Badge variant="outline">Archived</Badge>}>
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left border border-border">
              <thead className="bg-accent/50 text-muted-foreground uppercase border-b border-border">
                <tr>
                  <th className="px-3 py-2">Version ID</th>
                  <th className="px-3 py-2">Date</th>
                  <th className="px-3 py-2">Features</th>
                  <th className="px-3 py-2">Label Regime</th>
                  <th className="px-3 py-2">Key Recorded Values</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {historicalRec.runs.map((run) => (
                  <tr key={run.version_id}>
                    <td className="px-3 py-2 font-mono">{run.version_id}</td>
                    <td className="px-3 py-2">{run.date}</td>
                    <td className="px-3 py-2 font-display">{run.num_features}</td>
                    <td className="px-3 py-2">{run.label_regime}</td>
                    <td className="px-3 py-2">
                      {run.rf_test_r2 !== undefined ? `RF Test R²=${run.rf_test_r2}` : ""}
                      {run.cv_5fold_mean_r2 !== undefined ? ` · 5-fold CV R²=${run.cv_5fold_mean_r2.toFixed(4)}` : ""}
                      {run.shap_faithfulness_score !== undefined ? `SHAP score=${run.shap_faithfulness_score.toFixed(4)}` : ""}
                      {run.latency_speedup_formatted ? ` · ${run.latency_speedup_formatted}` : ""}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </DashboardCard>

        <DashboardCard id="architecture" title="System architecture">
          <MarkdownView markdown={systemArchMd} />
        </DashboardCard>

        <DashboardCard id="literature" title="Related work">
          <MarkdownView markdown={relatedWorkMd} />
        </DashboardCard>

        <DashboardCard id="summary" title="Engineering summary">
          <MarkdownView markdown={summaryMd} />
        </DashboardCard>
      </div>
    </DashboardPageLayout>
  );
}
