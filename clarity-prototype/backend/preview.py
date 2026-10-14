"""Inert, evidence-linked snapshots of captured source HTML.

This module never fetches a resource. Only our nonce-authorized script runs;
source markup is reduced to readable structure before it enters the document.
"""

from __future__ import annotations

import html
import ipaddress
import json
import re
import secrets
from collections import defaultdict
from urllib.parse import unquote, urljoin, urlsplit, urlunsplit

from bs4 import BeautifulSoup, Comment, NavigableString, Tag


_ALLOWED = frozenset("a abbr article aside b blockquote br caption cite code col colgroup dd del details div dl dt em figcaption figure h1 h2 h3 h4 h5 h6 header hr i kbd li main mark nav ol p pre q rp rt ruby s samp section small span strong sub summary sup table tbody td tfoot th thead time tr u ul var footer".split())
_DROP = frozenset("script style noscript template iframe frame frameset object embed svg math canvas video audio source track link meta base title input select textarea option optgroup button".split())
_BLOCK = frozenset("article aside blockquote caption dd details div dl dt figcaption figure h1 h2 h3 h4 h5 h6 header hr li main nav ol p pre section summary table tbody td tfoot th thead tr ul footer".split())
_SEVERITIES = frozenset(("critical", "high", "medium", "low", "informational"))


