"""Named Gemini credentials stored locally, separate from review payloads."""
import json
import os
import tempfile
import uuid
from contextlib import contextmanager
from contextvars import ContextVar

from .config import setting
from .storage import data_dir

SELECTED = ContextVar('gemini_key_id', default='default')


def saved():
    path = data_dir() / 'gemini-keys.json'
    return json.loads(path.read_text()) if path.exists() else {'keys': [], 'default': 'default'}


def resolve(identifier=None):
    identifier = identifier or SELECTED.get()
    if identifier == 'default': return setting('GEMINI_API_KEY')
    for item in saved()['keys']:
        if item['id'] == identifier: return item['key']
    raise ValueError('Selected Gemini key no longer exists. Select another key.')


@contextmanager
def selected(identifier):
    token = SELECTED.set(identifier or 'default')
    try: yield
    finally: SELECTED.reset(token)


def listing():
    state = saved()
    keys = [{'id': 'default', 'name': 'Default (.env)'}] if setting('GEMINI_API_KEY') else []
    keys += [{'id': item['id'], 'name': item['name']} for item in state['keys']]
    return {'keys': keys, 'default': state['default'] if any(k['id'] == state['default'] for k in keys) else (keys[0]['id'] if keys else '')}


def add(name, key, make_default=False):
    state = saved()
    identifier = str(uuid.uuid4())
    state['keys'].append({'id': identifier, 'name': name.strip(), 'key': key.strip()})
    if make_default: state['default'] = identifier
    directory = data_dir()
    fd, temp = tempfile.mkstemp(dir=directory, prefix='.gemini-keys-')
    try:
        with os.fdopen(fd, 'w') as file: json.dump(state, file)
        os.replace(temp, directory / 'gemini-keys.json')
    finally:
        if os.path.exists(temp): os.unlink(temp)
    return identifier
