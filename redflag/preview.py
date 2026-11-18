"""Page preview: the stored page as it looked, with issues highlighted in place.

The site's own scripts are removed and blocked by a content security policy; only our small highlighter
runs. Images and styles still load from the live site through a <base> tag, so pages look like the real site.
Text documents (contracts, entity documents) are shown as a plain page.
"""
import html
import json
import os
import re
import secrets
import urllib.parse

from . import checklist, review

SEV_COLORS = {"Critical": "#9a2a20", "Major": "#8a5a00", "Minor": "#55524b", "High": "#8a5a00", "Moderate": "#55524b", "Informational": "#30516b"}


def _sanitize(raw):
    raw = re.sub(r"(?is)<script\b.*?</script\s*>", "", raw)
    raw = re.sub(r"(?is)<script\b[^>]*/?>", "", raw)
    raw = re.sub(r"(?is)</?noscript[^>]*>", "", raw)
    raw = re.sub(r"(?is)<meta[^>]+http-equiv\s*=\s*[\"']?refresh[^>]*>", "", raw)
    raw = re.sub(r"(?is)<base\b[^>]*>", "", raw)
    raw = re.sub(r"""(?is)\son[a-z]+\s*=\s*("[^"]*"|'[^']*'|[^\s>]+)""", "", raw)
    raw = re.sub(r"(?is)(href|src|action)\s*=\s*([\"'])\s*javascript:[^\"']*\2", r'\1="#"', raw)
    return raw


def _text_page(doc):
    e = html.escape
    out = ["<!doctype html><html><head><meta charset=utf-8><style>",
           "body{background:#fffdf8;color:#1b1b1b;font:16px/1.6 Charter,Georgia,serif;margin:0;padding:2.5rem 3rem;}",
           "main{max-width:46rem;margin:0 auto;} h1{font-size:1.15rem;border-bottom:1px solid #d6d1c4;padding-bottom:.4rem;}",
           "p{margin:.6rem 0;} p.h{font-weight:700;margin-top:1.4rem;} .n{color:#a09a8c;font-size:12px;margin-right:.6rem;}",
           "</style></head><body><main><h1>%s</h1>" % e(doc["path"])]
    for n, p in enumerate(doc["paragraphs"], 1):
        is_head = p["heading"] == p["text"]
        out.append("<p%s><span class=n>%d</span>%s</p>" % (" class=h" if is_head else "", n, e(p["text"])))
    out.append("</main></body></html>")
    return "".join(out)


def _key(url):
    p = urllib.parse.urlsplit(url)
    return (p.netloc.lower().replace("www.", "") + p.path.rstrip("/")).lower()


