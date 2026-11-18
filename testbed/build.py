#!/usr/bin/env python3
"""Build the test companies and their answer keys from the specs in testbed/specs.

Run: python3 testbed/build.py
"""
import html
import importlib.util
import json
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from redflag import checklist, reader  # noqa: E402
from redflag.gemini import norm  # noqa: E402

OUT = os.path.join(HERE, "companies")
MARK = re.compile(r"\[\[([A-Z0-9,@\-]+)\|(.+?)\]\]")


def strip(text, found):
    def sub(m):
        found.append((m.group(1), m.group(2)))
        return m.group(2)
    return MARK.sub(sub, text)


def inline(t):
    return html.escape(t, quote=False)


BRANDS = {"lanternway": "#2f5d62", "petalcycle": "#a8466b", "corvane": "#22406b", "tidemark": "#1f6f8b", "larkspur": "#5a4b8a"}


def site_css(color):
    return """<style>
*{box-sizing:border-box} body{margin:0;font:17px/1.6 "Avenir Next","Segoe UI",Helvetica,sans-serif;color:#1d2328;background:#fff}
header{display:flex;align-items:center;gap:2rem;flex-wrap:wrap;padding:1rem 6vw;border-bottom:1px solid #e6e8ea;background:#fff}
header strong{display:flex;align-items:center;gap:.6rem;font-size:1.3rem;color:%(c)s}
header nav{display:flex;flex-wrap:wrap;gap:1.4rem} header nav a{color:#1d2328;text-decoration:none;font-size:15px}
main{max-width:60rem;margin:0 auto;padding:3rem 6vw 4rem}
.hero{background:%(tint)s;padding:3.5rem 6vw;display:grid;grid-template-columns:minmax(0,1.2fr) minmax(0,1fr);gap:3rem;align-items:center}
.hero h1{font-size:3rem} .hero p{font-size:1.15rem;color:#2c3640} .hero .art{width:100%%;max-width:420px;justify-self:end}
.hero + main{padding-top:2rem}
h1{font-size:2.6rem;line-height:1.15;margin:0 0 1.2rem;color:#111} h2{font-size:1.4rem;margin:2.2rem 0 .6rem;color:%(c)s}
p{margin:.7rem 0;max-width:42rem} ul{padding-left:1.2rem} li{margin:.3rem 0}
main>p:first-of-type{font-size:1.2rem;color:#3b4650}
.btn{display:inline-block;background:%(c)s;color:#fff;padding:.75rem 1.4rem;border-radius:6px;text-decoration:none;font-weight:600;margin-top:.8rem}
footer{padding:2rem 6vw;background:#f4f6f7;color:#5b6670;font-size:14px} footer a{color:#5b6670;margin-left:.8rem}
</style>""" % {"c": color, "tint": tint(color)}


def tint(color, amount=0.88):
    c = color.lstrip("#")
    rgb = [int(c[i:i + 2], 16) for i in (0, 2, 4)]
    return "#" + "".join("%02x" % int(v + (255 - v) * amount) for v in rgb)


def hero_art(color):
    """A simple product illustration: an app window with a chart and cards, in the brand color."""
    t = tint(color, 0.75)
    return ('<svg class="art" viewBox="0 0 360 260" aria-hidden="true"><rect x="10" y="10" width="340" height="240" rx="14" fill="#fff" '
            'stroke="%(t)s" stroke-width="2"/><rect x="10" y="10" width="340" height="34" rx="14" fill="%(c)s"/>'
            '<circle cx="34" cy="27" r="5" fill="#fff" opacity=".7"/><circle cx="52" cy="27" r="5" fill="#fff" opacity=".5"/>'
            '<rect x="30" y="64" width="130" height="14" rx="4" fill="%(t)s"/><rect x="30" y="86" width="90" height="10" rx="4" fill="%(t)s"/>'
            '<polyline points="30,200 80,170 120,182 170,140 215,152 260,110 330,124" fill="none" stroke="%(c)s" stroke-width="5" '
            'stroke-linecap="round" stroke-linejoin="round"/><rect x="200" y="60" width="130" height="56" rx="8" fill="%(t)s"/>'
            '<rect x="214" y="74" width="60" height="10" rx="3" fill="%(c)s"/><rect x="214" y="92" width="96" height="8" rx="3" fill="#fff"/>'
            '<rect x="30" y="216" width="300" height="16" rx="5" fill="%(t)s"/></svg>') % {"c": color, "t": t}


