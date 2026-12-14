import { handlePredictPost } from "@/lib/predict-handler";
import { isPublicDemoMode } from "@/lib/design-review";
import { DEMO_VERILOG } from "@/lib/demo-rtl";

const DEMO_BODY_LIMIT = 16 * 1024;
let sample: Promise<{status: number; json: string}> | undefined;

async function readSample(request: Request) {
  if (Number(request.headers.get("content-length")) > DEMO_BODY_LIMIT) return null;
  const reader = request.body?.getReader();
  if (!reader) return null;
  const bytes = new Uint8Array(DEMO_BODY_LIMIT);
  let length = 0;
  try {
    while (true) {
      const {done, value} = await reader.read();
      if (done) break;
      if (length + value.byteLength > bytes.length) {
        void reader.cancel().catch(() => {});
        return null;
      }
      bytes.set(value, length);
      length += value.byteLength;
    }
    return JSON.parse(new TextDecoder().decode(bytes.subarray(0, length)));
  } finally {
    reader.releaseLock();
  }
}

export async function POST(request: Request) {
  if (!isPublicDemoMode()) return handlePredictPost(request);

  // Only the bundled example can start native tools on the public server.
  // Rebuild the payload from constants. Share one successful run per process.
  const body = await readSample(request).catch(() => null);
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
    sample = handlePredictPost(trusted).then(async response => {
      const json = await response.text();
      if (!response.ok) sample = undefined;
      return {status: response.status, json};
    }).catch(err => { sample = undefined; throw err; });
  }
  const {json, status} = await sample;
  return new Response(json, {status, headers: {"Content-Type": "application/json"}});
}
