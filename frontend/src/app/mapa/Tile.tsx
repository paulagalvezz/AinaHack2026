import { useId } from "react";
import { color, type Step, type Icon } from "./flow";

function SymbolArt({ icon, paint }: { icon: Icon; paint: string }) {
  switch (icon) {
    case "video":
      return <g transform="translate(24 9) skewY(-9)">
        <rect x="3" y="3" width="72" height="50" rx="8" fill="#46617e" />
        <rect width="72" height="50" rx="8" fill={paint} stroke="#d8edff" strokeWidth="1.5" />
        <rect x="4" y="4" width="64" height="42" rx="5" fill="#16293f" />
        <path d="M30 15Q30 13 32 14L49 24Q51 25 49 26L32 36Q30 37 30 35Z" fill={paint} />
        <path d="M10 40H62" stroke="#6885a4" strokeWidth="2" />
        <path d="M10 40H25" stroke="white" strokeWidth="2" />
        <circle cx="25" cy="40" r="2" fill="white" />
      </g>;
    case "audio":
      return <g transform="translate(21 30) skewY(-9)" strokeLinecap="round">
        {[8,18,34,21,49,32,14,39,25,11,19,7].map((h,i) =>
          <path key={i} d={`M${i * 7} ${6-h/2} v${h}`} stroke="currentColor" strokeWidth="4.3" />)}
      </g>;
    case "whisper":
      return <g stroke={paint} strokeWidth="4" strokeLinecap="round">
        <path d="M38 31a22 22 0 0 0 44 0M60 54v8M49 63h22" fill="none" />
        <rect x="46" y="3" width="28" height="42" rx="14" strokeWidth="1.4" fill={paint} />
        <path d="M47 18h7m-7 6h7m-7 6h7m19-12h-7m7 6h-7m7 6h-7" stroke="#0c6884" strokeWidth="2.1" />
        <path d="M28 22v13m-7-9v5m71-9v13m7-9v5" strokeWidth="2" />
      </g>;
    case "lesson":
      return <g transform="translate(37 9) skewY(-10)">
        <rect x="7" y="5" width="44" height="54" rx="5" fill="#3c526e" stroke="#9eb6cc" />
        <rect width="45" height="55" rx="5" fill={paint} stroke="#dcf0ff" />
        <path d="M9 13h16M9 24h27M9 31h27M9 38h21M9 45h12" stroke="#2b4460" strokeWidth="3" strokeLinecap="round" />
      </g>;
    case "alia":
      return <g stroke={paint} strokeLinejoin="round">
        <path fill="#482c76" fillOpacity=".75" strokeWidth="2" d="M60 4 85 17 89 44 60 61 32 45 34 17Z" />
        <path fill="none" strokeWidth="1.8" d="M60 4 60 32 85 17 60 61 34 17 60 32 32 45 89 44 60 32Z" />
        {[[60,4],[85,17],[89,44],[60,61],[32,45],[34,17],[60,32]].map(([x,y]) =>
          <circle key={x+"-"+y} cx={x} cy={y} r={y===32?7:4.7} strokeWidth="1.8" fill={paint} />)}
      </g>;
    case "matxa":
      return <g fill={paint} stroke={paint} strokeLinejoin="round" strokeLinecap="round">
        <path d="M25 25H38L57 9V57L38 42H25Z" strokeWidth="4"/>
        <path d="M38 25V42" stroke="#ac6127" strokeWidth="1.5"/>
        <path d="M69 24Q77 32 69 42M78 15Q95 32 78 51M87 7Q111 31 87 59" strokeWidth="4.5" fill="none" />
      </g>;
    case "result":
      return <g transform="translate(26 15) skewY(-11)">
        <rect x="7" y="6" width="62" height="46" rx="6" fill="#155148" stroke="currentColor" />
        <rect width="62" height="46" rx="6" fill="#123836" stroke={paint} strokeWidth="2.5" />
        <path d="M10 12h26M10 21h41M10 29h23" stroke={paint} strokeWidth="3" strokeLinecap="round" />
        <circle cx="54" cy="42" r="15" fill={paint} />
        <path d="m47 42 5 5 9-10" fill="none" stroke="#104238" strokeWidth="3.3" strokeLinecap="round" strokeLinejoin="round" />
      </g>;
    case "db":
      return <g stroke={paint} strokeWidth="2.4" fill="#304866">
        {[35,21,7].map(y=><g key={y}><path d={`M33 ${y+8} v14 a27 9 0 0 0 54 0 v-14`}/><ellipse cx="60" cy={y+8} rx="27" ry="9" /></g>)}
      </g>;
    case "salamandra":
      return <g fill={paint} fontWeight="bold" fontSize="33">
        <text x="20" y="35">A</text><text x="65" y="57">文</text>
        <path d="M58 14h23v10m-5-5 5 5 5-5M60 52H38V42m-5 5 5-5 5 5" fill="none" stroke={paint} strokeWidth="3" />
      </g>;
  }
}

export function Tile({ step }: { step: Step }) {
  const id = useId();
  const tint = color(step);
  const plate = "M54 45Q60 42 66 45L113 69Q120 73 113 77L66 102Q60 105 54 102L7 77Q0 73 7 69Z";
  return (
    <svg viewBox="0 -6 120 126" aria-hidden="true" style={{ color: tint }}>
      <defs>
        <linearGradient id={id+"face"} x1="0" y1="0" x2=".8" y2="1">
          <stop stopColor="white" /><stop offset=".54" stopColor={tint}/><stop offset="1" stopColor={tint} stopOpacity=".72"/>
        </linearGradient>
        <linearGradient id={id+"edge"}>
          <stop stopColor={tint} stopOpacity=".35"/><stop offset=".48" stopColor={tint} stopOpacity=".1"/>
          <stop offset=".51" stopColor={tint} stopOpacity=".43"/><stop offset="1" stopColor={tint} stopOpacity=".12"/>
        </linearGradient>
        <radialGradient id={id+"top"}>
          <stop stopColor={tint} stopOpacity=".55"/><stop offset="1" stopColor={tint} stopOpacity=".07"/>
        </radialGradient>
      </defs>
      <path d={plate} transform="translate(0 13)" fill="#080f1c" stroke={tint} strokeOpacity=".36" />
      <path d={plate} transform="translate(0 9)" fill="#101c2c" stroke={tint} strokeWidth="1.7" />
      <path d="M4 73v6q0 2 3 4l47 25q6 3 12 0l47-25q3-2 3-4v-6Z" fill={`url(#${id}edge)`}/>
      <path d={plate} fill="#101c2c" stroke={tint} strokeWidth="1.3"/>
      <path d={plate} fill={`url(#${id}top)`}/>
      <path d={plate} transform="translate(12 14.6) scale(.8)" fill="none" stroke={tint} opacity=".42"/>
      <ellipse cx="60" cy="72" rx="19" ry="4" fill={tint} opacity=".24" />
      <g style={{ filter: `drop-shadow(0 3px 6px ${tint}55)` }}>
        <SymbolArt icon={step.icon} paint={`url(#${id}face)`} />
      </g>
    </svg>
  );
}
