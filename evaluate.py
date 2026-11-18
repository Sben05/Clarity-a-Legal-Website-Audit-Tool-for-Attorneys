"""Score every test company: python3 app.py eval"""
import json
import os
import time

from redflag import agents, review, score, settings

ROOT = os.path.dirname(os.path.abspath(__file__))
TESTBED = os.path.join(ROOT, "testbed", "companies")


def main(args):
    from app import read_folder
    s = settings.load()
    if not s.get("key") or not s.get("model"):
        print("Add a Gemini key in Settings first (run python3 app.py and open Settings).")
        return 1
    rows = []
    only = [a for a in args if not a.startswith("-")]
    for slug in sorted(os.listdir(TESTBED)):
        if only and slug not in only:
            continue
        folder = os.path.join(TESTBED, slug)
        with open(os.path.join(folder, "answer_key.json")) as f:
            key = json.load(f)
        r = review.create(key["company"], read_folder(folder), key)
        review.start(r["id"], set(range(len(r["documents"]))), {a["id"] for a in agents.AGENTS})
        while review.load(r["id"])["status"] in ("Queued", "Running"):
            time.sleep(2)
        r = review.load(r["id"])
        sc = score.score(r)
        rows.append((key["company"], "held out" if key.get("held_out") else "development", sc, r))
        print("%-22s %-12s critical found %-11s all found %-11s precision %-11s on clean docs %d  (%s)" % (
            key["company"], rows[-1][1], "%d/%d %s" % (*sc["critical"], score.pct(sc["critical"])),
            "%d/%d %s" % (*sc["all"], score.pct(sc["all"])), "%d/%d %s" % (*sc["precision"], score.pct(sc["precision"])),
            sc["on_clean"], r["status"] + (": " + r["error"] if r["error"] else "")))
    tot = lambda k, dev: (sum(x[2][k][0] for x in rows if (x[1] == "development") == dev),
                          sum(x[2][k][1] for x in rows if (x[1] == "development") == dev))
    for dev in (True, False):
        print("%s total: critical found %s, all found %s, precision %s" % (
            "Development" if dev else "Held-out", score.pct(tot("critical", dev)), score.pct(tot("all", dev)),
            score.pct(tot("precision", dev))))
    return 0
