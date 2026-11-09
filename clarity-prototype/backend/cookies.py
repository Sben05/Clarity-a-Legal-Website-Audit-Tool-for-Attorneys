"""Read-only browser observation of third-party tracking.

Each page is loaded in fresh browser contexts: before any consent choice, after
rejecting, after accepting, with a Global Privacy Control signal, and while
typing fictional text into a form field (never submitted). Third-party requests
are recorded. Posts, images, fonts and media are blocked; some GET requests are
allowed so the page can render. Only host names, parameter names and yes/no
flags are kept. No cookie values, storage values or payload values are retained.
"""
import asyncio
import os
import hashlib
import json
import re
from urllib.parse import parse_qsl, unquote, urlsplit

import httpx
from bs4 import BeautifulSoup

from . import trackers
from .crawler import MAX_BYTES, USER_AGENT, CrawlError, client, extract_html, validate_url
from .schemas import Finding, Source
from .storage import now

CHOICES = {
    'reject': re.compile(r'^(reject all|reject optional cookies|reject cookies|decline all|decline optional cookies|only necessary|necessary only|use necessary cookies only|deny all|deny)$', re.I),
    'accept': re.compile(r'^(accept all|accept all cookies|allow all cookies|accept cookies|allow all|accept|i agree|agree)$', re.I),
}
LIMITATIONS = ('Only public pages were loaded. Nothing was submitted and no account was used. Cookie values, storage values and request values were thrown away; only host names and parameter names were kept. '
               'Requests to other companies were recorded, and their posts, images and fonts were blocked. Media and WebSockets were blocked. '
               'Mobile, regional, logged-in and server-side tracking (such as conversion APIs) were not checked.')
# Set CLARITY_STRICT_PROXY=1 to fetch every browser resource through the DNS-pinned Python client instead.
STRICT_PROXY = os.environ.get('CLARITY_STRICT_PROXY') == '1'
STATES = ('before choice', 'reject', 'accept', 'gpc', 'typing')
KNOWN_COOKIES = (('_ga', 'Google Analytics', 'analytics'), ('_gid', 'Google Analytics', 'analytics'), ('_gat', 'Google Analytics', 'analytics'), ('_gcl_', 'Google Ads', 'advertising'),
                 ('_fbp', 'Meta', 'advertising'), ('_fbc', 'Meta', 'advertising'), ('_ttp', 'TikTok', 'advertising'), ('_uet', 'Microsoft Advertising', 'advertising'),
                 ('_clck', 'Microsoft Clarity', 'session replay'), ('_clsk', 'Microsoft Clarity', 'session replay'), ('_hj', 'Hotjar', 'session replay'),
                 ('ajs_', 'Segment', 'analytics'), ('__hs', 'HubSpot', 'marketing'), ('hubspotutk', 'HubSpot', 'marketing'), ('_pin_unauth', 'Pinterest', 'advertising'),
                 ('_scid', 'Snap', 'advertising'), ('li_', 'LinkedIn', 'advertising'), ('_rdt_', 'Reddit', 'advertising'), ('mp_', 'Mixpanel', 'analytics'),
                 ('amplitude_', 'Amplitude', 'analytics'), ('_hp2_', 'Heap', 'analytics'), ('_lo_', 'Lucky Orange', 'session replay'))
HASHED = re.compile(r'(?<![a-f0-9])[a-f0-9]{64}(?![a-f0-9])|[\w.+-]+(?:@|%40)[\w-]+\.[\w.]+', re.I)
PROMISE = re.compile(r"(?:we )?(?:never|do not|don't|will not) (?:sell|share|disclose)[^.]{0,80}|not sold|no third[- ]part(?:y|ies)[^.]{0,60}|only (?:you|your (?:doctor|provider|care team)) (?:can )?see", re.I)


def registrable(host):
    parts = (host or '').lower().split('.')
    if len(parts) >= 3 and parts[-2] in ('co', 'com', 'org', 'gov', 'ac', 'net') and len(parts[-1]) == 2:
        return '.'.join(parts[-3:])
    return '.'.join(parts[-2:])


def same_party(host, first):
    return bool(host) and registrable(host) == registrable(first)


def cookie_company(name):
    for prefix, company, category in KNOWN_COOKIES:
        if name.startswith(prefix):
            return company, category
    return None


