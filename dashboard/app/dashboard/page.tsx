"use client";

import React, { useState } from "react";
import DashboardPageLayout from "@/components/dashboard/layout";
import DashboardCard from "@/components/dashboard/card";
import { Badge } from "@/components/ui/badge";
import AtomIcon from "@/components/icons/atom";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
} from "recharts";

import { FEATURE_CATEGORIES, type FeatureKey } from "@/lib/predict-contract";
import trainingMetrics from "@/data/training_metrics.json";
import faithfulnessReport from "@/data/faithfulness_report.json";
import shapValuesData from "@/data/shap_values.json";
import ablationDataRaw from "@/data/ablation_study_results.json";

export default function InteractiveDashboard() {
  const [searchQuery, setSearchQuery] = useState("");

  const trainCount = trainingMetrics.split_sizes.train;
  const valCount = trainingMetrics.split_sizes.val;
  const testCount = trainingMetrics.split_sizes.test;
  const totalModules = trainCount + valCount + testCount;

  const kpis = [
    {
      label: "TRAINING / TOTAL SPLIT",
      value: `${trainCount} / ${totalModules}`,
      description: `${trainCount} train · ${valCount} val · ${testCount} test`,
    },
    {
      label: "MANIFEST FEATURES",
      value: trainingMetrics.num_features,
      description: "EXACT SCHEMA DIMENSIONS",
    },
    {
      label: "SYNTHETIC HELD-OUT R²",
      value: trainingMetrics.metrics.test.r2.toFixed(4),
      description: `MAE ${trainingMetrics.metrics.test.mae.toFixed(2)} GENERIC CELLS (n=${testCount})`,
    },
    {
      label: "GLOBAL RANK SCORE",
      value: faithfulnessReport.faithfulness_score.toFixed(4),
      description: `SHAP VS ABLATION (${faithfulnessReport.correlation_metrics.num_features} FEATURES)`,
    },
  ];

  const shapData = shapValuesData.feature_importance.map((f) => ({
    feature: f.feature,
    importance: f.importance,
  }));

  const ablationData = ablationDataRaw.map((a) => ({
    feature: a.feature,
    delta: a.mean_abs_pred_change_cells ?? a.ablation_score,
  }));

  const ablationMap = new Map(
    ablationDataRaw.map((a) => [
      a.feature,
      {
        predDelta: a.mean_abs_pred_change_cells ?? a.ablation_score,
        r2Drop: a.r2_drop,
      },
    ])
  );

  const featureTableData = shapValuesData.feature_importance.map((f, i) => {
    const ab = ablationMap.get(f.feature);
    const category =
      FEATURE_CATEGORIES[f.feature as FeatureKey] ?? "Unclassified";
    return {
      name: f.feature,
      shap: f.importance,
      ablationPredDelta: ab ? ab.predDelta : null,
      r2Drop: ab && typeof ab.r2Drop === "number" ? ab.r2Drop : null,
      rank: i + 1,
      category,
    };
  });

  const filteredFeatures = featureTableData.filter(
    (f) =>
      f.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
      f.category.toLowerCase().includes(searchQuery.toLowerCase())
  );

  return (
    <DashboardPageLayout
      header={{
        title: "Feature Analysis",
        description: "Global TreeSHAP & Mean-Replacement Ablation (Generic Cell Units)",
        icon: AtomIcon,
      }}
    >
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
        {kpis.map((kpi) => (
          <div key={kpi.label} className="rounded-lg bg-card border border-border p-4">
            <div className="text-xs uppercase text-muted-foreground tracking-wide font-medium mb-1">
              {kpi.label}
            </div>
            <div className="text-2xl font-display text-primary">{kpi.value}</div>
            <div className="text-xs text-muted-foreground mt-1">{kpi.description}</div>
          </div>
        ))}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 items-stretch gap-6 mb-6">
        <DashboardCard title="GLOBAL MEAN |SHAP| IMPORTANCE (GENERIC CELLS)" className="h-full">
          <div className="h-[420px] w-full pt-4">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={shapData} layout="vertical" margin={{ left: 165, right: 24, top: 16, bottom: 10 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
                <XAxis type="number" stroke="var(--muted-foreground)" />
                <YAxis dataKey="feature" type="category" width={165} tick={{ fontSize: 10 }} stroke="var(--muted-foreground)" />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "var(--card)",
                    borderColor: "var(--border)",
                    borderRadius: "8px",
                  }}
                />
                <Bar dataKey="importance" name="Mean |SHAP| (generic cells)" fill="var(--color-primary)" radius={[0, 4, 4, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </DashboardCard>

        <DashboardCard title="MEAN |Δ PREDICTION| UNDER MEAN REPLACEMENT (GENERIC CELLS)" className="h-full">
          <p className="text-xs text-muted-foreground mb-2">
            Perturbation: column-mean replacement across {ablationDataRaw[0]?.cohort_size ?? totalModules} synthetic modules. Units are predicted generic synthesized cells (not R² drop).
          </p>
          <div className="h-[390px] w-full pt-2">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={ablationData} layout="vertical" margin={{ left: 165, right: 24, top: 12, bottom: 10 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
                <XAxis type="number" stroke="var(--muted-foreground)" />
                <YAxis dataKey="feature" type="category" width={165} tick={{ fontSize: 10 }} stroke="var(--muted-foreground)" />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "var(--card)",
                    borderColor: "var(--border)",
                    borderRadius: "8px",
                  }}
                />
                <Bar dataKey="delta" name="Mean |Δ Pred| (cells)" fill="var(--color-warning)" radius={[0, 4, 4, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </DashboardCard>
      </div>

      <DashboardCard
        title="SEARCHABLE FEATURE ANALYSIS TABLE"
        addon={<Badge variant="outline">{filteredFeatures.length} FEATURES</Badge>}
      >
        <div className="mb-4">
          <label htmlFor="feature-search" className="sr-only">
            Filter features by name or category
          </label>
          <input
            id="feature-search"
            type="text"
            placeholder="Search features by name or category (e.g. Bitwidth, Source Complexity)..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="w-full max-w-md px-3 py-2 text-sm rounded-md border border-border bg-background text-foreground outline-none focus:ring-2 focus:ring-primary"
          />
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="text-xs uppercase bg-accent/50 text-muted-foreground border-b border-border">
              <tr>
                <th className="px-4 py-3">Rank</th>
                <th className="px-4 py-3">Feature Name</th>
                <th className="px-4 py-3">Category</th>
                <th className="px-4 py-3">Mean |SHAP| (cells)</th>
                <th className="px-4 py-3">Mean |Δ Pred| (cells)</th>
                <th className="px-4 py-3">Cohort ΔR²</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {filteredFeatures.map((row) => (
                <tr key={row.name} className="hover:bg-accent/30 transition-colors">
                  <td className="px-4 py-3 font-display">#{row.rank}</td>
                  <td className="px-4 py-3 font-mono font-medium">{row.name}</td>
                  <td className="px-4 py-3">
                    <Badge variant="outline">{row.category}</Badge>
                  </td>
                  <td className="px-4 py-3 font-display text-primary">{row.shap.toFixed(4)}</td>
                  <td className="px-4 py-3 font-display text-warning">
                    {row.ablationPredDelta !== null ? row.ablationPredDelta.toFixed(4) : "Missing"}
                  </td>
                  <td className="px-4 py-3 font-display">
                    {row.r2Drop !== null ? row.r2Drop.toFixed(4) : "Missing"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </DashboardCard>
    </DashboardPageLayout>
  );
}
