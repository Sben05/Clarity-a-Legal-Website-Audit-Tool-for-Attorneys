"""Reviews: storage, website capture, and the run.

Status flow: Capturing (only when a web address was given) -> Selecting (the attorney picks documents and
agents) -> Queued -> Running -> Done or Failed.
"""
import json
import os
import re
import shutil
import threading
import time
import uuid
import urllib.parse
from concurrent.futures import ThreadPoolExecutor

from . import agents, capture, checklist, gemini, inventory, knowledge, reader, settings, website_rules  # noqa: F401

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIR = os.path.join(os.environ.get('CLARITY_DATA_DIR', os.path.join(ROOT, 'data')), 'reviews')
DECISIONS = ["Not reviewed", "Confirmed", "Dismissed"]
STATES = ["Open", "Resolved", "Dismissed"]


def state(x):
    """Open, Resolved or Dismissed. Older reviews only have a decision."""
    return x.get("state") or ("Dismissed" if x.get("decision") == "Dismissed" else "Open")
ORDER = {"website": 0, "marketing": 1, "contract": 2, "entity": 3}
_locks = {}


def _lock(rid):
    return _locks.setdefault(rid, threading.Lock())


def path(rid):
    return os.path.join(DIR, rid, "review.json")


def load(rid):
    if not rid.isalnum():
        return None
    try:
        with open(path(rid)) as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def save(r):
    os.makedirs(os.path.dirname(path(r["id"])), exist_ok=True)
    tmp = path(r["id"]) + ".tmp"
    with open(tmp, "w") as f:
        json.dump(r, f)
    os.replace(tmp, path(r["id"]))


def update(rid, fn):
    with _lock(rid):
        r = load(rid)
        fn(r)
        save(r)
        return r


def all_reviews():
    out = []
    if os.path.isdir(DIR):
        for rid in os.listdir(DIR):
            r = load(rid)
            if r:
                out.append(r)
    return sorted(out, key=lambda r: r["created"], reverse=True)


def delete(rid):
    if rid.isalnum() and os.path.isdir(os.path.join(DIR, rid)):
        shutil.rmtree(os.path.join(DIR, rid))


def _log(rid, msg):
    update(rid, lambda r: r["log"].append([time.strftime("%H:%M:%S"), msg]))


def raw_dir(rid):
    return os.path.join(DIR, rid, "raw")


def _keep_raw(rid, p, data):
    """Keep the original file so the preview can show the page as it looked."""
    import hashlib
    name = hashlib.sha1(p.encode()).hexdigest()[:16] + os.path.splitext(p)[1].lower()
    os.makedirs(raw_dir(rid), exist_ok=True)
    with open(os.path.join(raw_dir(rid), name), "wb") as f:
        f.write(data)
    return name


def _read(files, r):
    """Add readable files to the review as documents. Returns the answer key if one was included."""
    key = None
    for p, data in reader.unpack(files):
        name = p.split("/")[-1]
        if name == "answer_key.json":
            try:
                key = json.loads(data)
            except ValueError:
                pass
            continue
        if name.startswith("."):
            continue
        if name.lower().split(".")[0] == "logo" and name.lower().endswith((".png", ".svg", ".jpg", ".jpeg", ".ico", ".webp")):
            r["logo"] = _keep_raw(r["id"], "logo/" + name, data)
            continue
        doc, why = reader.read_file(p, data)
        if doc:
            doc["status"] = "Waiting"
            doc["raw"] = _keep_raw(r["id"], p, data)
            r["documents"].append(doc)
        else:
            r["skipped"].append({"path": p, "reason": why})
    r["documents"].sort(key=lambda d: (ORDER[d["kind"]], d["path"]))
    return key


def set_logo(rid, name, data):
    ext = os.path.splitext(name)[1].lower()
    if ext not in (".png", ".svg", ".jpg", ".jpeg", ".webp", ".gif", ".ico"):
        raise ValueError("Use a .png, .svg, .jpg or .webp image.")
    stored = _keep_raw(rid, "logo/upload-%d%s" % (time.time(), ext), data)
    update(rid, lambda rv: rv.update(logo=stored))


def default_docs(r):
    """Review every captured readable page; never silently truncate to three pages."""
    return list(range(len(r['documents'])))


