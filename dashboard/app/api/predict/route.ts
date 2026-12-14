import { handlePredictPost } from "@/lib/predict-handler";
import { isPublicDemoMode } from "@/lib/design-review";
import { DEMO_VERILOG } from "@/lib/demo-rtl";

let sample: Promise<Response> | undefined;

export async function POST(request: Request) {
  if (!isPublicDemoMode()) return handlePredictPost(request);

  // Only the bundled example can start native tools on the public server.
  // Rebuild the payload from constants. Share one successful run per process.
  const body = await request.json().catch(() => null);
  if (body?.code !== DEMO_VERILOG || (body.target ?? "asic") !== "asic" ||
      (body.topModule && body.topModule !== "ripple_adder_4bit")) {
    return Response.json({success:false, error_code:"public_demo_only",
      error:"Use the bundled adder here. Run the local workspace for custom RTL."}, {status:403});
  }
  if (!sample) {
    const trusted = new Request(request.url, {
      method: "POST", headers: {"Content-Type":"application/json"},
      body: JSON.stringify({code:DEMO_VERILOG,target:"asic",filename:"ripple_adder_4bit.v"})
    });
    sample = handlePredictPost(trusted).then(response => {
      if (!response.ok) sample = undefined;
      return response;
    }).catch(err => { sample = undefined; throw err; });
  }
  return (await sample).clone();
}
