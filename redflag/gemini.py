"""Gemini calls. One call per document (long documents are split into parts)."""
import hashlib
import json
import os
import re
import socket
import ssl
import subprocess
import threading
import time
import urllib.error
import urllib.request

from . import agents as agents_mod
from . import checklist, inventory

API = "https://generativelanguage.googleapis.com/v1beta"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(os.environ.get('CLARITY_DATA_DIR', os.path.join(ROOT, 'data')), 'cache')
MAX_CHARS = 60000
DEFAULT_MODEL = "gemini-3-flash-preview"

SYSTEM = (
    "You help a health care regulatory lawyer do a first-pass red flag review of a digital health company. "
    "You read one document and list passages that match items on the checklist. "
    "Rules: use only checklist ids given. Copy the quote exactly from the numbered paragraph, word for word, "
    "one or two sentences at most. Report a passage only when its words actually do what the item describes. "
    "Skip compliant language, such as accurate disclaimers. One passage may match more than one item. "
    "For website inventory items, preserve evidence limits and distinguish information requests from potential red flags. "
    "If nothing matches, return an empty list."
)

SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "issues": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "item_id": {"type": "STRING"},
                    "paragraph": {"type": "INTEGER"},
                    "quote": {"type": "STRING"},
                    "reason": {"type": "STRING"},
                    "finding_type": {"type": "STRING", "enum": ["Potential red flag", "Information needed"]},
                },
                "required": ["item_id", "paragraph", "quote", "reason", "finding_type"],
            },
        }
    },
    "required": ["issues"],
}


class GeminiError(Exception):
    pass


def _post(url, key, body, timeout=90):
    data = json.dumps(body).encode()
    req = urllib.request.Request(url, data=data, method="POST" if body is not None else "GET",
                                 headers={"Content-Type": "application/json", "x-goog-api-key": key})
    if body is None:
        req.data = None
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode(errors="replace")
    except urllib.error.URLError as e:
        if isinstance(e.reason, ssl.SSLError):
            return _curl(url, key, data if body is not None else None, timeout)
        if isinstance(e.reason, socket.timeout):
            return 504, '{"error": {"message": "timed out"}}'
        raise GeminiError("No connection to Google (%s)." % e.reason)
    except (socket.timeout, TimeoutError):
        return 504, '{"error": {"message": "timed out"}}'


def _curl(url, key, data, timeout):
    """Fallback when Python cannot verify certificates; macOS curl uses the system keychain."""
    cmd = ["curl", "-s", "-m", str(timeout), "-w", "\n%{http_code}", "-H", "Content-Type: application/json",
           "-H", "x-goog-api-key: " + key, url]
    if data is not None:
        cmd[1:1] = ["-X", "POST", "--data-binary", "@-"]
    p = subprocess.run(cmd, input=data, capture_output=True)
    out = p.stdout.decode(errors="replace")
    body, _, code = out.rpartition("\n")
    if not code.isdigit():
        raise GeminiError("No connection to Google.")
    return int(code), body


def _error_text(status, body):
    try:
        msg = json.loads(body)["error"]["message"]
    except Exception:
        msg = body[:200]
    if "location is not supported" in msg:
        return ("Google refused the request because of this computer's network location. "
                "Turn off any VPN or use another network, then try again.")
    if "API key not valid" in msg or status in (401, 403):
        return "Google did not accept the API key (%s)." % msg
    if status == 404:
        return "Model not found (%s)." % msg
    return "Gemini returned %s: %s" % (status, msg)


def test(key, model):
    """One tiny call to confirm the key and model work."""
    body = {"contents": [{"role": "user", "parts": [{"text": "Reply with the word ready."}]}]}
    status, text = _post("%s/models/%s:generateContent" % (API, model), key, body, timeout=20)
    if status != 200:
        raise GeminiError(_error_text(status, text))


def list_models(key):
    status, body = _post(API + "/models?pageSize=200", key, None, timeout=30)
    if status != 200:
        raise GeminiError(_error_text(status, body))
    names = []
    for m in json.loads(body).get("models", []):
        name = m["name"].split("/", 1)[1]
        if "generateContent" in m.get("supportedGenerationMethods", []) and name.startswith("gemini") \
                and not re.search(r"image|tts|audio|live|embedding|robotics|computer", name):
            names.append(name)
    return names


