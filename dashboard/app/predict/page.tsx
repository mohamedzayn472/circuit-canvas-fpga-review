import { isPublicDemoMode } from "@/lib/design-review";
import PredictTool from "./estimator";

export const dynamic = "force-dynamic";

export default function PredictPage() {
  return <PredictTool publicDemo={isPublicDemoMode()} />;
}
