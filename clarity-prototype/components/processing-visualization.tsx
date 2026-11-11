export default function ProcessingVisualization({ label = "Request pending" }: { label?: string }) {
  return <div className="processing-visualization" role="img" aria-label={`Processing visualization. ${label}. Animation only.`}>
    <div className="processing-caption"><span>Processing visualization</span><small>{label} · Animation only</small></div>
    <svg className="processing-diagram" viewBox="0 0 500 60" preserveAspectRatio="xMidYMid meet" aria-hidden="true">
      <g className="processing-links"><path d="M28 30H100L165 12H245L315 30H390L470 30" /><path d="M100 30L165 48H245L315 30" /><path d="M165 12L245 48M165 48L245 12" /></g>
      <g className="processing-flow"><path d="M28 30H100L165 12H245L315 30H390L470 30" /><path d="M100 30L165 48H245L315 30" /></g>
      {[28,100,165,245,315,390,470].map((x, i) => <g key={x} className="processing-node" style={{ animationDelay: `${i * .18}s` }}><rect x={x-9} y="21" width="18" height="18" rx="4" /><path d={`M${x-3} 27l-3 3 3 3m6-6 3 3-3 3`} /></g>)}
      {[165,245].map(x => <g key={x}><circle cx={x} cy="12" r="4" /><circle cx={x} cy="48" r="4" /></g>)}
    </svg>
  </div>;
}