def body_keys(post_data, content_type):
    """Parameter names only, never values."""
    if not post_data:
        return []
    try:
        if 'json' in content_type or post_data.lstrip().startswith(('{', '[')):
            value = json.loads(post_data)
            if isinstance(value, list) and value and isinstance(value[0], dict):
                value = value[0]
            return sorted(value.keys())[:30] if isinstance(value, dict) else []
        return sorted(set(k for k, _ in parse_qsl(post_data)))[:30]
    except (ValueError, TypeError):
        return []


def request_meta(request, page_url, page_title, headers):
    p = urlsplit(request.url)
    try:
        post = request.post_data or ''
    except Exception:
        post = ''
    referer = headers.get('referer', '')
    haystack = unquote(request.url + ' ' + post + ' ' + referer)
    page_path = urlsplit(page_url).path
    title = (page_title or '')[:24].lower()
    return {'host': p.hostname or '', 'method': request.method, 'resource_type': request.resource_type,
            'parameter_names': sorted(set(k for k, _ in parse_qsl(p.query)))[:50], 'body_keys': body_keys(post, headers.get('content-type', '')),
            'body_bytes': len(post), 'carries_page_url': bool(page_url in haystack or (page_path not in ('', '/') and page_path in haystack)),
            'carries_title': bool(len(title) >= 8 and title in haystack.lower()), 'referer_has_path': bool(referer and urlsplit(referer).path not in ('', '/')),
            'has_identifier': bool(HASHED.search(haystack))}


def static_references(html, first):
    """Third-party hosts named in the page's own markup."""
    soup = BeautifulSoup(html or '', 'html.parser')
    found = {}
    for tag in soup.find_all(['script', 'img', 'iframe', 'link']):
        value = tag.get('src') or tag.get('href') or ''
        host = urlsplit(value if value.startswith(('http', '//')) else '').hostname if value else None
        if host and not same_party(host, first) and tag.name != 'link':
            found.setdefault(host, tag.name)
    return [{'host': h, 'tag': t} for h, t in sorted(found.items())][:80]


def choose_targets(sources, limit=4):
    pages = [s for s in sources if s.kind == 'website']
    home = pages[:1]
    sensitive = [s for s in pages[1:] if trackers.is_sensitive_page(s.url, s.title)]
    others = [s for s in pages[1:] if s not in sensitive and not re.search(r'privacy|terms|cookie|legal', s.url, re.I)]
    return (home + sensitive + others)[:limit]


