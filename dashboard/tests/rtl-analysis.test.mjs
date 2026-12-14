import test from "node:test";
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {createRequire} from "node:module";
import {createElement} from "react";
import {renderToStaticMarkup} from "react-dom/server";
import ts from "typescript";

// Load only our local components. This exercises actual React output without a browser.
function loadComponent(name) {
  const code = readFileSync(new URL("../components/"+name+".tsx",import.meta.url),"utf8");
  const {outputText} = ts.transpileModule(code, {compilerOptions:{
    module:ts.ModuleKind.CommonJS, jsx:ts.JsxEmit.ReactJSX,target:ts.ScriptTarget.ES2022
  }});
  const exports = {};
  new Function("require","exports",outputText)(createRequire(import.meta.url),exports);
  return exports;
}

test("Standalone editor defaults to automatic detection and no baseline",()=>{
  const {default:Editor}=loadComponent("rtl-source-pair");
  const html=renderToStaticMarkup(createElement(Editor,{busy:false}));
  assert.match(html,/Analyze design/);
  assert.match(html,/Design RTL/);
  assert.match(html,/Detect automatically/);
  assert.match(html,/Internal block/);
  assert.match(html,/LFE5U-85F/);
  assert.doesNotMatch(html,/Baseline RTL/);
});

const {default:Result,TimingPaths}=loadComponent("rtl-analysis");
const data={top:"alu",frontend:"yosys",target:"LFE5U-25F-6BG381C",routed:false,
  verdict:"INCOMPLETE",stage:"Synthesized only",checks:[{id:"build",message:"<missing pins>",status:"INCOMPLETE"}],
  provenance:{synth_cells_flat:{LUT4:11}},paths:[],clocks:[],resources:[]};
test("Synthesis-only result preserves primitive counts and hides routed tables",()=>{
  const html=renderToStaticMarkup(createElement(Result,{result:data,saveEvidence:()=>{}}));
  assert.match(html,/INCOMPLETE/);
  assert.match(html,/LUT4/);
  assert.match(html,/&lt;missing pins&gt;/);
  assert.match(html,/Evidence ZIP/);
  assert.doesNotMatch(html,/Routed resources|Routed clock timing/);
});

test("Timing chart orders valid paths by delay and ignores malformed entries",()=>{
  const p={from_domain:"sys",to_domain:"sys",hop_count:3};
  const paths=[{...p,total_delay_ns:3.25},null,{...p,total_delay_ns:7.5},{}];
  const html=renderToStaticMarkup(createElement(TimingPaths,{paths}));
  assert.ok(html.includes("3.250 ns") && html.indexOf("7.500 ns") < html.indexOf("3.250 ns"));
  assert.doesNotMatch(html,/NaN|undefined/);
});

test("Routed view preserves a zero count, a zero cap and negative slack",()=>{
  const result={...data,verdict:"FAIL",routed:true,checks:[],
    clocks:[{clock_name:"bus",target_mhz:200,candidate_achieved_mhz:150,setup_slack_ns:-1.667,status:"FAIL"}],
    resources:[{resource_id:"DP16KD",candidate_used:0,candidate_available:56,project_max_used:0,status:"PASS"}]};
  const html=renderToStaticMarkup(createElement(Result,{result}));
  assert.match(html,/0.00%/);
  assert.match(html,/<td>0<\/td><td>PASS/);
  assert.match(html,/-1.667/);
});
