"""Find a site's pages so the user can pick which ones to review, then fetch exactly those."""
import asyncio
import re
import time
from urllib.parse import urljoin, urlsplit, urlunsplit
from urllib.robotparser import RobotFileParser

import httpcore
import httpx
from bs4 import BeautifulSoup

from .crawler import USER_AGENT, CrawlError, client, extract_html, fetch, validate_url

TAGS = (
    ('Blog', r'/(blog|articles?|news|resources|stories|insights|learn|guides?|library|posts?|press)(/|$)'),
    ('Legal', r'privacy|terms|cookie|hipaa|notice|legal|consent|accessibility|disclaimer|polic|ccpa|gdpr|do-not-sell|nondiscrimination'),
    ('Pricing', r'pric|plans?\b|cost|insurance|billing|subscription|payment|membership'),
    ('About', r'about|team|faq|help|support|contact|careers|jobs|partners|security|trust|investor'),
    ('Care', r'how-it-works|services?|treatment|condition|therap|medication|prescri|program|clinic|\bcare\b|doctor|provider|telehealth|visit|diagnos|\btests?\b|lab|weight|mental|health'),
    ('Product', r'product|feature|\bapp\b|platform|technology|science|research|clinical|evidence|stud(y|ies)|outcome|\bai\b|results'),
)
SKIP = re.compile(r'\.(pdf|docx?|png|jpe?g|gif|svg|webp|zip|mp4|mp3|css|js|xml|json|ics)$|/(wp-admin|wp-json|cart|checkout|login|signin|sign-in|account|logout|cdn-cgi)(/|$)', re.I)


def tag_for(path, label=''):
    hay = (path + ' ' + label).lower()
    if path in ('', '/'):
        return 'Home'
    for name, pattern in TAGS:
        if re.search(pattern, hay):
            return name
    return 'Other'


def label_for(path):
    slug = [p for p in path.split('/') if p]
    if not slug:
        return 'Home'
    words = re.sub(r'[-_]+', ' ', slug[-1]).strip()
    return (words[:1].upper() + words[1:])[:80] or path


def normal(url, host):
    p = urlsplit(url)
    if p.scheme not in ('http', 'https') or (p.hostname or '').lower().removeprefix('www.') != host.removeprefix('www.') or p.username or p.password or p.port not in (None, 80, 443):
        return None
    if SKIP.search(p.path):
        return None
    return urlunsplit((p.scheme, p.netloc, p.path or '/', '', ''))


async def robots_for(session, origin):
    rp = RobotFileParser()
    sitemaps = []
    try:
        _, body = await fetch(session, origin + '/robots.txt', html=False)
        rp.parse(body.splitlines())
        sitemaps = [l.split(':', 1)[1].strip() for l in body.splitlines() if l.lower().startswith('sitemap:')]
    except CrawlError as exc:
        if 'HTTP 401' in str(exc) or 'HTTP 403' in str(exc):
            rp.parse(['User-agent: *', 'Disallow: /'])
        else:
            rp.parse([])
    except (httpx.HTTPError, httpcore.NetworkError, OSError):
        rp.parse([])
    return rp, sitemaps


async def sitemap_urls(session, sitemaps, origin, limit=800):
    queue = list(dict.fromkeys(sitemaps or [origin + '/sitemap.xml']))[:4]
    found, fetched = [], 0
    while queue and len(found) < limit and fetched < 8:
        target = queue.pop(0)
        fetched += 1
        try:
            _, body = await asyncio.wait_for(fetch(session, target, html=False), 12)
        except Exception:
            continue
        locs = re.findall(r'<loc>\s*([^<\s]+)\s*</loc>', body)
        if '<sitemapindex' in body:
            # Prefer page sitemaps over post, product or image ones.
            locs.sort(key=lambda u: (bool(re.search(r'post|blog|article|product|image|video|news|author|tag|categor', u, re.I)), len(u)))
            queue.extend(locs[:6])
        else:
            found.extend(locs)
    return found[:limit]


def suggest(pages, limit=12):
    """Home, the legal pages, pricing and the main care and product pages."""
    order = {'Home': 0, 'Legal': 1, 'Pricing': 2, 'Care': 3, 'Product': 4, 'About': 5, 'Other': 6, 'Blog': 9}
    def score(p):
        depth = p['path'].strip('/').count('/') + (1 if p['path'].strip('/') else 0)
        legal_core = 0 if re.search(r'privacy|terms|cookie|hipaa|notice-of-privacy', p['path'], re.I) else 1
        return (order[p['tag']], legal_core if p['tag'] == 'Legal' else 0, not p['linked'], depth, len(p['path']))
    picked, per_tag = [], {}
    caps = {'Home': 1, 'Legal': 4, 'Pricing': 2, 'Care': 3, 'Product': 3, 'About': 2, 'Other': 1, 'Blog': 0}
    for p in sorted(pages, key=score):
        if p['blocked'] or len(picked) >= limit:
            continue
        if per_tag.get(p['tag'], 0) < caps[p['tag']] and p['path'].strip('/').count('/') < 2:
            per_tag[p['tag']] = per_tag.get(p['tag'], 0) + 1
            picked.append(p['url'])
    return picked


