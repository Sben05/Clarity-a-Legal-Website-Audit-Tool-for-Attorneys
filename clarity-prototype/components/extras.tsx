"use client";
import { useEffect, useState } from "react";
import { apiBase, path, previewUrl, shortDate } from "@/lib/api";
import type { Review } from "@/lib/types";
import { DetailBack, Icon, InfoSheet } from "./ui";

export function Pages({ review }: { review: Review }) {
  const [query, setQuery] = useState("");
  const [selected, setSelected] = useState<string | null>(null);
  const [detailOpen, setDetailOpen] = useState(false);
  const pages = review.sources.filter(s => s.kind !== "technical" && `${s.title} ${s.url}`.toLowerCase().includes(query.toLowerCase()));
  const page = pages.find(s => s.id === selected) || pages[0];
  return <div className="split-view" data-detail-open={detailOpen}><section className="group list-pane"><header className="group-head"><h2>Saved pages</h2><span className="count">{pages.length}</span></header><div className="pane-tools"><div className="search-field"><Icon name="search" size={17} /><input type="search" placeholder="Search" aria-label="Search saved pages" value={query} onChange={e => setQuery(e.target.value)} /></div></div><div className="scroll-area selection-list" tabIndex={0}>{pages.map(s => <button type="button" key={s.id} className={`result-row ${page?.id === s.id ? "selected" : ""}`} aria-pressed={page?.id === s.id} onClick={() => { setSelected(s.id); setDetailOpen(true); }}><span className="row-meta">{s.blocks?.length || 0} passages</span><strong>{s.title}</strong><small>{path(s.url)}</small></button>)}{!pages.length && <p className="empty-note">No matching pages.</p>}</div></section><section className="group detail-pane"><header className="group-head detail-toolbar"><DetailBack onClick={() => setDetailOpen(false)} /><span className="field-note">Saved text</span>{page && page.kind !== "document" && <a className="text-button" href={previewUrl(review.id, page.id)} target="_blank" rel="noreferrer">Open saved copy ↗</a>}</header><div className="scroll-area detail-body" tabIndex={0}>{page ? <><p className="overline">Saved {shortDate(page.extracted_at)}</p><h2>{page.title}</h2><p className="field-note break-word">{page.url}</p><p className="field-note">Captured source text used in this review.</p><ol className="passage-list">{page.blocks?.map((b, i) => <li key={b.id}><span className="passage-number">{i + 1}</span><div><small>{b.kind}</small><p>{b.text}</p></div></li>)}</ol>{!page.blocks?.length && <p>Open the saved copy to read it.</p>}</> : <div className="empty-state"><Icon name="pages" size={36} /><p>Select a page.</p></div>}</div></section></div>;
}

