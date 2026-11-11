import asyncio

import httpx
from fastapi.testclient import TestClient

from backend import httptrace, usage
from backend.app import app


def test_usage_counts_retries_and_groq_headers_without_trace(tmp_path, monkeypatch):
    monkeypatch.setenv('CLARITY_DATA_DIR', str(tmp_path))
    monkeypatch.setenv('GROQ_API_KEY', 'usage-test-key')
    async def run():
        responses = iter([200, 429, 200])
        async with httpx.AsyncClient(transport=httpx.MockTransport(lambda request: httpx.Response(next(responses), headers={
            'x-ratelimit-remaining-requests': '98', 'x-ratelimit-reset-requests': '23h59m',
            'x-ratelimit-remaining-tokens': '4000', 'x-ratelimit-reset-tokens': '59.5s',
        }, json={})), event_hooks=httptrace.hooks()) as client:
            await client.get('https://api.groq.com/openai/v1/models')
            for _ in range(2):
                await client.post('https://api.groq.com/openai/v1/chat/completions', headers={'Authorization': 'Bearer usage-test-key'}, json={'model': 'test-model'})
    asyncio.run(run())
    row = usage.snapshot('groq')['models'][0]
    assert row['used'] == 2
    assert row['source'] == 'provider' and row['remaining'] == 98
    assert row['tokens_remaining'] == 4000
    assert 'usage-test-key' not in (tmp_path / 'clarity.sqlite3').read_bytes().decode(errors='ignore')
    monkeypatch.setenv('GROQ_API_KEY', 'different-key')
    assert usage.snapshot('groq')['models'] == []


def test_gemini_estimates_and_pacific_reset(tmp_path, monkeypatch):
    monkeypatch.setenv('CLARITY_DATA_DIR', str(tmp_path))
    monkeypatch.setenv('GEMINI_API_KEY', 'test-key')
    # DST change day is 25 hours; midnight must follow the Pacific calendar.
    from datetime import datetime
    from zoneinfo import ZoneInfo
    at = datetime(2026, 11, 1, 12, tzinfo=ZoneInfo('America/Los_Angeles')).timestamp()
    monkeypatch.setattr(usage.time, 'time', lambda: at)
    start, end = usage.window('gemini', at)
    assert end - start == 25 * 3600
    usage.save_limit('gemini', 'flash', 10)
    with usage.connection() as conn:
        for timestamp in [start - 1, start + 1, at]:
            conn.execute('INSERT INTO usage_requests(provider,scope,model,at,headers) VALUES (?,?,?,?,?)', ('gemini', usage.scope('gemini'), 'flash', timestamp, '{}'))
    row = usage.snapshot('gemini', ['flash', 'pro'])['models'][0]
    assert row['model'] == 'flash' and row['used'] == 2
    assert row['remaining'] == 8 and row['source'] == 'estimate'
    assert usage.snapshot('gemini', ['pro'])['models'][1]['remaining'] is None
    monkeypatch.setattr(usage.time, 'time', lambda: end + 1)
    assert usage.snapshot('gemini')['models'][0]['remaining'] == 10


def test_expired_headers_unknown_and_api_validation(tmp_path, monkeypatch):
    monkeypatch.setenv('CLARITY_DATA_DIR', str(tmp_path))
    import json
    with usage.connection() as conn:
        conn.execute('INSERT INTO usage_requests(provider,scope,model,at,headers) VALUES (?,?,?,?,?)', ('groq', usage.scope('groq'), 'x', usage.time.time(), json.dumps({'_observed_at': 1, 'x-ratelimit-remaining-requests': '100', 'x-ratelimit-reset-requests': '1h'})))
    assert usage.snapshot('groq')['models'][0]['remaining'] is None
    with TestClient(app) as client:
        assert client.get('/api/usage?provider=invalid').status_code == 422
        assert client.post('/api/usage/gemini/limit', json={'model': 'flash', 'daily_limit': -1}).status_code == 422
        assert client.post('/api/usage/gemini/limit', json={'model': 'flash', 'daily_limit': 20}).json()['models'][0]['remaining'] == 20
        assert client.post('/api/usage/gemini/limit', json={'model': 'flash', 'daily_limit': None}).json()['models'][0]['remaining'] is None
