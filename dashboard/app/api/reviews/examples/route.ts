import fs from "fs";
import path from "path";
import { NextResponse } from "next/server";
import { isPublicDemoMode, parseDesignReviewJson } from "@/lib/design-review";

export const dynamic = "force-dynamic";

type ExampleCaseSpec = {
  id: string;
  label: string;
  description: string;
  dirName: string;
};

const EXAMPLE_SPECS: ExampleCaseSpec[] = [
  {
    id: "daq-fifo16-to-fifo512-pass",
    label: "Streaming DAQ: FIFO depth 16 -> 512 (EBR) [PASS]",
    description:
      "Static nextpnr-ecp5 routed timing (123.32 MHz vs 100 MHz) and utilization (1/56 DP16KD, 55 free) on LFE5U-25F-6BG381C, paired with separate Icarus Verilog stall-burst simulation; physical hardware validation pending.",
    dirName: "fifo16_to_fifo512_pass",
  },
  {
    id: "daq-fifo16-to-oversized-reserve-fail",
    label: "Streaming DAQ: FIFO depth 16 -> 16384 [FAIL: Project Reserve]",
    description:
      "Static nextpnr-ecp5 routed timing (130.74 MHz) fits LFE5U-25F physically but consumes 16/56 DP16KD blocks (40 remaining < 44 required), failing project EBR reserve; physical hardware validation pending.",
    dirName: "fifo16_to_oversized_reserve_fail",
  },
];

export async function GET() {
  const repoRoot = path.resolve(process.cwd(), "..");
  const reviewsRoot = path.join(repoRoot, "examples", "streaming_daq", "reviews");
  const items = [];
  const publicDemoMode = isPublicDemoMode();

  for (const spec of EXAMPLE_SPECS) {
    const jsonPath = path.join(reviewsRoot, spec.dirName, "review.json");
    if (!fs.existsSync(jsonPath)) continue;
    try {
      const raw = fs.readFileSync(jsonPath, "utf-8");
      const parsed = parseDesignReviewJson(raw);
      if (!parsed.ok) continue;
      items.push({
        id: spec.id,
        label: spec.label,
        description: spec.description,
        review: parsed.review,
      });
    } catch {
      // Skip unreadable bundle
    }
  }

  return NextResponse.json({
    ok: true,
    publicDemoMode,
    localDirCompareEnabled: !publicDemoMode,
    examples: items,
  });
}
