"use client";

import DashboardPageLayout from "@/components/dashboard/layout";
import DashboardCard from "@/components/dashboard/card";
import { Badge } from "@/components/ui/badge";
import BoomIcon from "@/components/icons/boom";
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import manifest from "@/data/manifest.json";
import learningCurveData from "@/data/learning_curve.json";
import cvResults from "@/data/cv_results.json";
import historicalRec from "@/data/historical_reconciliation.json";

export default function LearningCurvePage() {
  const chartData = learningCurveData.map((d) => ({
    samples: d.train_samples,
    trainR2: d.train_r2,
    testR2: d.test_r2,
    trainMae: d.train_mae,
    testMae: d.test_mae,
  }));

  const firstPoint = learningCurveData[0];
  const lastPoint = learningCurveData[learningCurveData.length - 1];
  const histV02 = historicalRec.runs.find((r) => r.version_id === "hist-v0.2-yosys13-20260721");

  return (
    <DashboardPageLayout
      header={{
        title: "Learning Curve & Cross-Validation",
        description: "Holdout Sample Trajectory, 5-Fold KFold, and Template-Family GroupKFold",
        icon: BoomIcon,
      }}
    >
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
        <div className="rounded-lg bg-card border border-border p-4">
          <div className="text-xs uppercase text-muted-foreground tracking-wide font-medium mb-1">
            INITIAL TEST R² ({firstPoint?.train_samples ?? 0} TRAIN)
          </div>
          <div className="text-2xl font-display">{firstPoint?.test_r2?.toFixed(4)}</div>
          <div className="text-xs text-muted-foreground mt-1">
            MAE {firstPoint?.test_mae?.toFixed(2)} cells (n={firstPoint?.test_samples} test)
          </div>
        </div>

        <div className="rounded-lg bg-card border border-border p-4">
          <div className="text-xs uppercase text-muted-foreground tracking-wide font-medium mb-1">
            FINAL TEST R² ({lastPoint?.train_samples ?? 0} TRAIN)
          </div>
          <div className="text-2xl font-display text-primary">{lastPoint?.test_r2?.toFixed(4)}</div>
          <div className="text-xs text-muted-foreground mt-1">
            At {lastPoint?.train_samples} train / {lastPoint?.test_samples} test of {lastPoint?.total_dataset_samples}
          </div>
        </div>

        <div className="rounded-lg bg-card border border-border p-4">
          <div className="text-xs uppercase text-muted-foreground tracking-wide font-medium mb-1">
            5-FOLD KFOLD MEAN R²
          </div>
          <div className="text-2xl font-display text-primary">{cvResults.metrics.r2_mean.toFixed(4)}</div>
          <div className="text-xs text-muted-foreground mt-1">
            ± {cvResults.metrics.r2_std.toFixed(4)} vs mean baseline ({cvResults.metrics.mean_baseline_r2_mean.toFixed(3)})
          </div>
        </div>

        <div className="rounded-lg bg-card border border-border p-4">
          <div className="text-xs uppercase text-muted-foreground tracking-wide font-medium mb-1">
            5-FOLD KFOLD MEAN MAE
          </div>
          <div className="text-2xl font-display text-warning">{cvResults.metrics.mae_mean.toFixed(2)}</div>
          <div className="text-xs text-muted-foreground mt-1">
            Baseline MAE: {cvResults.metrics.mean_baseline_mae_mean.toFixed(2)} generic cells
          </div>
        </div>
      </div>

      <DashboardCard
        title="R² TRAJECTORY VS TRAINING SET SIZE"
        addon={<Badge variant="outline">MODEL {manifest.model.sha256.slice(0, 10)}</Badge>}
      >
        <p className="text-xs text-muted-foreground mb-2">
          Splitter: {lastPoint?.splitter ?? "80/20 holdout"} · Target unit: {manifest.label_contract.unit_display}.
        </p>
        <div className="h-80 w-full pt-2">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={chartData} margin={{ top: 10, right: 30, left: 10, bottom: 25 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
              <XAxis
                dataKey="samples"
                stroke="var(--muted-foreground)"
                label={{ value: "Training Sample Count", position: "insideBottom", offset: -15 }}
              />
              <YAxis stroke="var(--muted-foreground)" domain={["auto", 1.0]} />
              <Tooltip
                contentStyle={{
                  backgroundColor: "var(--card)",
                  borderColor: "var(--border)",
                  borderRadius: "8px",
                }}
              />
              <Legend verticalAlign="top" align="right" wrapperStyle={{ paddingBottom: "15px" }} />
              <Line type="monotone" dataKey="trainR2" name="Train R²" stroke="var(--color-success)" strokeWidth={2} dot={{ r: 4 }} />
              <Line type="monotone" dataKey="testR2" name="Held-Out Test R²" stroke="var(--color-primary)" strokeWidth={2} dot={{ r: 4 }} />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </DashboardCard>

      <div className="mt-6 space-y-6">
        <DashboardCard
          title="5-FOLD KFOLD CROSS-VALIDATION RESULTS (WITH CONSTANT-MEAN BASELINE)"
          addon={<Badge variant="outline">{cvResults.splitter}</Badge>}
        >
          <p className="text-xs text-muted-foreground mb-4">
            Target: <code>{cvResults.label_unit}</code> across {cvResults.total_samples} synthetic modules ({cvResults.num_features} features). Pre-audit artifact reconciliation:{" "}
            {histV02 ? `the archived 13-feature v0.2 CV run yielded negative R² (${histV02.cv_5fold_mean_r2?.toFixed(4)}) because it ran on legacy multi-driver/dead-code Yosys labels uncorrelated with 13 surface counts (r=0.0312), whereas the learning curve was from an earlier regex-label run.` : ""}
          </p>
          <div className="overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead className="text-xs uppercase bg-accent/50 text-muted-foreground border-b border-border">
                <tr>
                  <th className="px-4 py-3">Fold</th>
                  <th className="px-4 py-3">Val Size</th>
                  <th className="px-4 py-3">Model R²</th>
                  <th className="px-4 py-3">Model MAE (cells)</th>
                  <th className="px-4 py-3">Mean Baseline R²</th>
                  <th className="px-4 py-3">Mean Baseline MAE</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {cvResults.per_fold.map((fold) => (
                  <tr key={fold.fold} className="hover:bg-accent/30 transition-colors">
                    <td className="px-4 py-3 font-medium">Fold #{fold.fold}</td>
                    <td className="px-4 py-3 font-display">{fold.val_size}</td>
                    <td className={`px-4 py-3 font-display ${fold.r2 < 0 ? "text-destructive" : "text-primary"}`}>
                      {fold.r2.toFixed(4)}
                    </td>
                    <td className="px-4 py-3 font-display">{fold.mae.toFixed(2)}</td>
                    <td className="px-4 py-3 font-display text-muted-foreground">{fold.mean_baseline_r2.toFixed(4)}</td>
                    <td className="px-4 py-3 font-display text-muted-foreground">{fold.mean_baseline_mae.toFixed(2)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </DashboardCard>

        {Array.isArray(cvResults.group_kfold_by_template_family) && cvResults.group_kfold_by_template_family.length > 0 && (
          <DashboardCard title="TEMPLATE-FAMILY GROUPKFOLD GENERALIZATION STRESS TEST" addon={<Badge variant="outline">UNSEEN FAMILIES PER FOLD</Badge>}>
            <div className="overflow-x-auto">
              <table className="w-full text-sm text-left">
                <thead className="text-xs uppercase bg-accent/50 text-muted-foreground border-b border-border">
                  <tr>
                    <th className="px-4 py-3">Fold</th>
                    <th className="px-4 py-3">Held-Out Template Family</th>
                    <th className="px-4 py-3">n</th>
                    <th className="px-4 py-3">R²</th>
                    <th className="px-4 py-3">MAE (cells)</th>
                    <th className="px-4 py-3">Mean Baseline MAE</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border">
                  {cvResults.group_kfold_by_template_family.map((g) => (
                    <tr key={g.fold} className="hover:bg-accent/30 transition-colors">
                      <td className="px-4 py-3 font-medium">Group #{g.fold}</td>
                      <td className="px-4 py-3 font-mono text-xs">{g.held_out_families.join(", ")}</td>
                      <td className="px-4 py-3 font-display">{g.val_size}</td>
                      <td className={`px-4 py-3 font-display ${g.r2 < 0 ? "text-destructive" : "text-primary"}`}>{g.r2.toFixed(4)}</td>
                      <td className="px-4 py-3 font-display">{g.mae.toFixed(2)}</td>
                      <td className="px-4 py-3 font-display text-muted-foreground">{g.mean_baseline_mae.toFixed(2)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </DashboardCard>
        )}
      </div>
    </DashboardPageLayout>
  );
}