async def observe(browser, source, state, hub=None):
    observation = {'source_id': source.id, 'url': source.url, 'title': source.title, 'state': state, 'captured_at': now(), 'status': 'not assessed', 'cookies': [], 'requests': [], 'blocked_requests': 0, 'choice': None, 'has_banner': None, 'has_field': None}
    context = await browser.new_context(service_workers='block', user_agent=USER_AGENT, accept_downloads=False,
                                        extra_http_headers={'Sec-GPC': '1'} if state == 'gpc' else {})
    if state == 'gpc':
        await context.add_init_script('Object.defineProperty(navigator, "globalPrivacyControl", {value: true, configurable: true});')
    rendered = None
    first = urlsplit(source.url).hostname or ''
    phase = {'name': 'load'}
    key = (urlsplit(source.url).path or '/') + '|' + state
    if hub:
        hub.session(key, url=source.url, state=state, action='Opening a fresh browser', status='running')

    last = {'action': 'Opening a fresh browser'}

    async def snap(page, action):
        if not hub:
            return
        last['action'] = action
        try:
            hub.frame(key, await page.screenshot(type='jpeg', quality=50, timeout=3000), url=page.url, state=state, action=action)
        except Exception:
            pass

    async def stream(page):
        # A steady frame feed so the run screen shows the browser as it works.
        # The raw DevTools capture does not wait for fonts or load events, so frames arrive while the page is still loading.
        import base64
        try:
            cdp = await page.context.new_cdp_session(page)
        except Exception:
            cdp = None
        while True:
            await asyncio.sleep(0.6)
            try:
                if cdp:
                    shot = await asyncio.wait_for(cdp.send('Page.captureScreenshot', {'format': 'jpeg', 'quality': 40}), 3)
                    jpeg = base64.b64decode(shot['data'])
                else:
                    jpeg = await page.screenshot(type='jpeg', quality=40, timeout=2000)
                hub.frame(key, jpeg, state=state, action=last['action'], **({'url': page.url} if page.url.startswith('http') else {}))
            except asyncio.CancelledError:
                raise
            except Exception:
                pass
    async with client(max_connections=6) as session:
        seen, byte_count = [0], [0]
        gate = asyncio.Semaphore(6)

        async def route_request(route):
            request = route.request
            seen[0] += 1
            try:
                headers = await request.all_headers()
            except Exception:
                headers = {}
            host = urlsplit(request.url).hostname or ''
            third = bool(host) and not same_party(host, first)
            if third:
                observation['requests'].append({**request_meta(request, source.url, source.title, headers), 'phase': phase['name'], 'delivered': False})
                if hub:
                    info = trackers.classify(host)
                    hub.browser.get(key, {})['requests'] = len(observation['requests'])
                    hub.net({'session': key, 'state': state, 'page': urlsplit(source.url).path or '/', 'host': host, 'company': info[0] if info else '', 'category': info[1] if info else 'unclassified',
                             'method': request.method, 'type': request.resource_type, 'blocked': request.method not in ('GET', 'HEAD') or request.resource_type in ('image', 'font', 'media'), 'typing': phase['name'] == 'typing'})
            try:
                if third and request.method not in ('GET', 'HEAD'):
                    observation['blocked_requests'] += 1
                    await route.abort()  # Recorded above; never sent.
                    return
                await validate_url(request.url)
                if request.method not in ('GET', 'HEAD') or request.resource_type == 'media' or (third and request.resource_type in ('image', 'font')) or seen[0] > 250 or byte_count[0] > 40_000_000:
                    observation['blocked_requests'] += 1
                    await route.abort()
                    return
                if request.is_navigation_request() and request.frame == request.frame.page.main_frame and urlsplit(request.url).hostname != first:
                    raise CrawlError('Off-domain main-frame navigation was not authorized.')
                if not STRICT_PROXY:
                    # The address was checked above; Chromium fetches it directly. Proxying every resource
                    # through Python made slow or throttling sites time out and never draw.
                    await route.continue_()
                    if third and observation['requests']:
                        for r in reversed(observation['requests']):
                            if r['host'] == host:
                                r['delivered'] = True
                                break
                    return
                forward = {k: v for k, v in headers.items() if k.lower() not in ('host', 'connection', 'content-length', 'accept-encoding')}
                async with gate:
                    response = await session.send(httpx.Request(request.method, request.url, headers=forward), stream=True)
                    try:
                        body = bytearray()
                        async for piece in response.aiter_bytes():
                            body.extend(piece)
                            byte_count[0] += len(piece)
                            if len(body) > MAX_BYTES or byte_count[0] > 40_000_000:
                                raise CrawlError('Browser resource exceeded capture limit.')
                        if response.is_redirect:
                            from urllib.parse import urljoin
                            await validate_url(urljoin(request.url, response.headers.get('location', '')))
                        response_headers = {k: v for k, v in response.headers.items() if k.lower() not in ('content-encoding', 'content-length', 'transfer-encoding', 'set-cookie')}
                        cookies = response.headers.get_list('set-cookie')
                        if cookies:
                            response_headers['set-cookie'] = '\n'.join(cookies)
                        await route.fulfill(status=response.status_code, headers=response_headers, body=bytes(body))
                        if third and observation['requests']:
                            for r in reversed(observation['requests']):
                                if r['host'] == host:
                                    r['delivered'] = True
                                    break
                    finally:
                        await response.aclose()
            except Exception as exc:
                if os.environ.get('CLARITY_DEBUG'):
                    print('route failed', request.url[:90], repr(exc)[:200])
                observation['blocked_requests'] += 1
                try:
                    await route.abort()
                except Exception:
                    pass

        async def block_socket(socket):
            await socket.close()

        await context.route('**/*', route_request)
        await context.route_web_socket('**/*', block_socket)
        page = await context.new_page()
        page.on('dialog', lambda dialog: asyncio.create_task(dialog.dismiss()))
        feed = asyncio.create_task(stream(page)) if hub else None
        try:
            last['action'] = 'Loading ' + (urlsplit(source.url).path or '/')
            if hub:
                hub.session(key, action=last['action'])
            # Slow sites still count: once the page has started, keep watching even if it never finishes loading.
            await page.goto(source.url, wait_until='commit', timeout=25000)
            last['action'] = 'Page is drawing'
            try:
                await page.wait_for_load_state('domcontentloaded', timeout=20000)
            except Exception:
                last['action'] = 'Page is slow, still watching its requests'
            await page.wait_for_timeout(1800)
            await snap(page, 'Page loaded' + (' with a Global Privacy Control signal' if state == 'gpc' else ''))
            containers = page.locator('[role=dialog], [id*=cookie i], [class*=cookie i], [id*=consent i], [class*=consent i], [id*=onetrust i]')
            if state in ('reject', 'accept'):
                # Consent controls only, inside cookie or consent containers. Never other buttons.
                buttons = containers.get_by_role('button', name=CHOICES[state])
                observation['has_banner'] = await buttons.count() > 0
                if not observation['has_banner']:
                    observation['status'] = 'not assessed: no unambiguous consent control found'
                    return observation, None
                observation['choice'] = ((await buttons.first.text_content()) or state).strip()[:40]
                if hub:
                    try:
                        await buttons.first.evaluate("e => { e.style.outline = '4px solid #ff5c4d'; e.style.outlineOffset = '2px'; }")
                    except Exception:
                        pass
                    await snap(page, f'Clicking "{observation["choice"]}"')
                await buttons.first.click(timeout=3000)
                await page.wait_for_timeout(1800)
                await snap(page, f'After clicking "{observation["choice"]}"')
            if state == 'typing':
                field = page.locator('input[type=text]:visible,input[type=email]:visible,input[type=tel]:visible,input:not([type]):visible,textarea:visible')
                observation['has_field'] = await field.count() > 0
                if not observation['has_field']:
                    observation['status'] = 'not assessed: no text field on this page'
                    return observation, None
                phase['name'] = 'typing'
                target = field.first
                kind = (await target.get_attribute('type') or 'text').lower()
                await target.click(timeout=3000)
                await target.press_sequentially('test@example.invalid' if kind == 'email' else 'Test Person', delay=40)  # Never submitted.
                if hub:
                    try:
                        await target.evaluate("e => { e.style.outline = '4px solid #ff5c4d'; }")
                    except Exception:
                        pass
                    await snap(page, 'Typed fictional text into a field (not submitted)')
                await page.wait_for_timeout(2000)
            if state != 'typing':
                for step in range(3):
                    await page.mouse.wheel(0, 900)
                    await page.wait_for_timeout(450)
                    await snap(page, f'Scrolling, step {step + 1} of 3')
            cookies = await context.cookies()
            observation['cookies'] = [{k: c.get(k) for k in ('name', 'domain', 'expires', 'secure', 'sameSite')} for c in cookies]
            if state == 'before choice':
                html = await page.content()
                rendered = extract_html(html, source.url)
                rendered.id = source.id + '-rendered'
                for block in rendered.blocks:
                    block['source_id'] = rendered.id
                rendered.title = source.title + ' (rendered)'
                rendered.method = 'Playwright Chromium + DOM blocks'
            observation['status'] = 'observed'
        except Exception:
            observation['status'] = 'not assessed: navigation or interaction failed'
        finally:
            if feed:
                feed.cancel()
            await context.close()
            if hub:
                hub.session(key, status='done' if observation['status'] == 'observed' else 'skipped', action=observation['status'].replace('not assessed: ', 'Skipped: ').capitalize() if observation['status'] != 'observed' else 'Done', cookies=len(observation['cookies']))
    return observation, rendered


