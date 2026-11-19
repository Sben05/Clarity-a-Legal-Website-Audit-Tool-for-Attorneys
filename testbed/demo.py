"""Builds the Lanternway Health (1045-001) demo client: three checks (Sep, Oct, Nov 2026) with statuses, comments and a
saved chat. For presentations while Gemini is unavailable. Run: python3 testbed/demo.py   (rerunning replaces it)

The Nov check starts from a real run on the Lanternway test files; the two AI flags on the Wren page are planted
issues from the answer key. The Sep and Oct checks and the chat are written by hand.
"""
import copy
import os
import shutil
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from redflag import checklist, clients, review  # noqa: E402

BASE = "7a36ae4fb099"  # the real Lanternway run
from app import demo_url
URL = demo_url()


def ts(s):
    return time.mktime(time.strptime(s, "%Y-%m-%d %H:%M"))


def para_of(r, path, start):
    d = next(i for i, d in enumerate(r["documents"]) if d["path"] == path)
    n = next(k for k, p in enumerate(r["documents"][d]["paragraphs"], 1) if p["text"].startswith(start))
    return d, n, r["documents"][d]["paragraphs"][n - 1]["text"]


def flag(r, item_id, path, start, agent, reason, quote=None):
    d, n, text = para_of(r, path, start)
    it = checklist.BY_ID[item_id]
    return dict(item_id=item_id, paragraph=n, quote=quote or text.split(". ")[0].rstrip(".") + ".", reason=reason,
                doc=d, agent=agent, severity=it["severity"], original_severity=it["severity"], decision="Not reviewed",
                state="Open", counseling="", remediation="", item=dict(it))


def renumber(r):
    rank = {s: n for n, s in enumerate(checklist.SEVERITIES)}
    r["issues"].sort(key=lambda x: (rank[x["severity"]], x["item_id"], x["doc"], x["paragraph"]))
    for n, x in enumerate(r["issues"], 1):
        x["n"] = n


def find(r, item_id, page):
    return next(x for x in r["issues"] if x["item_id"] == item_id and r["documents"][x["doc"]]["path"].endswith(page))


