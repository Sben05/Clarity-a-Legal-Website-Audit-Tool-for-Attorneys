"use client";
import { useCallback, useEffect, useState } from "react";
import Home from "./home";
import ReviewView from "./review";
import LaunchScreen from "./launch-screen";

export type Route = { review: string | null; tab: string };
function read(): Route { const q = new URLSearchParams(window.location.search); return { review: q.get("r"), tab: q.get("tab") || "findings" }; }
export default function App() {
  const [route, setRoute] = useState<Route | null>(null);
  const [homeVersion, setHomeVersion] = useState(0);
  const [launching, setLaunching] = useState(true);
  const finishLaunch = useCallback(() => setLaunching(false), []);
  useEffect(() => { setRoute(read()); const pop = () => setRoute(read()); window.addEventListener("popstate", pop); return () => window.removeEventListener("popstate", pop); }, []);
  useEffect(() => {
    const viewport = window.visualViewport;
    const fit = () => {
      if (viewport?.scale === 1) document.documentElement.style.setProperty("--app-height", `${viewport.height}px`);
      else document.documentElement.style.removeProperty("--app-height");
    };
    fit(); viewport?.addEventListener("resize", fit);
    return () => { viewport?.removeEventListener("resize", fit); document.documentElement.style.removeProperty("--app-height"); };
  }, []);
  const go = useCallback((next: Route) => {
    const q = new URLSearchParams(); if (next.review) q.set("r", next.review); if (next.review && next.tab !== "findings") q.set("tab", next.tab);
    window.history.pushState(null, "", q.toString() ? "?" + q : window.location.pathname); setRoute(next);
  }, []);
  const newReview = () => { setHomeVersion(v => v + 1); go({ review: null, tab: "findings" }); };
  return <><div className="app-frame" inert={launching}><header className="app-bar"><a className="app-brand" href="?" onClick={e => { e.preventDefault(); newReview(); }}>Clarity</a><button type="button" className="text-button" onClick={newReview}>New review</button></header><div className="app-content">{route ? route.review ? <ReviewView key={route.review} id={route.review} tab={route.tab} go={go} /> : <Home key={homeVersion} go={go} /> : <div className="empty-state">Loading…</div>}</div></div>{launching && <LaunchScreen onDone={finishLaunch} />}</>;
}
