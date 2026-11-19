"""Clients: a name, a client-matter number and the last website checked. Stored in data/clients.json.

Each review (one flag check) points at its client with r["client_id"].
"""
import json
import os
import threading
import time
import uuid

from . import review

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FILE = os.path.join(os.environ.get('CLARITY_DATA_DIR', os.path.join(ROOT, 'data')), 'clients.json')
_lock = threading.Lock()


def _load():
    try:
        with open(FILE) as f:
            return json.load(f)
    except (OSError, ValueError):
        return []


def _save(cs):
    os.makedirs(os.path.dirname(FILE), exist_ok=True)
    tmp = FILE + ".tmp"
    with open(tmp, "w") as f:
        json.dump(cs, f, indent=1)
    os.replace(tmp, FILE)


def all_clients():
    return _load()


def get(cid):
    return next((c for c in _load() if c["id"] == cid), None)


def create(name, matter, url=""):
    name, matter = name.strip(), matter.strip()
    if not name:
        raise ValueError("Enter the client name.")
    c = {"id": uuid.uuid4().hex[:10], "name": name, "matter": matter, "url": url.strip(), "created": time.time()}
    with _lock:
        cs = _load()
        cs.append(c)
        _save(cs)
    return c


def update(cid, **kw):
    with _lock:
        cs = _load()
        for c in cs:
            if c["id"] == cid:
                c.update(kw)
        _save(cs)


def delete(cid):
    for r in reviews_of(cid):
        review.delete(r["id"])
    with _lock:
        _save([c for c in _load() if c["id"] != cid])


def reviews_of(cid, rs=None):
    """Newest first."""
    rs = review.all_reviews() if rs is None else rs
    return [r for r in rs if r.get("client_id") == cid]


def checks(cid, rs=None):
    """Finished flag checks, newest first."""
    return [r for r in reviews_of(cid, rs) if r["status"] in ("Done", "Failed")]


def last_check(cid, rs=None):
    done = checks(cid, rs)
    return (done[0].get("finished") or done[0]["created"]) if done else None


def clean_name(company):
    return company.split("|")[0].strip() or company.strip()


def migrate(matters=None):
    """Reviews made before clients existed get a client, matched by name. matters: name -> client-matter number."""
    rs = [r for r in review.all_reviews() if not r.get("client_id")]
    if not rs:
        return
    with _lock:
        cs = _load()
        for r in sorted(rs, key=lambda r: r["created"]):
            name = clean_name(r["company"])
            c = next((c for c in cs if c["name"].lower() == name.lower()), None)
            if not c:
                c = {"id": uuid.uuid4().hex[:10], "name": name, "matter": "", "url": "", "created": r["created"]}
                cs.append(c)
            matter = r.get("matter") or (r.get("answer_key") or {}).get("matter") or (matters or {}).get(name, "")
            if not c["matter"] and matter and matter != "Example":
                c["matter"] = matter
            if r.get("url"):
                c["url"] = r["url"]
            review.update(r["id"], lambda rv, cid=c["id"]: rv.update(client_id=cid))
        _save(cs)
