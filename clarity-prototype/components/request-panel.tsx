"use client";
import { useEffect, useRef, useState } from "react";
import { api } from "@/lib/api";
import ProcessingVisualization from "./processing-visualization";
import type { HttpTrace, Live, LlmCall, Review } from "@/lib/types";

const statusLabel = (s: string) => ({ queued: "Queued", running: "Running", waiting: "Retry pending", done: "Completed", completed: "Completed", failed: "Failed" })[s as "queued"] || s;

function httpText(trace: HttpTrace): string {
  if (!trace.attempts.length) return "No HTTP request has been sent for this call yet.";
  return trace.attempts.map(attempt => {
    const req = attempt.request, res = attempt.response;
    const headers = (values: Record<string,string>) => Object.entries(values).map(([k,v]) => `${k}: ${v}`).join("\n");
    return [
      `ATTEMPT ${attempt.id} · ${attempt.started_at}`,
      "", `${req.method} ${req.url}`, headers(req.headers), "", req.body,
      req.body_truncated ? "\n[Request body exceeds the capture limit.]" : "",
      "\n──────────────── RESPONSE ────────────────\n",
      res ? `${res.http_version} ${res.status_code} ${res.reason}\n${headers(res.headers)}\n\n${res.body}${res.body_truncated ? "\n[Response body exceeds the capture limit.]" : ""}\n\n[${res.bytes_received.toLocaleString()} bytes received${res.complete ? "; response complete" : "; receiving"}]` : "No response headers received yet.",
    ].filter((line): line is string => line !== undefined).join("\n");
  }).join("\n\n════════════════════════════════════════\n\n");
}

export default function RequestPanel({ review, live, calls = live.calls }: { review: Review; live: Live; calls?: LlmCall[] }) {
  const [selected, setSelected] = useState("");
  const [trace, setTrace] = useState<HttpTrace | null>(null);
  const [error, setError] = useState("");
  const [follow, setFollow] = useState(false);
  const log = useRef<HTMLPreElement>(null);
  const ordered = [...calls].reverse();
  const latest = ordered.find(c => c.status === "running" || c.status === "waiting") || ordered.find(c => c.status === "queued") || ordered[0];
  const call = calls.find(c => String(c.id) === selected) || latest;
  useEffect(() => {
    let stopped = false;
    let timer: ReturnType<typeof setTimeout>;
    setTrace(null); setError("");
    if (!call) return;
    const ongoing = ["queued", "running", "waiting"].includes(call.status);
    const load = async () => {
      try {
        const value = await api<HttpTrace>(`/api/reviews/${review.id}/calls/${call.id}/http`);
        if (!stopped) { setTrace(value); setError(""); }
      } catch (e) {
        if (!stopped) setError(e instanceof Error ? e.message : "Unable to load the HTTP capture.");
      } finally {
        if (!stopped && ongoing) timer = setTimeout(load, 750);
      }
    };
    load();
    return () => { stopped = true; clearTimeout(timer); };
  }, [review.id, call?.id, call?.status]);
  useEffect(() => {
    if (follow && log.current) log.current.scrollTop = log.current.scrollHeight;
  }, [trace, follow]);
  const preparing = !call && !live.done && !live.waiting && ["agents", "second"].includes(live.phase || "");
  const text = trace ? httpText(trace) : error ? `${error}\n\nSaved call record (HTTP capture unavailable):\n${JSON.stringify(call, null, 2)}` : call ? `Loading HTTP capture for call ${call.id}…` : preparing ? "No HTTP requests have been sent yet." : "No AI HTTP requests have been recorded. Start AI analysis to send requests.";
  return <section className="live-panel request-panel" aria-label="AI request details">
    <header className="group-head"><h3>AI HTTP requests</h3><span className="count">{calls.length} calls</span></header>
    <div className="request-selector"><label className="sr-only" htmlFor="request-history">Request history</label><select id="request-history" value={selected} onChange={e => setSelected(e.target.value)}><option value="">Current or latest call</option>{ordered.map(c => <option key={c.id} value={String(c.id)}>Call {c.id} · {c.model} · {statusLabel(c.status)}</option>)}</select></div>
    <div className="http-toolbar"><span>{call ? `Call ${call.id} · ${statusLabel(call.status)}` : "HTTP capture"} · Credentials redacted</span><button type="button" className="text-button" aria-pressed={follow} onClick={() => setFollow(v => !v)}>Follow response</button></div>
    {(preparing || (call && ["queued", "running", "waiting"].includes(call.status) && !trace?.attempts.some(a => !!a.response?.body))) && <ProcessingVisualization label={preparing ? "Preparing AI requests" : call?.status === "queued" ? "Call queued" : call?.status === "waiting" ? "Retry pending" : "Awaiting response"} />}
    <pre ref={log} className="scroll-area http-console" tabIndex={0} onScroll={() => { if (follow && log.current && log.current.scrollHeight - log.current.scrollTop - log.current.clientHeight > 80) setFollow(false); }}>{text}</pre>
  </section>;
}
