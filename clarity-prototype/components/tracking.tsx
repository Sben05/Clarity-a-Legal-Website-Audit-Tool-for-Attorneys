"use client";
import { useState } from "react";
import { path } from "@/lib/api";
import type { Recipient, Review } from "@/lib/types";
import { Ladder } from "./findings";
import CookieGuide from "./cookie-guide";
import { DetailBack, Icon, InfoSheet } from "./ui";
const STATES: [string, string][] = [["before choice", "Before consent choice"], ["accept", "After accept"], ["reject", "After reject"], ["gpc", "With Global Privacy Control"], ["typing", "During test typing"]];
const watched = (r: Recipient) => r.category === "advertising" || r.category === "session replay";
function Map({ recipients, pages }: { recipients: Recipient[]; pages: string[] }) {
  const rows = recipients.filter((r) => r.category !== "functional" && r.category !== "consent").slice(0, 16);
  const used = pages.filter((p) => rows.some((r) => r.pages.includes(p)));
  const n = Math.max(rows.length, used.length);
  if (!rows.length) return null;
  const h = n * 26 + 16;
  const py = (i: number) => 16 + i * 26 + (used.length < n ? ((n - used.length) * 13) : 0);
  const cy = (i: number) => 16 + i * 26 + (rows.length < n ? ((n - rows.length) * 13) : 0);
  return (
    <svg viewBox={`0 0 760 ${h}`} width="100%" role="img" aria-label="Observed requests by page and company">
      {rows.map((r, ci) => r.pages.filter((p) => used.includes(p)).map((p) => {
        const early = ["before choice", "reject"].some((s) => r.states[s]?.pages.includes(p));
        const bad = early && watched(r) && r.disclosure.status !== "named";
        return <line key={r.company + p} x1={230} y1={py(used.indexOf(p)) - 4} x2={500} y2={cy(ci) - 4} className={bad ? "warn" : ""} />;
      }))}
      {used.map((p, i) => <text key={p} x={224} y={py(i)} textAnchor="end">{path(p).slice(0, 34)}</text>)}
      {rows.map((r, i) => <text key={r.company} x={506} y={cy(i)} className={watched(r) && r.disclosure.status === "not named" ? "bad" : ""}>{r.company} ({r.category})</text>)}
    </svg>
  );
}

