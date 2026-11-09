export const apiBase = process.env.NEXT_PUBLIC_API_URL || "";

export async function api<T>(path: string, init?: RequestInit, timeout = 20000): Promise<T> {
  const response = await fetch(apiBase + path, {
    ...init,
    headers: { "Content-Type": "application/json", ...init?.headers },
    signal: AbortSignal.timeout(timeout),
  });
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    const first = Array.isArray(body.detail) ? body.detail[0]?.msg : body.detail;
    throw new Error(typeof first === "string" ? first.replace(/^Value error, /, "") : "The request failed. Check the input and try again.");
  }
  return response.json();
}

export async function text(path: string): Promise<string> {
  const response = await fetch(apiBase + path, { signal: AbortSignal.timeout(20000) });
  if (!response.ok) throw new Error("Unable to load the summary.");
  return response.text();
}

export const shortDate = (value: string) => new Date(value).toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" });

export function shortUrl(url: string) {
  try {
    const p = new URL(url);
    return p.origin + (p.pathname === "/" ? "/" : p.pathname);
  } catch {
    return url;
  }
}

export function path(url: string) {
  try {
    const p = new URL(url);
    return p.pathname || "/";
  } catch {
    return url;
  }
}

export function previewUrl(reviewId: string, sourceId: string) {
  const token = Array.from(crypto.getRandomValues(new Uint8Array(12)), (b) => b.toString(16).padStart(2, "0")).join("");
  return `${apiBase}/api/reviews/${reviewId}/sources/${sourceId}/preview?token=${token}`;
}
