"use client";

import { useEffect, useState } from "react";
import { ArrowRight, Cpu, FileUp, LoaderCircle, Play } from "lucide-react";

type Source = {name:string; code:string};
const fileTypes = ".v,.sv,.vh,.svh,.inc,.mem,.hex,.bin,.dat,.mif,.txt";
const allowed = new Set(fileTypes.split(","));
function settings(value:string, field:string, decimal=false):Record<string,number> {
  const pairs = value.trim() ? value.split(/[,\n]/) : [];
  const result:Record<string,number> = Object.create(null);
  for (const pair of pairs) {
    const parts = pair.trim().split(/\s*=\s*/);
    if (parts.length!==2 || !/^[a-z_]\w*$/i.test(parts[0]) || parts[0] in result ||
        !(decimal ? /^\d+(?:\.\d{1,3})?$/ : /^-?\d+$/).test(parts[1])) {
      throw new Error("Check "+field+". Use unique NAME=value entries separated by commas.");
    }
    result[parts[0]]=Number(parts[1]);
  }
  return result;
}
const resources = [
  ["TRELLIS_COMB", "Logic cells"], ["TRELLIS_FF", "Flip-flops"],
  ["DP16KD", "Block RAMs"], ["MULT18X18D", "DSP multipliers"],
];
const blank = () => [{name:"design.sv", code:""}];
const counter = (width:number) => [{
  name:"counter.sv",
  code:`module counter (
  input wire clk,
  input wire rst,
  output reg [${width - 1}:0] value
);
  always @(posedge clk) begin
    if (rst) value <= 0;
    else value <= value + 1;
  end
endmodule`
}];

function SourcePane({label, files, setFiles, onIssue, setReading}: {
  label:string; files:Source[]; setFiles:(files:Source[])=>void;
  onIssue:(error:string)=>void; setReading:(reading:boolean)=>void;
}) {
  const [selected, select] = useState(0);
  const index = Math.min(selected, files.length-1);
  const current = files[index];
  async function load(items: File[], folder=false) {
    if (!items.length) return;
    const supported = (f:File)=>allowed.has(f.name.slice(f.name.lastIndexOf(".")).toLowerCase());
    if (folder) items=items.filter(f=>supported(f) && !/\.(txt|bin)$/i.test(f.name));
    if (!items.length || items.length > 256 || items.reduce((n,f)=>n+f.size,0)>8*1024*1024 ||
        items.some(f=>!supported(f))) {
      onIssue(label + " accepts 1–256 RTL, header and text memory files, up to 8 MiB combined.");
      return;
    }
    setReading(true);
    try {
      const loaded = await Promise.all(items.map(async file=>({
        name:folder ? file.webkitRelativePath.split("/").slice(1).join("/") : file.name,
        code:await file.text()
      })));
      select(0);
      setFiles(loaded);
    } catch {
      onIssue("Could not read the selected files. Check access and try again.");
    } finally { setReading(false); }
  }
  return <section className="pair-pane" aria-label={label+" source files"}>
    <div className="pair-bar">
      <strong>{label}</strong>
      <label className="pair-load"><FileUp size={15}/> {files.length>1 || current.code ? "Replace files" : "Load files"}
        <input type="file" multiple accept={fileTypes} aria-label={label+" files"} className="sr-only"
          onChange={e=>{ void load(Array.from(e.target.files ?? [])); e.target.value=""; }}/>
      </label>
      <label className="pair-load">Load folder
        <input type="file" multiple ref={node=>{node?.setAttribute("webkitdirectory","");}}
          className="sr-only" aria-label={label+" folder"}
          onChange={e=>{ void load(Array.from(e.target.files ?? []),true); e.target.value=""; }}/>
      </label>
    </div>
    <select aria-label={label+" active file"} value={index} onChange={e=>select(Number(e.target.value))}>
      {files.map((f,i)=><option key={i} value={i}>{f.name} · {i+1} of {files.length}</option>)}
    </select>
    {files.length>1 && <button type="button" onClick={()=>{
      setFiles(files.filter((_,i)=>i!==index)); select(Math.max(index-1,0));
    }}>Exclude selected file</button>}
    <textarea spellCheck={false} aria-label={label+" RTL"} value={current.code}
      placeholder="Paste a module here or select all source files together."
      onChange={e=>setFiles(files.map((f,i)=>i===index?{...f,code:e.target.value}:f))}/>
  </section>;
}

