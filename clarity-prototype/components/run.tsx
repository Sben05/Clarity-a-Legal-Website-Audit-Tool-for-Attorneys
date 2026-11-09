"use client";
import { useEffect, useState, type ReactNode } from "react";
import { api, apiBase } from "@/lib/api";
import { agentColor, agentShort } from "@/lib/agents";
import type { AgentState, BrowserSession, Live, NetItem, Review } from "@/lib/types";
import CookieGuide from "./cookie-guide";
import RequestPanel from "./request-panel";
import ProcessingVisualization from "./processing-visualization";
import NextImage from "next/image";
import { Icon, MotionVideo } from "./ui";

type Key = "browser" | "pages" | "agents" | "second" | "done";
type State = "wait" | "now" | "done" | "ready" | "locked";

const isActive = (s: string) => s === "running" || s === "waiting";
const word = (s: string) => ({ parsed: "Saved", fetching: "Opening", parsing: "Reading", waiting: "Waiting", failed: "Failed", completed: "Done", partial: "Partial", running: "Working", queued: "Queued", done: "Done", skipped: "Skipped" })[s as "parsed"] || s;
const sq = (s: string) => (s === "completed" || s === "parsed" || s === "done" ? "ok" : isActive(s) || s === "fetching" || s === "parsing" ? "run" : s === "failed" || s === "partial" || s === "skipped" ? "bad" : "");

type Info = { name: string; big: string; sub: string };
const INFO: Record<Key, Info> = {
  pages: { name: "Save pages", big: "Save pages", sub: "Save selected pages as source text for findings." },
  browser: { name: "Test tracking", big: "Test tracking", sub: "Record browser requests before and after consent choices, then compare observations with privacy disclosures." },
  agents: { name: "Check statements", big: "Check statements", sub: "Check relevant passages against 16 topic checklists for potential issues." },
  second: { name: "Verify findings", big: "Verify findings", sub: "Recheck High findings against the source text. Lower severity if the text does not support the finding." },
  done: { name: "Results", big: "Review results", sub: "Review findings, source quotes, tracking observations, and coverage." },
};
const ART: Record<Key, string> = { pages: "/media/desk.jpg", browser: "/media/dash.jpg", agents: "/media/steth.jpg", second: "/media/doctor.jpg", done: "/media/clarity-hero.jpg" };
const ORDER: Key[] = ["pages", "agents", "browser", "second", "done"];
const START_LABELS: Record<Key, string> = { pages: "Start page collection", agents: "Start AI analysis", browser: "Start tracking check", second: "Start verification", done: "View results" };
const CONSENT: [string, string][] = [["before choice", "Before choice"], ["accept", "After accept"], ["reject", "After reject"], ["gpc", "GPC"], ["typing", "Test typing"]];
const consentName = (s: string) => CONSENT.find((c) => c[0] === s)?.[1] || s;
const HOT = new Set(["advertising", "session replay"]);

function fallback(review: Review): Live {
  return { version: 0, done: true, elapsed: review.duration, stage: review.stage, counts: {}, pages: review.sources.filter(s => s.kind !== "technical").map(s => ({ url: s.url, path: s.url.replace(/^https?:\/\/[^/]+/, "") || "/", status: "parsed", source_id: s.id, title: s.title, passages: s.blocks?.length || 0, ms: null, note: "" })), passages: {}, agents: review.agents || [], calls: review.llm_calls || [], browser: [], network: [], events: (review.events || []).map(e => ({ at: 0, text: e.message, kind: "info" })) };
}

function Clock({ seconds }: { seconds: number }) {
  return <span className="mono clock">{String(Math.floor(seconds / 60)).padStart(2, "0")}:{String(Math.floor(seconds % 60)).padStart(2, "0")}</span>;
}
const Bar = ({ value, max }: { value: number; max: number }) => <span className="mini"><i style={{ width: `${max ? Math.min(100, (100 * value) / max) : 0}%` }} /></span>;