def summarize(observations, sources, disclosure_urls=None):
    """Group observations by recipient company and compare with the captured notices."""
    selected_urls = set(disclosure_urls) if disclosure_urls is not None else None
    notices = [s for s in sources if s.kind != 'technical' and (s.url in selected_urls if selected_urls is not None else re.search(r'privacy|cookie|tracking', s.url + ' ' + s.title, re.I))]
    notice_text = [(s, s.text) for s in notices]
    promises = []
    for s, t in notice_text:
        m = PROMISE.search(t)
        if m:
            promises.append({'source_id': s.id, 'source_url': s.url, 'quote': t[max(0, m.start() - 40):m.end() + 60].strip()})
    pages = {}
    recipients = {}
    for o in observations:
        if o['status'] != 'observed':
            continue
        first = urlsplit(o['url']).hostname or ''
        sensitive = trackers.is_sensitive_page(o['url'], o.get('title', ''))
        pages.setdefault(o['url'], {'url': o['url'], 'title': o.get('title', ''), 'sensitive': sensitive, 'states': []})['states'].append(o['state'])

        def entry(company, category, names, host):
            r = recipients.setdefault(company, {'company': company, 'category': category, 'names': list(names), 'hosts': [], 'cookies': [], 'pages': [], 'states': {}, 'methods': [], 'parameter_names': [],
                                                'carries_page_url': False, 'carries_title': False, 'referer_has_path': False, 'has_identifier': False, 'post_observed': False, 'typing_traffic': False, 'sensitive_pages': [], 'static_only': False})
            if host and host not in r['hosts']:
                r['hosts'].append(host)
            return r
        for req in o['requests']:
            if o['state'] == 'typing' and req.get('phase') != 'typing':
                continue  # Page-load traffic is already counted under the other states.
            info = trackers.classify(req['host'])
            company, category, names = info if info else (req['host'], 'unclassified', ())
            r = entry(company, category, names, req['host'])
            slot = r['states'].setdefault(o['state'], {'requests': 0, 'pages': []})
            slot['requests'] += 1
            if o['url'] not in slot['pages']:
                slot['pages'].append(o['url'])
            if o['url'] not in r['pages']:
                r['pages'].append(o['url'])
            if sensitive and o['url'] not in r['sensitive_pages']:
                r['sensitive_pages'].append(o['url'])
            for key in ('carries_page_url', 'carries_title', 'referer_has_path', 'has_identifier'):
                r[key] = r[key] or req[key]
            if req['method'] not in ('GET', 'HEAD') or req['resource_type'] in ('ping', 'beacon'):
                r['post_observed'] = True
            if req.get('phase') == 'typing':
                r['typing_traffic'] = True
            for k in req['parameter_names'] + req['body_keys']:
                if k not in r['parameter_names'] and len(r['parameter_names']) < 40:
                    r['parameter_names'].append(k)
            if req['method'] not in r['methods']:
                r['methods'].append(req['method'])
        for c in ([] if o['state'] == 'typing' else o['cookies']):
            known = cookie_company(c['name'])
            info = trackers.classify((c.get('domain') or '').lstrip('.'))
            company, category = (known or (info[0], info[1]) if (known or info) else (None, None))
            if not company:
                continue
            r = entry(company, category, (info[2] if info else ()), None)
            if c['name'] not in r['cookies']:
                r['cookies'].append(c['name'])
            slot = r['states'].setdefault(o['state'], {'requests': 0, 'pages': []})
            if o['url'] not in slot['pages']:
                slot['pages'].append(o['url'])
            if o['url'] not in r['pages']:
                r['pages'].append(o['url'])
            if sensitive and o['url'] not in r['sensitive_pages']:
                r['sensitive_pages'].append(o['url'])
    for r in recipients.values():
        names = tuple(dict.fromkeys([r['company'].lower(), *r['names'], *[h for h in r['hosts']]]))
        quote, found = None, None
        for s, t in notice_text:
            quote = trackers.mentioned(names, t)
            if quote:
                found = s
                break
        r['disclosure'] = {'status': 'named' if quote else ('not named' if notices else 'no notice captured'), 'quote': quote, 'source_id': found.id if found else None, 'source_url': found.url if found else None}
        r['evidence_level'] = 3 if (r['parameter_names'] or r['post_observed']) else 2
    return {'pages': list(pages.values()), 'recipients': sorted(recipients.values(), key=lambda r: (r['category'] == 'unclassified', r['category'], r['company'])), 'promises': promises,
            'notices': [{'source_id': s.id, 'url': s.url, 'title': s.title} for s in notices]}


