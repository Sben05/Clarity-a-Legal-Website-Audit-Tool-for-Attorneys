"""Persistent local request counts and provider quota snapshots, never invented limits."""
import hashlib
import json
import logging
import re
import time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from . import storage
from .config import setting
from .credentials import resolve as gemini_key

KEYS = {'gemini': 'GEMINI_API_KEY', 'groq': 'GROQ_API_KEY', 'nvidia': 'NVIDIA_API_KEY'}


def scope(provider, key=None):
    value = key if key is not None else gemini_key() if provider == 'gemini' else setting(KEYS.get(provider, 'UNUSED_API_KEY'))
    return hashlib.sha256(value.encode()).hexdigest()


def connection():
    conn = storage.db()
    conn.executescript('''
        CREATE TABLE IF NOT EXISTS usage_requests (
          id INTEGER PRIMARY KEY, provider TEXT, scope TEXT, model TEXT, at REAL, headers TEXT);
        CREATE INDEX IF NOT EXISTS usage_lookup ON usage_requests(provider,scope,model,at);
        CREATE TABLE IF NOT EXISTS usage_limits (
          provider TEXT, scope TEXT, model TEXT, daily INTEGER,
          PRIMARY KEY(provider,scope,model));
    ''')
    return conn


def window(provider, at):
    if provider == 'gemini':
        day = datetime.fromtimestamp(at, ZoneInfo('America/Los_Angeles')).replace(hour=0, minute=0, second=0, microsecond=0)
        return day.timestamp(), (day + timedelta(days=1)).timestamp()
    return at - 86400, None


def duration(value):
    parts = re.findall(r'(\d+(?:\.\d+)?)(ms|d|h|m|s)', value or '')
    if not parts or ''.join(n + u for n, u in parts) != value: return None
    return sum(float(n) * {'ms': .001, 's': 1, 'm': 60, 'h': 3600, 'd': 86400}[u] for n, u in parts)


async def request_hook(request):
    # Only generation POSTs count; catalog/discovery requests never consume this counter.
    if request.method != 'POST': return
    host = request.url.host
    provider = {'generativelanguage.googleapis.com': 'gemini', 'api.groq.com': 'groq', 'integrate.api.nvidia.com': 'nvidia'}.get(host)
    if not provider: return
    try:
        raw = await request.aread()
        model = request.url.path.split('/models/', 1)[1].split(':', 1)[0] if provider == 'gemini' else json.loads(raw).get('model', '')
        key = request.headers.get('x-goog-api-key', '') if provider == 'gemini' else request.headers.get('authorization', '').removeprefix('Bearer ')
        if not model: return
        with connection() as conn:
            cursor = conn.execute('INSERT INTO usage_requests(provider,scope,model,at,headers) VALUES (?,?,?,?,?)', (provider, scope(provider, key), model, time.time(), '{}'))
            request.extensions['clarity_usage_id'] = cursor.lastrowid
    except Exception:
        logging.getLogger(__name__).exception('Could not record local usage')


async def response_hook(response):
    identifier = response.request.extensions.get('clarity_usage_id')
    if identifier is None: return
    try:
        headers = {k: v for k, v in response.headers.items() if k.startswith('x-ratelimit-')}
        # The snapshot timestamp is when the response arrives, not when it was sent.
        headers['_observed_at'] = time.time()
        with connection() as conn:
            conn.execute('UPDATE usage_requests SET headers=? WHERE id=?', (json.dumps(headers), identifier))
    except Exception:
        logging.getLogger(__name__).exception('Could not record quota headers')


def save_limit(provider, model, daily):
    with connection() as conn:
        conn.execute('INSERT OR REPLACE INTO usage_limits VALUES (?,?,?,?)', (provider, scope(provider), model, daily))


def snapshot(provider, models=()):
    at = time.time()
    start, reset = window(provider, at)
    account = scope(provider)
    with connection() as conn:
        rows = conn.execute('SELECT model,COUNT(*) AS used FROM usage_requests WHERE provider=? AND scope=? AND at>=? GROUP BY model', (provider, account, start)).fetchall()
        limits = conn.execute('SELECT model,daily FROM usage_limits WHERE provider=? AND scope=?', (provider, account)).fetchall()
        # Only retain recent raw counters; limits persist.
        conn.execute('DELETE FROM usage_requests WHERE at<?', (at - 7 * 86400,))
        counts = {r['model']: r['used'] for r in rows}
        caps = {r['model']: r['daily'] for r in limits}
        result = []
        for model in sorted(set(models) | counts.keys() | caps.keys()):
            used, cap = counts.get(model, 0), caps.get(model)
            item = dict(model=model, used=used, daily_limit=cap, remaining=max(0, cap-used) if cap is not None else None,
                        source='estimate' if cap is not None else 'unknown', resets_at=reset, reported_at=None, tokens_remaining=None, tokens_reset_at=None)
            if provider == 'groq':
                row = conn.execute("SELECT headers FROM usage_requests WHERE provider=? AND scope=? AND model=? AND headers!='{}' ORDER BY id DESC LIMIT 1", (provider, account, model)).fetchone()
                headers = json.loads(row['headers']) if row else {}
                observed = headers.get('_observed_at', 0)
                for unit, target, reset_key in [('requests', 'remaining', 'resets_at'), ('tokens', 'tokens_remaining', 'tokens_reset_at')]:
                    seconds = duration(headers.get('x-ratelimit-reset-' + unit))
                    value = headers.get('x-ratelimit-remaining-' + unit, '')
                    if seconds is not None and str(value).isdigit() and observed + seconds > at:
                        item[target] = int(value)
                        item[reset_key] = observed + seconds
                        item['reported_at'] = observed
                        if unit == 'requests': item['source'] = 'provider'
            result.append(item)
    return dict(provider=provider, models=result, window='Pacific day' if provider == 'gemini' else 'last 24 hours', updated_at=at)
