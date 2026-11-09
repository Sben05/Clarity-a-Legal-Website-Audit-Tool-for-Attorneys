import type { FoundPage } from "./types";

const DISCLOSURE = /privacy|cookie|tracking/i;
const SETTINGS = /settings|preferences|opt[-_/ ]?out|choices|manage|banner/i;

export function isDisclosurePage(url: string, label = "") {
  try {
    const parsed = new URL(url);
    const text = `${parsed.pathname} ${label}`;
    return DISCLOSURE.test(text) && !SETTINGS.test(text);
  } catch {
    const text = `${url} ${label}`;
    return DISCLOSURE.test(text) && !SETTINGS.test(text);
  }
}

export function firstDisclosurePage(pages: FoundPage[]) {
  const candidates = pages.filter((page) => !page.blocked && isDisclosurePage(page.url, page.label));
  candidates.sort((left, right) => Number(/privacy/i.test(right.url + right.label)) - Number(/privacy/i.test(left.url + left.label)));
  return candidates[0]?.url || null;
}
