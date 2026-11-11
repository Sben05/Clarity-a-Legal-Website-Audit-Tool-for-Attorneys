"""Capture actual provider HTTP exchanges without exposing authentication material."""
import json
import time
from contextvars import ContextVar
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from .storage import data_dir, now
from . import usage

CURRENT = ContextVar('ai_http_capture', default=None)
MAX_BODY = 131072
MAX_ATTEMPTS = 12
SECRET_HEADERS = {'authorization', 'proxy-authorization', 'x-goog-api-key', 'x-api-key', 'api-key', 'cookie', 'set-cookie'}
SECRET_FIELDS = {'api_key', 'apikey', 'key', 'access_token', 'refresh_token', 'client_secret', 'password', 'authorization'}


class Capture:
    def __init__(self, changed=None):
        self.record = {'version': 0, 'attempts': []}
        self.changed = changed
        self.secrets = set()
        self.last_notify = 0.0

    def text(self, value):
        result = str(value)
        for secret in sorted(self.secrets, key=len, reverse=True):
            if secret: result = result.replace(secret, '[REDACTED]')
        return result

    def headers(self, headers):
        result = {}
        for name, value in headers.items():
            if name.lower() in SECRET_HEADERS:
                self.secrets.add(value)
                if value.lower().startswith('bearer '): self.secrets.add(value[7:])
                result[name] = '[REDACTED]'
            else:
                result[name] = self.text(value)
        return result

    def body(self, value):
        text = self.text(value)
        try:
            def scrub(item):
                if isinstance(item, dict): return {k: '[REDACTED]' if k.lower() in SECRET_FIELDS else scrub(v) for k, v in item.items()}
                if isinstance(item, list): return [scrub(v) for v in item]
                return item
            return json.dumps(scrub(json.loads(text)), ensure_ascii=False, indent=2)
        except (ValueError, TypeError):
            return text

    def touch(self, force=False):
        self.record['version'] += 1
        if self.changed and (force or time.monotonic() - self.last_notify > .2):
            self.last_notify = time.monotonic()
            self.changed(self.record)

    async def request(self, request):
        if len(self.record['attempts']) >= MAX_ATTEMPTS: return
        # Register credentials before serializing the URL or body.
        headers = self.headers(request.headers)
        parts = urlsplit(str(request.url))
        for secret in (parts.username, parts.password):
            if secret: self.secrets.add(secret)
        query = []
        for name, value in parse_qsl(parts.query, keep_blank_values=True):
            if name.lower() in SECRET_FIELDS:
                self.secrets.add(value); value = '[REDACTED]'
            query.append((name, value))
        host = parts.netloc.rsplit('@', 1)[-1]
        raw = await request.aread()
        decoded = raw[:MAX_BODY].decode('utf-8', errors='replace')
        attempt = {'id': len(self.record['attempts']) + 1, 'started_at': now(),
                   'request': {'method': request.method, 'url': self.text(urlunsplit((parts.scheme, host, parts.path, urlencode(query), ''))),
                               'headers': headers, 'body': self.body(decoded[:MAX_BODY]), 'body_truncated': len(raw) > MAX_BODY},
                   'response': None}
        request.extensions['clarity_trace_attempt'] = attempt
        self.record['attempts'].append(attempt)
        self.touch(True)

    async def response(self, response):
        attempt = response.request.extensions.get('clarity_trace_attempt')
        if not attempt: return
        record = {'status_code': response.status_code, 'reason': response.reason_phrase,
                  'http_version': response.http_version, 'headers': self.headers(response.headers),
                  'body': '', 'bytes_received': 0, 'body_truncated': False, 'complete': False}
        attempt['response'] = record
        buffer = bytearray()

        def append(chunk):
            record['bytes_received'] += len(chunk)
            remaining = max(0, MAX_BODY - len(buffer))
            buffer.extend(chunk[:remaining])
            record['body_truncated'] = record['bytes_received'] > MAX_BODY
            if time.monotonic() - self.last_notify > .2:
                record['body'] = self.body(buffer.decode('utf-8', errors='replace'))
                self.touch(True)

        if response.is_stream_consumed:
            append(response.content)
            record['complete'] = True
            record['body'] = self.body(buffer.decode('utf-8', errors='replace'))
            self.touch(True)
            return
        original = response.aiter_bytes
        consumed = False

        async def traced_bytes(chunk_size=None):
            nonlocal consumed
            if consumed:
                async for chunk in original(chunk_size): yield chunk
                return
            consumed = True
            try:
                async for chunk in original(chunk_size):
                    append(chunk)
                    yield chunk
                record['complete'] = True
            finally:
                record['body'] = self.body(buffer.decode('utf-8', errors='replace'))
                self.touch(True)
        # Capture decoded bytes at the boundary consumed by both JSON and SSE clients.
        response.aiter_bytes = traced_bytes
        self.touch(True)

    def save(self, review_id, call_id):
        directory = data_dir() / 'http-traces' / review_id
        directory.mkdir(parents=True, exist_ok=True)
        target = directory / f'{call_id}.json'
        pending = target.with_suffix('.tmp')
        pending.write_text(json.dumps(self.record, ensure_ascii=False))
        pending.replace(target)


def hooks():
    capture = CURRENT.get()
    return {'request': [usage.request_hook] + ([capture.request] if capture else []),
            'response': [usage.response_hook] + ([capture.response] if capture else [])}
