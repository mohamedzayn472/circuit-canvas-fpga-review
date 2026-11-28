import React from "react";
import Link from "next/link";

interface DashboardPageLayoutProps {
  children: React.ReactNode;
  header: { title: string; description?: string; icon: React.ElementType };
}

export default function DashboardPageLayout({ children, header }: DashboardPageLayoutProps) {
  return <section className="rtl-route">
    <header className="rtl-route-heading">
      <header.icon className="rtl-route-icon" aria-hidden="true" />
      <div><h1>{header.title}</h1>{header.description && <p>{header.description}</p>}</div>
      {!["RTL workbench", "Overview", "Run history", "Compare runs", "Methods", "Not found"].includes(header.title) &&
        <Link href="/docs">Methods</Link>}
    </header>
    <div className="rtl-route-body">{children}</div>
  </section>;
}
