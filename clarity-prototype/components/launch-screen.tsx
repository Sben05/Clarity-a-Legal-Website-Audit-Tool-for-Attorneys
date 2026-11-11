"use client";
import { useEffect, useRef, useState } from "react";
import { Icon } from "./ui";

export default function LaunchScreen({ onDone }: { onDone: () => void }) {
  const [leaving, setLeaving] = useState(false);
  const skip = useRef<HTMLButtonElement>(null);
  const finish = useRef(onDone);
  finish.current = onDone;

  useEffect(() => {
    const motion = matchMedia("(prefers-reduced-motion: reduce)");
    if (motion.matches) { finish.current(); return; }
    skip.current?.focus({ preventScroll: true });
    const exit = setTimeout(() => setLeaving(true), 3350);
    const done = setTimeout(() => finish.current(), 3700);
    const reduce = () => { if (motion.matches) finish.current(); };
    motion.addEventListener("change", reduce);
    return () => { clearTimeout(exit); clearTimeout(done); motion.removeEventListener("change", reduce); };
  }, []);

  return <div className={`launch-screen ${leaving ? "leaving" : ""}`} role="dialog" aria-modal="true" aria-label="Welcome to Clarity" onKeyDown={e => { if (e.key === "Escape") onDone(); }}>
    <button ref={skip} type="button" className="icon-button launch-skip" aria-label="Skip intro" onClick={onDone}><Icon name="close" size={18} /></button>
    <div className="launch-composition" aria-hidden="true">
      <div className="launch-halo" />
      <svg className="launch-dial" viewBox="0 0 440 440" fill="none">
        <g className="dial-ticks">{Array.from({ length: 60 }, (_, i) => <line key={i} x1="220" y1="20" x2="220" y2={i % 5 === 0 ? 33 : 25} transform={`rotate(${i * 6} 220 220)`} />)}</g>
        <circle className="dial-outer" cx="220" cy="220" r="173" pathLength="100" />
        <circle className="dial-inner" cx="220" cy="220" r="151" pathLength="100" />
        <path className="dial-cross" d="M0 220h55m330 0h55M220 0v55m0 330v55" />
        <g className="dial-traces"><path d="M48 220h85l34-42h106l34 42h85" /><path d="M100 335l75-75h90l75 75" /><path d="M110 110l63 54h94l63-54" /></g>
      </svg>
      <div className="launch-page-stack">{[0,1,2].map(i => <div key={i} className={`launch-page page-${i}`}><div className="launch-page-top"><i /><i /><i /></div><div className="launch-page-content"><b /><i /><i /><i /><i /><i /></div>{i === 2 && <><div className="launch-beam" /><span className="launch-page-mark mark-one" /><span className="launch-page-mark mark-two" /></>}</div>)}</div>
      <svg className="launch-monogram" viewBox="0 0 120 120" fill="none"><circle cx="60" cy="60" r="39" pathLength="100" /><path d="M85 34h16V18M85 86h16v16" /></svg>
      <div className="launch-wordmark">{'Clarity'.split('').map((letter, i) => <span key={i} style={{ animationDelay: `${1.98 + i * .045}s` }}>{letter}</span>)}<span className="launch-period" style={{ animationDelay: '2.27s' }}>.</span></div>
      <span className="launch-wordmark-note">Website review for legal teams.</span>
    </div>
  </div>;
}