export default function TrackingTab({ review, running }: { review: Review; running: boolean }) {
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState("all");
  const [selected, setSelected] = useState<string | null>(null);
  const [detailOpen, setDetailOpen] = useState(false);
  const t = review.tracking;
  if (!t) return <div className="empty-state"><Icon name="globe" size={36} /><h2>{running ? "Tracking check in progress" : "No tracking results"}</h2><p>{review.cookie_report?.warnings?.[0] || "No completed browser check is available."}</p></div>;
  const tested = new Set(t.pages.flatMap(p => p.states));
  const shown = t.recipients.filter(r => r.company.toLowerCase().includes(query.toLowerCase()) && (filter === "all" || r.disclosure.status === "not named"));
  const r = shown.find(r => r.company === selected) || shown[0];
  return <div className="content-stack"><div className="section-toolbar"><span className="toolbar-summary">{t.pages.length} pages · {t.recipients.length} companies observed</span><div className="toolbar-actions"><CookieGuide /><InfoSheet label="More" title="Tracking details"><h3>Page-to-company requests</h3><p>A red dashed line marks a request to an advertising or session-replay company before consent or after rejection, without a captured policy disclosure.</p><Map recipients={t.recipients} pages={t.pages.map(p => p.url)} />{t.promises.length > 0 && <><h3>Privacy statements</h3>{t.promises.map(p => <blockquote key={p.quote}>{p.quote}<cite>{path(p.source_url)}</cite></blockquote>)}</>}{t.static_only.length > 0 && <><h3>Code references without observed requests</h3><ul>{t.static_only.map((s, i) => <li key={`${s.host}-${i}`}>{s.company} ({s.host}) on {path(s.url)}. No request was observed.</li>)}</ul></>}<h3>Limits</h3><p>“Observed” means a request or cookie was recorded. “None observed” applies only to completed tests. “Not tested” means no conclusion is available.</p><ul>{t.not_assessed.map((n, i) => <li key={i}>{n}</li>)}</ul><p>{review.cookie_report?.limitations}</p></InfoSheet></div></div><div className="split-view" data-detail-open={detailOpen}><section className="group list-pane"><header className="group-head"><h2>Companies</h2><span className="count">{shown.length}</span></header><div className="pane-tools"><div className="search-field"><Icon name="search" size={17} /><input type="search" aria-label="Search companies" placeholder="Search" value={query} onChange={e => setQuery(e.target.value)} /></div><div className="segmented"><button type="button" aria-pressed={filter === "all"} onClick={() => setFilter("all")}>All</button><button type="button" aria-pressed={filter === "missing"} onClick={() => setFilter("missing")}>Not disclosed</button></div></div><div className="scroll-area selection-list" tabIndex={0}>{shown.map(item => <button type="button" className={`result-row ${item.company === r?.company ? "selected" : ""}`} key={item.company} aria-pressed={item.company === r?.company} onClick={() => { setSelected(item.company); setDetailOpen(true); }}><span className={`severity ${item.disclosure.status === "not named" ? "sev-Moderate" : ""}`}>{item.disclosure.status === "named" ? "Disclosed" : item.disclosure.status === "not named" ? "Not disclosed" : "No captured policy"}</span><strong>{item.company}</strong><small>{item.category}</small></button>)}{!shown.length && <p className="empty-note">{t.recipients.length ? "No matching companies." : "No external requests were observed in completed tests."}</p>}</div></section><section className="group detail-pane"><header className="group-head detail-toolbar"><DetailBack onClick={() => setDetailOpen(false)} /><span className="field-note">Observations</span></header><div className="scroll-area detail-body" tabIndex={0}>{r ? <><p className="overline">{r.category}</p><h2>{r.company}</h2><Ladder level={r.evidence_level} /><h3>By test condition</h3><div className="consent-results">{STATES.map(([key, label]) => <div key={key}><span>{label}</span><strong className={r.states[key] ? "status-observed" : ""}>{r.states[key] ? `Observed${r.states[key].requests ? ` · ${r.states[key].requests} requests` : ""}` : tested.has(key) ? "None observed" : "Not tested"}</strong></div>)}</div><h3>Policy disclosure</h3>{r.disclosure.quote ? <blockquote>{r.disclosure.quote}{r.disclosure.source_url && <cite>{path(r.disclosure.source_url)}</cite>}</blockquote> : <p>{r.disclosure.status === "no notice captured" ? "No policy was captured for comparison." : "No matching disclosure was found in the captured policy."}</p>}<h3>Details</h3><dl className="settings-summary compact-summary"><div><dt>Hosts</dt><dd>{r.hosts.join(", ") || "No request recorded"}</dd></div><div><dt>Cookie names</dt><dd>{r.cookies.join(", ") || "None identified"}</dd></div><div><dt>Page URL or title in request</dt><dd>{r.carries_page_url || r.carries_title ? "Yes" : "No"}</dd></div><div><dt>Potential identifier in request</dt><dd>{r.has_identifier ? "Yes" : "No"}</dd></div><div><dt>Request during test typing</dt><dd>{r.typing_traffic ? "Yes" : "No"}</dd></div></dl>{r.parameter_names.length > 0 && <><h3>Request parameter names</h3><p className="mono">{r.parameter_names.join(", ")}</p></>}<h3>Pages with observed requests</h3><ul>{r.pages.map(p => <li key={p}>{path(p)}</li>)}</ul></> : <div className="empty-state"><Icon name="globe" size={36} /><p>Select a company.</p></div>}</div></section></div></div>;
}
