"use client";

import React, { useState } from "react";
import DashboardPageLayout from "@/components/dashboard/layout";
import DashboardCard from "@/components/dashboard/card";
import { Badge } from "@/components/ui/badge";
import EmailIcon from "@/components/icons/email";
import {
  CartesianGrid,
  ReferenceLine,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import realEvalData from "@/data/real_rtl_evaluation.json";
import heldoutFamilies from "@/data/heldout_families_evaluation.json";
import historicalRec from "@/data/historical_reconciliation.json";

export default function ValidationPage() {
  const [excludeOutlier, setExcludeOutlier] = useState(false);
  const [useLogScale, setUseLogScale] = useState(false);

  const rawModules = realEvalData.per_module_predictions;
  const all17 = realEvalData.out_of_distribution_metrics;
  const noFifo16 = realEvalData.excluding_axis_fifo_metrics;
  const preAuditRecomp = historicalRec.real_rtl_pre_audit_recomputation;

  const displayModules = excludeOutlier
    ? rawModules.filter((m) => m.module_id !== "axis_fifo")
    : rawModules;

  const scatterPoints = displayModules.map((m) => ({
    name: m.module_id,
    actual: m.actual_gates,
    predicted: m.predicted_gates, // full-precision unrounded predictions
    errorAbs: m.error_abs,
    errorPct: m.error_pct,
  }));

  const maxAxisVal = Math.max(
    ...scatterPoints.map((p) => Math.max(p.actual, p.predicted)),
    100
  );

  return (
    <DashboardPageLayout
      header={{
        title: "Real-World Validation",
        description: "Strict Holdout Benchmarking: 17 Real Open-Source Verilog Modules & Width Sweeps",
        icon: EmailIcon,
      }}
    >
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-6">
        <DashboardCard
          title={`ALL ${all17.n} OPEN-SOURCE MODULES (FULL PRECISION)`}
          addon={<Badge variant="outline-destructive">INCLUDES axis_fifo (133,594 CELLS)</Badge>}
        >
          <div className="grid grid-cols-3 gap-3 text-sm">
            <div>
              <div className="text-xs text-muted-foreground">R²</div>
              <div className="text-xl font-display text-destructive">{all17.r2.toFixed(4)}</div>
            </div>
            <div>
              <div className="text-xs text-muted-foreground">MAE (cells)</div>
              <div className="text-xl font-display text-warning">{all17.mae.toFixed(2)}</div>
            </div>
            <div>
              <div className="text-xs text-muted-foreground">Median AE (cells)</div>
              <div className="text-xl font-display">{all17.median_ae.toFixed(2)}</div>
            </div>
          </div>
        </DashboardCard>

        <DashboardCard
          title={`EXCLUDING axis_fifo (n=${noFifo16.n}, FULL PRECISION)`}
          addon={<Badge variant="outline">7 – 4,092 YOSYS CELLS</Badge>}
        >
          <div className="grid grid-cols-3 gap-3 text-sm">
            <div>
              <div className="text-xs text-muted-foreground">R²</div>
              <div className="text-xl font-display text-primary">{noFifo16.r2.toFixed(4)}</div>
            </div>
            <div>
              <div className="text-xs text-muted-foreground">MAE (cells)</div>
              <div className="text-xl font-display text-warning">{noFifo16.mae.toFixed(2)}</div>
            </div>
            <div>
              <div className="text-xs text-muted-foreground">Median AE (cells)</div>
              <div className="text-xl font-display">{noFifo16.median_ae.toFixed(2)}</div>
            </div>
          </div>
        </DashboardCard>
      </div>

      <div className="rounded-lg border border-border bg-card p-4 mb-6 text-xs text-muted-foreground space-y-1">
        <div>
          <strong className="text-foreground">Holdout &amp; OOD Boundary:</strong>{" "}
          {realEvalData.strict_holdout_note} Removing <code>axis_fifo</code> isolates the remaining {noFifo16.n} modules (where pre-audit 13-feature predictions still produced R² ≈{" "}
          <code>{preAuditRecomp.excluding_axis_fifo_16.r2_rounded_rows.toFixed(4)}</code> and MAE{" "}
          <code>{preAuditRecomp.excluding_axis_fifo_16.mae_rounded_rows.toFixed(2)}</code> on rounded rows). Full-precision active serving predictions are shown below.
        </div>
        <div>
          <strong className="text-foreground">Held-out parameter width sweeps &amp; unseen families:</strong>{" "}
          Evaluated across {heldoutFamilies.num_designs} held-out designs (adders/multipliers 2–32 bits, barrel shifter, Gray-to-binary, priority encoder, CRC-8, synchronous 16×8 RAM): R² ={" "}
          <code>{heldoutFamilies.metrics.r2.toFixed(4)}</code>, MAE ={" "}
          <code>{heldoutFamilies.metrics.mae.toFixed(2)}</code> cells, Median AE ={" "}
          <code>{heldoutFamilies.metrics.median_ae.toFixed(2)}</code> cells.
        </div>
      </div>

      <DashboardCard
        title="ACTUAL YOSYS CELLS VS FULL-PRECISION PREDICTED CELLS"
        addon={
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={() => setExcludeOutlier(!excludeOutlier)}
              className="text-xs px-3 py-1 rounded bg-accent border border-border hover:bg-accent/80 font-medium text-foreground transition-colors"
            >
              {excludeOutlier ? "Show axis_fifo on chart" : "Hide axis_fifo on chart"}
            </button>
            <button
              type="button"
              onClick={() => setUseLogScale(!useLogScale)}
              className="text-xs px-3 py-1 rounded bg-accent border border-border hover:bg-accent/80 font-medium text-foreground transition-colors"
            >
              {useLogScale ? "Switch to Linear Axis" : "Switch to Log10 Axis"}
            </button>
          </div>
        }
      >
        <div className="h-80 w-full pt-4">
          <ResponsiveContainer width="100%" height="100%">
            <ScatterChart margin={{ top: 20, right: 24, bottom: 24, left: 24 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
              <XAxis
                dataKey="actual"
                type="number"
                scale={useLogScale ? "log" : "auto"}
                domain={useLogScale ? [1, maxAxisVal] : [0, "auto"]}
                allowDataOverflow={useLogScale}
                name="Yosys Generic Cells"
                stroke="var(--muted-foreground)"
                label={{ value: "Measured Yosys Cells", position: "insideBottom", offset: -12 }}
              />
              <YAxis
                dataKey="predicted"
                type="number"
                scale={useLogScale ? "log" : "auto"}
                domain={useLogScale ? [1, maxAxisVal] : [0, "auto"]}
                allowDataOverflow={useLogScale}
                name="Predicted Cells"
                stroke="var(--muted-foreground)"
                label={{ value: "ML Predicted Cells", angle: -90, position: "insideLeft" }}
              />
              <ReferenceLine
                segment={[
                  { x: useLogScale ? 1 : 0, y: useLogScale ? 1 : 0 },
                  { x: maxAxisVal, y: maxAxisVal },
                ]}
                stroke="#16796c"
                strokeDasharray="4 4"
                label={{ value: "y = x parity", position: "insideTopRight", fill: "#16796c", fontSize: 10 }}
              />
              <Tooltip
                cursor={{ strokeDasharray: "3 3" }}
                content={({ payload }) => {
                  if (!payload || !payload.length) return null;
                  const data = payload[0].payload;
                  return (
                    <div className="bg-card border border-border p-3 rounded-md text-xs shadow-lg space-y-1">
                      <div className="font-bold text-primary">{data.name}</div>
                      <div>Measured Yosys: <span className="font-display">{data.actual.toLocaleString()} cells</span></div>
                      <div>ML Predicted (full): <span className="font-display">{data.predicted.toFixed(2)} cells</span></div>
                      <div>Abs Error: <span className="font-display text-warning">{data.errorAbs.toFixed(2)} ({data.errorPct.toFixed(1)}%)</span></div>
                    </div>
                  );
                }}
              />
              <Scatter name="Real RTL Modules" data={scatterPoints} fill="var(--color-primary)" />
            </ScatterChart>
          </ResponsiveContainer>
        </div>
      </DashboardCard>

      <div className="mt-6">
        <DashboardCard title={`PER-MODULE PREDICTION BREAKDOWN (${realEvalData.num_modules} REAL RTL MODULES)`}>
          <div className="overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead className="text-xs uppercase bg-accent/50 text-muted-foreground border-b border-border">
                <tr>
                  <th className="px-4 py-3">Module ID</th>
                  <th className="px-4 py-3">Yosys Cells</th>
                  <th className="px-4 py-3">Predicted (Full)</th>
                  <th className="px-4 py-3">Abs. Error</th>
                  <th className="px-4 py-3">Error %</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {rawModules.map((m) => (
                  <tr
                    key={m.module_id}
                    className={
                      m.module_id === "axis_fifo"
                        ? "bg-destructive/10 hover:bg-destructive/20 transition-colors"
                        : "hover:bg-[rgba(15,40,100,0.04)] transition-colors"
                    }
                  >
                    <td className="px-4 py-3 font-mono font-medium">
                      {m.module_id}
                      {m.module_id === "axis_fifo" && (
                        <Badge variant="outline-destructive" className="ml-2">
                          EXTREME OUTLIER
                        </Badge>
                      )}
                    </td>
                    <td className="px-4 py-3 font-display">{m.actual_gates.toLocaleString()}</td>
                    <td className="px-4 py-3 font-display text-primary">{m.predicted_gates.toFixed(2)}</td>
                    <td className="px-4 py-3 font-display">{m.error_abs.toFixed(2)}</td>
                    <td className="px-4 py-3 font-display text-warning">{m.error_pct.toFixed(2)}%</td>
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