export default function RunView({ review, live: incoming, onStop, onOpen }: { review: Review; live: Live | null; onStop: () => void; onOpen: (tab: string) => void }) {
  const running = review.status === "queued" || review.status === "running";
  const live = incoming || review.live || fallback(review);
  const browserOn = !review.sample && review.request?.inspect_cookies !== false;
  const hasAgents = (live.agents?.length || 0) > 0;
  const plan: Key[] = (live.plan && live.plan.length ? live.plan : ORDER.filter(k => (k !== "browser" || browserOn) && ((k !== "agents" && k !== "second") || hasAgents))) as Key[];
  const phase = (live.phase || (running ? "" : "done")) as Key | "";
  const waiting = (running ? live.waiting || null : null) as Key | null;
  const firstView = (running ? live.waiting || live.phase || "pages" : "done") as Key;
  const [view, setView] = useState<Key>(firstView);
  const [intro, setIntro] = useState<Key | null>(running && live.waiting ? firstView : null);
  const [busy, setBusy] = useState(false);
  const [startError, setStartError] = useState("");
  const [now, setNow] = useState(() => Date.now());
  const [received, setReceived] = useState(() => Date.now());
  useEffect(() => { if (!running) setIntro(null); }, [running]);
  useEffect(() => setReceived(Date.now()), [live.version]);
  useEffect(() => { if (!running) return; const t = setInterval(() => setNow(Date.now()), 1000); return () => clearInterval(t); }, [running]);
  const closeIntro = () => setIntro(null);
  // Live updates change status and counts; only user actions change the selected stage.

  const elapsed = running && !live.done ? live.elapsed + (now - received) / 1000 : review.duration || live.elapsed;
  const pages = live.pages;
  const pageDone = pages.filter(p => p.status === "parsed" || p.status === "failed").length;
  const passages = pages.reduce((n, p) => n + p.passages, 0);
  const agents = live.agents;
  const agentsDone = agents.filter(a => a.status === "completed" || a.status === "partial").length;
  const selected = agents.reduce((n, a) => n + a.blocks_selected, 0);
  const assessed = agents.reduce((n, a) => n + a.blocks_assessed, 0);
  const browserDone = live.browser.filter(b => b.status !== "running").length;
  const raised = running ? Object.values(live.passages).filter(p => p[1] === "high" || p[1] === "moderate" || p[1] === "info").length : review.findings.length;
    const finished = !running;

  const at = plan.indexOf(phase as Key);
  const stateOf = (k: Key): State => {
    if (finished) return "done";
    const i = plan.indexOf(k);
    if (at < 0) return waiting === k ? "ready" : i === 0 ? "wait" : "locked";
    if (i < at) return "done";
    if (i === at) return waiting ? "done" : "now";
    return waiting === k ? "ready" : "locked";
  };
  const state = Object.fromEntries(plan.map(k => [k, stateOf(k)])) as Record<Key, State>;

  const checkText = [String(live.counts?.browser || ""), live.stage, ...[...live.events].reverse().map(e => e.text)].map(t => /Browser check (\d+) of (\d+)/.exec(t || "")).find(Boolean);
  const checks: [number, number] = checkText ? [Number(checkText[1]), Number(checkText[2])] : [browserDone, Math.max(live.browser.length, 1)];
  const counts: Record<Key, string> = {
    pages: `${pageDone} of ${pages.length} pages`,
    browser: `${checks[0]} of ${checks[1]} checks`,
    agents: `${agentsDone} of ${agents.length} topics`,
    second: `${raised} flagged`,
    done: finished ? `${review.findings.length} findings` : "",
  };
  const fraction: Record<Key, [number, number]> = { pages: [pageDone, pages.length], browser: checks, agents: [assessed, selected], second: [state.second === "done" ? 1 : 0, 1], done: [finished ? 1 : 0, 1] };

  const pos = Math.max(0, plan.indexOf(view));
  const nextKey = plan[pos + 1];
  const goTo = (k: Key, withIntro: boolean) => { setView(k); setStartError(""); setIntro(withIntro ? k : null); };
  async function startIntro(k: Key) {
    if (stateOf(k) !== "ready") {
      if (stateOf(k) !== "wait") closeIntro();
      return;
    }
    setBusy(true);
    setStartError("");
    try {
      await api(`/api/reviews/${review.id}/continue`, { method: "POST", body: JSON.stringify({ step: k }) });
      closeIntro();
    } catch (e) {
      setStartError(e instanceof Error ? e.message : "Unable to start this stage. Retry.");
    } finally { setBusy(false); }
  }
  const info = INFO[view];
  const status = state[view];
  const note = review.status === "queued" && !waiting ? "Waiting for another review to finish."
    : status === "done" && waiting && plan.indexOf(waiting) === pos + 1 ? "Stage complete. Start the next stage to continue."
    : "";
  const label = (k: Key) => stateOf(k) === "now" ? "RUNNING" : stateOf(k) === "done" ? "DONE" : stateOf(k) === "ready" ? "READY" : "NOT YET";

  const primaryDisabled = busy || (intro ? stateOf(intro) === "wait" : status === "ready" ? false : status === "now" || status === "wait" || (nextKey ? state[nextKey] === "locked" : running));
  const primaryLabel = busy ? "Starting…" : intro ? stateOf(intro) === "ready" ? intro === "done" ? "View results" : "Start" : stateOf(intro) === "wait" ? "Getting ready…" : "Show progress" : status === "now" ? "Working…" : status === "ready" ? view === "done" ? "View results" : "Start" : nextKey ? "Next" : running ? "Finalizing…" : "See findings";
  const primaryAction = () => { if (intro) startIntro(intro); else if (status === "ready") startIntro(view); else if (nextKey) goTo(nextKey, state[nextKey] === "ready"); else if (!running) onOpen("findings"); };
  return <section className="run" aria-label="Review progress">
    <nav className="run-stages" aria-label="Review stages">{plan.map((k, i) => <button type="button" key={k} className={`${state[k]} ${view === k ? "selected" : ""}`} disabled={state[k] === "locked"} aria-current={view === k ? "step" : undefined} onClick={() => goTo(k, state[k] === "ready")}><span className="stage-number">{state[k] === "done" ? <Icon name="check" size={12} /> : i + 1}</span><span>{INFO[k].name}<small>{state[k] === "ready" ? "Ready" : state[k] === "now" ? counts[k] : state[k] === "done" ? "Done" : "Not yet"}</small></span><Bar value={state[k] === "done" ? 1 : state[k] === "now" ? fraction[k][0] : 0} max={state[k] === "done" ? 1 : state[k] === "now" ? fraction[k][1] : 1} /></button>)}</nav>
    <div className={`stage s-${view}`}><header className="stage-top"><div><span className="stage-kicker">Stage {pos + 1} of {plan.length}</span><h2>{info.name}</h2></div><div className="stage-status">{!intro && status === "ready" && <button type="button" className="primary stage-start" disabled={busy} onClick={() => startIntro(view)}><Icon name="play" size={16} />{busy ? "Starting…" : START_LABELS[view]}</button>}<span className={`status-label ${status}`}>{label(view).toLowerCase()}</span><Clock seconds={elapsed} />{!intro && status !== "ready" && <button type="button" className="text-button" onClick={() => setIntro(view)}>Stage details</button>}</div></header><div className="stage-viewport">
    {intro ? <div className="stage-introduction" key={intro}><div className="intro-copy"><h2>{INFO[intro].big}</h2><p>{INFO[intro].sub}</p>{stateOf(intro) === "ready" && <button type="button" className="primary stage-start" disabled={busy} onClick={() => startIntro(intro)}><Icon name="play" size={18} />{busy ? "Starting…" : START_LABELS[intro]}</button>}{intro === "browser" && <><CookieGuide compact /></>}<span className="intro-hint">{stateOf(intro) === "ready" ? "Press Start to run this stage." : stateOf(intro) === "now" ? "Running now." : stateOf(intro) === "done" ? "Finished." : "Preparing."}</span></div><div className="intro-art">{intro === "browser" ? <MotionVideo label="Spinning globe" /> : <NextImage src={ART[intro]} width={1600} height={1067} alt="" />}</div></div> : <>
      {view === "browser" && <BrowserStage live={live} review={review} running={running} />}
      {view === "pages" && <PagesStage live={live} passages={passages} review={review} />}
      {view === "agents" && <AgentsStage review={review} agents={agents} live={live} assessed={assessed} selected={selected} />}
      {view === "second" && <SecondStage review={review} live={live} raised={raised} state={state.second} />}
      {view === "done" && <DoneStage review={review} live={live} elapsed={elapsed} passages={passages} running={running} onOpen={onOpen} />}
    </>}
    </div></div><footer className="action-bar run-actions">{startError && <p className="action-error" role="alert">{startError}</p>}<div className="action-row"><div>{running && <button type="button" className="text-button danger" onClick={onStop}>Stop</button>}</div><span className="action-context">{waiting ? "Waiting for Start" : note || (running ? "Working…" : "Finished")}</span><button type="button" className="primary" disabled={primaryDisabled} onClick={primaryAction}>{primaryLabel}<Icon name="chevron" size={17} /></button></div></footer>
  </section>;
}

