import asyncio
import json
import stat

from fastapi.testclient import TestClient
from backend import credentials, usage
from backend.app import app


def test_saved_credentials_hidden_and_private(tmp_path, monkeypatch):
    monkeypatch.setenv('CLARITY_DATA_DIR', str(tmp_path))
    monkeypatch.setenv('GEMINI_API_KEY', 'original-secret-key')
    with TestClient(app) as client:
        response = client.post('/api/keys/gemini', json={'name': 'Demo', 'key': 'demo-private-key-123456789'})
        assert response.status_code == 201
        identifier = response.json()['added']
        assert 'demo-private' not in response.text
        assert 'original-secret' not in client.get('/api/keys/gemini').text
        with credentials.selected(identifier):
            assert credentials.resolve() == 'demo-private-key-123456789'
        assert credentials.resolve() == 'original-secret-key'
        assert stat.S_IMODE((tmp_path / 'gemini-keys.json').stat().st_mode) == 0o600
        assert client.get('/api/models?provider=gemini&key_id=missing').status_code == 422
        assert client.get('/api/usage?provider=gemini&key_id=missing').status_code == 422
        assert client.post('/api/keys/gemini', json={'name': ' ', 'key': 'demo-private-key-123456789'}).status_code == 422


def test_context_isolated_and_usage_limits_key_scoped(tmp_path, monkeypatch):
    monkeypatch.setenv('CLARITY_DATA_DIR', str(tmp_path))
    monkeypatch.setenv('GEMINI_API_KEY', 'default-key')
    identifier = credentials.add('Demo', 'second-private-key')
    async def call(key_id):
        with credentials.selected(key_id):
            await asyncio.sleep(0)
            return credentials.resolve()
    async def run():
        assert await asyncio.gather(call('default'), call(identifier)) == ['default-key', 'second-private-key']
    asyncio.run(run())
    with credentials.selected(identifier):
        usage.save_limit('gemini', 'flash', 100)
        assert usage.snapshot('gemini')['models'][0]['daily_limit'] == 100
    assert usage.snapshot('gemini')['models'] == []


def test_review_worker_binds_saved_selection(tmp_path, monkeypatch):
    monkeypatch.setenv('CLARITY_DATA_DIR', str(tmp_path))
    from backend import storage
    import importlib
    module = importlib.import_module('backend.app')
    identifier = credentials.add('Demo', 'demo-worker-key')
    storage.save_review({'id': 'key-review', 'request': {'gemini_key_id': identifier}})
    seen = []
    async def job(review_id, hub): seen.append(credentials.resolve())
    monkeypatch.setattr(module, 'review_job', job)
    asyncio.run(module.run_review('key-review'))
    assert seen == ['demo-worker-key']