def technical_source(page_url, title, lines, captured_at):
    body = '\n'.join(lines)
    return Source(id='runtime-' + hashlib.sha256(page_url.encode()).hexdigest()[:24], url=page_url, title='Browser observation: ' + (title or page_url)[:80], text=body,
                  extracted_at=captured_at, method='Playwright Chromium, host names and parameter names only', content_length=len(body), kind='technical')


def line_for(r, state):
    slot = r['states'].get(state, {})
    return f"{r['company']} ({r['category']}) {state}: {slot.get('requests', 0)} request(s) to {', '.join(r['hosts'][:3]) or 'cookie only'}" + (f"; cookies {', '.join(r['cookies'][:4])}" if r['cookies'] else '') + (f"; parameters {', '.join(r['parameter_names'][:8])}" if r['parameter_names'] else '')


def build_findings(summary, sources_by_page, captured_at):
    """One finding per recipient, with the strongest observation as its quote."""
    findings, technical = [], {}
    promise = summary['promises'][0] if summary['promises'] else None
    for r in summary['recipients']:
        if r['category'] in ('functional', 'consent', 'unclassified'):
            continue  # Unclassified hosts stay in the Tracking table and do not become findings.
        sensitive_cat = r['category'] in trackers.SENSITIVE_CATEGORIES
        before = [s for s in ('before choice', 'reject') if s in r['states']]
        gpc = 'gpc' in r['states']
        undisclosed = r['disclosure']['status'] in ('not named',)
        on_health = bool(r['sensitive_pages'])
        ids = ['TR-01']
        if on_health:
            ids.append('TR-02')
        if r['parameter_names'] or r['post_observed']:
            ids.append('TR-03')
        if r['carries_page_url'] or r['carries_title'] or r['referer_has_path']:
            ids.append('TR-04')
        if r['has_identifier']:
            ids.append('TR-05')
        if before and sensitive_cat:
            ids.append('TR-06')
        if gpc and sensitive_cat:
            ids.append('TR-08')
        if r['typing_traffic'] and r['category'] in ('session replay', 'advertising'):
            ids.append('TR-09')
        if undisclosed or (promise and sensitive_cat):
            ids.append('TR-11')
        # Appendix C: High when a sensitive transmission sits beside a conflicting promise or missing disclosure.
        if sensitive_cat and on_health and (undisclosed or promise) and r['evidence_level'] >= 3:
            severity, outcome = 'High', 'Potential red flag'
        elif sensitive_cat and (before or gpc) and undisclosed:
            severity, outcome = 'Moderate', 'Potential red flag'
        elif undisclosed and r['category'] != 'unclassified':
            severity, outcome = 'Moderate', 'Information needed'
        else:
            severity, outcome = 'Informational', 'Information needed'
        # Line used as the quote, taken from the observation that best supports the concern.
        page = (r['sensitive_pages'] or r['pages'])[0]
        order = ['typing', 'reject', 'before choice', 'gpc', 'accept']
        state = next((s for s in order if s in r['states'] and page in r['states'][s]['pages']), next(iter(r['states']), 'before choice'))
        title = next((p['title'] for p in summary['pages'] if p['url'] == page), '')
        lines = technical.setdefault(page, {'title': title, 'lines': []})['lines']
        quote = line_for(r, state)
        if quote not in lines:
            lines.append(quote)
        states = [s for s in order if s in r['states']]
        parts = [f"{r['company']} ({r['category']}) was contacted on {len(r['pages'])} page(s) in these browser states: {', '.join(states)}."]
        if on_health:
            parts.append('One of these pages looks health related from its address or title.')
        if r['carries_page_url'] or r['carries_title']:
            parts.append('Requests to this company carried the page address or title.')
        if r['has_identifier']:
            parts.append('A request carried what looks like an email or a hashed identifier.')
        if r['typing_traffic']:
            parts.append('Requests were sent while fictional text was typed into a field.')
        if gpc:
            parts.append('It was also contacted when a Global Privacy Control signal was sent.')
        parts.append({'named': 'The captured notice names it.', 'not named': 'The captured notice has no mention of it.', 'no notice captured': 'No privacy notice was captured, so the notice was not compared.'}[r['disclosure']['status']])
        if promise and sensitive_cat:
            parts.append('The notice also makes a sharing promise.')
        findings.append(Finding(
            id='track-' + hashlib.sha256(r['company'].encode()).hexdigest()[:20], title=f"{r['company']} contacted from the site", severity=severity, category='Cookies, Tracking, Session Replay & Interception',
            agent_id='TR', inventory_ids=ids, evidence_type='WT', outcome=outcome, evidence_level=r['evidence_level'], source_id='', source_url=page, source_kind='technical', quote=quote,
            explanation=' '.join(parts), attorney_reason='Compare the observed contact with the notice, the vendor list, the consent flow and the applicable law.',
            questions=['What data does this company receive, and under what contract or role?', 'What consent or authorization covers it in each browser state?', 'Does the notice and any sharing promise match this contact?'],
            next_step='Ask privacy counsel and the client for the vendor list, the tag configuration and the consent records for this company.',
            issue_type='Potential issue' if outcome == 'Potential red flag' else 'Missing information', confidence=0, confidence_label='Observed contact (evidence level %d of 5); purpose and legal effect unverified' % r['evidence_level'],
            legal_authority='Law not checked yet.', evidence_group=hashlib.sha256(r['company'].encode()).hexdigest()[:20],
            occurrences=[{'source_id': '', 'source_url': p, 'quote': line_for(r, next((s for s in order if s in r['states'] and p in r['states'][s]['pages']), state))} for p in r['pages'][:6]],
            detail={'recipient': r['company'], 'states': states}))
    sources = [technical_source(p, v['title'], v['lines'], captured_at) for p, v in technical.items()]
    by_page = {s.url: s for s in sources}
    for f in findings:
        s = by_page.get(f.source_url)
        if s:
            f.source_id = s.id
            for o in f.occurrences:
                o['source_id'] = by_page[o['source_url']].id if o['source_url'] in by_page else s.id
                o['quote'] = f.quote if o['source_url'] not in by_page or o['quote'] not in by_page[o['source_url']].text else o['quote']
    findings = [f for f in findings if f.source_id]
    return findings, sources