def create(company, files=(), answer_key=None, url="", matter="", logo=None, auto_start=False, client_id=""):
    """files: list of (path, bytes). url: website to capture. With auto_start the review starts with the
    default pages and the generalist agent as soon as the site is captured; otherwise it waits for Start."""
    r = {
        "id": uuid.uuid4().hex[:12], "company": company.strip(), "name_from_site": not company.strip(),
        "created": time.time(), "finished": None, "status": "Selecting", "error": "", "url": url.strip(),
        "model": "", "documents": [], "skipped": [], "issues": [], "dropped": [], "log": [],
        "answer_key": answer_key, "done": 0, "tasks": 0, "agents": [], "logo": "", "matter": matter.strip(),
        "auto_start": auto_start, "client_id": client_id,
    }
    if not r["company"]:
        r["company"] = capture.domain_of(url) if url else "Unnamed client"
    key = _read(list(files), r)
    if r["answer_key"] is None:
        r["answer_key"] = key
    if logo:
        r["logo"] = _keep_raw(r["id"], "logo/" + logo[0], logo[1])
    if r["url"]:
        r["status"] = "Capturing"
        save(r)
        threading.Thread(target=_capture, args=(r["id"], r["url"]), daemon=True).start()
    else:
        save(r)
    return r


def _capture(rid, url):
    try:
        files, urls, problems, logo = capture.capture(url, lambda m: _log(rid, m))
    except capture.CaptureError as e:
        update(rid, lambda r: r.update(status="Selecting", error=str(e)))
        return
    except Exception as e:
        update(rid, lambda r: r.update(status="Selecting", error="Website capture failed (%s)." % e))
        return

    def f(r):
        before = len(r["documents"])
        if logo and not r.get("logo"):
            r["logo"] = _keep_raw(rid, "logo/logo" + logo[0], logo[1])
        for p, data in files:
            doc, why = reader.read_file(p, data)
            if doc:
                doc.update(status="Waiting", url=urls[p], kind="website", part="web", raw=_keep_raw(rid, p, data))
                r["documents"].append(doc)
            else:
                r["skipped"].append({"path": urls[p], "reason": why})
        r["documents"].sort(key=lambda d: (ORDER[d["kind"]], d["path"]))
        r["skipped"] += problems
        r["status"] = "Selecting"
        if r.get("name_from_site") and files:
            r["company"] = capture.site_name(files[0][1], r["company"]) or r["company"]
        if len(r["documents"]) == before:
            r["error"] = "No readable pages were found at %s." % url
    r = update(rid, f)
    if r.get("auto_start") and r["documents"] and not r.get("error"):
        start_default(rid)


def start(rid, keep, agent_ids):
    """keep: document indexes to review. agent_ids: agents to run."""
    def f(r):
        r["documents"] = [d for i, d in enumerate(r["documents"]) if i in keep]
        r["agents"] = [a["id"] for a in agents.AGENTS if a["id"] in agent_ids]
        r["status"] = "Queued"
        r["error"] = ""
        r["created"] = time.time()
    update(rid, f)
    threading.Thread(target=run, args=(rid,), daemon=True).start()


def start_default(rid):
    """Start with no choices to make: every captured website page or uploaded document, with the Generalist."""
    r = load(rid)
    if r.get('url'):
        update(rid, lambda rv: rv.update(coverage=inventory.snapshot(rv['documents'])))
    keep = set(default_docs(r)) if r.get("url") else set(range(len(r["documents"])))
    start(rid, keep, {agents.DEFAULT})


def tasks_for(r):
    """One task per (document, agent) where the agent has checklist items for that kind of document."""
    out = []
    for i, d in enumerate(r["documents"]):
        for aid in r["agents"]:
            if agents.items(agents.BY_ID[aid], d["part"]):
                out.append((i, aid))
    return out


def run(rid):
    # Source-supported rules run before external model availability is tested.
    update(rid, website_rules.apply)
    s = settings.load()
    key, model = s.get("key", ""), s.get("model", "")

    def log(msg):
        _log(rid, msg)

    def fail(msg):
        update(rid, lambda r: r.update(status="Failed", error=msg, finished=time.time()))

    r = load(rid)
    tasks = tasks_for(r)
    if not tasks:
        return fail("The selected agents have nothing to check in the selected documents.")
    if not key:
        return fail("No Gemini API key. Add one in Settings, then start a new review.")
    update(rid, lambda rv: rv.update(status="Running", tasks=len(tasks), done=0))

    out = {"found": [], "problems": {}, "error": None, "chain": None}
    _live(rid, r, tasks, key, model, s, log, threading.Event(), out)
    if out["error"]:
        return fail(out["error"])
    _finish(rid, out, log)


