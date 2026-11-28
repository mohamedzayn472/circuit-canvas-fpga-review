"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Activity, BookOpen, ChartNoAxesCombined, CircuitBoard, ClipboardList, GitCompareArrows, House, Layers3, ListChecks, PanelTop, Timer } from "lucide-react";

const groups = [
  { label: "Workspace", links: [
    { href: "/", label: "Overview", icon: House },
    { href: "/compare", label: "Compare revisions", icon: GitCompareArrows },
    { href: "/predict", label: "Paste RTL & estimate", icon: PanelTop },
    { href: "/runs", label: "Run history", icon: ClipboardList },
  ] },
  { label: "Studies", links: [
    { href: "/dashboard", label: "Feature analysis", icon: Activity },
    { href: "/validation", label: "RTL validation", icon: ListChecks },
    { href: "/model-comparison", label: "Model comparison", icon: Layers3 },
    { href: "/learning-curve", label: "Learning curve", icon: ChartNoAxesCombined },
    { href: "/faithfulness", label: "Attribution agreement", icon: GitCompareArrows },
    { href: "/latency", label: "Latency", icon: Timer },
    { href: "/docs", label: "Methods", icon: BookOpen },
  ] },
];

export default function WorkbenchShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  return <div className="rtl-shell">
    <a className="rtl-skip" href="#rtl-main">Skip to content</a>
    <aside className="rtl-sidebar">
      <Link className="rtl-brand" href="/"><CircuitBoard size={24} aria-hidden="true" /><span><strong>AICHD</strong><small>Circuit Canvas</small></span></Link>
      <nav aria-label="Main navigation">
        {groups.map(group => <section key={group.label} aria-label={group.label}><p>{group.label}</p>
          {group.links.map(({ href, label, icon: Icon }) => <Link key={href} href={href} aria-current={pathname === href ? "page" : undefined}><Icon size={15} aria-hidden="true" />{label}</Link>)}
        </section>)}
      </nav>
    </aside>
    <main id="rtl-main" className="rtl-main">{children}</main>
  </div>;
}
