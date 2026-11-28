import { handlePredictPost } from "@/lib/predict-handler";

export async function POST(request: Request) {
  return handlePredictPost(request);
}
