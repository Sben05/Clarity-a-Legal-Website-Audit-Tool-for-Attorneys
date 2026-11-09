"use client";
import { useEffect, useId, useRef, useState, type KeyboardEvent, type ReactNode } from "react";

export function navigateRadioGroup(event: KeyboardEvent<HTMLElement>) {
  if (!["ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight", "Home", "End"].includes(event.key)) return;
  const choices = Array.from(event.currentTarget.querySelectorAll<HTMLButtonElement>('button[role="radio"]:not(:disabled)'));
  if (!choices.length) return;
  event.preventDefault();
  const current = choices.indexOf(document.activeElement as HTMLButtonElement);
  const next = event.key === "Home" ? 0 : event.key === "End" ? choices.length - 1 : (current + (event.key === "ArrowLeft" || event.key === "ArrowUp" ? -1 : 1) + choices.length) % choices.length;
  choices[next].focus(); choices[next].click();
}

export type IconName = "globe" | "pages" | "settings" | "check" | "play" | "shield" | "document" | "search" | "chevron" | "back" | "plus" | "close";
export function Icon({ name, size = 20 }: { name: IconName; size?: number }) {
  const paths: Record<IconName, ReactNode> = {
    globe: <><circle cx="12" cy="12" r="9" /><ellipse cx="12" cy="12" rx="4" ry="9" /><path d="M3 12h18" /></>,
    pages: <><rect x="7" y="3" width="13" height="16" rx="2" /><path d="M4 7v13a2 2 0 0 0 2 2h10M10 8h7M10 12h7M10 16h4" /></>,
    settings: <><path d="M4 6h16M4 12h16M4 18h16" /><circle cx="8" cy="6" r="2" /><circle cx="16" cy="12" r="2" /><circle cx="9" cy="18" r="2" /></>,
    check: <path d="m5 12 4 4L19 6" />,
    play: <path d="m8 4 12 8-12 8Z" />,
    shield: <><path d="m12 2 8 4v6c0 5-8 10-8 10S4 17 4 12V6Z" /><path d="m8 12 3 3 5-6" /></>,
    document: <><path d="M14 3H6a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V9Z" /><path d="M14 3v6h6M8 13h8M8 17h6" /></>,
    search: <><circle cx="10" cy="10" r="6.5" /><path d="m15 15 6 6" /></>,
    chevron: <path d="m9 5 7 7-7 7" />,
    back: <path d="m15 5-7 7 7 7" />,
    plus: <path d="M12 4v16M4 12h16" />,
    close: <path d="m6 6 12 12M6 18 18 6" />,
  };
  return <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{paths[name]}</svg>;
}

export function Sheet({ open, onClose, title, children }: { open: boolean; onClose: () => void; title: string; children: ReactNode }) {
  const ref = useRef<HTMLDialogElement>(null);
  const id = useId();
  useEffect(() => { const dialog = ref.current; if (open && !dialog?.open) dialog?.showModal(); else if (!open && dialog?.open) dialog.close(); }, [open]);
  return <dialog ref={ref} className="sheet" aria-labelledby={id} onCancel={onClose} onClose={onClose} onClick={e => { if (e.target === e.currentTarget) { const rect = e.currentTarget.getBoundingClientRect(); if (e.clientX < rect.left || e.clientX > rect.right || e.clientY < rect.top || e.clientY > rect.bottom) onClose(); } }}><header className="sheet-header"><h2 id={id}>{title}</h2><button type="button" className="text-button" onClick={onClose}>Close</button></header><div className="sheet-body scroll-area" tabIndex={0}>{children}</div></dialog>;
}

export function InfoSheet({ label, title, children }: { label: string; title?: string; children: ReactNode }) {
  const [open, setOpen] = useState(false);
  return <><button type="button" className="text-button" onClick={() => setOpen(true)}>{label}</button><Sheet open={open} onClose={() => setOpen(false)} title={title || label}>{children}</Sheet></>;
}

export function MotionVideo({ className = "", label = "Network illustration", poster = "/media/doctor.jpg", src = "/media/globe.mp4" }: { className?: string; label?: string; poster?: string; src?: string }) {
  const ref = useRef<HTMLVideoElement>(null);
  const [playing, setPlaying] = useState(false);
  useEffect(() => {
    const query = matchMedia("(prefers-reduced-motion: reduce)");
    const update = () => { if (query.matches) ref.current?.pause(); else ref.current?.play().catch(() => {}); };
    update(); query.addEventListener("change", update);
    return () => query.removeEventListener("change", update);
  }, []);
  return <div className={`motion-video ${className}`}><video ref={ref} src={src} muted loop playsInline preload="auto" poster={poster || undefined} aria-label={label} onPlay={() => setPlaying(true)} onPause={() => setPlaying(false)} /><button type="button" className="media-control" onClick={() => { if (playing) ref.current?.pause(); else ref.current?.play().catch(() => {}); }}>{playing ? "Pause" : "Play"}</button></div>;
}

export function DetailBack({ onClick, label = "Back to list" }: { onClick: () => void; label?: string }) {
  return <button type="button" className="detail-back text-button" onClick={onClick}><Icon name="back" size={16} />{label}</button>;
}