function StageColumns({ first, second, labels }: { first: ReactNode; second: ReactNode; labels: [string, string] }) {
  const [pane, setPane] = useState(0);
  return <div className="stage-columns" data-pane={pane}><div className="segmented compact-only"><button type="button" aria-pressed={pane === 0} onClick={() => setPane(0)}>{labels[0]}</button><button type="button" aria-pressed={pane === 1} onClick={() => setPane(1)}>{labels[1]}</button></div><div className="stage-panes"><div className="stage-pane first-pane">{first}</div><div className="stage-pane second-pane">{second}</div></div></div>;
}

/* A frame that swaps only once the next image has loaded, so the view never flashes blank. */
function Frame({ src, alt }: { src: string; alt: string }) {
  const [shown, setShown] = useState<string | null>(null);
  const [bad, setBad] = useState(false);
  useEffect(() => {
    const img = new Image();
    img.onload = () => { setShown(src); setBad(false); };
    img.onerror = () => setBad(true);
    img.src = src;
  }, [src]);
  if (!shown) return <div className="bw-wait">{bad ? "No screenshot available" : "Waiting for a screenshot"}</div>;
  return <img src={shown} alt={alt} />;
}


function Window({ s, review, n }: { s: BrowserSession; review: Review; n: number }) {
  const path = (s.url || s.key.split("|")[0]).replace(/^https?:\/\/[^/]+/, "") || "/";
  const how = s.state || s.key.split("|")[1] || "";
  const action = s.action || "Working";
  const loading = s.status === "running" && /^(Opening|Loading|Page is drawing|Page is slow)/.test(action);
  return (
    <div className={`bw ${s.status === "running" ? "on" : ""}`}>
      <div className="bw-bar"><span className="bw-n">Browser {n}</span><span className="bw-url mono">{path}</span><span className="bw-state">{consentName(how)}</span></div>
      <div className="bw-body">
        {s.frame > 0 ? <Frame src={`${apiBase}/api/reviews/${review.id}/live/frame?key=${encodeURIComponent(s.key)}&v=${s.frame}`} alt={`Browser at ${path}`} /> : null}
        {(loading || s.frame === 0) && (
          <div className="bw-load"><b>{s.status === "running" ? `Loading ${path}` : word(s.status)}</b></div>
        )}
      </div>
      <div className="bw-foot"><span className="grow">{action}</span><span className="mono">{s.requests} external requests</span></div>
    </div>
  );
}