MARKS = {
    # Simple symbols drawn in a 40 x 40 box, one per company.
    "lanternway": '<rect x="9" y="6" width="22" height="30" rx="9" fill="none" stroke="{c}" stroke-width="4"/>'
                  '<circle cx="20" cy="22" r="5.5" fill="{a}"/><rect x="15" y="2" width="10" height="5" rx="2" fill="{c}"/>',
    "petalcycle": '<ellipse cx="20" cy="11" rx="6" ry="10" fill="{c}"/><ellipse cx="11" cy="25" rx="6" ry="10" fill="{a}" '
                  'transform="rotate(-60 11 25)"/><ellipse cx="29" cy="25" rx="6" ry="10" fill="{c}" opacity=".7" '
                  'transform="rotate(60 29 25)"/>',
    "corvane": '<path d="M4 30 L20 8 L36 30" fill="none" stroke="{c}" stroke-width="6" stroke-linejoin="round"/>'
               '<circle cx="20" cy="31" r="5" fill="{a}"/>',
    "tidemark": '<path d="M2 16 Q11 6 20 16 T38 16" fill="none" stroke="{c}" stroke-width="5" stroke-linecap="round"/>'
                '<path d="M2 28 Q11 18 20 28 T38 28" fill="none" stroke="{a}" stroke-width="5" stroke-linecap="round"/>',
    "larkspur": '<circle cx="20" cy="7" r="5" fill="{c}"/><circle cx="14" cy="18" r="5" fill="{a}"/>'
                '<circle cx="26" cy="18" r="5" fill="{c}" opacity=".8"/><circle cx="20" cy="29" r="5" fill="{a}"/>'
                '<rect x="18.5" y="31" width="3" height="8" fill="{c}"/>',
}
ACCENTS = {"lanternway": "#e0a43a", "petalcycle": "#e98aa8", "corvane": "#2fa4d8", "tidemark": "#48b6c9", "larkspur": "#8fd18a"}


def mark_svg(slug, color, size=34):
    m = MARKS.get(slug, '<rect x="4" y="4" width="32" height="32" rx="8" fill="{c}"/>')
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 40 40" aria-hidden="true">%s</svg>'
            % (size, size, m.format(c=color, a=ACCENTS.get(slug, color))))


def render_site_page(c, pages, fname, title, blocks, scripts, found):
    nav = " ".join('<a href="%s">%s</a>' % (p[0], html.escape(p[1])) for p in pages if p[0] not in ("privacy.html", "terms.html"))
    head_scripts = "\n".join('<script async src="%s"></script>' % html.escape(strip(s, found)) for s in scripts)
    body = []
    hero = []
    if blocks and blocks[0].startswith("# "):
        rest = blocks[1:]
        take = []
        while rest and len(take) < 3 and not rest[0].startswith(("## ", "- ")):
            take.append(rest.pop(0))
        hero = [blocks[0]] + take
        blocks = rest
    in_list = False
    for b in blocks:
        b = strip(b, found)
        if b.startswith("- "):
            if not in_list:
                body.append("<ul>")
                in_list = True
            body.append("<li>%s</li>" % inline(b[2:]))
            continue
        if in_list:
            body.append("</ul>")
            in_list = False
        if b.startswith("# "):
            body.append("<h1>%s</h1>" % inline(b[2:]))
        elif b.startswith("## "):
            body.append("<h2>%s</h2>" % inline(b[3:]))
        elif b.startswith("[button] "):
            body.append('<p><a class="btn" href="#">%s</a></p>' % inline(b[9:]))
        else:
            body.append("<p>%s</p>" % inline(b))
    if in_list:
        body.append("</ul>")
    hero_html = ""
    if hero:
        parts = []
        for h in hero:
            h = strip(h, found)
            if h.startswith("# "):
                parts.append("<h1>%s</h1>" % inline(h[2:]))
            elif h.startswith("[button] "):
                parts.append('<p><a class="btn" href="#">%s</a></p>' % inline(h[9:]))
            else:
                parts.append("<p>%s</p>" % inline(h))
        hero_html = '<section class="hero"><div>%s</div>%s</section>' % ("\n".join(parts), hero_art(c["brand"]))
    return """<!doctype html>
<!-- %s -->
<html lang="en"><head><meta charset="utf-8"><title>%s | %s</title>
%s
%s
</head><body>
<header><strong>%s%s</strong>
<nav>%s</nav></header>
%s
<main>
%s
</main>
<footer><small>Copyright 2026 %s. <a href="privacy.html">Privacy Policy</a> <a href="terms.html">Terms of Service</a></small></footer>
</body></html>
""" % ("Synthetic test document. Fictional company created for testing.", html.escape(title), html.escape(c["short"]),
       head_scripts, site_css(c["brand"]), mark_svg(c["slug"], c["brand"]), html.escape(c["short"]), nav, hero_html, "\n".join(body),
       html.escape(c["legal"]))


