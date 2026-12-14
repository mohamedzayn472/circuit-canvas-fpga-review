// Run with node e2e/local-review.mjs [port] against the local Next production build.
import assert from "node:assert/strict";

const origin = "http://127.0.0.1:" + Number(process.argv[2] || 3000);
const post = (data, source=origin) => fetch(origin+"/api/reviews/build", {
  method:"POST", headers:{"content-type":"application/json",origin:source},body:JSON.stringify(data)
});
const counter = bits => [{name:"counter.sv", code:`module counter(input clk, input rst, output reg [${bits-1}:0] value);
  always @(posedge clk) if (rst) value <= 0; else value <= value + 1;
endmodule`}];
const inputs = {top:"counter",clock:"clk",mhz:100,base:counter(8),candidate:counter(16)};
const env = await (await fetch(origin+"/api/reviews/examples")).json();
assert.equal((await post(inputs, "https://example.org")).status,403);
if (env.publicDemoMode) {
  assert.equal((await post(inputs)).status,403);
  console.log("Public mode blocks source builds.");
} else {
  assert.equal(env.localDirCompareEnabled,true);
  for (const [change,verdict] of [
    [{limits:{TRELLIS_FF:16}}, "PASS"],
    [{limits:{TRELLIS_FF:12}}, "FAIL"],
    [{mhz:1500}, "FAIL"],
    [{candidate:[{name:"wire.v",code:"module counter(input clk,input rst,output out);assign out=rst;endmodule"}]}, "INCOMPLETE"],
  ]) {
    const result = await post({...inputs,...change});
    const data = await result.json();
    assert.equal(result.status,200,data.error);
    assert.equal(data.review.decision.verdict,verdict);
    assert.ok(data.markdown.includes(verdict) && data.html.includes(verdict));
    assert.equal(Buffer.from(data.evidence, "base64").subarray(0,2).toString(), "PK");
    const ff = data.review.resources.find(row=>row.resource_id==="TRELLIS_FF");
    console.log(verdict, ff.base_used, ff.candidate_used, data.review.clocks[0].candidate_achieved_mhz);
  }
  for (const bad of [{top:"bad name"},{candidate:[{name:"oops.sv",code:"module counter(input clk, ;"}]}]) {
    const result = await post({...inputs,...bad});
    const data = await result.json();
    assert.equal(result.status,422);
    assert.equal(data.review,undefined);
    assert.match(data.error,/identifier|oops.sv/);
  }
  console.log("Rejected invalid top and failed synthesis. No stale verdict.");
  const combo = [{name:"math.sv",code:"module math(input [5:0] a,b,output [6:0] y); assign y=a+b; endmodule"}];
  const dual = [{name:"two.sv",code:`module two(input a,b,output reg [5:0] x,y);
    always @(posedge a) x<=x+1;
    always @(posedge b) y<=y+2;
    endmodule`}];
  for (const [sources,opts,verdict] of [
    [combo,{},"PASS"],
    [combo,{limits:{TRELLIS_COMB:0}},"FAIL"],
    [dual,{clocks:{a:80,b:60}},"PASS"],
    [dual,{clocks:{a:80}},"INCOMPLETE"],
    [counter(8),{candidateParameters:{},block:true},"PASS"],
  ]) {
    const response=await post({mode:"single",mhz:100,candidate:sources,...opts});
    const data=await response.json();
    assert.equal(response.status,200,data.error);
    assert.equal(data.analysis.verdict,verdict,JSON.stringify(data.analysis.checks));
    assert.ok(data.analysis.routed);
    assert.equal(data.review,undefined);
    assert.ok(data.evidence);
    assert.equal(data.analysis.top,sources[0].code.split(" ")[1].split("(")[0]);
    console.log("Single",data.analysis.top,verdict,data.analysis.clocks.length);
  }
  for(const sources of [combo,dual]){
    const response=await post({mhz:100,candidate:sources,base:sources});
    const data=await response.json();
    assert.equal(response.status,200,data.error);
    assert.equal(data.review.decision.verdict,"PASS");
    assert.ok(data.html.includes("PASS"));
    assert.equal(data.review.clocks.length,sources===combo?0:2);
    console.log("Auto comparison",data.review.project.name,data.review.decision.verdict);
  }
}