async def inspect(sources, progress, on_rendered=None, hub=None, disclosure_urls=None):
    result = {'status': 'running', 'observations': [], 'warnings': [], 'limitations': LIMITATIONS, 'pages_tested': 0, 'states_tested': 0, 'tracking': None}
    try:
        from playwright.async_api import async_playwright
    except ImportError:
        return {**result, 'status': 'not assessed', 'warnings': ['Browser inspection is unavailable. Install Python Playwright and Chromium.']}, [], []
    targets = choose_targets(sources)
    skipped = []
    try:
        async with async_playwright() as playwright:
            browser = await playwright.chromium.launch(headless=True, args=['--disable-quic', '--force-webrtc-ip-handling-policy=disable_non_proxied_udp'])
            try:
                gate = asyncio.Semaphore(3)
                done = [0]
                jobs = [(s, state) for i, s in enumerate(targets) for state in STATES if state != 'accept' or i == 0]

                async def run(source, state):
                    async with gate:
                        observation, rendered = await observe(browser, source, state, hub)
                        done[0] += 1
                        await progress(f'Browser check {done[0]} of {len(jobs)}')
                        return observation, rendered
                outcomes = await asyncio.gather(*[run(s, st) for s, st in jobs], return_exceptions=True)
                for (source, state), outcome in zip(jobs, outcomes):
                    if isinstance(outcome, Exception):
                        skipped.append(f'{source.url} {state}: failed')
                        continue
                    observation, rendered = outcome
                    observation['static'] = static_references(source.html, urlsplit(source.url).hostname or '') if state == 'before choice' else []
                    result['observations'].append(observation)
                    if observation['status'] == 'observed':
                        result['states_tested'] += 1
                    else:
                        skipped.append(f"{source.url} {state}: {observation['status']}")
                    if state == 'before choice' and rendered and on_rendered:
                        await on_rendered(rendered)
            finally:
                await browser.close()
        result['pages_tested'] = len(targets)
    except Exception:
        result['warnings'].append('Browser inspection could not finish. Pages and states that did not run are not assessed.')
    summary = summarize(result['observations'], sources, disclosure_urls)
    # Static references that never produced a request: level 1 only.
    seen_hosts = {h for r in summary['recipients'] for h in r['hosts']}
    static = {}
    for o in result['observations']:
        for ref in o.get('static', []):
            if ref['host'] not in seen_hosts:
                info = trackers.classify(ref['host'])
                static.setdefault(info[0] if info else ref['host'], {'company': info[0] if info else ref['host'], 'category': info[1] if info else 'unclassified', 'host': ref['host'], 'tag': ref['tag'], 'url': o['url']})
    summary['static_only'] = [v for v in static.values() if v['category'] not in ('functional', 'consent', 'embed')]
    summary['not_assessed'] = skipped[:40]
    summary['states_tested'] = result['states_tested']
    findings, technical = build_findings(summary, {s.url: s for s in sources}, now())
    result['tracking'] = summary
    result['status'] = 'partial' if skipped or result['warnings'] else 'completed'
    if skipped:
        result['warnings'].append(f'{len(skipped)} page and state combinations were not assessed (no banner, no form field, or a load failure).')
    return result, technical, findings
