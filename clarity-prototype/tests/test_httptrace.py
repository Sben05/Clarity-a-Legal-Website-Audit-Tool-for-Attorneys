import asyncio
import gzip
import importlib
import json

import httpx
from fastapi.testclient import TestClient

from backend import analysis, httptrace, live, storage
from backend.schemas import ClaimsOutput, ReviewRequest
from backend.app import app, sample_sources


class Chunks(httpx.AsyncByteStream):
    def __init__(self, chunks): self.chunks = chunks
    async def __aiter__(self):
        for chunk in self.chunks: yield chunk


def test_http_capture_is_actual_decoded_request_response_with_credentials_redacted():
    async def run():
        capture = httptrace.Capture()
        payload = json.dumps({'result': 'accepted', 'echo': 'test-secret-token'}).encode()
        def handler(request):
            assert json.loads(request.content) == {'messages': [{'content': 'Actual prompt'}]}
            return httpx.Response(200, headers={'content-encoding': 'gzip', 'content-type': 'application/json'}, stream=Chunks([gzip.compress(payload)]))
        token = httptrace.CURRENT.set(capture)
        try:
            async with httpx.AsyncClient(transport=httpx.MockTransport(handler), event_hooks=httptrace.hooks()) as client:
                response = await client.post('https://provider.example/generate?key=test-query-secret', headers={'Authorization': 'Bearer test-secret-token'}, json={'messages': [{'content': 'Actual prompt'}]})
                assert response.json()['result'] == 'accepted'
        finally: httptrace.CURRENT.reset(token)
        recorded = json.dumps(capture.record)
        assert 'test-secret-token' not in recorded and 'test-query-secret' not in recorded
        attempt = capture.record['attempts'][0]
        assert attempt['request']['headers']['authorization'] == '[REDACTED]'
        assert json.loads(attempt['request']['body'])['messages'][0]['content'] == 'Actual prompt'
        assert json.loads(attempt['response']['body'])['result'] == 'accepted'
        assert attempt['response']['complete'] is True and attempt['response']['status_code'] == 200
        assert attempt['response']['bytes_received'] == len(payload)
    asyncio.run(run())


def test_streaming_provider_captures_real_sse_chunks_and_request_json(monkeypatch):
    monkeypatch.setenv('GEMINI_API_KEY', 'test-gemini-secret')
    original = httpx.AsyncClient
    chunk = b'data: {"candidates":[{"content":{"parts":[{"text":"{\\"claims\\":[]}"}]},"finishReason":"STOP"}]}\n\n'
    def handler(request):
        assert ':streamGenerateContent' in str(request.url)
        return httpx.Response(200, headers={'content-type': 'text/event-stream'}, stream=Chunks([chunk[:40], chunk[40:]]))
    monkeypatch.setattr(httpx, 'AsyncClient', lambda **kwargs: original(**{**kwargs, 'transport': httpx.MockTransport(handler)}))
    async def run():
        capture = httptrace.Capture()
        token = httptrace.CURRENT.set(capture)
        output = []
        async def text(value): output.append(value)
        try: result = await analysis.stream_call('test-model', ClaimsOutput, 'Source material', 'gemini', text)
        finally: httptrace.CURRENT.reset(token)
        assert result.claims == [] and output[-1] == '{"claims":[]}'
        attempt = capture.record['attempts'][0]
        assert attempt['request']['method'] == 'POST'
        assert json.loads(attempt['request']['body'])['contents'][0]['parts'][0]['text'] == 'Source material'
        assert attempt['response']['body'] == chunk.decode()
        assert attempt['response']['complete'] is True
        assert 'test-gemini-secret' not in json.dumps(capture.record)
    asyncio.run(run())


def test_capture_records_retry_attempts_and_isolates_concurrent_calls():
    async def run():
        async def one(label):
            capture = httptrace.Capture()
            count = 0
            def handler(request):
                nonlocal count
                count += 1
                return httpx.Response(429 if count == 1 else 200, json={'call': label, 'attempt': count})
            token = httptrace.CURRENT.set(capture)
            try:
                async with httpx.AsyncClient(transport=httpx.MockTransport(handler), event_hooks=httptrace.hooks()) as client:
                    await client.post('https://provider.example/call', json={'call': label})
                    await asyncio.sleep(0)
                    await client.post('https://provider.example/call', json={'call': label})
            finally: httptrace.CURRENT.reset(token)
            return capture.record
        first, second = await asyncio.gather(one('first'), one('second'))
        assert len(first['attempts']) == len(second['attempts']) == 2
        assert [a['response']['status_code'] for a in first['attempts']] == [429, 200]
        assert all(json.loads(a['response']['body'])['call'] == 'first' for a in first['attempts'])
        assert all(json.loads(a['request']['body'])['call'] == 'second' for a in second['attempts'])
    asyncio.run(run())


def test_http_trace_endpoint_preserves_live_and_saved_exchanges(tmp_path, monkeypatch):
    monkeypatch.setenv('CLARITY_DATA_DIR', str(tmp_path))
    storage.save_review({'id': 'http-example', 'created_at': '2026-11-11', 'status': 'completed', 'agent_mode': True})
    hub = live.open_hub('http-example')
    hub.http_traces[1] = {'version': 1, 'attempts': []}
    try:
        with TestClient(app) as client:
            response = client.get('/api/reviews/http-example/calls/1/http')
            assert response.status_code == 200 and response.json()['version'] == 1
            assert response.headers['cache-control'] == 'no-store'
            assert client.get('/api/reviews/http-example/calls/99/http').status_code == 404
            capture = httptrace.Capture()
            capture.record = {'version': 2, 'attempts': [{'id': 1, 'request': {'method': 'POST'}}]}
            capture.save('http-example', 2)
            assert client.get('/api/reviews/http-example/calls/2/http').json()['attempts'][0]['request']['method'] == 'POST'
    finally: live.HUBS.pop('http-example', None)