def pick_default(models):
    def rank(n):
        nums = [float(x) for x in re.findall(r"\d+(?:\.\d+)?", n)[:1]] or [0]
        return (("flash" in n and "lite" not in n), "preview" not in n and "exp" not in n, nums[0], -len(n))
    return sorted(models, key=rank, reverse=True)[0] if models else ""


def _prompt(doc, items, start, paras, agent=None):
    lines = []
    research = any(i.get("inventory_version") for i in items)
    if research:
        lines += [inventory.GUARDRAILS, ""]
        groups = {i['id'].split('-')[0] for i in items}
        lines += [g['context'] for g in inventory.GROUPS if g['id'] in groups]
    if agent and not research:
        lines += ["You are the %s specialist on the review team (%s)" % (agent["name"], agent["focus"]),
                  "Background knowledge for your area. Use it to decide what is and is not a problem:",
                  agent["knowledge"].strip(), ""]
        from . import knowledge
        refs = knowledge.references_text(agent)
        if refs:
            lines += ["Reference material supplied by the firm for your area:", refs, ""]
    lines += ["Checklist:"]
    for it in items:
        lines.append("%s: %s. Look for: %s" % (it["id"], ("[" + it.get("evidence", "") + "] " if research else "") + it["title"], it["look_for"]))
    lines.append("")
    lines.append("Document: %s (%s)" % (doc["path"], doc["kind"]))
    for n, p in enumerate(paras, start):
        lines.append("[%d] %s" % (n, p["text"]))
    return "\n".join(lines)


class Chain:
    """The model to use, with automatic fallback when Google reports a model as busy or out of quota."""

    def __init__(self, key, first, log=lambda m: None):
        self.key, self.log = key, log
        self.models = [first] + [m for m in FALLBACKS if m != first]
        self.i = 0
        self.used = []
        self.no_thinking = set()
        self.lock = threading.Lock()

    @property
    def current(self):
        return self.models[self.i]

    def skip(self, model, why):
        """Move past `model`. Returns False when no models are left."""
        with self.lock:
            if self.models[self.i] != model:
                return True
            if self.i + 1 >= len(self.models):
                return False
            self.i += 1
            self.log("%s %s. Switching to %s." % (model, why, self.models[self.i]))
            return True

    def start(self):
        """Find the first model that answers a test call."""
        last = ""
        while True:
            m = self.current
            try:
                test(self.key, m)
                self.log("Using %s." % m)
                return m
            except GeminiError as e:
                last = str(e)
                if not ("busy" in last or "503" in last or "429" in last or "504" in last or "not found" in last
                        or "500" in last or "timed out" in last):
                    raise
                if not self.skip(m, "did not answer the test call"):
                    raise GeminiError("No Gemini model answered. Last reply: " + last)


FALLBACKS = ["gemini-3-flash-preview", "gemini-3.5-flash-lite", "gemini-3.8-flash", "gemini-3.7-flash",
             "gemini-3.6-flash", "gemini-3.5-flash", "gemini-flash-latest", "gemini-3.1-flash-lite"]


def _cache_path(model, prompt):
    h = hashlib.sha256((model + "\n" + SYSTEM + "\n" + prompt).encode()).hexdigest()
    return os.path.join(CACHE, h + ".json")


