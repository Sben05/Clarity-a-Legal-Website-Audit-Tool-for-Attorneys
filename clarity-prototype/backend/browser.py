"""Page screenshots for the page picker.

One shared headless Chromium. Every request is checked with validate_url and
fetched through the DNS-pinned client, the same as the crawler. Scripts and
calls to other companies are blocked so a preview never fires a tracker; their
stylesheets, images and fonts load so the page looks right.
"""
import asyncio
from collections import OrderedDict
from urllib.parse import urljoin, urlsplit

import httpx

from .cookies import same_party
from .crawler import MAX_BYTES, USER_AGENT, client, validate_url

_state = {'playwright': None, 'browser': None, 'lock': None}
_cache = OrderedDict()
_gate = asyncio.Semaphore(4)


async def browser():
    if _state['lock'] is None:
        _state['lock'] = asyncio.Lock()
    async with _state['lock']:
        if _state['browser'] is None or not _state['browser'].is_connected():
            from playwright.async_api import async_playwright
            _state['playwright'] = await async_playwright().start()
            _state['browser'] = await _state['playwright'].chromium.launch(headless=True, args=['--disable-quic', '--force-webrtc-ip-handling-policy=disable_non_proxied_udp'])
        return _state['browser']


async def shutdown():
    if _state['browser']:
        await _state['browser'].close()
    if _state['playwright']:
        await _state['playwright'].stop()
    _state.update(playwright=None, browser=None)


_pending = {}


async def screenshot(url, width=1280, height=860):
    url = await validate_url(url)
    if url in _cache:
        _cache.move_to_end(url)
        return _cache[url]
    if url not in _pending:
        _pending[url] = asyncio.ensure_future(_shoot(url, width, height))
        _pending[url].add_done_callback(lambda _f, u=url: _pending.pop(u, None))
    return await asyncio.shield(_pending[url])


async def _shoot(url, width, height):
    first = urlsplit(url).hostname or ''
    async with _gate:
        b = await browser()
        context = await b.new_context(viewport={'width': width, 'height': height}, service_workers='block', user_agent=USER_AGENT, accept_downloads=False)
        total = [0]
        async with client(max_connections=6) as session:
            async def route(r):
                request = r.request
                try:
                    host = urlsplit(request.url).hostname or ''
                    third = not same_party(host, first)
                    if request.method != 'GET' or (third and request.resource_type not in ('stylesheet', 'image', 'font')) or request.resource_type == 'media' or total[0] > 25_000_000:
                        await r.abort()
                        return
                    await validate_url(request.url)
                    if request.is_navigation_request() and request.frame == request.frame.page.main_frame and third:
                        await r.abort()
                        return
                    headers = {k: v for k, v in (await request.all_headers()).items() if k.lower() not in ('host', 'connection', 'content-length', 'accept-encoding', 'cookie')}
                    response = await session.send(httpx.Request('GET', request.url, headers=headers), stream=True)
                    try:
                        body = bytearray()
                        async for piece in response.aiter_bytes():
                            body.extend(piece)
                            total[0] += len(piece)
                            if len(body) > MAX_BYTES:
                                raise ValueError('too large')
                        if response.is_redirect:
                            await validate_url(urljoin(request.url, response.headers.get('location', '')))
                        keep = {k: v for k, v in response.headers.items() if k.lower() not in ('content-encoding', 'content-length', 'transfer-encoding', 'set-cookie')}
                        await r.fulfill(status=response.status_code, headers=keep, body=bytes(body))
                    finally:
                        await response.aclose()
                except Exception:
                    try:
                        await r.abort()
                    except Exception:
                        pass
            await context.route('**/*', route)
            await context.route_web_socket('**/*', lambda ws: ws.close())
            page = await context.new_page()
            page.on('dialog', lambda d: asyncio.create_task(d.dismiss()))
            try:
                try:
                    await page.goto(url, wait_until='domcontentloaded', timeout=9000)
                except Exception:
                    pass  # A slow page still gets a picture of whatever has drawn.
                try:
                    await page.wait_for_load_state('load', timeout=2500)
                except Exception:
                    pass
                await page.wait_for_timeout(350)
                image = await page.screenshot(type='jpeg', quality=55)
            finally:
                await context.close()
    _cache[url] = image
    while len(_cache) > 80:
        _cache.popitem(last=False)
    return image
