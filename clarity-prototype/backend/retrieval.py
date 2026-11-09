"""Per-agent block retrieval. BM25 over blocks, plus pattern hits and required regions.

No model or network is needed. Each agent gets only the blocks likely to matter
to its inventory, so a page is not read sixteen times.
"""
import math
import re
from collections import Counter

from . import lexicon

STOP = frozenset("a an and are as at be by do does for from has have how if in into is it its of on or that the their this to was were what when where which who will with your you not any all can may than then there these those such other more most".split())
TOKEN = re.compile(r"[a-z0-9$%']+")


def stem(word):
    for suffix in ("ing", "ed", "es", "s", "ly"):
        if len(word) > len(suffix) + 3 and word.endswith(suffix):
            return word[:-len(suffix)]
    return word


def tokens(text):
    return [stem(t) for t in TOKEN.findall(text.lower()) if t not in STOP and len(t) > 1]


class Index:
    def __init__(self, blocks):
        self.blocks = blocks
        self.terms = [Counter(tokens(b["text"] + " " + " ".join(b.get("headings", [])[-1:]))) for b in blocks]
        self.length = [sum(c.values()) or 1 for c in self.terms]
        self.avg = (sum(self.length) / len(self.length)) if blocks else 1
        df = Counter()
        for c in self.terms:
            df.update(c.keys())
        n = len(blocks)
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}

    def score(self, query_terms, k1=1.4, b=0.75):
        result = []
        for i, counts in enumerate(self.terms):
            s = 0.0
            for t in query_terms:
                tf = counts.get(t)
                if tf:
                    s += self.idf.get(t, 0) * tf * (k1 + 1) / (tf + k1 * (1 - b + b * self.length[i] / self.avg))
            result.append(s)
        return result


def query_for(agent):
    """Terms from every item question in the agent's inventory."""
    counts = Counter()
    for item in agent["items"]:
        counts.update(tokens(item["question"].split("Obtain")[0]))
    # Keep the most characteristic terms, not every word.
    return [t for t, _ in counts.most_common(40)]


def select(agent, index, top_k=14, min_score=4.0):
    """Return [{block, reasons}] ordered by position. reasons says why it was chosen."""
    chosen = {}

    def add(i, reason):
        chosen.setdefault(i, []).append(reason)

    for i, block in enumerate(index.blocks):
        for ids, label in lexicon.hits(agent["id"], block["text"]):
            add(i, {"via": "pattern", "label": label, "inventory_ids": ids})
        if block["region"] in lexicon.ALWAYS.get(agent["id"], ()) and len(block["text"]) > 25:
            add(i, {"via": "region", "label": block["region"], "inventory_ids": []})
    scores = index.score(query_for(agent))
    ranked = sorted(range(len(scores)), key=lambda i: -scores[i])
    kept = 0
    for i in ranked:
        if scores[i] < min_score or kept >= top_k:
            break
        if i not in chosen:
            add(i, {"via": "retrieval", "label": f"score {scores[i]:.1f}", "inventory_ids": []})
        kept += 1
    return [{"block": index.blocks[i], "reasons": chosen[i]} for i in sorted(chosen)]
