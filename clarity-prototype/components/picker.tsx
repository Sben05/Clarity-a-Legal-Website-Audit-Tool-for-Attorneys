"use client";
import { useMemo, useState } from "react";
import type { Discovery, FoundPage } from "@/lib/types";
import { firstDisclosurePage, isDisclosurePage } from "@/lib/disclosure";
import { Icon, Sheet } from "./ui";

const TAGS = ["Home", "Legal", "Pricing", "Care", "Product", "About", "Other", "Blog"];
const MAX = 60;

export default function Picker({ found, picked, setPicked }: { found: Discovery; picked: string[]; setPicked: (v: string[]) => void }) {
  const [filter, setFilter] = useState("");
  const [panel, setPanel] = useState("available");
  const [policyOpen, setPolicyOpen] = useState(false);
  const [tag, setTag] = useState("All");
  const [limit, setLimit] = useState(150);
  const [manual, setManual] = useState("");
  const [manualError, setManualError] = useState("");
  const set = useMemo(() => new Set(picked), [picked]);
  const byUrl = useMemo(() => new Map(found.pages.map((p) => [p.url, p])), [found]);
  const disclosure = picked.find((url) => isDisclosurePage(url, byUrl.get(url)?.label)) || null;
  const defaultDisclosure = firstDisclosurePage(found.pages);
  const keepDisclosure = (urls: string[]) => {
    const required = disclosure || defaultDisclosure;
    return Array.from(new Set([...(required ? [required] : []), ...urls])).slice(0, MAX);
  };

  function addPolicy() {
    setManualError("");
    try {
      const next = new URL(manual.trim(), found.url);
      if (!/^https?:$/.test(next.protocol) || next.origin !== new URL(found.url).origin || !isDisclosurePage(next.href)) {
        setManualError("Enter a privacy or cookie policy URL on this website.");
        return;
      }
      next.hash = "";
      setPicked(Array.from(new Set([next.href, ...picked])).slice(0, MAX));
      setManual("");
      setPolicyOpen(false);
    } catch {
      setManualError("Enter a valid website address.");
    }
  }

  const counts = useMemo(() => {
    const c: Record<string, number> = {};
    found.pages.forEach((p) => (c[p.tag] = (c[p.tag] || 0) + 1));
    return c;
  }, [found]);

  const shown = useMemo(() => {
    const q = filter.trim().toLowerCase();
    return found.pages.filter((p) => (tag === "All" || p.tag === tag) && (!q || p.path.toLowerCase().includes(q) || p.label.toLowerCase().includes(q)));
  }, [found, filter, tag]);

  const add = (url: string) => { if (!set.has(url) && picked.length < MAX) setPicked([...picked, url]); };
  const remove = (url: string) => {
    if (url === disclosure && !picked.some((u) => u !== url && isDisclosurePage(u, byUrl.get(u)?.label))) return;
    setPicked(picked.filter((u) => u !== url));
  };
  const toggle = (p: FoundPage) => { if (p.blocked) return; if (set.has(p.url)) remove(p.url); else add(p.url); };
  const legalPricing = found.pages.filter((p) => !p.blocked && (p.tag === "Home" || p.tag === "Legal" || p.tag === "Pricing")).map((p) => p.url).slice(0, 30);
  const addShown = () => setPicked(keepDisclosure([...picked, ...shown.filter((p) => !p.blocked).map((p) => p.url)]));

  return <div className="page-picker" data-section={panel}>
    <div className={`policy-strip ${disclosure ? "complete" : ""}`}><Icon name={disclosure ? "shield" : "document"} /><span className="row-copy"><strong>{disclosure ? "Policy selected" : "Select a privacy or cookie policy"}</strong><small title={disclosure || ""}>{disclosure ? byUrl.get(disclosure)?.label || disclosure : "Required to compare observed tracking with privacy disclosures."}</small></span><button type="button" className="text-button" onClick={() => setPolicyOpen(true)}>{disclosure ? "Add another" : "Add policy"}</button></div>
    <div className="segmented compact-only"><button type="button" aria-pressed={panel === "available"} onClick={() => setPanel("available")}>Found · {found.pages.length}</button><button type="button" aria-pressed={panel === "selected"} onClick={() => setPanel("selected")}>Selected · {picked.length}</button></div>
    <div className="picker-columns">
      <section className="group picker-available" aria-label="Available pages"><header className="group-head"><h2>Available pages</h2><span className="count">{found.pages.length}</span></header><div className="pane-tools"><div className="search-field"><Icon name="search" size={17} /><input type="search" value={filter} placeholder="Search" aria-label="Search pages" onChange={e => { setFilter(e.target.value); setLimit(150); }} /></div><div className="toolbar-row"><select aria-label="Page category" value={tag} onChange={e => { setTag(e.target.value); setLimit(150); }}>{["All", ...TAGS].filter(t => t === "All" || counts[t]).map(t => <option key={t} value={t}>{t === "All" ? "All categories" : t} ({t === "All" ? found.pages.length : counts[t]})</option>)}</select><button type="button" className="text-button" onClick={addShown} disabled={!shown.length || picked.length >= MAX}>Add all shown</button></div></div><ul className="scroll-area picker-list" tabIndex={0}>{shown.slice(0, limit).map(p => {
        const on = set.has(p.url);
        const required = p.url === disclosure && !picked.some(u => u !== p.url && isDisclosurePage(u, byUrl.get(u)?.label));
        return <li key={p.url}><button type="button" className={`list-row page-choice ${on ? "chosen" : ""}`} aria-pressed={on} disabled={p.blocked || required || (!on && picked.length >= MAX)} onClick={() => toggle(p)}><span className={`check-mark ${on ? "checked" : ""}`}>{on ? <Icon name="check" size={14} /> : <Icon name="plus" size={14} />}</span><span className="row-copy"><strong>{p.label}</strong><small>{p.path}</small></span><span className="row-meta">{p.blocked ? "Blocked" : required ? "Required" : isDisclosurePage(p.url, p.label) ? "Policy" : p.tag}</span></button></li>;
      })}{shown.length > limit && <li><button type="button" className="list-row text-button" onClick={() => setLimit(limit + 300)}>Show more</button></li>}{!shown.length && <li className="empty-note">No matching pages.</li>}</ul></section>
      <section className="group picker-selected" aria-label="Selected pages"><header className="group-head"><h2>Selected pages</h2><div className="picker-selection-actions"><span className="count">{picked.length} / {MAX}</span><button type="button" className="text-button" disabled={!picked.length} onClick={() => setPicked([])}>Clear all pages</button></div></header><div className="pane-tools"><div className="segmented"><button type="button" onClick={() => setPicked(keepDisclosure(found.suggested))}>Suggested pages</button><button type="button" onClick={() => setPicked(keepDisclosure(legalPricing))}>Legal & pricing</button></div><div className="toolbar-row"><span className="field-note">Fewer pages reduce review time.</span><button type="button" className="text-button" disabled={!picked.length} onClick={() => setPicked(disclosure ? [disclosure] : [])}>Keep policy only</button></div></div><ol className="scroll-area picker-list" tabIndex={0}>{picked.map(u => {
        const p = byUrl.get(u); const required = u === disclosure && !picked.some(other => other !== u && isDisclosurePage(other, byUrl.get(other)?.label));
        return <li className="list-row" key={u}><span className="row-icon"><Icon name={isDisclosurePage(u, p?.label) ? "shield" : "document"} /></span><span className="row-copy"><strong>{p?.label || u}</strong><small>{required ? "Required policy" : p?.path || u}</small></span><button type="button" className="icon-button" disabled={required} onClick={() => remove(u)} aria-label={`Remove ${p?.label || u}`}><Icon name="close" size={17} /></button></li>;
      })}{!picked.length && <li className="empty-note">Select pages from the available list.</li>}</ol></section>
    </div>
    <Sheet open={policyOpen} onClose={() => setPolicyOpen(false)} title="Add a policy page"><p>Paste the address of the site’s privacy or cookie policy.</p><form onSubmit={e => { e.preventDefault(); addPolicy(); }}><label htmlFor="policy-url">Policy address</label><input id="policy-url" type="text" inputMode="url" value={manual} onChange={e => setManual(e.target.value)} placeholder="https://example.com/privacy" />{manualError && <p role="alert" className="error">{manualError}</p>}<button className="primary sheet-submit" type="submit">Add</button></form></Sheet>
  </div>;
}
