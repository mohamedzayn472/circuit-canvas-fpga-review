"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { BookOpen, ChartNoAxesCombined, CircuitBoard, ClipboardList, GitCompareArrows, House, Layers3, ListChecks, PanelTop, Timer, Search, X, Menu, ChevronDown, ArrowUpRight } from "lucide-react";
import { MotionConfig, motion, useReducedMotion } from "framer-motion";

const routes = [
  ["/", "Overview", House], ["/compare", "Compare", GitCompareArrows],
  ["/predict", "RTL estimator", PanelTop], ["/runs", "Run history", ClipboardList],
  ["/dashboard", "Feature analysis", CircuitBoard], ["/validation", "RTL validation", ListChecks],
  ["/model-comparison", "Model comparison", Layers3], ["/learning-curve", "Learning curve", ChartNoAxesCombined],
  ["/faithfulness", "Attribution agreement", GitCompareArrows], ["/latency", "Latency", Timer],
  ["/docs", "Methods", BookOpen],
] as const;

export default function WorkbenchShell({children}: {children: React.ReactNode}) {
  const path = usePathname(), router = useRouter();
  const modal = useRef<HTMLDialogElement>(null);
  const [query, setQuery] = useState("");
  const [studies, setStudies] = useState(false);
  const reduce = useReducedMotion();
  function open(onlyStudies = false) {
    setStudies(onlyStudies);
    setQuery("");
    modal.current?.showModal();
    modal.current?.querySelector("input")?.focus();
  }
  useEffect(() => {
    const handle = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        if (modal.current?.open) modal.current.close();
        else open();
      }
    };
    window.addEventListener("keydown", handle);
    return () => window.removeEventListener("keydown", handle);
  }, []);
  const matches = (studies ? routes.slice(4,10) : routes).filter(([url,label]) =>
    (url+" "+label).toLowerCase().includes(query.trim().toLowerCase()));
  const marker = <motion.span className="nav-marker" layoutId="nav-marker" transition={{duration:reduce ? 0 : .27}}/>;
  return <MotionConfig reducedMotion="user"><div className="rtl-shell studio">
    <a className="rtl-skip" href="#rtl-main">Skip to content</a>
    <header className="app-bar"><div>
      <Link className="product" href="/" aria-label="FPGA Build Review home">
        <svg viewBox="0 0 36 36" width="34" height="34" aria-hidden="true">
          <path fill="#2853ed" d="M1 10 18 1l17 9-17 9zM1 18l5-2.7 12 6.4 12-6.4 5 2.7-17 9zM1 26l5-2.7 12 6.4 12-6.4 5 2.7-17 9z"/>
        </svg>FPGA Build Review
      </Link>
      <nav aria-label="Workspace">
        {routes.slice(0,4).map(([url,name])=><Link key={url} href={url} aria-current={path===url?"page":undefined}>
          {name}{path===url && marker}</Link>)}
        <button onClick={()=>open(true)}>Studies <ChevronDown size={14}/>{routes.slice(4,10).some(([url])=>url===path)&&marker}</button>
      </nav>
      <div className="bar-tools">
        <button className="quick" aria-label="Search pages" onClick={()=>open()}><Search size={16}/><kbd>Ctrl K</kbd></button>
        <Link href="/docs" aria-label="Methods" title="Methods"><BookOpen size={19}/></Link>
        <button className="compact-menu" aria-label="Open navigation" onClick={()=>open()}><Menu size={21}/></button>
      </div>
    </div></header>
    <dialog ref={modal} className="jump" aria-label={studies?"Studies":"Workspace navigation"} onClick={e=>{if(e.target===modal.current) modal.current.close()}}>
      <section><div><Search size={20}/><input value={query} aria-label="Find a page" placeholder={studies?"Find a study…":"Find a page…"}
        onChange={e=>setQuery(e.target.value)} onKeyDown={e=>{if(e.key==="Enter"&&matches.length){modal.current?.close();router.push(matches[0][0])}}}/>
        <button aria-label="Close" onClick={()=>modal.current?.close()}><X size={18}/></button></div>
        {matches.map(([url,name,Icon])=><Link key={url} href={url} onClick={()=>modal.current?.close()}><Icon size={17}/>{name}<ArrowUpRight size={15}/></Link>)}
        {!matches.length&&<p>No matching pages</p>}
      </section>
    </dialog>
    <main className="rtl-main" id="rtl-main" key={path}>{children}</main>
  </div></MotionConfig>;
}