def render(r, i):
    """Return (html, nonce) for document i of review r, or None."""
    if not 0 <= i < len(r["documents"]):
        return None
    doc = r["documents"][i]
    raw_path = os.path.join(review.raw_dir(r["id"]), doc.get("raw", "")) if doc.get("raw") else ""
    is_html = doc["path"].lower().endswith((".html", ".htm")) and raw_path and os.path.exists(raw_path)
    if is_html:
        with open(raw_path, "rb") as f:
            page = _sanitize(f.read().decode("utf-8", "replace"))
    else:
        page = _text_page(doc)
    nonce = secrets.token_urlsafe(12)

    pages = {}
    for j, d in enumerate(r["documents"]):
        if d.get("url"):
            pages[_key(d["url"])] = j
        pages[d["path"].split("/")[-1].lower()] = j
    issues = [{"n": x["n"], "quote": x["quote"], "severity": x["severity"], "decision": "Dismissed" if x.get("state") == "Dismissed" or x["decision"] == "Dismissed" else x["decision"],
               "title": checklist.item_of(x)["title"]} for x in r["issues"] if x["doc"] == i]
    data = {"issues": issues, "pages": pages, "colors": SEV_COLORS, "self": i}

    style = """<style>
mark.rf-mark{background:#f6e3a1 !important;color:inherit !important;cursor:pointer;outline:2px solid var(--rf);outline-offset:1px;padding:0 1px;}
.rf-block{outline:2px solid var(--rf) !important;outline-offset:3px;background:rgba(246,227,161,.45) !important;cursor:pointer;}
.rf-tag{display:inline-block;font:700 11px/16px Menlo,monospace;color:#fff !important;background:var(--rf);padding:0 4px;margin-right:3px;
  vertical-align:2px;border-radius:2px;cursor:pointer;text-decoration:none !important;}
.rf-active{outline-width:4px !important;}
.rf-dismissed{background:transparent !important;outline-style:dashed !important;opacity:.75;}
</style>"""
    script = """<script nonce="%s">
(function () {
  var D = %s;
  function norm(s) {
    return s.replace(/[\\u2018\\u2019]/g, "'").replace(/[\\u201c\\u201d]/g, '"').replace(/[\\u2013\\u2014]/g, '-')
            .replace(/\\s+/g, ' ').trim().toLowerCase();
  }
  function esc(s) { return s.replace(/[.*+?^${}()|[\\]\\\\]/g, '\\\\$&'); }
  function pattern(q) {
    var words = norm(q).split(' ').map(function (w) {
      return esc(w).replace(/'/g, "['\\u2018\\u2019]").replace(/"/g, '["\\u201c\\u201d]').replace(/-/g, '[-\\u2013\\u2014]');
    });
    return new RegExp(words.join('\\\\s+'), 'i');
  }
  function deepest(q) {
    var best = null, nq = norm(q);
    var all = document.body ? document.body.getElementsByTagName('*') : [];
    for (var k = 0; k < all.length; k++) {
      var el = all[k];
      if (/^(SCRIPT|STYLE|HEAD|TITLE)$/.test(el.tagName)) continue;
      if (norm(el.textContent || '').indexOf(nq) >= 0) best = el;
    }
    return best;
  }
  function tag(issue) {
    var t = document.createElement('span');
    t.className = 'rf-tag'; t.textContent = issue.n; t.style.setProperty('--rf', D.colors[issue.severity]);
    t.setAttribute('data-n', issue.n); t.title = issue.title;
    return t;
  }
  var found = [], missing = [];
  D.issues.forEach(function (issue) {
    var el = deepest(issue.quote);
    if (!el) { missing.push(issue.n); return; }
    var re = pattern(issue.quote), done = false;
    var walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT, null);
    var node;
    while (!done && (node = walker.nextNode())) {
      var m = re.exec(node.data);
      if (!m) continue;
      var after = node.splitText(m.index);
      after.splitText(m[0].length);
      var mark = document.createElement('mark');
      mark.className = 'rf-mark' + (issue.decision === 'Dismissed' ? ' rf-dismissed' : '');
      mark.setAttribute('data-n', issue.n); mark.title = issue.title;
      mark.style.setProperty('--rf', D.colors[issue.severity]);
      after.parentNode.insertBefore(mark, after);
      mark.appendChild(after);
      mark.parentNode.insertBefore(tag(issue), mark);
      done = true;
    }
    if (!done) {
      el.classList.add('rf-block');
      if (issue.decision === 'Dismissed') el.classList.add('rf-dismissed');
      el.setAttribute('data-n', issue.n); el.style.setProperty('--rf', D.colors[issue.severity]);
      el.insertBefore(tag(issue), el.firstChild);
    }
    found.push(issue.n);
  });
  function focus(n) {
    var hits = document.querySelectorAll('[data-n="' + n + '"]');
    Array.prototype.forEach.call(document.querySelectorAll('.rf-active'), function (x) { x.classList.remove('rf-active'); });
    Array.prototype.forEach.call(hits, function (x) { if (!x.classList.contains('rf-tag')) x.classList.add('rf-active'); });
    if (hits.length) hits[hits.length - 1].scrollIntoView({block: 'center'});
  }
  function key(u) {
    try { var p = new URL(u, document.baseURI); return (p.host.replace(/^www\\./, '') + p.pathname.replace(/\\/$/, '')).toLowerCase(); }
    catch (e) { return ''; }
  }
  document.addEventListener('click', function (ev) {
    var hit = ev.target.closest('[data-n]');
    if (hit) { ev.preventDefault(); ev.stopPropagation(); parent.postMessage({rf: 'issue', n: +hit.getAttribute('data-n')}, '*'); return; }
    var a = ev.target.closest('a[href]');
    if (a) {
      ev.preventDefault();
      var href = a.getAttribute('href') || '';
      if (href.charAt(0) === '#') { var t = document.getElementById(href.slice(1)); if (t) t.scrollIntoView(); return; }
      var k = key(href), base = (href.split('?')[0].split('#')[0].split('/').pop() || '').toLowerCase();
      var doc = D.pages[k] !== undefined ? D.pages[k] : D.pages[base];
      if (base && D.pages[base + '.html'] !== undefined && doc === undefined) doc = D.pages[base + '.html'];
      parent.postMessage(doc !== undefined ? {rf: 'open', doc: doc} : {rf: 'outside', url: a.href}, '*');
    }
  }, true);
  document.addEventListener('submit', function (ev) { ev.preventDefault(); }, true);
  window.addEventListener('message', function (ev) { if (ev.data && ev.data.rf === 'focus') focus(ev.data.n); });
  parent.postMessage({rf: 'ready', found: found, missing: missing}, '*');
})();
</script>""" % (nonce, json.dumps(data).replace("</", "<\\/"))

    base = '<base href="%s">' % html.escape(doc["url"]) if doc.get("url") else ""
    head = re.search(r"(?is)<head[^>]*>", page)
    if head:
        page = page[:head.end()] + base + page[head.end():]
    else:
        page = base + page
    if re.search(r"(?is)</body\s*>", page):
        page = re.sub(r"(?is)</body\s*>", lambda m: style + script + m.group(0), page, count=1)
    else:
        page += style + script
    return page, nonce


def csp(nonce):
    return ("default-src * data: blob: 'unsafe-inline'; script-src 'nonce-%s'; object-src 'none'; "
            "form-action 'none'; frame-ancestors 'self'" % nonce)
