"use client";
import { useEffect, useState } from "react";
import { api, apiBase, shortDate, shortUrl } from "@/lib/api";
import type { Live, Review } from "@/lib/types";
import type { Route } from "./app";
import Findings from "./findings";
import TrackingTab from "./tracking";
import RunView from "./run";
import { Coverage, Memo, Pages } from "./extras";
import { InfoSheet } from "./ui";

const tabs: { key: string; label: string; sub: string }[] = [
  { key: "run", label: "Progress", sub: "Stage status, saved text, browser activity, and AI output." },
  { key: "findings", label: "Findings", sub: "Potential issues for attorney review. Select a finding to see its evidence." },
  { key: "tracking", label: "Tracking", sub: "Observed browser requests compared with privacy disclosures." },
  { key: "pages", label: "Saved pages", sub: "Source text captured from the selected pages." },
  { key: "coverage", label: "Coverage", sub: "Passages assessed, skipped, or not checked." },
  { key: "memo", label: "Summary", sub: "Draft findings and evidence for attorney review." },
];

export default function ReviewView({ id, tab, go }: { id: string; tab: string; go: (r: Route) => void }) {
  const [review, setReview] = useState<Review | null>(null);
  const [live, setLive] = useState<Live | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let stop = false;
    let source: EventSource | null = null;
    let poll: ReturnType<typeof setInterval> | undefined;
    async function full() {
      const r = await api<Review>(`/api/reviews/${id}`, undefined, 60000);
      if (!stop) setReview(r);
      return r;
    }
    function close() {
      source?.close();
      source = null;
      if (poll) clearInterval(poll);
    }
    full().then((r) => {
      if (stop || !(r.status === "queued" || r.status === "running")) return;
      source = new EventSource(`${apiBase}/api/reviews/${id}/live`);
      source.onmessage = (e) => { if (!stop) setLive(JSON.parse(e.data)); };
      source.addEventListener("end", () => { close(); full().catch(() => {}); });
      // The stream can drop; a slow status check makes sure the page notices the end.
      poll = setInterval(async () => {
        try {
          const s = await api<Partial<Review>>(`/api/reviews/${id}/status`);
          if (s.status === "completed" || s.status === "failed") { close(); full().catch(() => {}); }
          else setReview((prev) => (prev ? { ...prev, status: s.status as string, stage: s.stage as string } : prev));
        } catch { /* keep the stream */ }
      }, 4000);
    }).catch((e) => { if (!stop) setError(e instanceof Error ? e.message : "Unable to load this review."); });
    return () => { stop = true; close(); };
  }, [id]);

  async function stopRun() {
    try { await api(`/api/reviews/${id}/stop`, { method: "POST" }); } catch { /* already stopped */ }
  }

  if (error) return <div className="empty-state"><h1>Unable to load review</h1><p role="alert">{error}</p></div>;
  if (!review) return <div className="empty-state">Loading…</div>;
  const running = review.status === "queued" || review.status === "running";
  const active = running && tab !== "run" && tab !== "pages" ? "run" : tabs.some(t => t.key === tab) ? tab : "findings";
  const counts: Record<string, number> = { findings: review.findings.length, pages: review.sources.filter((s) => s.kind !== "technical").length };

  const section = tabs.find(t => t.key === active)!;
  return <main className="screen review"><header className="screen-head"><div><p className="overline">{review.company_name} · {running ? "Running" : review.status === "failed" ? "Stopped" : "Done"}</p><h1>{section.label}</h1><p className="screen-subtitle">{section.sub}</p></div><InfoSheet label="About this review" title="About this review"><dl className="settings-summary"><div><dt>Website</dt><dd>{review.url ? <a href={review.url} target="_blank" rel="noreferrer">{shortUrl(review.url)}</a> : "Fictional demo"}</dd></div><div><dt>Started</dt><dd>{shortDate(review.created_at)}</dd></div><div><dt>Analysis</dt><dd>{review.analysis_mode || "Preparing"}</dd></div><div><dt>Status</dt><dd>{review.status}</dd></div></dl></InfoSheet></header><nav className="tabs" aria-label="Sections">{tabs.map(item => {
    const locked = running && item.key !== "run" && item.key !== "pages";
    return <button type="button" key={item.key} className={active === item.key ? "on" : ""} aria-current={active === item.key ? "page" : undefined} disabled={locked} title={locked ? "Available when the review completes" : item.label} onClick={() => go({ review: id, tab: item.key })}>{item.label}{counts[item.key] !== undefined && !running && <span className="tab-count">{counts[item.key]}</span>}</button>;
  })}</nav>{review.status === "failed" && <div className="message-banner" role="alert">{review.error || "The review stopped before it finished."}</div>}<div className="screen-body review-content" key={active}>
      {active === "run" && <RunView review={review} live={live} onStop={stopRun} onOpen={t => go({ review: id, tab: t })} />}
      {active === "findings" && <Findings review={review} />}
      {active === "tracking" && <TrackingTab review={review} running={running} />}
      {active === "pages" && <Pages review={review} />}
      {active === "coverage" && <Coverage review={review} />}
      {active === "memo" && <Memo review={review} />}
    </div></main>;
}