def _normalize(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def _web_url(value: str, base: str = "") -> str | None:
    """Resolve ordinary website links; never retain executable URL schemes."""
    try:
        resolved = urljoin(base, value.strip())
        parts = urlsplit(resolved)
        if parts.scheme.lower() not in ("http", "https") or not parts.hostname or parts.username or parts.password:
            return None
        hostname = unquote(parts.hostname).rstrip(".").lower().encode("idna").decode("ascii")
        if hostname == "localhost" or hostname.endswith((".localhost", ".local", ".internal")):
            return None
        try:
            address = ipaddress.ip_address(hostname.split("%")[0])
        except ValueError:
            # Browsers accept abbreviated, octal, and hexadecimal IPv4 hosts;
            # do not offer these alternate numeric destinations as public URLs.
            if re.fullmatch(r"(?:0x[0-9a-f]+|\d+)(?:\.(?:0x[0-9a-f]+|\d+))*", hostname, re.I):
                return None
        else:
            mapped = getattr(address, "ipv4_mapped", None)
            if not address.is_global or address.is_reserved or address.is_multicast or (mapped and not mapped.is_global):
                return None
        # Accessing .port also rejects malformed URLs instead of raising later.
        if parts.port not in (None, 80, 443):
            return None
        return urlunsplit((parts.scheme.lower(), parts.netloc.lower(), parts.path or "/", parts.query, parts.fragment))
    except (ValueError, TypeError):
        return None


def _url_key(value: str) -> str | None:
    safe = _web_url(value)
    if not safe:
        return None
    parts = urlsplit(safe)
    return urlunsplit((parts.scheme, parts.netloc, parts.path.rstrip("/") or "/", parts.query, ""))


def _sanitize(raw: str, source_url: str, sources: list[dict]) -> Tag:
    soup = BeautifulSoup(raw, "html.parser")
    if soup.head:
        soup.head.decompose()
    region = soup.body or soup
    source_urls = {_url_key(str(item.get("url", ""))): str(item.get("id", "")) for item in sources}
    source_urls.pop(None, None)
    anchors = {}
    links = []
    for comment in region.find_all(string=lambda value: isinstance(value, Comment)):
        comment.extract()
    for index, tag in enumerate(list(region.find_all(True))):
        if tag.parent is None:  # Parent may have already removed this subtree.
            continue
        name = str(tag.name).lower()
        hidden_style = re.search(r"(?:^|;)\s*(?:display\s*:\s*none|visibility\s*:\s*hidden)\b", str(tag.get("style", "")), re.I)
        if name in _DROP or tag.has_attr("hidden") or str(tag.get("aria-hidden", "")).lower() == "true" or hidden_style:
            tag.decompose()
            continue
        if name == "img":
            # Retain descriptive source text while discarding every asset URL.
            alt = str(tag.get("alt", "")).strip()
            if alt:
                tag.name = "span"
                tag.attrs = {"class": "clarity-image-label"}
                tag.clear()
                tag.append(NavigableString(alt))
            else:
                tag.decompose()
            continue
        if name not in _ALLOWED:
            tag.unwrap()
            continue
        original_id = str(tag.get("id", ""))
        attributes = {}
        if original_id:
            identifier = f"capture-node-{index}"
            anchors[original_id] = identifier
            attributes["id"] = identifier
        if name in ("td", "th"):
            for attribute in ("colspan", "rowspan"):
                value = str(tag.get(attribute, ""))
                if value.isdigit() and 1 <= int(value) <= 30:
                    attributes[attribute] = value
        if name == "ol":
            start = str(tag.get("start", ""))
            if re.fullmatch(r"-?\d{1,6}", start):
                attributes["start"] = start
        if name == "details":
            attributes["open"] = ""
        if name == "a":
            links.append((tag, str(tag.get("href", ""))))
        tag.attrs = attributes
        if name == "main":
            tag.name = "section"
    for tag, destination in links:
        if tag.parent is None:
            continue
        safe = _web_url(destination, source_url)
        if not safe:
            tag.name = "span"
            continue
        parts = urlsplit(safe)
        anchor = anchors.get(unquote(parts.fragment))
        same_page = _url_key(safe) == _url_key(source_url)
        tag["href"] = "#"
        if same_page and anchor:
            tag["data-anchor"] = anchor
            tag["title"] = "Jump within this captured page"
        elif _url_key(safe) in source_urls:
            tag["data-source-id"] = source_urls[_url_key(safe)]
            tag["title"] = "Open this captured page in the review"
        else:
            tag["data-external-url"] = safe
            tag["title"] = "Original website link; this page was not captured"
    # A new container prevents original body attributes from reaching output.
    container = soup.new_tag("div")
    container["class"] = "clarity-captured-content"
    for child in list(region.contents):
        container.append(child.extract())
    return container


def _highlight(container: Tag, findings: list[dict]) -> list[str]:
    """Map normalized quote spans back onto their exact original text nodes.

    Synthetic whitespace at block boundaries matches extractor line breaks;
    split inline elements are otherwise concatenated without invented spaces.
    Every rendered highlight wraps existing strings, preserving source text.
    """
    nodes: list[NavigableString] = []
    raw_chars: list[str] = []
    positions: list[tuple[int, int] | None] = []

    def visit(element):
        if isinstance(element, NavigableString):
            node_id = len(nodes)
            nodes.append(element)
            value = str(element)
            raw_chars.extend(value)
            positions.extend((node_id, offset) for offset in range(len(value)))
        elif isinstance(element, Tag):
            block = element.name in _BLOCK or element.name == "br"
            if block:
                raw_chars.append("\n")
                positions.append(None)
            for child in element.contents:
                visit(child)
            if block:
                raw_chars.append("\n")
                positions.append(None)

    visit(container)
    normalized = []
    bounds = []
    for raw_index, char in enumerate(raw_chars):
        if char.isspace():
            if normalized and normalized[-1] == " ":
                bounds[-1][1] = raw_index + 1
            else:
                normalized.append(" ")
                bounds.append([raw_index, raw_index + 1])
        else:
            normalized.append(char)
            bounds.append([raw_index, raw_index + 1])
    text = "".join(normalized)
    intervals = defaultdict(list)
    matched = []
    finding_by_id = {str(item.get("id", "")): item for item in findings if item.get("id")}
    for finding_id, finding in finding_by_id.items():
        quote = _normalize(str(finding.get("quote", "")))
        if not quote:
            continue
        start = 0
        found = False
        while True:
            match = text.find(quote, start)
            if match < 0:
                break
            finish = match + len(quote)
            raw_start, raw_finish = bounds[match][0], bounds[finish - 1][1]
            ranges = {}
            for position in positions[raw_start:raw_finish]:
                if position is not None:
                    node_id, offset = position
                    if node_id not in ranges:
                        ranges[node_id] = [offset, offset + 1]
                    else:
                        ranges[node_id][1] = offset + 1
            for node_id, (first, last) in ranges.items():
                intervals[node_id].append((first, last, finding_id))
            found = found or bool(ranges)
            start = finish
        if found:
            matched.append(finding_id)

    for node_id, spans in intervals.items():
        node = nodes[node_id]
        original = str(node)
        boundaries = sorted({0, len(original), *(start for start, _, _ in spans), *(end for _, end, _ in spans)})
        replacements = []
        for start, finish in zip(boundaries, boundaries[1:]):
            if start == finish:
                continue
            ids = list(dict.fromkeys(finding_id for first, last, finding_id in spans if first <= start and last >= finish))
            exact_text = original[start:finish]
            if not ids:
                replacements.append(NavigableString(exact_text))
                continue
            mark = Tag(name="mark", attrs={})
            mark["data-finding-id"] = ids[0]
            mark["data-finding-ids"] = json.dumps(ids, ensure_ascii=True)
            severity = str(finding_by_id[ids[0]].get("severity", "informational")).lower()
            mark["data-severity"] = severity if severity in _SEVERITIES else "informational"
            mark["tabindex"] = "0"
            mark["role"] = "button"
            titles = "; ".join(str(finding_by_id[item].get("title", "Review finding")) for item in ids)
            mark["aria-label"] = "Inspect finding: " + titles
            mark["title"] = titles
            mark.append(NavigableString(exact_text))
            replacements.append(mark)
        for replacement in replacements:
            node.insert_before(replacement)
        node.extract()
    return matched


_CSS = """
:root{color-scheme:light;--ink:#152d31;--muted:#64767b;--line:#e2eae8;--paper:#fff;--accent:#147d75}
*{box-sizing:border-box}html{scroll-behavior:smooth;scroll-padding-top:110px}body{margin:0;background:#f2f6f3;color:var(--ink);font:16px/1.8 ui-sans-serif,system-ui,-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;overflow-wrap:anywhere}
.clarity-snapshot-bar{position:sticky;top:0;z-index:5;padding:16px 30px;background:rgba(255,255,255,.97);border-bottom:1px solid var(--line);box-shadow:0 3px 18px #152d3106;font-size:12px;line-height:1.55}
.clarity-snapshot-label{display:flex;align-items:center;gap:8px;color:var(--accent);font-size:10px;font-weight:800;letter-spacing:.17em;text-transform:uppercase}.clarity-snapshot-label::before{content:'';width:7px;height:7px;border-radius:50%;background:#32ad91}
.clarity-snapshot-url{margin-top:4px;font-size:12px;color:var(--muted);word-break:break-all}.clarity-snapshot-hint{margin-top:5px;font-size:11px;color:#758785}
.clarity-page{margin:26px auto 54px;max-width:920px;padding:42px 48px;background:var(--paper);border:1px solid var(--line);border-radius:16px;box-shadow:0 15px 45px #284d4310}.clarity-page h1{font-size:clamp(27px,5vw,42px);line-height:1.18;letter-spacing:-.035em;margin:0 0 24px}.clarity-page h2{font-size:27px;line-height:1.3;letter-spacing:-.025em;margin:38px 0 16px}.clarity-page h3{font-size:20px;line-height:1.4;margin:25px 0 12px}.clarity-page h4,.clarity-page h5,.clarity-page h6{font-size:17px;margin:23px 0 10px}.clarity-page p{margin:0 0 19px}.clarity-page a{color:var(--accent);text-decoration:underline;text-decoration-color:#b1d5cc;text-underline-offset:4px;cursor:pointer}.clarity-page a:hover{color:#064d47;text-decoration-color:currentColor}.clarity-page nav,.clarity-page header,.clarity-page footer{font-size:13px;color:var(--muted);padding:12px 0;margin:12px 0;border-block:1px solid var(--line)}.clarity-page nav a{display:inline-block;margin-right:16px}.clarity-page ul,.clarity-page ol{padding-left:25px;margin:16px 0 24px}.clarity-page li{margin:8px 0}.clarity-page blockquote{margin:24px 0;border-left:3px solid #badbd2;padding:16px 24px;background:#f4f9f7;border-radius:0 9px 9px 0}.clarity-page table{width:100%;border-collapse:collapse;font-size:14px;line-height:1.6;margin:24px 0}.clarity-page td,.clarity-page th{border:1px solid var(--line);padding:12px;text-align:left;vertical-align:top}.clarity-page th{background:#f1f6f3;font-weight:650}.clarity-page hr{border:0;border-top:1px solid var(--line);margin:30px 0}.clarity-page pre,.clarity-page code{white-space:pre-wrap;word-break:break-word;font:13px/1.7 ui-monospace,SFMono-Regular,monospace;background:#f3f6f5;border-radius:6px}.clarity-page pre{padding:18px}.clarity-page details{margin:18px 0}.clarity-page summary{cursor:pointer;font-weight:650}.clarity-image-label{display:block;font-size:12px;color:var(--muted);border:1px dashed var(--line);padding:12px 16px;margin:12px 0;border-radius:9px}.clarity-reader{white-space:pre-wrap}
mark[data-finding-id]{color:inherit;background:#fff1ba;box-shadow:0 2px 0 #dfad48;padding:2px 1px;border-radius:3px;cursor:pointer;transition:background .18s,box-shadow .18s;box-decoration-break:clone;-webkit-box-decoration-break:clone}mark[data-severity=critical],mark[data-severity=high]{background:#ffe3db;box-shadow:0 2px 0 #ef8e72}mark[data-severity=low],mark[data-severity=informational]{background:#daf0e7;box-shadow:0 2px 0 #77bfa4}mark[data-finding-id]:hover{background:#f5d89b}mark[data-finding-id]:focus-visible{outline:2px solid #137970;outline-offset:4px}mark[data-active=true]{background:#f3c77f!important;box-shadow:0 0 0 3px #d8943d44,0 2px 0 #c88930!important}
@media(max-width:620px){body{font-size:15px}.clarity-snapshot-bar{padding:12px 20px}.clarity-page{margin:14px 10px 30px;padding:26px 22px;border-radius:11px}.clarity-page h2{font-size:23px}.clarity-page table{font-size:12px}.clarity-page td,.clarity-page th{padding:8px}}
@media(prefers-reduced-motion:reduce){html{scroll-behavior:auto}mark{transition:none}}
"""


_CSS += """
mark[data-severity=critical]{--highlight-bg:#f9e1e5;--highlight-accent:#ce5360}
mark[data-severity=high]{--highlight-bg:#f8e7d1;--highlight-accent:#d48d43}
mark[data-severity=medium]{--highlight-bg:#faf1c9;--highlight-accent:#baa443}
mark[data-severity=low]{--highlight-bg:#edf4db;--highlight-accent:#86a651}
mark[data-severity=informational]{--highlight-bg:#e0f2e9;--highlight-accent:#479681}
mark[data-finding-id][data-severity]{background:var(--highlight-bg)!important;box-shadow:0 2px 0 var(--highlight-accent)!important}
mark[data-active=true][data-severity]{background:var(--highlight-bg)!important;box-shadow:0 0 0 3px #173c4522,0 2px 0 var(--highlight-accent)!important;outline:1px solid var(--highlight-accent);outline-offset:3px}
/* Plain look: flat paper, serif text, flat highlights. */
:root{--ink:#1a1a1a;--muted:#5c5a52;--line:#c9c4b3;--paper:#fbfaf6;--accent:#1a1a1a}
html{scroll-behavior:auto}body{background:#fbfaf6!important;font:16px/1.5 Charter,Georgia,serif!important;color:#1a1a1a}
.clarity-snapshot-bar{background:#fbfaf6!important;box-shadow:none!important;border-bottom:1px solid #1a1a1a!important}
.clarity-snapshot-label{letter-spacing:0!important;text-transform:none!important;font-weight:700!important;color:#1a1a1a!important;font-size:13px!important}
.clarity-page{background:#fff!important;border:1px solid #c9c4b3!important;border-radius:0!important;box-shadow:none!important}
mark[data-finding-id],mark[data-finding-id][data-severity]{background:#ece9dd!important;box-shadow:none!important;border-radius:0!important;transition:none!important;border-bottom:2px solid #5c5a52;color:inherit}
mark[data-severity=high],mark[data-severity=critical]{border-bottom-color:#8a1c1c}
mark[data-active=true],mark[data-active=true][data-severity]{outline:2px solid #1a1a1a!important;outline-offset:2px;box-shadow:none!important}
"""

_SCRIPT = """
(() => {
  const config = CONFIG;
  const send = (type, extra = {}) => parent.postMessage({type, token: config.token, source_id: config.source_id, ...extra}, '*');
  const ids = element => { try { return JSON.parse(element.dataset.findingIds || '[]'); } catch { return []; } };
  let focused = null;
  document.addEventListener('click', event => {
    const mark = event.target.closest('mark[data-finding-id]');
    if (mark) { event.preventDefault(); const values = ids(mark); send('clarity-preview-select', {finding_id: values.includes(focused) ? focused : values[0]}); return; }
    const anchor = event.target.closest('a');
    if (!anchor) return;
    event.preventDefault();
    if (anchor.dataset.anchor) document.getElementById(anchor.dataset.anchor)?.scrollIntoView({behavior:'smooth', block:'center'});
    else if (anchor.dataset.sourceId) send('clarity-preview-navigate', {source_id: anchor.dataset.sourceId});
    else if (anchor.dataset.externalUrl) send('clarity-preview-external', {url: anchor.dataset.externalUrl});
  });
  document.addEventListener('keydown', event => {
    if (event.altKey && (event.key === 'ArrowLeft' || event.key === 'ArrowRight')) { event.preventDefault(); send('clarity-preview-step', {direction:event.key === 'ArrowLeft' ? -1 : 1}); return; }
    if ((event.key === 'Enter' || event.key === ' ') && event.target.matches('mark[data-finding-id]')) { event.preventDefault(); event.target.click(); }
  });
  window.addEventListener('message', event => {
    if (event.source !== parent || !event.data || event.data.token !== config.token) return;
    if (event.data.type === 'clarity-preview-init') { send('clarity-preview-ready', {matched_ids:config.matched_ids}); return; }
    if (event.data.type !== 'clarity-preview-focus') return;
    focused = event.data.finding_id;
    let first = null;
    document.querySelectorAll('mark[data-finding-id]').forEach(mark => {
      const active = ids(mark).includes(focused);
      mark.dataset.active = String(active);
      if (active && !first) first = mark;
    });
    if (first) { first.scrollIntoView({behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth', block:'center'}); first.focus({preventScroll:true}); }
  });
  send('clarity-preview-ready', {matched_ids:config.matched_ids});
})();
"""


def render_preview(source: dict, sources: list[dict], findings: list[dict], token: str) -> str:
    """Render captured website HTML (or its exact extracted-text reader).

    Embed in an iframe with ``sandbox="allow-scripts"``. Messages include the
    caller's token, so its parent must validate both event.source and token.
    Uncaptured HTTP(S) links emit ``clarity-preview-external`` rather than
    navigating the iframe. No original scripts, CSS, assets, or forms survive.
    """
    source_id = str(source.get("id", ""))
    source_url = str(source.get("url", ""))
    raw = str(source.get("html", "") or "")
    if raw.strip():
        content = _sanitize(raw, source_url, sources)
        label = "Captured website"
    else:
        soup = BeautifulSoup("", "html.parser")
        content = soup.new_tag("div", attrs={"class": "clarity-captured-content clarity-reader"})
        content.append(NavigableString(str(source.get("text", ""))))
        label = "Captured source text"
    relevant = [finding for finding in findings if str(finding.get("source_id", "")) == source_id]
    matched = _highlight(content, relevant)
    nonce = secrets.token_urlsafe(24)
    title = html.escape(str(source.get("title", "Captured source")))
    display_url = html.escape(source_url)
    captured_at = html.escape(str(source.get("extracted_at", "")))
    timestamp = f", captured {captured_at}" if captured_at else ""
    config = json.dumps({"token": str(token), "source_id": source_id, "matched_ids": matched}, ensure_ascii=True).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    script = _SCRIPT.replace("CONFIG", config)
    csp = f"default-src 'none'; script-src 'nonce-{nonce}'; style-src 'nonce-{nonce}'; img-src 'none'; font-src 'none'; connect-src 'none'; frame-src 'none'; object-src 'none'; media-src 'none'; base-uri 'none'; form-action 'none'"
    return f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="{html.escape(csp, quote=True)}"><title>{title}, Clarity evidence</title><style nonce="{nonce}">{_CSS}</style></head>
<body><header class="clarity-snapshot-bar"><div class="clarity-snapshot-label">{label}, evidence view</div><div class="clarity-snapshot-url">{display_url}</div><div class="clarity-snapshot-hint">{len(matched)} linked finding{'s' if len(matched) != 1 else ''}, Select highlighted text to inspect evidence{timestamp}</div></header><main class="clarity-page" id="clarity-document">{content}</main><script nonce="{nonce}">{script}</script></body></html>'''
