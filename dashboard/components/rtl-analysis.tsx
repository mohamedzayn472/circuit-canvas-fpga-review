"use client";

import type { BuildSideSummary, ClockComparisonRow, DesignReviewDocument, ResourceComparisonRow, ReviewCheck } from "@/lib/design-review";
type Paths = DesignReviewDocument["critical_paths"]["candidate"];

export type Analysis = {
  top:string; target:string; frontend:string; verdict:string; scope:string; routed:boolean; stage:string;
  resources:Pick<ResourceComparisonRow,"resource_id"|"candidate_used"|"candidate_available"|"project_max_used"|"status">[];
  clocks:Pick<ClockComparisonRow,"clock_name"|"candidate_achieved_mhz"|"target_mhz"|"setup_slack_ns"|"status">[];
  checks:ReviewCheck[]; paths:Paths;
  provenance:{synth_cells_flat:Record<string,number>; source_digest:string};
  tools:BuildSideSummary["toolchain"];
};

export function TimingPaths({paths}:{paths:Paths}) {
  if (!Array.isArray(paths)) return null;
  const rows=paths.filter(p=>typeof p?.from_domain==="string" && typeof p.to_domain==="string" &&
    Number.isFinite(p.total_delay_ns) && Number.isFinite(p.hop_count))
    .sort((a,b)=>b.total_delay_ns-a.total_delay_ns).slice(0,8);
  if (!rows.length) return null;
  const longest=Math.max(.001,rows[0].total_delay_ns);
  return <section className="rtl-panel rtl-detail timing-paths">
    <h2>Critical paths</h2>
    <p>Routed path delays in nanoseconds. Asynchronous paths have no clock requirement here.</p>
    {rows.map((p,i)=><div key={i}>
      <span>{p.from_domain} → {p.to_domain}</span>
      <span className="path-line"><i style={{width:Math.max(0,p.total_delay_ns/longest*100)+"%"}}/></span>
      <strong>{p.total_delay_ns.toFixed(3)} ns</strong>
      <small>{p.hop_count} hops</small>
    </div>)}
  </section>;
}

export default function AnalysisResult({result:r,saveJson,saveEvidence}:{
  result:Analysis; saveJson:()=>void; saveEvidence?:(()=>void);
}) {
  const cells=Object.entries(r.provenance.synth_cells_flat).filter(([k])=>k!=="$scopeinfo");
  const issues=r.checks.filter(check=>check.status!=="PASS");
  return <>
    <section className={"rtl-panel rtl-detail rtl-verdict-banner rtl-verdict-"+r.verdict.toLowerCase()} aria-live="polite">
      <div className="pair-bar">
        <h2>{r.top} · {r.verdict}</h2>
        <div className="rtl-toolbar-actions">
          <button type="button" onClick={saveJson}>Download analysis</button>
          {saveEvidence?<button type="button" onClick={saveEvidence}>Evidence ZIP</button>:<span>Archive exceeds 8 MiB</span>}
        </div>
      </div>
      <p>{r.stage} · {r.target} · {r.frontend==="slang"?"Slang":"Yosys native"}</p>
      {issues.map(c=><p key={c.id}><strong>{c.status}</strong> {c.message}</p>)}
      {!r.routed && <p>Only synthesis evidence is available. For wide modules try internal block routing under Elaboration and routing.</p>}
      <p>{r.scope}</p>
    </section>
    {r.routed && <section className="rtl-panel">
      <div className="rtl-panel-title"><h2>Routed resources</h2></div>
      <div className="rtl-table-scroll"><table className="rtl-run-table">
        <thead><tr><th>Resource</th><th>Used</th><th>Capacity</th><th>Utilization</th><th>Project limit</th><th>Result</th></tr></thead>
        <tbody>{r.resources.filter(row=>row.candidate_used!=null || row.project_max_used!=null).map(row=>
          <tr key={row.resource_id}><th scope="row">{row.resource_id}</th>
          <td>{row.candidate_used??"Unavailable"}</td><td>{row.candidate_available??"Unavailable"}</td>
          <td>{row.candidate_used!=null && row.candidate_available ? (100*row.candidate_used/row.candidate_available).toFixed(2)+"%" : "—"}</td>
          <td>{row.project_max_used??"—"}</td><td>{row.status}</td></tr>)}</tbody>
      </table></div>
    </section>}
    {r.routed && r.clocks.length>0 && <section className="rtl-panel">
      <div className="rtl-panel-title"><h2>Routed clock timing</h2></div>
      <div className="rtl-table-scroll"><table className="rtl-run-table">
        <thead><tr><th>Clock</th><th>Target (MHz)</th><th>Fmax (MHz)</th><th>Setup slack (ns)</th><th>Result</th></tr></thead>
        <tbody>{r.clocks.map(c=><tr key={c.clock_name}><th scope="row">{c.clock_name}</th>
          <td>{c.target_mhz??"—"}</td><td>{c.candidate_achieved_mhz??"Unavailable"}</td>
          <td>{c.setup_slack_ns??"—"}</td><td>{c.status}</td></tr>)}</tbody>
      </table></div>
    </section>}
    {r.routed && <TimingPaths paths={r.paths}/>}
    <section className="rtl-panel rtl-detail">
      <h2>Yosys primitives before routing</h2>
      <p>These counts can change during packing and placement.</p>
      <div className="primitive-list">{cells.length?cells.map(([k,v])=><span key={k}>{k} <strong>{v}</strong></span>):"No mapped logic cells reported."}</div>
      <p>{r.tools?.yosys_version} · {r.tools?.nextpnr_version}</p>
    </section>
  </>;
}