def render_html_doc(title, blocks, found):
    body = []
    for b in blocks:
        b = strip(b, found)
        if b.startswith("# "):
            body.append("<h1>%s</h1>" % inline(b[2:]))
        elif b.startswith("## "):
            body.append("<h2>%s</h2>" % inline(b[3:]))
        elif b.startswith("[button] "):
            body.append('<p><a href="#">%s</a></p>' % inline(b[9:]))
        else:
            body.append("<p>%s</p>" % inline(b))
    return "<!doctype html>\n<!-- Synthetic test document. Fictional company created for testing. -->\n" \
           "<html><head><meta charset=\"utf-8\"><title>%s</title></head><body>\n%s\n</body></html>\n" % (
               html.escape(title), "\n".join(body))


def render_text(blocks, found):
    out = []
    for b in blocks:
        b = strip(b, found)
        if b.startswith("# ") or b.startswith("## "):
            out.append(b.lstrip("#").strip().upper())
        else:
            out.append(b)
    return "\n\n".join(out) + "\n"


def locate(path, raw, found, key_issues, prefix):
    doc, why = reader.read_file(path, raw.encode())
    assert doc, (path, why)
    for ids, text in found:
        t = norm(text)
        hits = [i for i, p in enumerate(doc["paragraphs"], 1) if t in norm(p["text"])]
        assert len(hits) == 1, "%s: trigger found %d times: %r" % (path, len(hits), text)
        n = hits[0]
        heading = doc["paragraphs"][n - 1]["heading"]
        for one in ids.split(","):
            iid, _, sev_override = one.partition("@")
            it = checklist.BY_ID[iid]
            assert doc["part"] in it["parts"], "%s: %s does not apply to %s" % (path, iid, doc["part"])
            key_issues.append({
                "key_id": "%s-%02d" % (prefix, len(key_issues) + 1),
                "issue_id": iid, "title": it["title"], "domain": it["area"], "jurisdiction": it["jurisdiction"],
                "severity": sev_override or it["severity"], "authority": it["authority"],
                "document": path, "paragraph": n,
                "location": "%s, paragraph %d%s" % (path, n, " (under \"%s\")" % heading if heading else ""),
                "trigger": text, "remediation": it["fix"],
            })
    return doc


def build(spec):
    C = spec.COMPANY
    c = dict(C["facts"], brand=BRANDS.get(C["slug"], "#33475b"), slug=C["slug"])
    folder = os.path.join(OUT, C["slug"])
    shutil.rmtree(folder, ignore_errors=True)
    os.makedirs(folder)
    with open(os.path.join(folder, "logo.svg"), "w") as f:
        f.write(mark_svg(C["slug"], c["brand"], 128))
    key = {"company": C["company"], "business": C["business"], "held_out": C.get("held_out", False),
           "matter": C.get("matter", ""),
           "documents": [], "clean_documents": [], "issues": []}
    prefix = C["prefix"]
    outputs = []
    pages = C["website"]
    for fname, title, blocks, scripts in pages:
        found = []
        raw = render_site_page(c, pages, fname, title, blocks, scripts, found)
        outputs.append(("website/" + fname, raw, found))
    for rel, blocks in C["files"]:
        found = []
        title = next((b[2:] for b in blocks if b.startswith("# ")), rel)
        raw = render_html_doc(title, blocks, found) if rel.endswith(".html") else render_text(blocks, found)
        outputs.append((rel, raw, found))
    for rel, raw, found in outputs:
        p = os.path.join(folder, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w") as f:
            f.write(raw)
        doc = locate(rel, raw, found, key["issues"], prefix)
        assert doc["kind"] == rel.split("/")[0].rstrip("s") or (doc["kind"] == "contract" and rel.startswith("contracts")), \
            "%s read as %s" % (rel, doc["kind"])
        key["documents"].append(rel)
        if not found:
            key["clean_documents"].append(rel)
    with open(os.path.join(folder, "answer_key.json"), "w") as f:
        json.dump(key, f, indent=1)
    n_web = len(pages)
    n_docs = len(C["files"])
    sevs = {s: len([i for i in key["issues"] if i["severity"] == s]) for s in checklist.SEVERITIES}
    print("%-28s website pages %2d, other documents %2d, planted issues %2d (%s), clean files %d" % (
        C["company"], n_web, n_docs, len(key["issues"]),
        ", ".join("%s %d" % (k, v) for k, v in sevs.items()), len(key["clean_documents"])))
    assert 8 <= n_web <= 15 and 18 <= n_docs <= 25, C["company"]


def main():
    specs_dir = os.path.join(HERE, "specs")
    sys.path.insert(0, HERE)
    for name in sorted(os.listdir(specs_dir)):
        if name.endswith(".py") and not name.startswith("_"):
            s = importlib.util.spec_from_file_location(name[:-3], os.path.join(specs_dir, name))
            mod = importlib.util.module_from_spec(s)
            s.loader.exec_module(mod)
            build(mod)


if __name__ == "__main__":
    main()
