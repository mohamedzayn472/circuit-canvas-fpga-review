import "./globals.css";
import "./workbench.css";
import { Metadata } from "next";
import WorkbenchShell from "@/components/workbench-shell";

export const metadata: Metadata = {
  metadataBase: new URL(process.env.NEXT_PUBLIC_APP_URL ?? "http://localhost:3000"),
  title: { template: "%s – AICHD Circuit Canvas", default: "AICHD Circuit Canvas — Explainable RTL Gate Estimation" },
  description: "AICHD Circuit Canvas is an interactive workspace for explainable RTL gate estimation, structural evidence, and Verilog inference.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="en"><body className="antialiased"><WorkbenchShell>{children}</WorkbenchShell></body></html>;
}