function keyed(items: NetItem[]) {
  const seen = new Map<string, number>();
  return items.map(n => { const base = `${n.at}|${n.session}|${n.host}|${n.type}|${n.method}`; const c = seen.get(base) || 0; seen.set(base, c + 1); return { n, key: `${base}|${c}` }; });
}

function BrowserStage({ live, review, running }: { live: Live; review: Review; running: boolean }) {
  const active = live.browser.filter(b => b.status === "running");
  const windows = (active.length ? active : live.browser.slice(-1)).slice(-3);
  const net = live.network;
  const rows = keyed(net).reverse();
  const companies = new Set(net.map(n => n.company || n.host)).size;
  const stateStatus = (s: string) => live.browser.some(b => (b.state || b.key.split("|")[1]) === s && b.status === "running") ? "now" : live.browser.some(b => (b.state || b.key.split("|")[1]) === s) ? "done" : "";
  return <StageColumns labels={["Browser", "Contacts"]} first={<div className="browser-pane"><div className="group-head"><h3>{active.length ? `${active.length} browser${active.length === 1 ? "" : "s"} open` : windows.length ? "Browsers closed" : "Browser"}</h3><span className="count">{live.browser.filter(b => b.status !== "running").length} done</span></div><div className={`browser-windows n${windows.length}`}>{windows.length ? windows.map((s, i) => <Window key={s.key} s={s} review={review} n={i + 1} />) : <div className="browser-empty">{running && live.phase === "browser" && !live.waiting ? <ProcessingVisualization label="Starting browser check" /> : <MotionVideo />}<p>{running ? "Browser sessions appear here." : "No browser screenshots are available."}</p></div>}</div><div className="cstates">{CONSENT.map(([k, name]) => <span key={k} className={`cs ${stateStatus(k)}`}><i />{name}<b>{net.filter(n => n.state === k).length}</b></span>)}</div></div>} second={<section className="live-panel"><header className="group-head"><h3>Observed requests</h3><span className="count">{net.length}</span></header><div className="live-summary">{companies} companies · {net.filter(n => n.blocked).length} blocked by Clarity</div><ul className="scroll-area request-list" tabIndex={0}>{rows.map(({ n, key }) => <li key={key}><span className={`request-marker ${HOT.has(n.category) ? "hot" : ""}`} /><span className="row-copy"><strong title={n.host}>{n.company || n.host}</strong><small>{n.category || "Unknown"} · {consentName(n.state)}</small><small>{n.method} {n.type}</small></span><span className="request-meta"><time>{n.at.toFixed(1)}s</time><small>{n.blocked ? "Blocked by Clarity" : "Allowed by Clarity"}</small></span></li>)}{!rows.length && <li className="empty-note">No requests recorded yet.</li>}</ul></section>} />;
}