export type BuildInput = {
  base:Source[]; candidate:Source[]; top:string; clock:string; mhz:number; limits:Record<string,number>;
  mode:"single"|"pair"; frontend:string; part:string; block:boolean;
  clocks:Record<string,number>; defines:Record<string,number>;
  baseParameters:Record<string,number>; candidateParameters:Record<string,number>;
};

export default function RtlSourcePair({busy, reset, run}:{
  busy:boolean; reset:()=>void; run:(input:BuildInput)=>void;
}) {
  const [base,setBase] = useState<Source[]>(blank);
  const [candidate,setCandidate] = useState<Source[]>(blank);
  const [top,setTop] = useState("");
  const [single,setSingle] = useState(true);
  const [clock,setClock] = useState("");
  const [part,setPart] = useState("LFE5U-25F-6BG381C");
  const [frontend,setFrontend] = useState("auto");
  const [block,setBlock] = useState(false);
  const [defines,setDefines] = useState("");
  const [baseParams,setBaseParams] = useState("");
  const [candidateParams,setCandidateParams] = useState("");
  const [mhz,setMhz] = useState("100");
  const [limits,setLimits] = useState<Record<string,string>>({});
  const [reading,setReading] = useState(false);
  const [issue,setIssue] = useState("");
  const [elapsed,setElapsed] = useState(0);
  useEffect(()=>{
    if (!busy) return;
    const start = Date.now();
    const timer = setInterval(()=>setElapsed(Math.floor((Date.now()-start)/1000)),1000);
    return ()=>clearInterval(timer);
  },[busy]);
  function changed() {reset(); setIssue("");}
  function replace(next:Source[]) {
    if (candidate.some(f=>f.code) && !window.confirm("Replace the candidate editor contents?")) return;
    changed();
    setCandidate(next);
  }
  function sample() {
    if ([...base,...candidate].some(f=>f.code) && !window.confirm("Replace both editors and limits with the counter example?")) return;
    changed();
    setSingle(false); setFrontend("auto"); setBlock(false); setPart("LFE5U-25F-6BG381C");
    setDefines(""); setBaseParams(""); setCandidateParams("");
    setBase(counter(8)); setCandidate(counter(16)); setTop("counter"); setClock(""); setMhz("100"); setLimits({});
  }
  const shared = {setReading, onIssue:(msg:string)=>{reset();setIssue(msg);}};
  return <form className="rtl-panel rtl-detail source-pair" onSubmit={e=>{
    e.preventDefault();
    changed();
    if ((single ? [candidate] : [base,candidate]).some(side=>!side.some(f=>/\.s?v$/i.test(f.name) && f.code.trim()))) {
      setIssue("Load or paste RTL in each visible editor before starting.");
      return;
    }
    setElapsed(0);
    try {
      const entry = clock.trim();
      run({base:single?[]:base,candidate,top:top.trim(),clock:"",mhz:Number(mhz),
        mode:single?"single":"pair",frontend,block,part,
        clocks:settings(entry && !entry.includes("=") ? entry+"="+mhz : entry, "clock targets",true),
        defines:settings(defines,"defines"),baseParameters:single?{}:settings(baseParams,"baseline parameters"),
        candidateParameters:settings(candidateParams,"parameters"),
        limits:Object.fromEntries(Object.entries(limits).filter(([,v])=>v!=="").map(([k,v])=>[k,Number(v)]))});
    } catch(e) {setIssue(e instanceof Error ? e.message : "Check build settings.");}
  }}>
    <fieldset disabled={busy||reading}>
      <div className="pair-bar">
        <h2><Cpu size={18}/> Local ECP5 build</h2>
        <button type="button" onClick={sample}>Load 8 → 16-bit counter</button>
      </div>
      <div className="source-switch" role="group" aria-label="Analysis mode">
        <button type="button" aria-pressed={single} onClick={()=>{if(!single){changed(); setSingle(true);}}}>Analyze one design</button>
        <button type="button" aria-pressed={!single} onClick={()=>{if(single){changed(); setSingle(false);}}}>Compare revisions</button>
      </div>
      <p>Paste trusted Verilog or SystemVerilog, or load a source folder with headers and memory data. Up to 256 files and 8 MiB per design. Exclude testbenches and generated netlists.</p>
      <div className={single?"single-source":"pair-grid"}>
        {!single && <SourcePane {...shared} label="Baseline" files={base} setFiles={files=>{changed();setBase(files);}}/>}
        <SourcePane {...shared} label={single?"Design":"Candidate"} files={candidate} setFiles={files=>{changed();setCandidate(files);}}/>
      </div>
      {!single && <button type="button" onClick={()=>replace(base)}>Copy baseline to candidate <ArrowRight size={15}/></button>}
      <div className="pair-controls">
        <label>Top module<input placeholder="Detect automatically" value={top} onChange={e=>{changed();setTop(e.target.value);}}/></label>
        <label>Default target (MHz)<input type="number" required min="1" max="2000" step="0.001" value={mhz} onChange={e=>{changed();setMhz(e.target.value);}}/></label>
        <label>Clock targets (optional)<input placeholder="clk=100, bus_clk=50" value={clock} onChange={e=>{changed();setClock(e.target.value);}}/></label>
        <label>Target device<select value={part} onChange={e=>{changed();setPart(e.target.value);}}>
          {[25,45,85].map(n=><option key={n}>LFE5U-{n}F-6BG381C</option>)}
        </select></label>
      </div>
      <p>Leave clock targets empty to apply the default to all detected clocks. For combinational designs, only resource requirements are checked.</p>
      <details className="rtl-expando">
        <summary>Elaboration and routing · {frontend} · {block?"Internal block":"Automatic pins"}</summary>
        <p>Use comma-separated integer overrides. Choose internal block routing for modules with more signals than package pins.</p>
        <div className="pair-controls">
          <label>Frontend<select value={frontend} onChange={e=>{changed();setFrontend(e.target.value);}}>
            <option value="auto">Automatic</option><option value="yosys">Yosys native</option><option value="slang">Slang (SystemVerilog)</option>
          </select></label>
          <label>Routing<select value={block?"block":"chip"} onChange={e=>{changed();setBlock(e.target.value==="block");}}>
            <option value="chip">Device with I/O</option><option value="block">Internal block</option>
          </select></label>
          <label>Defines<input placeholder="FAST=1" value={defines} onChange={e=>{changed();setDefines(e.target.value);}}/></label>
          {!single && <label>Baseline parameters<input placeholder="WIDTH=8" value={baseParams} onChange={e=>{changed();setBaseParams(e.target.value);}}/></label>}
          <label>{single?"Top":"Candidate"} parameters<input placeholder="WIDTH=16" value={candidateParams} onChange={e=>{changed();setCandidateParams(e.target.value);}}/></label>
        </div>
      </details>
      <details className="rtl-expando">
        <summary>Resource limits · {Object.values(limits).filter(Boolean).length || "none"} set</summary>
        <p>Enter maximum counts. Leave a field blank to use device capacity alone. Zero is a valid limit.</p>
        <div className="pair-controls">{resources.map(([id,label])=><label key={id}>{label}
          <input type="number" min="0" max="100000" step="1" placeholder="Device limit" value={limits[id]??""}
            onChange={e=>{changed(); setLimits({...limits,[id]:e.target.value});}}/>
        </label>)}</div>
      </details>
      <div className="pair-bar">
        <span>{part} · Seed 1 · {block?"Internal block":"Automatic I/O placement"}</span>
        <button className="rtl-primary" type="submit">{busy?<LoaderCircle size={16}/>:<Play size={16}/>}
          {busy?"Building… "+elapsed+" s":single?"Analyze design":"Build and compare"}</button>
      </div>
    </fieldset>
    {issue && <p role="alert">{issue}</p>}
    <p>Yosys and nextpnr run locally. Temporary build files are removed after each run. Results cover routed timing and utilization only. Verify functionality and board pins separately.</p>
  </form>;
}