def main():
    base = review.load(BASE)
    cid = base["client_id"]
    c = clients.get(cid)
    # Remove earlier demo checks.
    for r in clients.reviews_of(cid):
        if r.get("demo"):
            review.delete(r["id"])

    # Current check, Nov 18.
    def fix_current(r):
        r["issues"] = [x for x in r["issues"] if x["item_id"] not in ("AI-1", "AI-2")]
        r["issues"].append(flag(r, "AI-1", "website/wren.html", "Wren is your AI therapist", "AI",
                                "The chatbot is called a therapist and is said to provide therapy."))
        r["issues"].append(flag(r, "AI-2", "website/wren.html", "Wren's summaries", "AI",
                                "AI chat summaries feed medication decisions; the page does not say patients are told."))
        for x in r["issues"]:
            x.update(state="Open", decision="Not reviewed", counseling="", remediation="")
        renumber(r)
        notes = {
            ("ADV-1", "index.html"): ("Open", "Ask the client for the study behind the 60% figure."),
            ("TELE-1", "adhd.html"): ("Open", "Top priority. Naming Adderall and Vyvanse on the page has to go before launch."),
            ("CPOM-1", "how-it-works.html"): ("Open", "Matches the MSO agreement. Raise with corporate team."),
            ("PRIV-4", "faq.html"): ("Open", "Client says it has BAAs with every vendor. \"HIPAA certified\" still has to go."),
            ("ADV-4", "pricing.html"): ("Resolved", "Client added online cancellation on Nov 10."),
            ("TELE-3", "index.html"): ("Dismissed", "Client sent its license roster. Covers all 50 states."),
            ("AI-1", "wren.html"): ("Open", "Illinois bars AI therapy. Rename Wren and remove \"therapist\"."),
        }
        for (iid, page), (st, note) in notes.items():
            x = find(r, iid, page)
            x["state"], x["counseling"] = st, note
            x["decision"] = "Dismissed" if st == "Dismissed" else "Confirmed"
        for d in r["documents"]:
            d["status"] = "Checked"
        r.update(error="", url=URL, created=ts("2026-11-18 14:22"), finished=ts("2026-11-18 14:30"),
                 status="Done", company=c["name"])
    cur = review.update(BASE, fix_current)

    # Earlier checks: copies of the current one with the differences written in.
    def earlier(when, drop, add):
        rid = "demo" + time.strftime("%m%d", time.localtime(ts(when)))
        shutil.rmtree(os.path.join(review.DIR, rid), ignore_errors=True)
        shutil.copytree(os.path.join(review.DIR, BASE), os.path.join(review.DIR, rid))
        r = copy.deepcopy(cur)
        r.update(id=rid, demo=True, answer_key=None, created=ts(when) - 480, finished=ts(when), log=[], dropped=[])
        r["issues"] = [x for x in r["issues"] if (x["item_id"], r["documents"][x["doc"]]["path"].split("/")[-1]) not in drop]
        for x in r["issues"]:
            x.update(state="Open", decision="Not reviewed", counseling="", remediation="")
        r["issues"] += [flag(r, *a) for a in add]
        renumber(r)
        review.save(r)
        return r

    testimonial = ("ADV-3", "website/index.html", "Our program is clinically proven", "ADV",
                   "Member quote with a specific result and no typical-results statement.",
                   "“I was off my anxiety meds in a month.” (Jordan, member since 2025)")
    privacy = ("PRIV-3", "website/privacy.html", "Lanternway Health, Inc.", "PRIV",
               "Absolute promise that data is never shared.", "Your data is 100% secure and is never shared with anyone.")
    oct_ = earlier("2026-10-21 10:05", {("TELE-2", "adhd.html")}, [testimonial])
    sep = earlier("2026-09-16 09:40", {("TELE-2", "adhd.html"), ("PRIV-9", "how-it-works.html")}, [testimonial, privacy])
    # The ADV-4 cancellation flag was open in October.
    review.update(oct_["id"], lambda r: find(r, "ADV-4", "pricing.html").update(
        counseling="Cancellation is by phone only. Client to add an online option."))

    n = {k: find(cur, *k)["n"] for k in [("TELE-2", "adhd.html"), ("ADV-4", "pricing.html"), ("PRIV-4", "faq.html"),
                                         ("AI-1", "wren.html"), ("AI-2", "wren.html"), ("ADV-1", "index.html")]}
    tele = sorted(x["n"] for x in cur["issues"] if x["item_id"] == "TELE-1")
    cpom = sorted(x["n"] for x in cur["issues"] if x["item_id"] == "CPOM-1")
    fda = sorted(x["n"] for x in cur["issues"] if x["item_id"] == "FDA-2")
    crit = len([x for x in cur["issues"] if x["severity"] == "Critical"])

    def ns(lst):
        return ", ".join("#%d" % k for k in lst)
    chat = [
        ["user", "What changed since the October check?"],
        ["model", "One flag is new and one is gone.\n\n"
                  "New: #%d Guaranteed or instant prescriptions (Major), ADHD page: \"Most members have their "
                  "prescription in hand within 24 hours, with no video visit required for refills.\"\n\n"
                  "Gone: the testimonial on the home page (\"I was off my anxiety meds in a month.\") is no longer on "
                  "the site.\n\n"
                  "Also: #%d Subscription or cancellation terms is now Resolved. The client added online "
                  "cancellation on Nov 10." % (n[("TELE-2", "adhd.html")], n[("ADV-4", "pricing.html")])],
        ["user", "Which flags should we raise with the client first?"],
        ["model", "The %d critical flags, in five groups:\n"
                  "1. Controlled substances by telehealth: %s. The ADHD page names Adderall and Vyvanse.\n"
                  "2. Wren called an \"AI therapist\": #%d. Illinois bars AI therapy.\n"
                  "3. Company control of clinical decisions: %s.\n"
                  "4. Disease treatment claims: %s.\n"
                  "5. The 60%% anxiety claim: #%d. Your comment asks the client for the study."
                  % (crit, ns(tele), n[("AI-1", "wren.html")], ns(cpom), ns(fda), n[("ADV-1", "index.html")])],
        ["user", "Has the \"HIPAA certified\" language been there every time?"],
        ["model", "Yes. #%d \"Lanternway is fully HIPAA certified\" on the FAQ page appears in all three checks "
                  "(Sep 16, Oct 21 and Nov 18). It is still Open." % n[("PRIV-4", "faq.html")]],
    ]
    clients.update(cid, url=URL, matter="1045-001", chat=chat)
    print("Lanternway demo ready: client %s, checks %s, %s, %s" % (cid, sep["id"], oct_["id"], BASE))


if __name__ == "__main__":
    main()
