"use client";

import DashboardPageLayout from "@/components/dashboard/layout";
import DashboardCard from "@/components/dashboard/card";
import { Badge } from "@/components/ui/badge";
import { Bullet } from "@/components/ui/bullet";
import CuteRobotIcon from "@/components/icons/cute-robot";

import manifest from "@/data/manifest.json";
import shapFaithfulness from "@/data/faithfulness_report.json";
import permFaithfulness from "@/data/faithfulness_report_permutation.json";
import historicalRec from "@/data/historical_reconciliation.json";

export default function FaithfulnessPage() {
  const shapTop5 = shapFaithfulness.explanation_ranking.slice(0, 5);
  const permTop5 = permFaithfulness.explanation_ranking.slice(0, 5);
  const ablationTop5 = shapFaithfulness.ablation_ranking.slice(0, 5);

  const shapTop5Overlap = shapFaithfulness.overlap_metrics.top_5_overlap;
  const permTop5Overlap = permFaithfulness.overlap_metrics.top_5_overlap;
  const universeSize = shapFaithfulness.correlation_metrics.num_features;
  const histV03 = historicalRec.runs.find((r) => r.version_id === "hist-v0.3-xai14-20260820");

  return (
    <DashboardPageLayout
      header={{
        title: "Rank Agreement (Faithfulness)",
        description: "Global Feature Ranking Alignment vs Mean-Replacement Ablation",
        icon: CuteRobotIcon,
      }}
    >
      <div className="rounded-lg border border-border bg-card p-4 mb-6 text-xs text-muted-foreground space-y-1">
        <div>
          <strong className="text-foreground">What this score measures:</strong>{" "}
          Aggregate rank agreement between global feature attributions and mean-replacement prediction sensitivity across{" "}
          <strong>{shapFaithfulness.evaluated_cohort_size}</strong> synthetic modules and{" "}
          <strong>{universeSize}</strong> manifest features (model SHA-256{" "}
          <code>{manifest.model.sha256.slice(0, 12)}</code>). It is a corpus-level diagnostic, not a per-design probability.
        </div>
        <div>
          <strong className="text-foreground">Formula:</strong>{" "}
          <code>{shapFaithfulness.formula}</code>
        </div>
        {histV03 && (
          <div>
            <strong className="text-foreground">Historical note:</strong> Pre-audit snapshots reported <code>0.9692</code> (14-feature 2026-08-20 run) and <code>0.9768</code> (earlier 13-feature docs), and erroneously requested <code>k=15</code> on a 14-feature universe. Unsupported <code>k &gt; {universeSize}</code> values are omitted automatically here.
          </div>
        )}
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6 mb-6">
        <div className="rounded-lg border border-success/40 bg-success/5 p-4">
          <div className="flex items-center justify-between mb-2">
            <div className="flex items-center gap-2">
              <Bullet size="sm" variant="success" />
              <span className="text-xs uppercase text-muted-foreground tracking-wide font-medium">
                TREESHAP RANK AGREEMENT
              </span>
            </div>
            <Badge variant="outline-success">PRIMARY ATTRIBUTION</Badge>
          </div>
          <div className="text-3xl font-display text-success">{shapFaithfulness.faithfulness_score.toFixed(4)}</div>
          <p className="text-xs text-muted-foreground mt-2">{shapFaithfulness.interpretation}</p>
        </div>

        <div className="rounded-lg border border-primary/40 bg-primary/5 p-4">
          <div className="flex items-center justify-between mb-2">
            <div className="flex items-center gap-2">
              <Bullet size="sm" variant="default" />
              <span className="text-xs uppercase text-muted-foreground tracking-wide font-medium">
                PERMUTATION RANK AGREEMENT
              </span>
            </div>
            <Badge variant="outline">BENCHMARK ATTRIBUTION</Badge>
          </div>
          <div className="text-3xl font-display text-primary">{permFaithfulness.faithfulness_score.toFixed(4)}</div>
          <p className="text-xs text-muted-foreground mt-2">{permFaithfulness.interpretation}</p>
        </div>
      </div>

      <DashboardCard title="RANK CORRELATION & FEASIBLE TOP-K OVERLAP STATISTICS">
        <div className="overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="text-xs uppercase bg-accent/50 text-muted-foreground border-b border-border">
              <tr>
                <th className="px-4 py-3">Metric</th>
                <th className="px-4 py-3">TreeSHAP</th>
                <th className="px-4 py-3">Permutation</th>
                <th className="px-4 py-3">Notes</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              <tr>
                <td className="px-4 py-3 font-medium">Aggregate Rank Agreement Score</td>
                <td className="px-4 py-3 font-display text-success">{shapFaithfulness.faithfulness_score.toFixed(4)}</td>
                <td className="px-4 py-3 font-display text-primary">{permFaithfulness.faithfulness_score.toFixed(4)}</td>
                <td className="px-4 py-3 text-xs text-muted-foreground">Weighted Spearman, Kendall, and Top-K overlap</td>
              </tr>
              <tr>
                <td className="px-4 py-3 font-medium">Spearman Rank Correlation (ρ)</td>
                <td className="px-4 py-3 font-display text-success">{shapFaithfulness.correlation_metrics.spearman_correlation.toFixed(4)}</td>
                <td className="px-4 py-3 font-display text-primary">{permFaithfulness.correlation_metrics.spearman_correlation.toFixed(4)}</td>
                <td className="px-4 py-3 text-xs text-muted-foreground">Across all {universeSize} features</td>
              </tr>
              <tr>
                <td className="px-4 py-3 font-medium">Kendall Tau Correlation (τ)</td>
                <td className="px-4 py-3 font-display text-success">{shapFaithfulness.correlation_metrics.kendall_correlation.toFixed(4)}</td>
                <td className="px-4 py-3 font-display text-primary">{permFaithfulness.correlation_metrics.kendall_correlation.toFixed(4)}</td>
                <td className="px-4 py-3 text-xs text-muted-foreground">Pairwise ordering concordance</td>
              </tr>
              <tr>
                <td className="px-4 py-3 font-medium">Top-5 Set Overlap (Separate Statistic)</td>
                <td className="px-4 py-3 font-display text-success">
                  {shapTop5Overlap}/5 ({(shapFaithfulness.overlap_metrics.top_5_overlap_ratio * 100).toFixed(0)}%)
                </td>
                <td className="px-4 py-3 font-display text-primary">
                  {permTop5Overlap}/5 ({(permFaithfulness.overlap_metrics.top_5_overlap_ratio * 100).toFixed(0)}%)
                </td>
                <td className="px-4 py-3 text-xs text-muted-foreground">
                  Shared: {shapFaithfulness.overlap_metrics.top_5_features.join(", ")}
                </td>
              </tr>
              <tr>
                <td className="px-4 py-3 font-medium">Top-10 Set Overlap</td>
                <td className="px-4 py-3 font-display text-success">
                  {shapFaithfulness.overlap_metrics.top_10_overlap}/10 ({(shapFaithfulness.overlap_metrics.top_10_overlap_ratio * 100).toFixed(0)}%)
                </td>
                <td className="px-4 py-3 font-display text-primary">
                  {permFaithfulness.overlap_metrics.top_10_overlap}/10 ({(permFaithfulness.overlap_metrics.top_10_overlap_ratio * 100).toFixed(0)}%)
                </td>
                <td className="px-4 py-3 text-xs text-muted-foreground">Feasible k=10 ≤ {universeSize}</td>
              </tr>
              <tr>
                <td className="px-4 py-3 font-medium">Top-15 Set Overlap</td>
                <td className="px-4 py-3 font-display text-success">
                  {shapFaithfulness.overlap_metrics.top_15_overlap}/15 ({(shapFaithfulness.overlap_metrics.top_15_overlap_ratio * 100).toFixed(1)}%)
                </td>
                <td className="px-4 py-3 font-display text-primary">
                  {permFaithfulness.overlap_metrics.top_15_overlap}/15 ({(permFaithfulness.overlap_metrics.top_15_overlap_ratio * 100).toFixed(1)}%)
                </td>
                <td className="px-4 py-3 text-xs text-muted-foreground">Feasible k=15 ≤ {universeSize}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </DashboardCard>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-6 mt-6">
        <DashboardCard title="SHAP ORDERED TOP 5" addon={<Badge variant="outline-success">{shapTop5Overlap}/5 MATCH ABLATION</Badge>}>
          <div className="space-y-2 pt-2">
            {shapTop5.map((entry) => (
              <div key={entry.feature} className="flex items-center justify-between p-2 rounded bg-success/10 border border-success/20">
                <span className="text-xs font-mono font-medium">
                  #{entry.rank} {entry.feature}
                </span>
                <Badge variant="outline-success">{entry.score.toFixed(2)}</Badge>
              </div>
            ))}
          </div>
        </DashboardCard>

        <DashboardCard title="PERMUTATION ORDERED TOP 5" addon={<Badge variant="outline">{permTop5Overlap}/5 MATCH ABLATION</Badge>}>
          <div className="space-y-2 pt-2">
            {permTop5.map((entry) => (
              <div key={entry.feature} className="flex items-center justify-between p-2 rounded bg-primary/10 border border-primary/20">
                <span className="text-xs font-mono font-medium">
                  #{entry.rank} {entry.feature}
                </span>
                <Badge variant="outline">{entry.score.toFixed(1)}</Badge>
              </div>
            ))}
          </div>
        </DashboardCard>

        <DashboardCard title="ABLATION ORDERED TOP 5" addon={<Badge variant="outline">REFERENCE</Badge>}>
          <div className="space-y-2 pt-2">
            {ablationTop5.map((entry) => (
              <div key={entry.feature} className="flex items-center justify-between p-2 rounded bg-accent/40 border border-border">
                <span className="text-xs font-mono font-medium">
                  #{entry.rank} {entry.feature}
                </span>
                <Badge variant="outline">{entry.score.toFixed(2)} cells</Badge>
              </div>
            ))}
          </div>
        </DashboardCard>
      </div>
    </DashboardPageLayout>
  );
}