def _call(chain, prompt, log):
    def body(think):
        cfg = {"temperature": 0, "responseMimeType": "application/json", "responseSchema": SCHEMA}
        if think:
            cfg["thinkingConfig"] = {"thinkingLevel": "low"}
        return {"systemInstruction": {"parts": [{"text": SYSTEM}]},
                "contents": [{"role": "user", "parts": [{"text": prompt}]}], "generationConfig": cfg}
    for m in chain.models:
        if os.path.exists(_cache_path(m, prompt)):
            with open(_cache_path(m, prompt)) as f:
                log("Saved answer from %s reused." % m)
                return json.load(f), m
    unreadable = {}
    for attempt in range(20):
        model = chain.current
        think = model not in chain.no_thinking
        t = time.time()
        status, text = _post("%s/models/%s:generateContent" % (API, model), chain.key, body(think))
        if status == 400 and think and "think" in text.lower():
            chain.no_thinking.add(model)
            continue
        if status == 200:
            try:
                data = json.loads(text)
                parsed = json.loads(data["candidates"][0]["content"]["parts"][0]["text"])
            except Exception:
                unreadable[model] = unreadable.get(model, 0) + 1
                log("Unreadable answer from %s." % model)
                if unreadable[model] >= 2 and not chain.skip(model, "gave unreadable answers"):
                    break
                continue
            os.makedirs(CACHE, exist_ok=True)
            with open(_cache_path(model, prompt), "w") as f:
                json.dump(parsed, f)
            log("Answer from %s in %.1f s." % (model, time.time() - t))
            return parsed, model
        # Google's per-minute errors also say "quota exceeded". They are retryable,
        # and must not exhaust the shared model chain for every concurrent page.
        daily_limit = bool(re.search(r'per.?day|daily', text, re.I))
        if status == 429 and not daily_limit:
            m = re.search(r'"retryDelay":\s*"(\d+)', text)
            wait = min(60, int(m.group(1)) + 1) if m else 30
            log("%s rate limit. Waiting %d s." % (model, wait))
            time.sleep(wait)
            continue
        if status in (404, 429, 500, 502, 503, 504):
            why = {404: "is not available", 429: "is out of quota", 504: "timed out"}.get(status, "is busy")
            if not chain.skip(model, why):
                raise GeminiError("Every Gemini model is busy or out of quota. Try again in a few minutes.")
            continue
        raise GeminiError(_error_text(status, text))
    raise GeminiError("Gemini did not answer after 20 tries.")


def norm(s):
    s = s.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    s = s.replace("—", "-").replace("–", "-").replace(" ", " ")
    return re.sub(r"\s+", " ", s).strip().lower()


def validate(doc, raw_issues, allowed_ids):
    """Keep an issue only if its id is on the checklist and its quote is in the document word for word."""
    kept, dropped = [], []
    paras = [norm(p["text"]) for p in doc["paragraphs"]]
    for r in raw_issues:
        iid = str(r.get("item_id", "")).strip()
        quote = str(r.get("quote", "")).strip().strip('"')
        q = norm(quote)
        if iid not in allowed_ids:
            dropped.append((r, "Checklist id %r is not on the list for this document." % iid))
            continue
        if len(q) < 4:
            dropped.append((r, "Empty quote."))
            continue
        n = r.get("paragraph")
        idx = None
        if isinstance(n, int) and 1 <= n <= len(paras) and q in paras[n - 1]:
            idx = n
        else:
            for i, p in enumerate(paras, 1):
                if q in p:
                    idx = i
                    break
        if idx is None:
            dropped.append((r, "Quote not found in the document."))
            continue
        it = checklist.BY_ID.get(iid, {})
        if it.get('inventory_version') and not inventory.text_reviewable(it):
            dropped.append((r, 'Requires client facts or technical testing; recorded in review coverage.'))
            continue
        if it.get('inventory_version') and re.search(r'\bcookie(?:s)?\b|\bcookie banner\b', q) and not re.search(r'health|symptom|assessment|medical|patient|diagnos|treatment', q):
            dropped.append((r, 'Cookie checks are excluded from this review.'))
            continue
        if it.get('inventory_version') and (doc['paragraphs'][idx - 1].get('heading') == doc['paragraphs'][idx - 1]['text'] or quote.endswith('?')):
            dropped.append((r, 'A heading or question alone does not establish an adverse practice.'))
            continue
        if iid == 'MA-03' and not re.search(r'clinically proven|validat|evidence.based|doctor.tested', q):
            dropped.append((r, 'Quote does not contain the evidence-strength claim required by MA-03.'))
            continue
        kind = r.get('finding_type', 'Information needed' if it.get('evidence') == 'WC' else 'Potential red flag')
        if kind not in ('Information needed', 'Potential red flag'):
            kind = 'Information needed'
        kept.append({"item_id": iid, "paragraph": idx, "quote": quote, "reason": str(r.get("reason", "")), 'finding_type': kind})
    return kept, dropped