function PagesStage({ live, passages, review }: { live: Live; passages: number; review: Review }) {
  const ready = live.pages.filter(p => p.source_id);
  const [pick, setPick] = useState<string | null>(null);
  const chosen = ready.find(p => p.source_id === pick) || ready[0];
  const [blocks, setBlocks] = useState<{ id: string; kind: string; region: string; text: string }[] | null>(null);
  const sid = chosen?.source_id || null;
  useEffect(() => {
    if (!sid) return;
    let stop = false; setBlocks(null);
    api<{ id: string; kind: string; region: string; text: string }[]>(`/api/reviews/${review.id}/live/page/${sid}`).then(b => { if (!stop) setBlocks(b); }).catch(() => { if (!stop) setBlocks([]); });
    return () => { stop = true; };
  }, [sid, review.id]);
  return <StageColumns labels={["Pages", "Text"]} first={<section className="live-panel"><header className="group-head"><h3>Pages</h3><span className="count">{live.pages.length}</span></header><div className="scroll-area live-page-list" tabIndex={0}>{live.pages.map(p => <button type="button" key={p.url} className={`list-row ${chosen?.url === p.url ? "selected" : ""}`} disabled={!p.source_id} onClick={() => setPick(p.source_id)}><span className={`sq ${sq(p.status)}`} /><span className="row-copy"><strong>{p.title || p.path || p.url}</strong><small>{p.status === "parsed" ? `${p.passages} passages saved` : word(p.status)}</small></span></button>)}{!live.pages.length && <p className="empty-note">Waiting for the first page.</p>}</div></section>} second={<section className="live-panel"><header className="group-head"><h3>Saved text</h3><span className="count">{passages} passages</span></header><ol className="scroll-area passage-list live-passages" tabIndex={0}>{!chosen && <li className="empty-note">{live.phase === "pages" && !live.waiting && !live.done ? <ProcessingVisualization label="Collecting selected pages" /> : "Source text appears after pages are saved."}</li>}{chosen && blocks === null && <li className="empty-note">Loading…</li>}{blocks?.map((b, i) => <li key={b.id}><span className="passage-number">{i + 1}</span><div><small>{b.kind}</small><p>{b.text}</p></div></li>)}</ol></section>} />;
}