export function Coverage({ review }: { review: Review }) {
  const [selected, setSelected] = useState<string | null>(null);
  const [detailOpen, setDetailOpen] = useState(false);
  const agents = review.agents || [];
  const agent = agents.find(a => a.id === selected) || agents[0];
  return <div className="content-stack"><div className="section-toolbar"><span className="toolbar-summary">{agents.length} topics</span><div className="toolbar-actions"><InfoSheet label="Coverage definitions" title="Coverage definitions"><p><b>Matched:</b> passages relevant to the topic. <b>Assessed:</b> passages processed by AI. Duplicate text is assessed once.</p><p><b>Over limit:</b> passages excluded by processing limits. <b>Failed:</b> passages with processing errors. No findings does not establish compliance.</p></InfoSheet><InfoSheet label={`Notes (${review.warnings.length})`} title="Notes">{review.warnings.length ? <ul>{Array.from(new Set(review.warnings)).map((w, i) => <li key={i}>{w}</li>)}</ul> : <p>No notes.</p>}</InfoSheet></div></div><div className="split-view" data-detail-open={detailOpen}><section className="group list-pane"><header className="group-head"><h2>Topics</h2></header><div className="scroll-area selection-list" tabIndex={0}>{agents.map(a => <button type="button" key={a.id} className={`result-row ${agent?.id === a.id ? "selected" : ""}`} aria-pressed={agent?.id === a.id} onClick={() => { setSelected(a.id); setDetailOpen(true); }}><strong>{a.name}</strong><small>{a.blocks_assessed} assessed · {a.findings_count} findings</small><span className="mini"><i style={{ width: `${a.blocks_selected ? Math.min(100, a.blocks_assessed / a.blocks_selected * 100) : 0}%` }} /></span></button>)}{!agents.length && <p className="empty-note">Rules-only review. No AI coverage is available.</p>}</div></section><section className="group detail-pane"><header className="group-head detail-toolbar"><DetailBack onClick={() => setDetailOpen(false)} /><span className="field-note">Topic</span></header><div className="scroll-area detail-body" tabIndex={0}>{agent ? <><h2>{agent.name}</h2><dl className="coverage-metrics"><div><dt>Matched</dt><dd>{agent.blocks_matched ?? agent.blocks_selected}</dd></div><div><dt>Assessed</dt><dd>{agent.blocks_assessed}</dd></div><div><dt>Over limit</dt><dd>{agent.blocks_over_cap ?? 0}</dd></div><div><dt>Failed</dt><dd>{agent.blocks_failed}</dd></div></dl>{agent.errors.length > 0 && <div className="detail-notice">{agent.errors.map((e, i) => <p key={i}>{e}</p>)}</div>}<h3>Checklist questions</h3><div className="checklist-items">{agent.inventory_coverage?.map(item => <div key={item.id}><span className="row-meta">{item.id} · {item.outcome}</span><p>{item.question.split("Obtain")[0]}</p>{item.explanation && <small>{item.explanation}</small>}</div>)}</div></> : <div className="empty-state"><Icon name="check" size={36} /><p>Select a topic.</p></div>}</div></section></div></div>;
}

export function Memo({ review }: { review: Review }) {
  const [documentUrl, setDocumentUrl] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  useEffect(() => {
    const controller = new AbortController();
    let objectUrl = "";
    setDocumentUrl(""); setError(""); setLoading(true);
    if (review.status !== "completed") return () => controller.abort();
    fetch(`${apiBase}/api/reviews/${review.id}/memo?format=pdf`, { signal: controller.signal })
      .then(async response => {
        if (!response.ok || !response.headers.get("content-type")?.includes("application/pdf")) throw new Error("Unable to generate the summary PDF.");
        const blob = await response.blob();
        if (controller.signal.aborted) return;
        objectUrl = URL.createObjectURL(blob);
        setDocumentUrl(objectUrl);
        setLoading(false);
      }).catch(e => { if (!controller.signal.aborted) { setError(e instanceof Error ? e.message : "Unable to load the PDF."); setLoading(false); } });
    return () => { controller.abort(); if (objectUrl) URL.revokeObjectURL(objectUrl); };
  }, [review.id, review.status]);
  if (review.status !== "completed") return <div className="empty-state"><Icon name="document" size={36} /><p>Summary available when the review completes.</p></div>;
  const pdfUrl = `${apiBase}/api/reviews/${review.id}/memo?format=pdf`;
  return <section className="group memo-pane"><header className="group-head"><div><h2>Full PDF summary</h2><small className="field-note">Website review report · Draft for attorney review</small></div><div className="toolbar-actions"><a className="text-button" href={pdfUrl} target="_blank" rel="noreferrer">Open PDF ↗</a><a className="button primary" href={`${pdfUrl}&download=true`}>Download PDF</a></div></header><div className="pdf-viewer" aria-busy={loading}>{error ? <p role="alert" className="error">{error}</p> : <>{loading && <p role="status" className="pdf-loading">Preparing PDF…</p>}{documentUrl && <iframe className="pdf-frame" title="Website review report PDF" src={`${documentUrl}#toolbar=1&navpanes=0&view=FitH`} onLoad={() => setLoading(false)} />}</>}</div></section>;
}