def check_document(doc, chain, log, agent=None):
    items = agents_mod.items(agent, doc["part"]) if agent else checklist.items_for(doc["part"])
    if doc.get('url'):
        items = [i for i in items if inventory.text_reviewable(i)]
    allowed = {i["id"] for i in items}
    batches = [items]
    if doc.get('url'):
        # Keep each practice area intact, with at most 45 questions in a focused pass.
        batches, batch = [], []
        for group in inventory.GROUPS:
            mine = [i for i in items if i['id'].startswith(group['id'] + '-')]
            if batch and len(batch) + len(mine) > 45:
                batches.append(batch)
                batch = []
            batch += mine
        if batch:
            batches.append(batch)
    found, dropped = [], []
    paras = doc["paragraphs"]
    start = 0
    while start < len(paras):
        end, size = start, 0
        while end < len(paras) and (size == 0 or size + len(paras[end]["text"]) < MAX_CHARS):
            size += len(paras[end]["text"])
            end += 1
        for batch in batches:
            if not batch:
                continue
            result, model = _call(chain, _prompt(doc, batch, start + 1, paras[start:end], agent), log)
            with chain.lock:
                if model not in chain.used:
                    chain.used.append(model)
            k, d = validate(doc, result.get("issues", []), {i['id'] for i in batch})
            found += k
            dropped += d
        start = end
    return found, dropped


CHAT_SYSTEM = (
    "You answer a lawyer's questions about website flag checks for one client. Use only the check data given. "
    "Be short and plain: a few sentences or a short list. Name flags by number and check date. "
    "If the data does not answer the question, say so. "
    "Write plain text only: no Markdown, no asterisks, no pound signs, no bold or italics. "
    "For a list, start each line with a hyphen and a space."
)


def plain(text):
    """Strip Markdown leftovers (bold, italics, headings, code ticks, table pipes) from a chat answer."""
    text = text.replace("\r\n", "\n")
    text = re.sub(r"```[a-zA-Z]*\n?", "", text)
    text = re.sub(r"`([^`]*)`", r"\1", text)
    text = re.sub(r"(\*\*|__)(.+?)\1", r"\2", text, flags=re.S)
    text = re.sub(r"(?<![\w*])\*(?!\s)([^*\n]+?)(?<!\s)\*(?![\w*])", r"\1", text)
    text = re.sub(r"(?<![\w_])_(?!\s)([^_\n]+?)(?<!\s)_(?![\w_])", r"\1", text)
    text = re.sub(r"(?m)^[ \t]{0,3}#{1,6}[ \t]*", "", text)
    text = re.sub(r"(?m)^([ \t]*)[*+•][ \t]+", r"\1- ", text)
    text = re.sub(r"(?m)^[ \t]*\|?[ \t]*:?-{3,}.*$\n?", "", text)
    text = re.sub(r"(?m)^[ \t]*>[ \t]?", "", text)
    text = text.replace("**", "").replace("__", "")
    text = re.sub(r"\[([^\]]+)\]\((https?://[^)]+)\)", r"\1 (\2)", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def ask(key, model, context, history, question, timeout=None):
    """One chat answer as plain text. history: list of (role, text) with role 'user' or 'model'.
    With timeout, raises GeminiError if no answer arrives within that many seconds."""
    if timeout:
        box = {}

        def go():
            try:
                box["answer"] = ask(key, model, context, history, question)
            except Exception as e:
                box["error"] = e
        t = threading.Thread(target=go, daemon=True)
        t.start()
        t.join(timeout)
        if t.is_alive():
            raise GeminiError("Gemini took longer than %g seconds." % timeout)
        if "error" in box:
            raise box["error"] if isinstance(box["error"], GeminiError) else GeminiError(str(box["error"]))
        return box["answer"]
    contents = [{"role": "user", "parts": [{"text": "Check data:\n" + context}]},
                {"role": "model", "parts": [{"text": "Understood."}]}]
    for role, text in history[-8:]:
        contents.append({"role": "model" if role == "model" else "user", "parts": [{"text": text[:4000]}]})
    contents.append({"role": "user", "parts": [{"text": question}]})
    body = {"systemInstruction": {"parts": [{"text": CHAT_SYSTEM}]}, "contents": contents,
            "generationConfig": {"temperature": 0.2}}
    chain = Chain(key, model or DEFAULT_MODEL)
    for _ in range(len(chain.models) + 2):
        m = chain.current
        status, text = _post("%s/models/%s:generateContent" % (API, m), key, body, timeout=60)
        if status == 200:
            try:
                parts = json.loads(text)["candidates"][0]["content"]["parts"]
                return plain("".join(p.get("text", "") for p in parts)) or "No answer."
            except Exception:
                raise GeminiError("Unreadable answer from %s." % m)
        if status in (404, 429, 500, 502, 503, 504):
            if not chain.skip(m, "is busy"):
                break
            continue
        raise GeminiError(_error_text(status, text))
    raise GeminiError("Every Gemini model is busy or out of quota. Try again in a few minutes.")