function AgentsStage({ review, agents, live, assessed, selected }: { review: Review; agents: AgentState[]; live: Live; assessed: number; selected: number }) {
  return <StageColumns labels={["Topics", "Requests"]} first={<section className="live-panel"><header className="group-head"><h3>Topics</h3><span className="count">{assessed} of {selected} read</span></header><div className="scroll-area agent-list" tabIndex={0}>{agents.map(a => <div key={a.id} className={`agent-row ${a.status === "running" ? "working" : ""}`}><span className="agent-mark" style={{ background: agentColor(a.id) }} /><div className="agent-copy"><strong>{agentShort(a.id)}</strong><small>{word(a.status)} · {a.findings_count} findings</small><Bar value={a.blocks_assessed} max={a.blocks_selected} /></div><span className="mono">{a.blocks_assessed}<small> / {a.blocks_selected}</small></span></div>)}{!agents.length && <p className="empty-note">No active checks.</p>}</div></section>} second={<RequestPanel review={review} live={live} />} />;
}

function SecondStage({ review, live, raised, state }: { review: Review; live: Live; raised: number; state: State }) {
  const vals = Object.values(live.passages);
  const rows: [string, string, number][] = [["High", "var(--high)", vals.filter(p => p[1] === "high").length], ["Moderate", "var(--moderate)", vals.filter(p => p[1] === "moderate").length], ["Informational", "var(--info)", vals.filter(p => p[1] === "info").length]];
  const top = Math.max(1, ...rows.map(r => r[2]));
  return <StageColumns labels={["Findings", "Requests"]} first={<section className="live-panel"><header className="group-head"><h3>Findings so far</h3><span className="count">{raised}</span></header><div className="scroll-area severity-chart" tabIndex={0}><span className="large-number">{raised}</span><p>potential findings</p>{rows.map(([n, color, value]) => <div className="severity-row" key={n}><span>{n}</span><span className="mini"><i style={{ width: `${value / top * 100}%`, background: color }} /></span><b>{value}</b></div>)}</div></section>} second={<RequestPanel review={review} live={live} />} />;
}

function DoneStage({ review, live, elapsed, passages, running, onOpen }: { review: Review; live: Live; elapsed: number; passages: number; running: boolean; onOpen: (t: string) => void }) {
  const high = review.findings.filter(f => f.severity === "High" || f.severity === "Critical").length;
  return <div className="completion-layout"><section className="completion-summary scroll-area" tabIndex={0}><h2>{running ? "Preparing results" : "Review complete"}</h2><p>{running ? "Generating the summary." : `Completed in ${Math.round(elapsed)} seconds.`}</p><dl className="coverage-metrics"><div><dt>Findings</dt><dd>{running ? "—" : review.findings.length}</dd></div><div><dt>High severity</dt><dd>{running ? "—" : high}</dd></div><div><dt>Pages</dt><dd>{live.pages.length || review.sources.length}</dd></div><div><dt>Passages</dt><dd>{passages}</dd></div></dl>{!running && <div className="completion-links"><button type="button" className="list-row" onClick={() => onOpen("findings")}><Icon name="pages" /><span className="row-copy">View detailed text liability findings</span><Icon name="chevron" size={16} /></button><button type="button" className="list-row" onClick={() => onOpen("tracking")}><Icon name="globe" /><span className="row-copy">View detailed tracking observations</span><Icon name="chevron" size={16} /></button><button type="button" className="list-row" onClick={() => onOpen("memo")}><Icon name="document" /><span className="row-copy">View full PDF summary</span><Icon name="chevron" size={16} /></button></div>}</section><div className="completion-art"><NextImage src="/media/clarity-hero.jpg" width={1600} height={1067} alt="" /></div></div>;
}