async def discover(url):
    url = await validate_url(url)
    started = time.monotonic()
    async with client() as session:
        origin = '{0.scheme}://{0.netloc}'.format(urlsplit(url))
        robots, sitemaps = await robots_for(session, origin)
        if not robots.can_fetch(USER_AGENT, url):
            raise CrawlError('robots.txt does not allow reading this site.')
        final, html = await fetch(session, url)
        host = (urlsplit(final).hostname or '').lower()
        home = extract_html(html, final)
        soup = BeautifulSoup(html, 'html.parser')
        linked = {}
        for a in soup.select('a[href]'):
            target = normal(urljoin(final, a.get('href', '')), host)
            if not target:
                continue
            text = re.sub(r'\s+', ' ', a.get_text(' ', strip=True))[:80]
            where = 'footer' if a.find_parent('footer') else 'nav' if a.find_parent(['nav', 'header']) else 'page'
            entry = linked.setdefault(target, {'label': text, 'where': where})
            if not entry['label'] and text:
                entry['label'] = text
        from_map = await sitemap_urls(session, sitemaps, '{0.scheme}://{0.netloc}'.format(urlsplit(final)))
    pages, seen = [], set()
    home_url = normal(final, host) or final
    for u in [home_url, *linked, *from_map]:
        n = normal(u, host)
        if not n or n in seen:
            continue
        seen.add(n)
        path = urlsplit(n).path or '/'
        info = linked.get(n, {})
        label = info.get('label') or label_for(path)
        pages.append({'url': n, 'path': path, 'label': 'Home' if n == home_url else label, 'tag': tag_for(path, label), 'where': info.get('where', 'sitemap'),
                      'linked': n in linked or n == home_url, 'blocked': not robots.can_fetch(USER_AGENT, n)})
        if len(pages) >= 600:
            break
    return {'url': home_url, 'title': home.title, 'description': home.description, 'pages': pages, 'suggested': suggest(pages),
            'counts': {'linked': len(linked), 'sitemap': len(from_map)}, 'seconds': round(time.monotonic() - started, 1)}


async def fetch_pages(urls, on_page, on_source, concurrency=4):
    """Fetch the picked pages in parallel. on_page(url, **status) reports each step."""
    sources, warnings = [], []
    first = await validate_url(urls[0])
    host = (urlsplit(first).hostname or '').lower()
    gate = asyncio.Semaphore(concurrency)
    async with client() as session:
        origin = '{0.scheme}://{0.netloc}'.format(urlsplit(first))
        robots, _ = await robots_for(session, origin)
        delay = min(5.0, robots.crawl_delay(USER_AGENT) or 0.0)

        async def one(position, url):
            async with gate:
                if delay:
                    await asyncio.sleep(delay)
                await on_page(url, status='fetching')
                started = time.monotonic()
                try:
                    if not normal(url, host):
                        raise CrawlError('This page is on another site.')
                    if not robots.can_fetch(USER_AGENT, url):
                        raise CrawlError('robots.txt does not allow this page.')
                    final, html = await asyncio.wait_for(fetch(session, url), 25)
                    await on_page(url, status='parsing', ms=round((time.monotonic() - started) * 1000))
                    source = await asyncio.to_thread(extract_html, html, final, 'website', time.monotonic() - started)
                    if len(source.text) < 30:
                        raise CrawlError('Too little text without running scripts.')
                    sources.append((position, source))
                    await on_page(url, status='parsed', source=source, ms=round((time.monotonic() - started) * 1000))
                    await on_source(source)
                except asyncio.TimeoutError:
                    warnings.append(f'Skipped {url}: timed out.')
                    await on_page(url, status='failed', note='Timed out')
                except (CrawlError, httpx.HTTPError, httpcore.NetworkError, OSError) as exc:
                    note = str(exc)[:160] if isinstance(exc, CrawlError) else 'Could not connect'
                    warnings.append(f'Skipped {url}: {note}')
                    await on_page(url, status='failed', note=note)
        await asyncio.gather(*[one(i, u) for i, u in enumerate(urls)])
    if not sources:
        raise CrawlError('None of the picked pages could be read. ' + (warnings[0] if warnings else ''))
    sources.sort(key=lambda t: t[0])
    warnings.append('Only the picked pages were read. Other pages, logged-in areas and server-side flows were not checked.')
    return [s for _, s in sources], warnings
