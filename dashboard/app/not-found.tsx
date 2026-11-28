import Link from "next/link";
import { FileQuestion } from "lucide-react";
import DashboardPageLayout from "@/components/dashboard/layout";

export default function NotFound() {
  return <DashboardPageLayout header={{ title: "Not found", icon: FileQuestion }}>
    <div className="rtl-panel rtl-detail">
      <p>This dashboard page could not be found.</p>
      <Link className="rtl-primary" href="/predict">Open workbench</Link>
    </div>
  </DashboardPageLayout>;
}
