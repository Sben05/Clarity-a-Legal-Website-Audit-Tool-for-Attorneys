"use client";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import type { Provider } from "@/lib/types";
import { InfoSheet } from "./ui";

type UsageRow = { model: string; used: number; daily_limit: number | null; remaining: number | null; source: string; resets_at: number | null; reported_at: number | null; tokens_remaining: number | null; tokens_reset_at: number | null };
type Usage = { provider: Provider; models: UsageRow[]; window: string };
const number = (value: number) => value.toLocaleString();
const time = (value: number) => new Date(value * 1000).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
function remaining(row?: UsageRow) {
  if (row?.remaining == null) return "Remaining quota unknown";
  return `${row.source === "estimate" ? "≈ " : "Last reported: "}${number(row.remaining)} requests remaining`;
}
export default function ModelUsage({ provider, model, models, keyId = "default" }: { provider: Provider; model: string; models: string[]; keyId?: string }) {
  const [data, setData] = useState<Usage | null>(null);
  const [error, setError] = useState("");
  const [limit, setLimit] = useState("");
  const [saving, setSaving] = useState(false);
  useEffect(() => {
    let active = true;
    setData(null); setError(""); setLimit("");
    const load = () => api<Usage>(`/api/usage?provider=${provider}&model=${encodeURIComponent(model)}&key_id=${encodeURIComponent(keyId)}`).then(value => {
      if (active) { setData(value); setError(""); }
    }).catch(() => { if (active) setError("Usage unavailable. Retrying shortly."); });
    void load(); const interval = setInterval(load, 10000);
    return () => { active = false; clearInterval(interval); };
  }, [provider, model, keyId]);
  const row = data?.models.find(item => item.model === model);
  useEffect(() => { setLimit(row?.daily_limit == null ? "" : String(row.daily_limit)); }, [row?.daily_limit]);
  async function save() {
    setSaving(true); setError("");
    try { setData(await api<Usage>("/api/usage/gemini/limit", { method: "POST", body: JSON.stringify({ model, key_id: keyId, daily_limit: limit === "" ? null : Number(limit) }) })); }
    catch (e) { setError(e instanceof Error ? e.message : "Unable to save limit."); }
    finally { setSaving(false); }
  }
  if (provider === "ollama" || provider === "rules") return <p className="field-note">Local processing. No hosted API quota.</p>;
  return <div className="model-usage" aria-label="Model usage">
    <strong>{data ? remaining(row) : "Loading usage…"}</strong>
    {data && <p className="field-note">{number(row?.used || 0)} requests sent by Clarity · {data.window}. Includes retries.</p>}
    {row?.resets_at && <p className="field-note">{row.source === "provider" ? "Reported reset" : "Daily reset"}: {time(row.resets_at)}{provider === "gemini" ? " (midnight Pacific)" : ""}.</p>}
    {row?.reported_at && <p className="field-note">Provider snapshot at {time(row.reported_at)}. Shared account usage may change this number.</p>}
    {row?.tokens_remaining != null && <p className="field-note">Last reported: {number(row.tokens_remaining)} tokens remaining this minute{row.tokens_reset_at ? ` · resets ${time(row.tokens_reset_at)}` : ""}.</p>}
    <InfoSheet label="Usage by model" title="Model usage">
      <p>Counts start when usage tracking is enabled. Requests from other apps and API keys are excluded. Remaining requests do not account for all token, speed, or billing limits.</p>
      <div className="usage-models">{Array.from(new Set([...models, ...(data?.models.map(item => item.model) || [])])).map(name => {
        const item = data?.models.find(value => value.model === name);
        return <div className="usage-model" key={name}><strong>{name}</strong><span>{remaining(item)}</span><small>{number(item?.used || 0)} requests sent · {data?.window || "current window"}</small></div>;
      })}</div>
      {provider === "gemini" && <form className="setting-field" onSubmit={e => { e.preventDefault(); void save(); }}>
        <label htmlFor="model-daily-limit">Daily request limit for {model}</label>
        <p>Copy this model’s limit from <a href="https://aistudio.google.com/rate-limit" target="_blank" rel="noreferrer">Google AI Studio</a>. Estimates subtract Clarity requests from this limit. Google shares quota across the project; changing keys starts a separate local counter.</p>
        <input id="model-daily-limit" type="number" min="0" max="1000000000" step="1" placeholder="Unknown" value={limit} onChange={e => setLimit(e.target.value)} />
        <button type="submit" className="primary" disabled={saving}>{saving ? "Saving…" : "Save daily limit"}</button>
      </form>}
      {provider === "groq" && <p>Remaining quota appears after a model returns quota headers. Expired snapshots are shown as unknown. <a href="https://console.groq.com/settings/limits" target="_blank" rel="noreferrer">View Groq limits</a>.</p>}
      {provider === "nvidia" && <p>NVIDIA’s generation API does not provide a remaining account balance here. Local request counts are available.</p>}
      {error && <p role="alert">{error}</p>}
    </InfoSheet>
    {error && <p className="field-note" role="status">{error}</p>}
  </div>;
}
