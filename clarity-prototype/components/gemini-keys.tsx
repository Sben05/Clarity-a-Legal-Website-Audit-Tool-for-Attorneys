"use client";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { Sheet } from "./ui";
type Keys = { keys: { id: string; name: string }[]; default: string; added?: string };
export default function GeminiKeys({ value, onChange }: { value: string; onChange: (id: string) => void }) {
  const [keys, setKeys] = useState<Keys['keys']>([]);
  const [open, setOpen] = useState(false);
  const [name, setName] = useState("");
  const [secret, setSecret] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => { let active = true; api<Keys>("/api/keys/gemini").then(data => { if (active) setKeys(data.keys); }).catch(() => { if (active) setError("Unable to load saved keys."); }); return () => { active = false; }; }, []);
  async function add() {
    setBusy(true); setError("");
    try {
      const data = await api<Keys>("/api/keys/gemini", { method: "POST", body: JSON.stringify({ name: name.trim(), key: secret.trim() }) });
      setKeys(data.keys); setSecret(""); setName(""); setOpen(false); if (data.added) onChange(data.added);
    } catch (e) { setError(e instanceof Error ? e.message : "Unable to save key."); }
    finally { setBusy(false); }
  }
  return <div className="setting-field"><label htmlFor="gemini-key">Gemini API key</label><select id="gemini-key" value={value} onChange={e => onChange(e.target.value)}>{keys.map(key => <option key={key.id} value={key.id}>{key.name}</option>)}</select><button type="button" className="text-button" onClick={() => { setError(""); setOpen(true); }}>Add API key</button><p className="field-note">Usage is counted per key. Keys from the same Google project share quota.</p>{error && !open && <p role="alert">{error}</p>}<Sheet open={open} onClose={() => { setOpen(false); setSecret(""); }} title="Add Gemini key"><form className="setting-field" onSubmit={e => { e.preventDefault(); void add(); }}><label htmlFor="key-name">Key name</label><input id="key-name" value={name} maxLength={60} required onChange={e => setName(e.target.value)} placeholder="Class demo" /><label htmlFor="key-secret">API key</label><input id="key-secret" type="password" autoComplete="off" value={secret} required minLength={20} maxLength={512} onChange={e => setSecret(e.target.value)} /><p>Saved on this server. The key is hidden after saving.</p>{error && <p role="alert">{error}</p>}<button className="primary" type="submit" disabled={busy || !name.trim() || !secret.trim()}>{busy ? "Saving…" : "Save and select key"}</button></form></Sheet></div>;
}
