"""In-memory run state for the live view.

Each running review has a Hub. Workers write into it and bump its version; the
SSE endpoint sends a snapshot whenever the version changes. Browser screenshots
are kept here too, latest frame per browser session. Nothing here is persisted;
the final snapshot is copied into the saved review when the run ends.
"""
import asyncio
import time

HUBS = {}
DROP_TASKS = set()
MAX_CALLS = 60
MAX_NET = 160
MAX_EVENTS = 60


class Hub:
    def __init__(self, review_id):
        self.review_id = review_id
        self.version = 0
        self._event = asyncio.Event()
        self.done = False
        self.started = time.time()
        self.pages = {}      # url -> {url, path, status, source_id, title, passages, ms, note}
        self.passages = {}   # block_id -> [source_id, state, [agent ids], call id]
        self.agents = []
        self.calls = []
        self.http_traces = {}
        self.browser = {}    # session key -> {key, url, state, action, status, frame, requests}
        self.network = []
        self.events = []
        self.stage = ''
        self.counts = {}
        self.frames = {}     # session key -> jpeg bytes
        self.blocks = {}     # source_id -> list of passage dicts for the reader
        self.plan = []       # stage keys in order, for example ['pages', 'browser', 'agents', 'second', 'done']
        self.phase = ''      # the stage running now, or the last one that ran
        self.waiting = None  # the next stage, while it waits for the person to continue
        self.step_mode = False
        self.gates = {}

    def start(self, step):
        self.phase = step
        self.waiting = None
        self.touch()

    async def gate(self, step):
        """Wait for the person to start this stage explicitly."""
        if self.step_mode:
            self.waiting = step
            self.touch()
            event = self.gates.setdefault(step, asyncio.Event())
            await event.wait()
        self.start(step)

    def release(self, step):
        self.gates.setdefault(step, asyncio.Event()).set()

    def touch(self):
        self.version += 1
        event, self._event = self._event, asyncio.Event()
        event.set()

    async def wait(self, version, timeout=10.0):
        if self.version != version:
            return
        try:
            await asyncio.wait_for(self._event.wait(), timeout)
        except asyncio.TimeoutError:
            pass

    def event(self, text, kind='info'):
        self.events.append({'at': round(time.time() - self.started, 1), 'text': text, 'kind': kind})
        self.events = self.events[-MAX_EVENTS:]
        self.touch()

    def page(self, url, **changes):
        entry = self.pages.setdefault(url, {'url': url, 'status': 'waiting', 'source_id': None, 'title': '', 'passages': 0, 'ms': None, 'note': ''})
        entry.update(changes)
        self.touch()

    def add_source(self, source):
        self.blocks[source.id] = [{'id': b['id'], 'kind': b['kind'], 'region': b['region'], 'headings': b['headings'][-2:], 'text': b['text'][:1200]} for b in source.blocks]
        self.touch()

    def mark(self, block_ids, state=None, agents=None, call=None, source_ids=None):
        for i, block_id in enumerate(block_ids):
            entry = self.passages.setdefault(block_id, [source_ids[i] if source_ids else '', 'picked', [], None])
            if state:
                rank = ('picked', 'reading', 'clear', 'info', 'moderate', 'high', 'gap')
                # A passage keeps its worst result; "reading" only replaces idle states.
                if state == 'reading':
                    if entry[1] in ('picked', 'reading', 'clear'):
                        entry[1] = 'reading'
                elif entry[1] in ('picked', 'reading') or rank.index(state) > rank.index(entry[1]):
                    entry[1] = state
            if agents:
                for a in agents:
                    if a not in entry[2]:
                        entry[2].append(a)
            if call is not None:
                entry[3] = call
        self.touch()

    def net(self, item):
        self.counts['requests'] = int(self.counts.get('requests', 0)) + 1
        self.network.append({**item, 'at': round(time.time() - self.started, 1)})
        self.network = self.network[-MAX_NET:]
        self.touch()

    def frame(self, key, jpeg, **meta):
        self.frames[key] = jpeg
        entry = self.browser.setdefault(key, {'key': key, 'frame': 0, 'requests': 0, 'status': 'running'})
        entry.update(meta)
        entry['frame'] += 1
        self.touch()

    def session(self, key, **meta):
        entry = self.browser.setdefault(key, {'key': key, 'frame': 0, 'requests': 0, 'status': 'running'})
        entry.update(meta)
        self.touch()

    def snapshot(self):
        return {'version': self.version, 'done': self.done, 'elapsed': round(time.time() - self.started, 1), 'stage': self.stage, 'counts': self.counts,
                'pages': list(self.pages.values()), 'passages': self.passages, 'agents': self.agents, 'calls': self.calls[-MAX_CALLS:],
                'browser': list(self.browser.values())[-12:], 'network': self.network, 'events': self.events,
                'plan': self.plan, 'phase': self.phase, 'waiting': self.waiting, 'step_mode': self.step_mode}

    def saved(self):
        """The part of the run worth keeping with the review, without frames or partial model text."""
        snap = self.snapshot()
        snap['calls'] = [{k: v for k, v in c.items() if k != 'partial'} for c in self.calls[-200:]]
        return snap


def open_hub(review_id):
    hub = Hub(review_id)
    HUBS[review_id] = hub
    return hub


def get(review_id):
    return HUBS.get(review_id)


def close(review_id, keep_seconds=900):
    hub = HUBS.get(review_id)
    if not hub:
        return
    hub.done = True
    hub.touch()

    async def drop():
        await asyncio.sleep(keep_seconds)
        if HUBS.get(review_id) is hub:
            HUBS.pop(review_id, None)
    task = asyncio.get_running_loop().create_task(drop())
    DROP_TASKS.add(task)
    task.add_done_callback(DROP_TASKS.discard)


async def shutdown():
    """Cancel delayed hub cleanup before the event loop closes."""
    tasks = list(DROP_TASKS)
    for task in tasks:
        task.cancel()
    if tasks:
        await asyncio.gather(*tasks, return_exceptions=True)
    HUBS.clear()
