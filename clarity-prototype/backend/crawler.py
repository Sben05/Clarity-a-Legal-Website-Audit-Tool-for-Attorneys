import asyncio
import hashlib
import ipaddress
import re
import socket
import ssl
import time
import uuid
from urllib.parse import urljoin, urlsplit, urlunsplit
from urllib.robotparser import RobotFileParser

import httpcore
import httpx
import trafilatura
from bs4 import BeautifulSoup
from httpcore._backends.auto import AutoBackend

from .blocks import segment
from .schemas import Source
from .storage import data_dir, now

USER_AGENT = "ClarityReview/1.0 (public regulatory diligence prototype; respects robots.txt)"
MAX_BYTES = 2_000_000


class CrawlError(ValueError):
    pass


async def public_addresses(host, port=443):
    lowered = host.lower().rstrip(".")
    if lowered in ("localhost", "metadata.google.internal") or lowered.endswith((".localhost", ".local", ".internal")):
        raise CrawlError("Local and private destinations are blocked.")
    try:
        records = await asyncio.to_thread(socket.getaddrinfo, host, port, 0, socket.SOCK_STREAM)
    except OSError:
        raise CrawlError("The website hostname could not be resolved.")
    addresses = sorted(set(r[4][0] for r in records))
    if not addresses:
        raise CrawlError("The website has no usable public address.")
    for address in addresses:
        parsed = ipaddress.ip_address(address.split("%")[0])
        mapped = getattr(parsed, "ipv4_mapped", None)
        if not parsed.is_global or (mapped and not mapped.is_global):
            raise CrawlError("Local, private, reserved, and metadata destinations are blocked.")
    return addresses


async def validate_url(url):
    try:
        parts = urlsplit(url)
        if parts.scheme not in ("http", "https") or not parts.hostname or parts.username or parts.password or parts.port not in (None, 80, 443):
            raise CrawlError("Use a public HTTP or HTTPS website with a standard port and no credentials.")
        await public_addresses(parts.hostname, parts.port or (443 if parts.scheme == "https" else 80))
    except (ValueError, TypeError) as exc:
        raise CrawlError(str(exc))
    return urlunsplit((parts.scheme, parts.netloc, parts.path or "/", parts.query, ""))


class PublicNetworkBackend(AutoBackend):
    """Connect to the validated IP itself; original hostname remains the TLS SNI.

    DNS is checked at connection time and cannot re-resolve between validation
    and connect. Every redirect creates a separately validated request.
    """
    async def connect_tcp(self, host, port, timeout=None, local_address=None, socket_options=None):
        addresses = await public_addresses(host, port)
        return await super().connect_tcp(addresses[0], port, timeout, local_address, socket_options)


def client(max_connections=3):
    transport = httpx.AsyncHTTPTransport(retries=0)
    # httpx 0.28/httpcore 1.0 are pinned: inject a DNS-pinning backend.
    transport._pool = httpcore.AsyncConnectionPool(ssl_context=ssl.create_default_context(), network_backend=PublicNetworkBackend(), max_connections=max_connections)
    return httpx.AsyncClient(transport=transport, timeout=httpx.Timeout(15, connect=8), follow_redirects=False, trust_env=False, headers={"User-Agent": USER_AGENT})


async def fetch(session, url, robots_check=None, html=True):
    for _ in range(6):
        url = await validate_url(url)
        if robots_check and not await robots_check(url):
            raise CrawlError("Access to this page is disallowed by robots.txt.")
        async with session.stream("GET", url) as response:
            if response.status_code in (301, 302, 303, 307, 308):
                location = response.headers.get("location")
                if not location:
                    raise CrawlError("The website returned a redirect without a destination.")
                url = urljoin(url, location)
                continue
            if response.status_code >= 400:
                raise CrawlError(f"The website returned HTTP {response.status_code}; access restrictions were not bypassed.")
            if html and not any(t in response.headers.get("content-type", "").lower() for t in ("text/html", "application/xhtml")):
                raise CrawlError("This URL does not return an HTML page.")
            content = bytearray()
            async for chunk in response.aiter_bytes():
                content.extend(chunk)
                if len(content) > MAX_BYTES:
                    raise CrawlError("This page exceeds the 2 MB extraction limit.")
            return str(response.url), bytes(content).decode(response.encoding or "utf-8", errors="replace")
    raise CrawlError("The website redirected too many times.")


def internal_links(soup, base_url):
    base = urlsplit(base_url)
    result = []
    for tag in soup.select("a[href]"):
        link = urljoin(base_url, tag.get("href", ""))
        parts = urlsplit(link)
        if parts.scheme not in ("http", "https") or parts.hostname != base.hostname or parts.username or parts.password or parts.port not in (None, 80, 443):
            continue
        if re.search(r"\.(pdf|docx?|png|jpg|svg|zip|mp4|css|js)$", parts.path, re.I):
            continue
        normalized = urlunsplit((parts.scheme, parts.netloc, parts.path or "/", "", ""))
        if normalized not in result:
            result.append(normalized)
    keywords = ("product", "service", "clinical", "research", "privacy", "cookie", "consent", "terms", "about", "how", "pricing", "faq")
    return sorted(result, key=lambda v: -sum(k in v.lower() for k in keywords))