def test_stage_execution_runs_agents_before_tracking_and_keeps_rendered_text(tmp_path, monkeypatch):
    monkeypatch.setenv('CLARITY_DATA_DIR', str(tmp_path))
    module = importlib.import_module('backend.app')
    events = []
    source = sample_sources()[0].model_copy(update={'url': 'https://bloom.example/', 'kind': 'website'})
    rendered = source.model_copy(update={'id': 'rendered-page', 'text': 'Privacy text rendered by scripts.'})
    class Swarm:
        def __init__(self, *args, **kwargs):
            self.states = {k: {'id': k, 'name': k, 'blocks_selected': 1, 'blocks_assessed': 1, 'errors': []} for k in ('MA','TR')}
            self.rejected = 0
        async def submit(self, page): pass
        async def analyze(self, pages=None, only=None): events.append('rendered' if pages else 'agents')
        async def finish(self): events.append('verify'); return []
        async def cancel(self): pass
    async def models(provider): return {'models': ['test-model']}
    async def fetch(pages, on_page, submit):
        events.append('pages'); await on_page(source.url, 'parsed', source=source); return [source], []
    async def inspect(sources, progress, on_rendered, hub, policies):
        events.append('browser'); await on_rendered(rendered)
        return {'status': 'completed', 'warnings': [], 'limitations': '', 'pages_tested': 1, 'states_tested': 1, 'tracking': {'pages': [], 'recipients': []}}, [], []
    monkeypatch.setattr(module.analysis, 'models', models)
    monkeypatch.setattr(module, 'fetch_pages', fetch)
    monkeypatch.setattr(module.specialists, 'SpecialistReview', Swarm)
    monkeypatch.setattr(module.cookies, 'inspect', inspect)
    request = ReviewRequest(url=source.url, pages=[source.url], provider='gemini', model='test-model', step_by_step=True)
    storage.save_review({'id': 'stage-order', 'status': 'queued', 'request': request.model_dump(), 'events': [], 'sources': [], 'warnings': [], 'findings': [], 'duration': 0, 'url': source.url, 'company_name': 'Bloom'})
    async def run():
        hub = live.Hub('stage-order')
        task = asyncio.create_task(module.review_job('stage-order', hub))
        try:
            for step in ('pages', 'agents', 'browser', 'second', 'done'):
                async def wait():
                    while hub.waiting != step and not task.done(): await asyncio.sleep(.001)
                await asyncio.wait_for(wait(), 1)
                assert hub.waiting == step, storage.get_review('stage-order').get('error')
                assert hub.plan == ['pages', 'agents', 'browser', 'second', 'done']
                if step == 'browser': assert events == ['pages', 'agents']
                hub.release(step)
            await asyncio.wait_for(task, 1)
            assert events == ['pages', 'agents', 'browser', 'rendered', 'verify']
            assert storage.get_review('stage-order')['status'] == 'completed'
        finally:
            if not task.done(): task.cancel()
    asyncio.run(run())


def test_specialist_http_calls_are_available_live_and_saved(tmp_path, monkeypatch):
    from backend import specialists
    monkeypatch.setenv('CLARITY_DATA_DIR', str(tmp_path))
    monkeypatch.setenv('GROQ_API_KEY', 'fake-groq-credential')
    original = httpx.AsyncClient
    def handler(request):
        return httpx.Response(200, json={'choices': [{'finish_reason': 'stop', 'message': {'content': '{"claims":[]}'}}]})
    monkeypatch.setattr(httpx, 'AsyncClient', lambda **kwargs: original(**{**kwargs, 'transport': httpx.MockTransport(handler)}))
    async def run():
        hub = live.Hub('recorded-call')
        async def notify(*args): pass
        worker = specialists.SpecialistReview([], 'test-model', 'groq', notify, hub=hub)
        result, call = await worker.call(ClaimsOutput, 'Actual source evidence', agent='MA')
        assert result.claims == []
        assert call['http_attempts'] == 1 and call['http_version'] > 0
        captured = hub.http_traces[call['id']]
        assert json.loads(captured['attempts'][0]['request']['body'])['messages'][1]['content'] == 'Actual source evidence'
        assert captured['attempts'][0]['response']['status_code'] == 200
        saved = json.loads((tmp_path / 'http-traces' / 'recorded-call' / f"{call['id']}.json").read_text())
        assert saved['attempts'][0]['response']['complete'] is True
        assert 'fake-groq-credential' not in json.dumps(saved)
    asyncio.run(run())


def test_http_body_limit_is_explicit_without_changing_provider_response():
    async def run():
        capture = httptrace.Capture()
        body = 'x' * (httptrace.MAX_BODY + 100)
        def handler(request): return httpx.Response(200, text=body)
        token = httptrace.CURRENT.set(capture)
        try:
            async with httpx.AsyncClient(transport=httpx.MockTransport(handler), event_hooks=httptrace.hooks()) as client:
                response = await client.post('https://provider.example/', json={'prompt': body})
                assert response.text == body
        finally: httptrace.CURRENT.reset(token)
        attempt = capture.record['attempts'][0]
        assert attempt['request']['body_truncated'] is True
        assert attempt['response']['body_truncated'] is True
        assert attempt['response']['bytes_received'] == len(body)
        assert len(attempt['response']['body']) == httptrace.MAX_BODY
    asyncio.run(run())
