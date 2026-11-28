"use client";

import DashboardPageLayout from "@/components/dashboard/layout";
import DashboardCard from "@/components/dashboard/card";
import { Badge } from "@/components/ui/badge";
import GearIcon from "@/components/icons/gear";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import manifest from "@/data/manifest.json";
import modelComparisonData from "@/data/model_comparison.json";
import historicalRec from "@/data/historical_reconciliation.json";

export default function ModelComparisonPage() {
  const modelData = modelComparisonData.map((m) => ({
    model: m.model_name,
    valR2: m.val_r2,
    testR2: m.test_r2,
    rmse: m.test_rmse,
    mae: m.test_mae,
    inferenceMs: m.latency_per_sample_ms,
    batch100Ms: m.latency_batch_100_ms,
    trainTimeSec: m.train_time_sec,
    isProduction: m.model_name === "RandomForest",
  }));

  const histV01 = historicalRec.runs.find((r) => r.version_id === "hist-v0.1-regex13-20260721");

  return (
    <DashboardPageLayout
      header={{
        title: "Model Comparison",
        description: `Identical ${modelComparisonData[0]?.split ?? "350/75/75"} Split · Target: Yosys Generic Cells`,
        icon: GearIcon,
      }}
    >
      {histV01 && (
        <div className="rounded-lg border border-border bg-card p-4 mb-6 text-xs text-muted-foreground">
          <strong className="text-foreground">Bundle provenance:</strong> All four algorithms below are evaluated on the active Yosys-labelled {manifest.model.num_features}-feature split (run <code>{manifest.run_id}</code>). Earlier archived reports cited Random Forest Test R² = <code>{histV01.rf_test_r2}</code> (MAE <code>{histV01.rf_test_mae}</code>) from the July 13-feature regex-label cohort and <code>0.8487</code> from the August heuristic-label cohort.
        </div>
      )}

      <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
        {modelData.map((m) => (
          <div key={m.model} className="rounded-lg bg-card border border-border p-4">
            <div className="flex items-center justify-between mb-2">
              <span className="text-xs uppercase text-muted-foreground tracking-wide font-medium">
                {m.model}
              </span>
              {m.isProduction && <Badge variant="outline-success">ACTIVE SERVING</Badge>}
            </div>
            <div className="text-2xl font-display">{m.testR2.toFixed(4)}</div>
            <div className="text-xs text-muted-foreground mt-1">
              Test R² · MAE {m.mae.toFixed(2)} cells
            </div>
          </div>
        ))}
      </div>

      <DashboardCard
        title="HELD-OUT TEST R² & ERROR COMPARISON (GENERIC CELLS)"
        addon={<Badge variant="outline">350 TRAIN / 75 VAL / 75 TEST</Badge>}
      >
        <div className="h-80 w-full pt-4">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={modelData}>
              <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
              <XAxis dataKey="model" stroke="var(--muted-foreground)" />
              <YAxis yAxisId="left" stroke="var(--muted-foreground)" domain={["auto", 1.0]} />
              <YAxis yAxisId="right" orientation="right" stroke="var(--muted-foreground)" />
              <Tooltip
                contentStyle={{
                  backgroundColor: "var(--card)",
                  borderColor: "var(--border)",
                  borderRadius: "8px",
                }}
              />
              <Legend />
              <Bar yAxisId="left" dataKey="testR2" name="Test R²" fill="var(--color-primary)" />
              <Bar yAxisId="right" dataKey="mae" name="Test MAE (cells)" fill="var(--color-warning)" />
              <Bar yAxisId="right" dataKey="rmse" name="Test RMSE (cells)" fill="var(--color-destructive)" />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </DashboardCard>

      <div className="mt-6">
        <DashboardCard title="DETAILED REGRESSION METRICS & SINGLE-ROW LATENCY">
          <div className="overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead className="text-xs uppercase bg-accent/50 text-muted-foreground border-b border-border">
                <tr>
                  <th className="px-4 py-3">Algorithm</th>
                  <th className="px-4 py-3">Val R²</th>
                  <th className="px-4 py-3">Test R²</th>
                  <th className="px-4 py-3">Test MAE</th>
                  <th className="px-4 py-3">Test RMSE</th>
                  <th className="px-4 py-3">Single-Row Predict (ms)</th>
                  <th className="px-4 py-3">Train Time (s)</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {modelData.map((row) => (
                  <tr key={row.model} className="hover:bg-accent/30 transition-colors">
                    <td className="px-4 py-3 font-medium">
                      {row.model}
                      {row.isProduction && <Badge variant="outline-success" className="ml-2">SERVING</Badge>}
                    </td>
                    <td className="px-4 py-3 font-display">{row.valR2.toFixed(4)}</td>
                    <td className="px-4 py-3 font-display text-primary">{row.testR2.toFixed(4)}</td>
                    <td className="px-4 py-3 font-display">{row.mae.toFixed(2)}</td>
                    <td className="px-4 py-3 font-display">{row.rmse.toFixed(2)}</td>
                    <td className="px-4 py-3 font-display">{row.inferenceMs.toFixed(4)} ms</td>
                    <td className="px-4 py-3 font-display">{row.trainTimeSec.toFixed(4)} s</td>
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
