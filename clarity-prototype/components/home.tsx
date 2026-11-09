"use client";
import { useEffect, useState } from "react";
import { api, shortDate } from "@/lib/api";
import type { Discovery, Provider, ProviderState, Review } from "@/lib/types";
import type { Route } from "./app";
import { firstDisclosurePage, isDisclosurePage } from "@/lib/disclosure";
import Picker from "./picker";
import ModelUsage from "./model-usage";
import GeminiKeys from "./gemini-keys";
import CookieGuide from "./cookie-guide";
import HeroStories from "./hero-stories";
import Image from "next/image";
import { Icon, InfoSheet, MotionVideo, navigateRadioGroup } from "./ui";

const NAMES: Record<Provider, string> = { nvidia: "NVIDIA", gemini: "Gemini", groq: "Groq", ollama: "Ollama", rules: "No AI" };
const ABOUT: Record<Provider, string> = { nvidia: "Hosted AI service", gemini: "Google AI service", groq: "Hosted AI service", ollama: "Local AI service", rules: "Pattern checks without an AI model." };
const STEPS: { label: string; title: string; sub: string }[] = [
  { label: "Website", title: "Enter a website", sub: "Enter the address to find available pages." },
  { label: "Pages", title: "Select pages", sub: "Choose pages to review, including a privacy or cookie policy." },
  { label: "Settings", title: "Review settings", sub: "Choose the analysis service and processing speed." },
  { label: "Start", title: "Confirm review", sub: "Confirm your selections, then start the review." },
];
export const RUN_STAGES = [
  { key: "pages", name: "Save pages", what: "Save selected pages as source text for findings." },
  { key: "agents", name: "Check statements", what: "Check relevant passages against 16 topic checklists." },
  { key: "browser", name: "Test tracking", what: "Record browser requests before and after consent choices." },
  { key: "second", name: "Verify findings", what: "Recheck High findings against the source text." },
  { key: "done", name: "Results", what: "Review findings, source quotes, tracking observations, and coverage." },
];
const ART: Record<number, { src: string; alt: string; line: string }> = {
  0: { src: "/media/doctor.jpg", alt: "A doctor in a white coat using a phone", line: "Compare website disclosures with observed browser behavior." },
  2: { src: "/media/desk.jpg", alt: "Two people reviewing notes at a desk", line: "Findings identify potential issues for attorney review." },
  3: { src: "/media/steth.jpg", alt: "A stethoscope on a desk", line: "Start each stage manually. Stop the review at any time." },
};
const fixUrl = (value: string) => { const v = value.trim(); return v && !/^https?:\/\//i.test(v) ? "https://" + v : v; };

export default function Home({ go }: { go: (route: Route) => void }) {
  const [url, setUrl] = useState("");
  const [found, setFound] = useState<Discovery | null>(null);
  const [picked, setPicked] = useState<string[]>([]);
  const [finding, setFinding] = useState(false);
  const [batch, setBatch] = useState(30);
  const [shared, setShared] = useState(true);
  const [parallel, setParallel] = useState(3);
  const [providers, setProviders] = useState<Partial<Record<Provider, ProviderState>>>({});
  const [provider, setProvider] = useState<Provider>("rules");
  const [model, setModel] = useState("");
  const [geminiKey, setGeminiKey] = useState("default");
  const [keyLoading, setKeyLoading] = useState(false);
  const [reviews, setReviews] = useState<Review[]>([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [offline, setOffline] = useState(false);
  const [step, setStep] = useState(0);
  const [settingTab, setSettingTab] = useState("reader");
  useEffect(() => {
    api<{ default: Provider; providers: Record<Provider, ProviderState> }>("/api/providers").then(p => {
      setProviders(p.providers); const first = p.providers[p.default]?.available ? p.default : "rules"; setProvider(first); setModel(p.providers[first]?.default || "");
    }).catch(() => setOffline(true));
    api<{ default: string }>("/api/keys/gemini").then(keys => setGeminiKey(keys.default || "default")).catch(() => {});
    api<Review[]>("/api/reviews").then(setReviews).catch(() => {});
  }, []);
  const disclosurePages = picked.filter(page => isDisclosurePage(page, found?.pages.find(item => item.url === page)?.label));
  const policySelected = disclosurePages.length > 0;
  const maxReach = found ? policySelected ? 3 : 1 : 0;
  const choose = (p: Provider) => { setProvider(p); setModel(providers[p]?.default || ""); };
  const navigate = (n: number) => { setError(""); setStep(n); };
  async function chooseKey(id: string) {
    setGeminiKey(id); setKeyLoading(true); setError("");
    try {
      const result = await api<ProviderState>(`/api/models?provider=gemini&key_id=${encodeURIComponent(id)}`);
      setProviders(old => ({ ...old, gemini: result }));
      if (!result.models.includes(model)) setModel(result.default);
    } catch (e) { setError(e instanceof Error ? e.message : "Unable to check key."); }
    finally { setKeyLoading(false); }
  }
  async function discover() {
    if (finding || !url.trim()) return;
    setError(""); setFinding(true);
    try {
      const d = await api<Discovery>("/api/discover", { method: "POST", body: JSON.stringify({ url: fixUrl(url) }) }, 45000);
      setFound(d); const policy = firstDisclosurePage(d.pages); setPicked(Array.from(new Set([...(policy ? [policy] : []), ...d.suggested])).slice(0, 60)); setStep(1);
    } catch (e) { setError(e instanceof Error ? e.message : "Unable to open the website. Check the address and retry."); }
    finally { setFinding(false); }
  }
  async function start(sample = false) {
    if (busy) return;
    if (!sample && !policySelected) { setError("Select a privacy or cookie policy to continue."); setStep(1); return; }
    setBusy(true); setError("");
    try {
      const body = { url: sample ? "" : found?.url || fixUrl(url), sample, gemini_key_id: provider === "gemini" ? geminiKey : "default", site_title: sample ? "" : (found?.title || "").slice(0, 200), pages: sample ? [] : picked, max_pages: Math.max(1, picked.length), depth: "Standard", provider, model: provider === "rules" ? "rules" : model || "rules", force_rules: provider === "rules", inspect_cookies: true, disclosure_pages: sample ? [] : disclosurePages, batch_size: batch, shared_calls: shared, parallel, step_by_step: true };
      const r = await api<Review>("/api/reviews", { method: "POST", body: JSON.stringify(body) }); go({ review: r.id, tab: "run" });
    } catch (e) { setError(e instanceof Error ? e.message : "Unable to start the review. Retry."); setBusy(false); }
  }
  const presets = [{ name: "Careful", b: 20, s: false, p: 4, text: "Smaller batches; more requests." }, { name: "Balanced", b: 30, s: true, p: 3, text: "Default batch and request settings." }, { name: "Quick", b: 60, s: true, p: 8, text: "Larger batches; fewer requests." }];
  const activePreset = presets.find(p => p.b === batch && p.s === shared && p.p === parallel)?.name || "Custom";
  const state = providers[provider];
  const host = found ? new URL(found.url).hostname : "";
  const enabled = !busy && !finding && !offline && !keyLoading && (step === 0 ? !!url.trim() : step === 1 ? !!picked.length && policySelected : step === 3 ? !!found && policySelected : true);
  const stages = RUN_STAGES.filter(s => provider !== "rules" || !["agents", "second"].includes(s.key));
  const doneLabel = (r: Review) => r.status === "completed" ? "Done" : r.status === "failed" ? "Stopped" : "Still running";
  if (step === 0) return <main className="landing">
    <section className="landing-copy">
      <p className="eyebrow">Digital health / Website review</p>
      <h1>Review website<br />liability<span className="headline-dot">.</span></h1>
      <p className="lede">For law firms and reviewers. Check website statements for potential liability and compare observed tracking with privacy disclosures.</p>
      <form className="landing-form" onSubmit={e => { e.preventDefault(); discover(); }}>
        <label htmlFor="site-address" className="sr-only">Website address</label>
        <input id="site-address" type="text" inputMode="url" autoComplete="url" placeholder="example.com" value={url} onChange={e => { setUrl(e.target.value); setFound(null); }} />
        <button type="submit" className="primary" disabled={!enabled}>{finding ? "Finding pages…" : "Find pages"}</button>
      </form>
      {(error || offline) && <p className="action-error" role="alert">{error || "Unable to connect to Clarity. Check that the service is running."}</p>}
      <p className="landing-alt"><button type="button" className="text-button inline" disabled={busy || finding || offline} onClick={() => start(true)}>Try a demo <span aria-hidden="true">↗</span></button></p>
      {reviews.length > 0 && <section className="landing-recent" aria-label="Past reviews"><h2>Recent reviews</h2><div className="scroll-area" tabIndex={0}>{reviews.map(r => <button type="button" className="list-row" key={r.id} onClick={() => go({ review: r.id, tab: r.status === "completed" ? "findings" : "run" })}><span className="row-copy"><strong>{r.company_name}</strong><small>{shortDate(r.created_at)} · {doneLabel(r)}</small></span><Icon name="chevron" size={16} /></button>)}</div></section>}
    </section>
    <aside className="landing-art"><MotionVideo className="landing-film" src="/media/healthcare-laptop.mp4" label="Doctor working on a laptop in a clinic" poster="/media/healthcare-laptop.jpg" /><div className="hero-shade" /><HeroStories /></aside>
  </main>;
  return <main className="screen setup">
    <header className="screen-head"><div><p className="overline">Step {step + 1} of 4</p><h1>{STEPS[step].title}</h1><p className="screen-subtitle">{STEPS[step].sub}</p></div>{step === 1 ? <CookieGuide compact /> : <InfoSheet label="How does this work?" title="How a review works"><ol className="explanation-list">{RUN_STAGES.map(s => <li key={s.key}><strong>{s.name}</strong><p>{s.what}</p></li>)}</ol></InfoSheet>}</header>
    <nav className="tabs" aria-label="Steps">{STEPS.map((item, i) => <button type="button" key={item.label} className={step === i ? "on" : ""} aria-current={step === i ? "step" : undefined} disabled={i > maxReach || busy || finding} onClick={() => navigate(i)}>{i + 1}. {item.label}</button>)}</nav>
    <div className="screen-body" key={step}>
      {step === 1 && found && <Picker found={found} picked={picked} setPicked={setPicked} />}
      {(step === 2 || step === 3) && <div className="with-side"><div className="side-main">
      {step === 2 && <div className="settings-layout" data-section={settingTab}><div className="segmented compact-only"><button type="button" aria-pressed={settingTab === "reader"} onClick={() => setSettingTab("reader")}>Analysis</button><button type="button" aria-pressed={settingTab === "pace"} onClick={() => setSettingTab("pace")}>Speed</button></div><section className="group settings-reader"><header className="group-head"><h2>Analysis service</h2></header><div className="scroll-area settings-scroll" tabIndex={0}><div className="choice-list" role="radiogroup" aria-label="Analysis service" onKeyDown={navigateRadioGroup}>{(Object.keys(NAMES) as Provider[]).map(p => <button type="button" role="radio" aria-checked={provider === p} className="choice-row" disabled={p !== "rules" && p !== "gemini" && !providers[p]?.available} key={p} onClick={() => choose(p)}><span className="row-copy"><strong>{NAMES[p]}</strong><small>{ABOUT[p]}{p !== "rules" && !providers[p]?.available ? " Unavailable." : ""}</small></span><span className={`radio-mark ${provider === p ? "checked" : ""}`}>{provider === p && <Icon name="check" size={13} />}</span></button>)}</div>{provider === "gemini" && <GeminiKeys value={geminiKey} onChange={chooseKey} />}{provider !== "rules" && state && <div className="setting-field"><label htmlFor="model">AI model</label><select id="model" value={model} onChange={e => setModel(e.target.value)}>{(state.models.length ? state.models : [state.default]).map(m => <option key={m}>{m}</option>)}</select>{state.error && <p className="field-note">{state.error}</p>}<ModelUsage provider={provider} model={model} models={state.models} keyId={provider === "gemini" ? geminiKey : "default"} /></div>}</div></section><section className="group settings-pace"><header className="group-head"><h2>Processing speed</h2></header><div className="scroll-area settings-scroll" tabIndex={0}>{provider === "rules" ? <div className="empty-state"><h3>Speed settings unavailable</h3><p>Rules-only analysis does not use AI speed settings.</p></div> : <><div className="choice-list" role="radiogroup" aria-label="Speed" onKeyDown={navigateRadioGroup}>{presets.map(p => <button type="button" role="radio" aria-checked={activePreset === p.name} className="choice-row" key={p.name} onClick={() => { setBatch(p.b); setShared(p.s); setParallel(p.p); }}><span className="row-copy"><strong>{p.name}</strong><small>{p.text}</small></span><span className={`radio-mark ${activePreset === p.name ? "checked" : ""}`}>{activePreset === p.name && <Icon name="check" size={13} />}</span></button>)}</div><div className="setting-field"><InfoSheet label="Advanced settings" title="Advanced settings"><label htmlFor="batch">Passages per request · {batch}</label><input id="batch" type="range" min={4} max={60} step={2} value={batch} onChange={e => setBatch(Number(e.target.value))} /><p>Larger batches reduce requests but may reduce accuracy.</p><label className="check"><input type="checkbox" checked={shared} onChange={e => setShared(e.target.checked)} />Combine topics in each AI request</label><p>Combining topics reduces the number of requests.</p><label htmlFor="parallel">Concurrent requests · {parallel}</label><input id="parallel" type="range" min={1} max={8} value={parallel} onChange={e => setParallel(Number(e.target.value))} /><p>Higher concurrency may reach the service’s rate limits.</p></InfoSheet></div></>}</div></section></div>}
      {step === 3 && <div className="ready-layout"><section className="group ready-summary"><header className="group-head"><h2>Review selections</h2></header><div className="scroll-area" tabIndex={0}><dl className="settings-summary"><div><dt>Website</dt><dd>{host}</dd></div><div><dt>Pages</dt><dd>{picked.length}<button type="button" className="text-button inline" onClick={() => navigate(1)}>Change</button></dd></div><div><dt>Privacy / cookie policy</dt><dd><span className="status-good">Selected</span></dd></div><div><dt>Analysis</dt><dd>{NAMES[provider]}<button type="button" className="text-button inline" onClick={() => navigate(2)}>Change</button></dd></div><div><dt>Speed</dt><dd>{provider === "rules" ? "Not applicable" : activePreset}</dd></div></dl><p className="inset-note">Each stage waits for you to press Start.</p></div></section><section className="group ready-plan"><header className="group-head"><h2>Review stages</h2></header><ol className="scroll-area stage-plan" tabIndex={0}>{stages.map((s, i) => <li key={s.key}><span>{i + 1}</span><div><strong>{s.name}</strong><p>{s.what}</p></div></li>)}</ol></section></div>}
      </div><aside className="side-art"><Image src={ART[step].src} width={1200} height={1200} alt={ART[step].alt} /><div className="hero-shade" /><p className="hero-line">{ART[step]?.line}</p></aside></div>}
    </div>
    <footer className="action-bar">{(error || offline) && <p className="action-error" role="alert">{error || "Unable to connect to Clarity. Check that the service is running."}</p>}<div className="action-row"><div>{step > 0 && <button type="button" className="text-button" disabled={busy} onClick={() => navigate(step - 1)}>Back</button>}</div><span className="action-context">{step === 1 ? `${picked.length} selected` : step === 2 ? `${NAMES[provider]}${provider === "rules" ? "" : ` · ${activePreset}`}` : step === 3 ? host : ""}</span><button type="button" className="primary" disabled={!enabled} onClick={() => { if (step === 0) discover(); else if (step === 3) start(); else navigate(step + 1); }}>{finding ? "Finding pages…" : busy ? "Starting…" : step === 0 ? "Find pages" : step === 3 ? "Start review" : "Next"}</button></div></footer>
  </main>;
}
