// Original isometric illustration. These decorative traces do not represent routing data.
const pins = Array.from({length:24}, (_,i)=>i);
const sides = [0,90,180,270];

export function Fabric() {
  return <svg className="fabric" viewBox="0 0 680 400" aria-hidden="true">
    <defs>
      <linearGradient id="rim" x2="1" y2=".35">
        <stop stopColor="#173965"/><stop offset=".495" stopColor="#285b99"/>
        <stop offset=".5" stopColor="#102345"/><stop offset="1" stopColor="#133264"/>
      </linearGradient>
      <linearGradient id="silicon" x1="0" y1="1" x2="1" y2="0">
        <stop stopColor="#215ef4"/><stop offset=".5" stopColor="#183dab"/><stop offset="1" stopColor="#367efa"/>
      </linearGradient>
      <radialGradient id="halo">
        <stop stopColor="#359aff" stopOpacity=".7"/><stop offset="1" stopColor="#1257ff" stopOpacity="0"/>
      </radialGradient>
      <pattern id="die-mesh" width="16" height="16" patternUnits="userSpaceOnUse">
        <rect width="14" height="14" fill="#1b458f" stroke="#5fb5ff" strokeWidth=".65"/>
        <path d="M1 3h12M1 6h12M1 9h12M1 12h12" stroke="#59aaff" strokeWidth=".5"/>
      </pattern>
      <pattern id="grid-mesh" width="36" height="36" patternUnits="userSpaceOnUse">
        <path d="M36 0H0V36" stroke="#74a0ff" strokeOpacity=".24" fill="none"/>
        <circle r="1.8" fill="#76bcff"/>
      </pattern>
      <g id="contact-row">{pins.map(i=><rect key={i} x={-117+i*10} width="5" y="119" height="18" rx="1" fill="#a1d7ff"/>)}</g>
    </defs>
    <ellipse cx="350" cy="218" rx="360" ry="195" fill="url(#halo)"/>
    <g transform="translate(352 240)">
      <g transform="matrix(.92 .44 -.92 .44 0 0)">
        <rect x="-570" y="-570" width="1140" height="1140" fill="url(#grid-mesh)"/>
        {sides.map(a=><g key={a} transform={"rotate("+a+")"}>
          {pins.map(i=>{
            const x=i*11-126, turn=165+Math.abs(i-12)*5, offset=(i<12?-1:1)*(30+(i*19)%68);
            const d="M"+x+" 106V"+turn+"l"+offset+" "+Math.abs(offset)+"v"+(54+i%4*28);
            return <g key={i} fill="none">
              <path d={d} stroke="#5495ff" strokeOpacity={i%3===0?".76":".37"} strokeWidth="1.35"/>
              <circle cx={x+offset} cy={turn+Math.abs(offset)+54+i%4*28} r="3" stroke="#71b8ff" fill="#183464"/>
              {i%4===0&&<path className="signal-path" style={{animationDelay:-(i+a)*.13+"s"}} d={d} stroke="#78efff" strokeWidth="2.7" strokeLinecap="round"/>}
            </g>
          })}
        </g>)}
      </g>
      {[0,1,2].map(i=><g key={i} transform={"translate(0 "+(-i*32)+")"}>
        <g className={"slab slab-"+i}>
          <path d="M-230 0v14L0 124l230-110V0Z" fill="url(#rim)" stroke="#71aeff" strokeWidth=".85"/>
          <path d="M-230 0 0-110 230 0 0 110Z" fill={i===1?"#245cff":"#112e60"} stroke="#94dfff" strokeWidth="1.8"/>
          <g transform="matrix(.92 .44 -.92 .44 0 0)">
            <rect x="-116" y="-116" width="232" height="232" fill={i===2?"url(#die-mesh)":"url(#silicon)"} stroke="#8fdbff"/>
            {sides.map(a=><use href="#contact-row" transform={"rotate("+a+")"} key={a}/>)}
            {i===2&&<>
              <rect x="-78" y="-78" width="156" height="156" fill="#0b204a" stroke="#91f2ff" strokeWidth="2"/>
              <rect x="-70" y="-70" width="140" height="140" fill="url(#silicon)" stroke="#77aaff"/>
              <path d="M-65-65H65L-65 26Z" fill="#fff" opacity=".09"/>
              <text textAnchor="middle" y="4" fontSize="32" fontWeight="650" letterSpacing="2" fill="#fff">ECP5</text>
              <text textAnchor="middle" y="26" fontFamily="monospace" fontSize="10" letterSpacing="3" fill="#cbf9ff">LFE5U-25F</text>
            </>}
          </g>
        </g>
      </g>)}
    </g>
  </svg>
}