def extract_html(html, url, kind="website", duration=0):
    soup = BeautifulSoup(html, "html.parser")
    title = soup.title.get_text(" ", strip=True) if soup.title else urlsplit(url).hostname or "Untitled page"
    meta = soup.find("meta", attrs={"name": "description"})
    description = meta.get("content", "") if meta else ""
    links = internal_links(soup, url)
    headings = [h.get_text(" ", strip=True) for h in soup.select("h1,h2,h3")][:40]
    source_id = str(uuid.uuid4())
    blocks, text = segment(html, source_id)
    method = "DOM blocks"
    if len(text) < 50:
        # Sparse markup: fall back to article extraction, then to plain text.
        cleaned = BeautifulSoup(html, "html.parser")
        for tag in cleaned.select("script,style,noscript,nav,[aria-hidden=true]"):
            tag.decompose()
        text = trafilatura.extract(str(cleaned), include_comments=False, include_tables=True, favor_recall=True) or (cleaned.body or cleaned).get_text("\n", strip=True)
        text = re.sub(r"[ \t]+", " ", text or "").strip()
        method = "Trafilatura fallback"
        blocks, offset = [], 0
        for line in [l.strip() for l in text.splitlines() if l.strip()]:
            blocks.append({"id": hashlib.sha256(f"{source_id}:{len(blocks)}:{line}".encode()).hexdigest()[:16], "index": len(blocks), "source_id": source_id, "kind": "text", "region": "main", "headings": [], "text": line, "start": 0, "end": 0})
        text = "\n".join(b["text"] for b in blocks)
        for b in blocks:
            b["start"] = text.index(b["text"], offset)
            b["end"] = b["start"] + len(b["text"])
            offset = b["end"]
    return Source(id=source_id, url=url, title=title, description=description, headings=headings, blocks=blocks,
                  text=text, html=html, links=links, extracted_at=now(), method=method,
                  content_length=len(text), kind=kind, fetch_duration=round(duration, 3))


def deduplicate(sources):
    seen = set()
    result = []
    for source in sources:
        digest = hashlib.sha256(re.sub(r"\s+", " ", source.text).strip().encode()).hexdigest()
        if digest not in seen and source.text:
            seen.add(digest)
            result.append(source)
    return result


async def crawl(url, max_pages, max_depth, progress, on_source=None):
    sources, warnings, seen, robots = [], [], set(), {}
    discovered = set([url])
    attempts = 0
    async with client() as session:
        async def allowed(target):
            p = urlsplit(target)
            origin = f"{p.scheme}://{p.netloc}"
            if origin not in robots:
                rp = RobotFileParser()
                try:
                    _, body = await fetch(session, origin + "/robots.txt", html=False)
                    rp.parse(body.splitlines())
                except CrawlError as exc:
                    if "HTTP 404" in str(exc):
                        rp.parse([])
                    elif "HTTP 401" in str(exc) or "HTTP 403" in str(exc):
                        rp.parse(["User-agent: *", "Disallow: /"])
                    else:
                        raise CrawlError("Unable to verify robots.txt access restrictions. Try another website.")
                robots[origin] = rp
            return robots[origin].can_fetch(USER_AGENT, target)

        queue = [(url, 0)]
        root_host = None
        while queue and len(sources) < max_pages and attempts < max_pages * 2:
            target, depth = queue.pop(0)
            if target in seen:
                continue
            seen.add(target)
            attempts += 1
            started = time.monotonic()
            try:
                await progress("Retrieving HTML", f"Retrieving {urlsplit(target).path or '/'}", len(sources), len(discovered))
                final, html = await fetch(session, target, robots_check=allowed)
                if root_host is None:
                    root_host = urlsplit(final).hostname
                elif urlsplit(final).hostname != root_host:
                    warnings.append("Skipped a page that redirected outside the company domain.")
                    continue
                source = extract_html(html, final, duration=time.monotonic() - started)
                if len(source.text) < 30:
                    warnings.append(f"{final}: insufficient extractable static text; JavaScript rendering may be required.")
                    continue
                sources.append(source)
                if on_source:
                    await on_source(source)
                cache = data_dir() / "cache"
                cache.mkdir(exist_ok=True)
                (cache / (hashlib.sha256(final.encode()).hexdigest() + ".json")).write_text(source.model_dump_json())
                await progress("Discovering relevant pages", "Discovering public company pages", len(sources), len(discovered))
                if depth < max_depth:
                    for link in source.links:
                        if urlsplit(link).hostname == root_host:
                            discovered.add(link)
                            if link not in seen:
                                queue.append((link, depth + 1))
                elif any(link not in seen for link in source.links):
                    warnings.append(f"Depth limit reached at {final}; deeper routes were not assessed.")
            except (CrawlError, httpx.HTTPError, httpcore.NetworkError, OSError) as exc:
                if not sources:
                    raise CrawlError(str(exc) if isinstance(exc, CrawlError) else "Could not connect to the website within the timeout. Access restrictions were not bypassed.")
                warnings.append(f"Skipped {target}: {str(exc)[:180]}")
            delay = max(0.5, robots.get(f"{urlsplit(target).scheme}://{urlsplit(target).netloc}", RobotFileParser()).crawl_delay(USER_AGENT) or 0)
            await asyncio.sleep(min(delay, 30))
    if not sources:
        raise CrawlError("No readable public HTML pages were found.")
    if queue:
        warnings.append(f"Crawl stopped at the configured page/attempt limit; {len(set(t for t, _ in queue) - seen)} discovered routes remain not assessed.")
    warnings.append('Coverage is limited to discovered public same-domain HTML routes. Authenticated paths, external journeys, unsupported media, unlinked routes and server-side flows are not assessed.')
    # Retain each URL occurrence even when its visible text duplicates another page.
    return sources, list(dict.fromkeys(warnings)), len(discovered)
