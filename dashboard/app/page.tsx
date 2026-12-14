"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { ArrowRight, ArrowUpRight, CheckCircle2, CircleX, Cpu, GitCompareArrows, Gauge, MemoryStick, Pause, Play, PanelTop, History, BookOpen } from "lucide-react";
import { motion, useReducedMotion } from "framer-motion";
import { Fabric } from "@/components/fabric";
import type { DesignReviewDocument } from "@/lib/design-review";

type Example = {id:string; review:DesignReviewDocument};
const depths:Record<string,string> = {"daq-fifo16-to-fifo512-pass":"512", "daq-fifo16-to-oversized-reserve-fail":"16,384"};

function ExampleExplorer() {
  const [examples,setExamples] = useState<Example[]>([]);
  const [index,setIndex] = useState(0);
  const [failed,setFailed] = useState(false);
  const reduce = useReducedMotion();
  useEffect(()=>{
    const controller = new AbortController();
    fetch("/api/reviews/examples",{signal:controller.signal}).then(res=>res.json()).then(data=>{
      if(!data.ok || !data.examples?.length) throw Error();
      setExamples(data.examples);
    }).catch(()=>{ if(!controller.signal.aborted) setFailed(true); });
    return ()=>controller.abort();
  },[]);
  const item = examples[index];
  if(!item) return <section className="sample blank" role="status">{failed?<span>Example reports unavailable. <Link href="/compare">Import your own review</Link></span>:"Loading example builds…"}</section>;
  const {review,id}=item;
  const clock=review.clocks.find(row=>row.clock_name==="clk_sys");
  const ram=review.resources.find(row=>row.resource_id==="DP16KD");
  const achieved=clock?.candidate_achieved_mhz, target=clock?.target_mhz;
  const free=ram?.remaining, reserve=ram?.project_min_reserve, total=ram?.candidate_available;
  const scale=Math.max(150,...examples.map(ex=>ex.review.clocks[0]?.candidate_achieved_mhz??0),target??0);
  const verdict=review.decision.verdict;
  const reason=free!=null&&reserve!=null&&free<reserve ? (reserve-free)+" blocks below reserve" :
    verdict==="PASS"?"All required checks passed":"Inspect checks for details";
  return <section className="sample" aria-label="Example build comparison">
    <div className="sample-head">
      <div><div className="micro">Example project</div><h2>Streaming DAQ</h2></div>
      <div className="revision-pick" role="group" aria-label="Candidate FIFO depth">
        {examples.map((ex,i)=><button key={ex.id} aria-pressed={i===index} onClick={()=>setIndex(i)}>
          {i===index&&<motion.i layoutId="fifo-pick" transition={{duration:reduce?0:.24}}/>}
          <span>FIFO {depths[ex.id]??ex.id}</span>
        </button>)}
      </div>
    </div>
    <div className="readouts" aria-live="polite">
      <article><div><Gauge size={17}/>Routed clock</div>
        <strong key={id}>{achieved?.toFixed(2)??"—"} <small>MHz</small></strong>
        <div className="meter" aria-hidden="true">
          {achieved!=null&&<motion.i initial={false} animate={{width:achieved/scale*100+"%"}} transition={{duration:reduce?0:.45}}/>}
          {target!=null&&<b style={{left:target/scale*100+"%"}}/>}
        </div>
        <p>Target {target??"—"} MHz · clk_sys</p>
      </article>
      <article><div><MemoryStick size={17}/>Block RAM available</div>
        <strong key={id}>{free??"—"} <small>/ {total??"—"} blocks</small></strong>
        <div className="ram" aria-hidden="true">{free!=null&&total!=null&&Array.from({length:total},(_,i)=>
          <i key={i} className={i<free?"free":i<(reserve??0)?"deficit":""} style={{transitionDelay:Math.abs(i-free)*6+"ms"}}/>)}</div>
        <p>Minimum reserve {reserve??"—"} blocks</p>
      </article>
      <article><div><GitCompareArrows size={17}/>Review verdict</div>
        <strong key={id} className={"result "+verdict}>{verdict==="PASS"?<CheckCircle2/>:<CircleX/>}{verdict}</strong>
        <p>{reason}</p>
      </article>
    </div>
    <div className="sample-foot"><span><Cpu size={16}/>{review.project.target_part} <em>·</em> FIFO 16 → {depths[id]??id}</span>
      <Link href={"/compare?example="+encodeURIComponent(id)}>View full report <ArrowRight size={16}/></Link></div>
  </section>
}

export default function Overview() {
  const [paused,setPaused]=useState(false);
  return <div className="overview">
    <section className={"cover"+(paused?" paused":"")}>
      <div className="cover-copy">
        <div className="micro"><span/>Lattice ECP5</div>
        <h1>Compare FPGA builds</h1>
        <p>Check timing, track resource changes and catch budget violations before merging RTL.</p>
        <div className="cover-actions">
          <Link href="/compare">Compare revisions <ArrowRight size={17}/></Link>
          <Link href="#examples">Explore examples</Link>
        </div>
      </div>
      <Fabric/>
      <button className="toggle-motion" aria-label={paused?"Play animation":"Pause animation"} onClick={()=>setPaused(!paused)}>{paused?<Play size={15}/>:<Pause size={15}/>}</button>
    </section>
    <div id="examples" className="section-line"><h2>Revision explorer</h2><span>Bundled reports</span></div>
    <ExampleExplorer/>
    <div className="section-line"><h2>RTL tools</h2></div>
    <div className="launchers">
      {([["/predict","RTL estimator","Explore pre-synthesis ASIC cell estimates.",PanelTop],["/runs","Run history","Reopen saved estimation runs.",History],["/docs","Methods","Inspect the model and its limitations.",BookOpen]] as const).map(([href,label,copy,Icon])=>
        <Link key={href} href={href}><Icon size={21}/><strong>{label}</strong><ArrowUpRight size={17}/><p>{copy}</p></Link>)}
    </div>
  </div>
}
