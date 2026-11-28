import Link from "next/link";
import { ArrowRight, CircuitBoard, GitCompareArrows, PanelTop } from "lucide-react";
import DashboardPageLayout from "@/components/dashboard/layout";
import manifest from "@/data/manifest.json";
import trainingMetrics from "@/data/training_metrics.json";

export default function Overview() {
  const { split_sizes: split, metrics } = trainingMetrics;
  return (
    <DashboardPageLayout
      header={{
        title: "Overview",
        description: "FPGA design-change review backed by measured synthesis, place-and-route, and pre-synthesis RTL estimation",
        icon: CircuitBoard,
      }}
    >
      <section className="rtl-panel rtl-detail">
        <h2>Primary workflow: Compare FPGA revisions</h2>
        <p>
          Review whether an RTL change still fits your target FPGA part, closes stated clock constraints, and preserves project resource reserves. Inspect bundled Lattice ECP5 (<code>LFE5U-25F-6BG381C</code>) builds or import your own <code>review.json</code> bundle.
        </p>
        <div style={{ display: "flex", flexWrap: "wrap", gap: 10 }}>
          <Link className="rtl-primary" href="/compare">
            <GitCompareArrows size={15} aria-hidden="true" /> Compare revisions <ArrowRight size={15} aria-hidden="true" />
          </Link>
          <Link className="rtl-secondary-link" href="/predict">
            <PanelTop size={15} aria-hidden="true" /> Paste RTL &amp; estimate (exploration)
          </Link>
        </div>
      </section>

      <section className="rtl-panel rtl-detail">
        <h2>Pre-synthesis exploration model (/predict)</h2>
        <dl className="rtl-key-values">
          <div><dt>Serving model</dt><dd>{manifest.model.model_type}</dd></div>
          <div><dt>Prediction unit</dt><dd>{manifest.label_contract.unit_display} (ASIC target only)</dd></div>
          <div><dt>Synthetic test R²</dt><dd>{metrics.test.r2.toFixed(4)}</dd></div>
          <div><dt>Synthetic test MAE</dt><dd>{metrics.test.mae.toFixed(2)} cells</dd></div>
          <div><dt>Training / validation / test</dt><dd>{split.train} / {split.val} / {split.test}</dd></div>
        </dl>
      </section>

      <section className="rtl-links" aria-label="Evaluation and methods">
        <Link href="/validation">Real-RTL validation<span>Inspect measured and predicted counts for each benchmark design.</span></Link>
        <Link href="/docs">Methods<span>Read the label definition, study design, and serving model manifest.</span></Link>
      </section>
    </DashboardPageLayout>
  );
}
