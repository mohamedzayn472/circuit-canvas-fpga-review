import "./globals.css";
import "./workbench.css";
import "./studio.css";
import { Metadata } from "next";
import WorkbenchShell from "@/components/workbench-shell";

export const metadata: Metadata = {
  metadataBase: new URL(process.env.NEXT_PUBLIC_APP_URL ?? "http://localhost:3000"),
  title: { template: "%s – FPGA Build Review", default: "FPGA Build Review — Timing and Resource Comparison" },
  description: "Compare routed ECP5 builds against clock targets and resource budgets. Inspect evidence and export a review report.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="en"><body className="antialiased"><WorkbenchShell>{children}</WorkbenchShell></body></html>;
}
