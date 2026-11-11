"use client";
import { useEffect, useState } from "react";

const STORIES = [
  { label: "Website statements", title: "Check claims\nand disclosures.", detail: "Identify statements and terms that may raise legal questions." },
  { label: "Browser tracking", title: "Compare tracking\nwith policy.", detail: "Check whether observed companies are named in privacy disclosures." },
  { label: "Review evidence", title: "Review findings\nand evidence.", detail: "Inspect source quotes, browser observations, and coverage." },
];

export default function HeroStories() {
  const [active, setActive] = useState(0);
  const [paused, setPaused] = useState(false);
  const [reduced, setReduced] = useState(true);
  const [hovered, setHovered] = useState(false);
  useEffect(() => {
    const q = matchMedia("(prefers-reduced-motion: reduce)");
    const update = () => setReduced(q.matches);
    update(); q.addEventListener("change", update);
    return () => q.removeEventListener("change", update);
  }, []);
  useEffect(() => {
    if (paused || reduced || hovered) return;
    const timer = setInterval(() => {
      if (!document.hidden) setActive(n => (n + 1) % STORIES.length);
    }, 5500);
    return () => clearInterval(timer);
  }, [paused, reduced, hovered, active]);

  return <section className="hero-stories" aria-label="What Clarity checks" aria-roledescription="carousel" onMouseEnter={() => setHovered(true)} onMouseLeave={() => setHovered(false)} onFocusCapture={() => setHovered(true)} onBlurCapture={e => { if (!e.currentTarget.contains(e.relatedTarget)) setHovered(false); }}>
    <div className="story-slides" aria-live="off">{STORIES.map((story, i) => <div key={story.label} className={`hero-story ${i === active ? "active" : ""}`} aria-hidden={i !== active}>
      <h2>{story.title}</h2><p>{story.detail}</p>
    </div>)}</div>
    <div className="story-controls"><div className="story-dots">{STORIES.map((story, i) => <button key={story.label} type="button" className={i === active ? "active" : ""} aria-label={`Show message ${i + 1}: ${story.label}`} aria-pressed={i === active} onClick={() => setActive(i)}><span /></button>)}</div>{!reduced && <button type="button" className="story-pause" aria-label={paused ? "Resume messages" : "Pause messages"} onClick={() => setPaused(v => !v)}>{paused ? "Resume" : "Pause"}</button>}</div>
  </section>;
}