def _live(rid, r, tasks, key, model, s, log, cancelled, out):
    """The Gemini part of a run. Writes only progress to the review; results go into `out`."""
    chain = gemini.Chain(key, model or gemini.DEFAULT_MODEL, log)
    out["chain"] = chain
    try:
        chain.start()
    except gemini.GeminiError as e:
        log(str(e))
        out["error"] = str(e)
        return
    except Exception as e:
        out["error"] = "%s: %s" % (e.__class__.__name__, e)
        return
    if not cancelled.is_set():
        update(rid, lambda rv: rv.update(model=chain.current))
    log("Running %d agents on %d documents: %d checks." % (len(r["agents"]), len(r["documents"]), len(tasks)))
    stop = threading.Event()
    lock = threading.Lock()

    def one(task):
        i, aid = task
        doc, agent = r["documents"][i], agents.BY_ID[aid]
        found, dropped, err = [], [], None
        if stop.is_set() or cancelled.is_set():
            err = "stopped after an earlier Gemini error."
        else:
            try:
                found, dropped = gemini.check_document(
                    doc, chain, lambda m: log("%s, %s agent: %s" % (doc["path"], agent["name"], m)), agent)
            except gemini.GeminiError as e:
                err = str(e)
                log("%s, %s agent: %s" % (doc["path"], agent["name"], e))
                stop.set()
            except Exception as e:
                err = "%s: %s" % (e.__class__.__name__, e)
        with lock:
            if err:
                out["problems"].setdefault(i, []).append("%s agent: %s" % (agent["name"], err))
            out["found"].append((i, aid, found, dropped))

        def f(rv):
            if not cancelled.is_set():
                rv["done"] += 1
        update(rid, f)

    # Website and marketing documents come first in the list, so they are checked first.
    with ThreadPoolExecutor(max_workers=int(s.get("parallel", 2 if r.get('url') else 8))) as pool:
        list(pool.map(one, tasks))


def _finish(rid, out, log):
    chain, problems = out["chain"], out["problems"]

    def finish(rv):
        seen = {(x["doc"], x["item_id"], x["paragraph"]) for x in rv["issues"]}
        for i, aid, found, dropped in out["found"]:
            for x in found:
                k = (i, x["item_id"], x["paragraph"])
                if k in seen:
                    continue
                seen.add(k)
                it = checklist.BY_ID[x["item_id"]]
                severity = 'Informational' if x.get('finding_type') == 'Information needed' else it['severity']
                rv["issues"].append(dict(x, doc=i, agent=aid, severity=severity, original_severity=severity,
                                         decision="Not reviewed", state="Open", counseling="", remediation="",
                                         finding_type=x.get("finding_type", "Potential red flag"),
                                         item=dict(it)))
            for raw, why in dropped:
                rv["dropped"].append({"doc": i, "agent": aid, "raw": raw, "why": why})
        rv["done"] = rv.get("tasks", rv["done"])
        for i, d in enumerate(rv["documents"]):
            d["status"] = "Not checked: " + problems[i][0] if i in problems else "Checked"
        rank = {sv: n for n, sv in enumerate(checklist.SEVERITIES)}
        rv["issues"].sort(key=lambda x: (rank[x["severity"]], rv["documents"][x["doc"]]["part"] != "web",
                                         x["item_id"], x["doc"], x["paragraph"]))
        for n, x in enumerate(rv["issues"], 1):
            x["n"] = n
        rv["model"] = ", ".join(chain.used) or chain.current
        failed = len(problems)
        rv["status"] = "Failed" if failed == len(rv["documents"]) else "Done"
        if failed:
            rv["error"] = "%d of %d documents were not fully checked. First reason: %s" % (
                failed, len(rv["documents"]), problems[min(problems)][0])
        rv["finished"] = time.time()
    update(rid, finish)
    if chain.used:
        st = settings.load()
        st["model"] = chain.used[-1]
        settings.save(st)
    log("Finished.")


def counts(r, issues=None):
    issues = r["issues"] if issues is None else issues
    table = {a: {s: 0 for s in checklist.SEVERITIES} for a in checklist.AREAS}
    for x in issues:
        if state(x) != "Dismissed":
            area = checklist.item_of(x)["area"]
            table.setdefault(area, {s: 0 for s in checklist.SEVERITIES})[x["severity"]] += 1
    return table
