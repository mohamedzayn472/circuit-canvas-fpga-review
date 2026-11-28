"use client";

import React, { useState } from "react";
import DashboardPageLayout from "@/components/dashboard/layout";
import DashboardCard from "@/components/dashboard/card";
import MonkeyIcon from "@/components/icons/monkey";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import latencyBenchmark from "@/data/latency_benchmark.json";
import modelComparison from "@/data/model_comparison.json";
import historicalRec from "@/data/historical_reconciliation.json";

export default function LatencyPage() {
  const [useLogScale, setUseLogScale] = useState(true);

  const speedup = latencyBenchmark.speedup_metrics;
  const single = latencyBenchmark.single_module_ml_inference;
  const batch = latencyBenchmark.batch_ml_inference;
  const e2e = latencyBenchmark.end_to_end_python_stages;
  const yosys = latencyBenchmark.real_yosys_synthesis;
  const cfg = latencyBenchmark.benchmark_config;

  const modelLatencies = modelComparison.map((m) => ({
    model: m.model_name,
    singleMs: m.latency_per_sample_ms,
    batchAmortizedMs: m.batch_amortized_per_sample_ms,
    batch100Ms: m.latency_batch_100_ms,
  }));

  const stageComparisonData = [
    { name: "Yosys Logical Synth", ms: Number(yosys.avg_yosys_per_module_ms.toFixed(3)) },
    { name: "Full Workbench (Elab+Yosys+ML+SHAP)", ms: Number(e2e.full_workbench_elab_synth_ml_shap_ms.toFixed(3)) },
    { name: "Parse + ML + TreeSHAP", ms: Number(e2e.feature_extract_plus_ml_plus_shap_ms.toFixed(3)) },
    { name: "Single-Row predict() (Model Only)", ms: Number(single.avg_latency_ms.toFixed(3)) },
    { name: "Batch-100 Amortized predict()", ms: Number(batch.per_module_latency_ms.toFixed(3)) },
  ];

  const histV03 = historicalRec.runs.find((r) => r.version_id === "hist-v0.3-xai14-20260820");

  return (
    <DashboardPageLayout
      header={{
        title: "Latency Benchmarks",
        description: "Separated Model-Only, Feature+SHAP, Full Workbench, and Yosys Logical Synthesis Timings",
        icon: MonkeyIcon,
      }}
    >
      <div className="rounded-lg border border-border bg-card p-4 mb-6 text-xs text-muted-foreground space-y-1">
        <div>
          <strong className="text-foreground">Methodology &amp; Platform:</strong>{" "}
          Measured on <code>{cfg.hardware_platform}</code> ({cfg.processor}, Python {cfg.python_version}),{" "}
          <code>n_jobs={cfg.n_jobs}</code>, {single.warmup_runs} warmup runs, {batch.batch_size} synthetic modules.{" "}
          {yosys.synthesis_scope}
        </div>
        <div>
          <strong className="text-foreground">Timing boundary warning:</strong>{" "}
          Model-only <code>predict()</code> timings use prepared in-memory 24-feature rows and do <strong>not</strong> reflect end-to-end website HTTP inference (which runs Yosys elaboration, synthesis, and TreeSHAP).{" "}
          {histV03 ? `Historical note: pre-audit 51.17 ms came from 1-row n_jobs=-1 joblib dispatch, 9.33 ms came from 75-row batch predict()/75, and 423.2x vs 548.9x came from August vs July batch runs.` : ""}
        </div>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
        <div className="rounded-lg bg-card border border-border p-4">
          <div className="text-xs uppercase text-muted-foreground tracking-wide font-medium mb-1">BATCH-100 MODEL SPEEDUP</div>
          <div className="text-3xl font-display text-success">{speedup.speedup_formatted}</div>
          <div className="text-xs text-muted-foreground mt-1">Prepared-row batch predict vs Yosys</div>
        </div>
        <div className="rounded-lg bg-card border border-border p-4">
          <div className="text-xs uppercase text-muted-foreground tracking-wide font-medium mb-1">1-ROW MODEL ONLY</div>
          <div className="text-3xl font-display text-primary">{single.avg_latency_ms.toFixed(2)} ms</div>
          <div className="text-xs text-muted-foreground mt-1">n_jobs=1, {single.num_runs} runs</div>
        </div>
        <div className="rounded-lg bg-card border border-border p-4">
          <div className="text-xs uppercase text-muted-foreground tracking-wide font-medium mb-1">PARSE + ML + SHAP</div>
          <div className="text-3xl font-display">{e2e.feature_extract_plus_ml_plus_shap_ms.toFixed(1)} ms</div>
          <div className="text-xs text-muted-foreground mt-1">Python-only end-to-end (no Yosys)</div>
        </div>
        <div className="rounded-lg bg-card border border-border p-4">
          <div className="text-xs uppercase text-muted-foreground tracking-wide font-medium mb-1">YOSYS LOGICAL SYNTH</div>
          <div className="text-3xl font-display text-destructive">{yosys.avg_yosys_per_module_ms.toFixed(1)} ms</div>
          <div className="text-xs text-muted-foreground mt-1">Full workbench: {e2e.full_workbench_elab_synth_ml_shap_ms.toFixed(1)} ms</div>
        </div>
      </div>

      <DashboardCard
        title={useLogScale ? "EXECUTION LATENCY BY STAGE (LOGARITHMIC SCALE, MS)" : "EXECUTION LATENCY BY STAGE (LINEAR SCALE, MS)"}
        addon={
          <button
            type="button"
            onClick={() => setUseLogScale(!useLogScale)}
            className="text-xs px-3 py-1 rounded bg-accent border border-border hover:bg-accent/80 font-medium text-foreground transition-colors"
          >
            {useLogScale ? "Switch to Linear Scale" : "Switch to Log10 Scale"}
          </button>
        }
      >
        <div className="h-80 w-full pt-4">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={stageComparisonData}>
              <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
              <XAxis dataKey="name" stroke="var(--muted-foreground)" tick={{ fontSize: 10 }} />
              <YAxis
                stroke="var(--muted-foreground)"
                scale={useLogScale ? "log" : "auto"}
                domain={useLogScale ? [0.1, "auto"] : [0, "auto"]}
                allowDataOverflow={useLogScale}
                label={{ value: useLogScale ? "Latency (ms, log10)" : "Latency (ms)", angle: -90, position: "insideLeft" }}
              />
              <Tooltip
                contentStyle={{
                  backgroundColor: "var(--card)",
                  borderColor: "var(--border)",
                  borderRadius: "8px",
                }}
              />
              <Bar dataKey="ms" name="Latency (ms)" fill="var(--color-primary)" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </DashboardCard>

      <div className="mt-6">
        <DashboardCard title="MODEL-ONLY PREPARED-FEATURE LATENCY BY ALGORITHM (n_jobs=1)">
          <div className="overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead className="text-xs uppercase bg-accent/50 text-muted-foreground border-b border-border">
                <tr>
                  <th className="px-4 py-3">Model Name</th>
                  <th className="px-4 py-3">Single-Row Latency</th>
                  <th className="px-4 py-3">Amortized / Sample</th>
                  <th className="px-4 py-3">Batch-100 Total</th>
                  <th className="px-4 py-3">Single-Row QPS</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {modelLatencies.map((m) => (
                  <tr key={m.model} className="hover:bg-accent/30 transition-colors">
                    <td className="px-4 py-3 font-medium">{m.model}</td>
                    <td className="px-4 py-3 font-display text-primary">{m.singleMs.toFixed(4)} ms</td>
                    <td className="px-4 py-3 font-display">{m.batchAmortizedMs.toFixed(4)} ms</td>
                    <td className="px-4 py-3 font-display">{m.batch100Ms.toFixed(4)} ms</td>
                    <td className="px-4 py-3 font-display text-success">{(1000 / m.singleMs).toFixed(1)} req/s</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </DashboardCard>
      </div>
    </DashboardPageLayout>
  );
}
