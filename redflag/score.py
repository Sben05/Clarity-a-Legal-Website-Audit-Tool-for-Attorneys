"""Compare a review's issues with an answer key.

A found issue matches a key entry when the checklist id and document are the same and
either the paragraph is the same or the quote overlaps the key's trigger language.
Scores use every issue Gemini reported, before any attorney decision.
"""
from .gemini import norm


def _base(p):
    return p.split("/")[-1]


def _overlap(a, b):
    a, b = norm(a), norm(b)
    return bool(a and b) and (a in b or b in a)


def score(r):
    key = r.get("answer_key")
    if not key:
        return None
    docs = r["documents"]
    found = r["issues"]
    selected = {_base(d["path"]) for d in docs}
    key = dict(key, issues=[k for k in key["issues"] if _base(k["document"]) in selected],
               clean_documents=[p for p in key.get("clean_documents", []) if _base(p) in selected])
    hit_key, hit_found = set(), set()
    for ki, k in enumerate(key["issues"]):
        for fi, f in enumerate(found):
            if f["item_id"] == k["issue_id"] and _base(docs[f["doc"]]["path"]) == _base(k["document"]) and \
                    (f["paragraph"] == k["paragraph"] or _overlap(f["quote"], k["trigger"])):
                hit_key.add(ki)
                hit_found.add(fi)

    def recall(sev=None):
        ks = [i for i, k in enumerate(key["issues"]) if sev is None or k["severity"] == sev]
        return len([i for i in ks if i in hit_key]), len(ks)

    clean = {_base(p) for p in key.get("clean_documents", [])}
    on_clean = [f for f in found if _base(docs[f["doc"]]["path"]) in clean]
    checked = {_base(d["path"]) for d in docs if d["status"] == "Checked"}
    return {
        "critical": recall("Critical"),
        "all": recall(),
        "precision": (len(hit_found), len(found)),
        "clean_docs": len(clean),
        "on_clean": len(on_clean),
        "missed": [k for i, k in enumerate(key["issues"]) if i not in hit_key],
        "extra": [f for i, f in enumerate(found) if i not in hit_found],
        "unchecked": sorted({_base(k["document"]) for k in key["issues"]} - checked),
        "held_out": key.get("held_out", False),
    }


def pct(pair):
    a, b = pair
    return "n/a" if not b else "%d%%" % round(100.0 * a / b)
