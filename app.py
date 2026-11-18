#!/usr/bin/env python3
"""Clarity red flag review. Run: python3 app.py   Then open http://127.0.0.1:8765"""
import email.parser
import email.policy
import html
import http.cookies
import json
import mimetypes
import os
import re
import sys
import threading
import time
import urllib.parse
import uuid
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from redflag import agents, checklist, clients, gemini, knowledge, memo, preview, review, score, settings, inventory, website_rules  # noqa: F401

ROOT = os.path.dirname(os.path.abspath(__file__))
TESTBED = os.path.join(ROOT, "testbed", "companies")
PORT = int(os.environ.get("PORT", "8765"))
HOST = os.environ.get("HOST", "127.0.0.1")
DEMO_ROOT = os.path.join(ROOT, "demo-site", "dist")
PUBLIC_DEMO_URL = '/demo/'
e = html.escape

REQUIRE_LOGIN = True
# A new key on every start, so the app always opens at the start screen, even if the browser kept an old session.
SESSION = __import__("secrets").token_hex(12)
PRESENTATION_CLIENTS = [
    ('Alder Behavioral Health', '1082-001'),
    ('Cedarbridge Medical Group', '1137-002'),
    ('Evermere Digital Therapeutics', '1204-001'),
    ('Harborstone Care', '1268-003'),
    ('Juniper Ridge Diagnostics', '1325-001'),
]
RETIRED_PRESENTATION_CLIENTS = {
    'LumaPath Health', 'Meridian Grove Pediatrics', 'Northvale Remote Care',
    'Oakwell Clinical Systems', "Solstice Women's Health", 'Veridian Recovery Partners',
    'Willowcrest Health Technologies',
}
DISCLAIMER = ("Clarity is an internal attorney work tool. Its output is a preliminary draft prepared with software from "
              "information provided by the client or collected from public sources, which has not been independently "
              "verified. It may be incomplete or inaccurate, it is not legal advice, and it may not be relied upon by "
              "any person. A qualified attorney must review every item before it is used or shared. Privileged and "
              "confidential; prepared at the direction of counsel.")
SEV_CLASS = {"Critical": "red", "High": "orange", "Major": "orange", "Moderate": "green", "Minor": "green", "Informational": "blue"}
AGENT_COLORS = {"GEN": "#8fa3b8", "ADV": "#c39be0", "FDA": "#7fb3e6", "PRIV": "#5fc7b8", "TELE": "#e0bd62",
                "FRAUD": "#e6927a", "CPOM": "#9fcb78", "AI": "#e38bb5", "CON": "#bba37c", "CORP": "#78c8e0"}
LIVE = ("Capturing", "Queued", "Running")


def settings_locked():
    return os.environ.get('CLARITY_LOCK_SETTINGS') == '1'


def public_origin():
    """The deployed origin, supplied by the host, or this machine's local origin."""
    configured = os.environ.get('PUBLIC_URL', '').strip().rstrip('/')
    if configured:
        parsed = urllib.parse.urlsplit(configured)
        if parsed.scheme in ('http', 'https') and parsed.netloc:
            return urllib.parse.urlunsplit((parsed.scheme, parsed.netloc, '', '', ''))
        raise ValueError('PUBLIC_URL must be an absolute HTTP or HTTPS origin.')
    railway_domain = os.environ.get('RAILWAY_PUBLIC_DOMAIN', '').strip()
    if railway_domain:
        if '/' in railway_domain or any(c.isspace() for c in railway_domain):
            raise ValueError('RAILWAY_PUBLIC_DOMAIN must be a hostname.')
        return 'https://' + railway_domain
    return 'http://127.0.0.1:%d' % PORT


def demo_url(origin=None):
    override = os.environ.get('DEMO_SITE_URL', '').strip()
    if override:
        parsed = urllib.parse.urlsplit(override)
        if parsed.scheme not in ('http', 'https') or not parsed.netloc:
            raise ValueError('DEMO_SITE_URL must be an absolute HTTP or HTTPS URL.')
        return override
    return (origin or public_origin()).rstrip('/') + PUBLIC_DEMO_URL


# ---------- small helpers ----------

THEME_JS = """<script>
(function () {
  var t = null, m = location.search.match(/[?&]theme=(light|dark)/);
  try { t = m ? m[1] : localStorage.getItem('clarity-theme'); if (m) localStorage.setItem('clarity-theme', t); } catch (err) { t = m && m[1]; }
  document.documentElement.setAttribute('data-theme', t === 'dark' ? 'dark' : 'light');
})();
</script>"""

TOGGLE_JS = """<script>
(function () {
  var b = document.getElementById('theme');
  if (!b) return;
  function label() {
    b.textContent = document.documentElement.getAttribute('data-theme') === 'light' ? 'Dark mode' : 'Light mode';
  }
  label();
  b.addEventListener('click', function () {
    var next = document.documentElement.getAttribute('data-theme') === 'light' ? 'dark' : 'light';
    document.documentElement.setAttribute('data-theme', next);
    try { localStorage.setItem('clarity-theme', next); } catch (err) {}
    label();
  });
})();
</script>"""


def page(title, body, wide=False, bare=False):
    if bare:
        top = ""
    else:
        top = ("<header><div class='wrap bar'><a class=brand href='/'>Clarity.</a><span class=tools>"
               "<button type=button class=quiet id=theme>Dark mode</button>"
               "<a href='/framework'>Review framework</a><a href='/rehearsal'>Demo setup</a>" +
               ("" if settings_locked() else "<a href='/settings'>Settings</a>") +
               "<a href='/logout'>Sign out</a></span></div></header>")
    return """<!doctype html><html lang="en" data-theme="light"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">%s
<title>%s</title>
<link rel="stylesheet" href="/static/style.css?v=%s"></head><body%s>
%s
<main class="wrap%s">%s</main>
%s
%s
</body></html>""" % (THEME_JS, e("Clarity." if title == "Clarity" else "%s: Clarity." % title), css_version(),
                     " class=bare" if bare else "", top, " wide" if wide else "", body,
                     "",
                     TOGGLE_JS)


def css_version():
    try:
        return str(int(os.path.getmtime(os.path.join(ROOT, "static", "style.css"))))
    except OSError:
        return "0"


def start_page(nxt="/"):
    b = "<div class=start><p class=start-top>Wilson Sonsini x NLaw Innovation Lab</p><div class=login><div class=login-box>"
    b += "<h1 class=login-brand>Clarity.</h1>"
    password = ('<label for=access-password>Demo access password</label>'
                '<input id=access-password type=password name=password autocomplete=current-password required>') \
        if os.environ.get("CLARITY_PASSWORD") else ""
    b += ("<form method=post action='/login'><input type=hidden name=next value='%s'>" + password +
          "<button class=primary autofocus>Get started</button></form></div></div>") % e(nxt)
    b += "<p class=start-disclaimer><strong>Disclaimer.</strong> %s</p></div>" % e(DISCLAIMER)
    return page("Clarity", b, bare=True)


def bar(done, total):
    w = 0 if not total else round(100.0 * done / total)
    return '<div class="progress" role="img" aria-label="%d of %d"><span style="width:%d%%"></span></div>' % (done, total, w)


def sev(s):
    return '<span class="sev %s"><i></i>%s</span>' % (SEV_CLASS.get(s, ""), e(s))


def when(t):
    return time.strftime("%b %-d, %Y %-I:%M %p", time.localtime(t)) if t else ""


def day(t):
    return time.strftime("%b %-d, %Y", time.localtime(t)) if t else ""


def opts(values, chosen):
    return "".join('<option%s>%s</option>' % (" selected" if v == chosen else "", e(v)) for v in values)


def samples():
    out = []
    if os.path.isdir(TESTBED):
        for slug in sorted(os.listdir(TESTBED)):
            k = os.path.join(TESTBED, slug, "answer_key.json")
            if os.path.exists(k):
                with open(k) as f:
                    key = json.load(f)
                out.append((slug, key))
    return out


def read_folder(folder):
    files = []
    for base, _, names in os.walk(folder):
        for n in sorted(names):
            if n.startswith("."):
                continue
            p = os.path.join(base, n)
            with open(p, "rb") as f:
                files.append((os.path.relpath(p, folder).replace(os.sep, "/"), f.read()))
    return files


def highlight(text, quotes):
    """Wrap each quote (list of (quote, href)) in <mark>."""
    t = e(text)
    for q, href in quotes:
        eq = e(q)
        if eq in t:
            t = t.replace(eq, '<a class="mark" href="%s"><mark>%s</mark></a>' % (href, eq), 1)
    return t


def page_name(d):
    """Short name of a page or document: the web path, or the file name."""
    if d.get("url"):
        p = urllib.parse.urlparse(d["url"]).path.rstrip("/")
        return p or "Home page"
    return re.sub(r"\.(html?|txt|md|docx)$", "", d["path"].split("/")[-1])


def agent_tag(aid):
    ag = agents.BY_ID.get(aid or "")
    name = ag["name"] if ag else "Agent"
    return "<span class=agent><i style='background:%s'></i>%s</span>" % (AGENT_COLORS.get(aid or "", "#999"), e(name))


def client_of(r):
    return clients.get(r.get("client_id", "")) if r else None


# ---------- clients home ----------

def home():
    rs = review.all_reviews()
    cs = clients.all_clients()
    s = settings.load()
    b = "<div class=titlebar><h1>Clients</h1><div class=home-tools>"
    b += "<label class=sr for=q>Search</label><input id=q placeholder='Search name or number' autocomplete=off>"
    b += ("<label class=inline-label for=sort>Sort</label><select id=sort><option value=last>Last check</option>"
          "<option value=name>Name</option><option value=matter>Client-matter number</option></select></div></div>")
    if not s.get("key"):
        b += ('<p class="notice">The demo host needs to configure the review model.</p>' if settings_locked() else
              '<p class="notice">Add a Gemini API key in <a href="/settings">Settings</a> before running a check.</p>')
    b += "<ul class=clients id=clients>"
    b += "<li class=fixed><a class='client add' href='/new'><span class=plus>+</span><span>New client</span></a></li>"
    for c in cs:
        last = clients.last_check(c["id"], rs) or 0
        b += ("<li data-name='%s' data-matter='%s' data-last='%d'><a class=client href='/c/%s'>"
              "<span class=client-matter>%s</span><span class=client-name>%s</span></a></li>") % (
            e(c["name"].lower()), e(c["matter"].lower()), last, c["id"], e(c["matter"] or "No number"), e(c["name"]))
    b += "</ul><p class=empty id=none hidden>No client matches.</p>"
    b += """<script>
(function () {
  var q = document.getElementById('q'), sort = document.getElementById('sort'), ul = document.getElementById('clients');
  try { sort.value = localStorage.getItem('clarity-sort') || 'last'; } catch (err) {}
  function apply() {
    var v = q.value.trim().toLowerCase(), k = sort.value, shown = 0;
    var items = Array.prototype.slice.call(ul.querySelectorAll('li[data-name]'));
    items.sort(function (a, b) {
      if (k === 'last') return (+b.dataset.last) - (+a.dataset.last) || a.dataset.name.localeCompare(b.dataset.name);
      var x = a.dataset[k] || '~', y = b.dataset[k] || '~';
      return x.localeCompare(y, undefined, {numeric: true});
    });
    items.forEach(function (li) {
      ul.appendChild(li);
      li.hidden = v && (li.dataset.name + ' ' + li.dataset.matter).indexOf(v) < 0;
      if (!li.hidden) shown++;
    });
    document.getElementById('none').hidden = !v || shown > 0;
  }
  q.addEventListener('input', apply);
  sort.addEventListener('change', function () { try { localStorage.setItem('clarity-sort', sort.value); } catch (err) {} apply(); });
  apply();
})();
</script>"""
    return page("Clients", b, wide=True)


def new_form(err="", name="", matter=""):
    b = "<p class=crumb><a href='/'>Clients</a></p><h1>New client</h1>"
    if err:
        b += '<p class="error">%s</p>' % e(err)
    b += """<form class="panel form narrow" method="post" action="/clients">
<label for="name">Client name</label>
<input id="name" name="name" value="%s" placeholder="Short name or formal entity name" autocomplete="off" required autofocus>
<label for="matter">Client-matter number</label>
<input id="matter" name="matter" value="%s" placeholder="1045-001" autocomplete="off">
<p class="actions"><button class="primary">Add client</button></p></form>""" % (e(name), e(matter))
    return page("New client", b)


# ---------- client dashboard ----------

def flag_box(r, x, cid):
    it = checklist.item_of(x)
    d = r["documents"][x["doc"]]
    st = review.state(x)
    quote = x["quote"] if len(x["quote"]) < 170 else x["quote"][:167] + "..."
    b = ("<article class='flag %s%s' id=f%d data-n=%d data-sev='%s' data-rank=%d data-area='%s' data-state='%s' "
         "data-agent='%s' data-page='%s'>") % (
        SEV_CLASS.get(x["severity"], ""), " is-dismissed" if st == "Dismissed" else "", x["n"], x["n"], e(x["severity"]),
        checklist.SEVERITIES.index(x["severity"]), e(it["area"]), st, e(x.get("agent") or ""), e(page_name(d)))
    b += "<div class=flag-top>%s<a class='state s-%s' href='/r/%s/i/%d' title='Open finding details'>%s</a></div>" % (sev(x["severity"]), st.lower(), r["id"], x["n"], st)
    b += "<h3><a href='/r/%s/i/%d'>%s</a></h3>" % (r["id"], x["n"], e(it["title"]))
    b += '<span hidden class=result-type>%s</span>' % e(x.get('finding_type', 'Potential red flag'))
    if x.get('finding_type'):
        b += '<p class=finding-type>%s</p>' % e(x['finding_type'])
    b += "<dl class=flag-meta><dt>Category</dt><dd>%s</dd><dt>Page</dt><dd>%s</dd></dl>" % (
        e(it["area"]), e(page_name(d)))
    b += "<p class=flag-quote>“%s”</p>" % e(quote)
    if x.get("counseling"):
        b += "<p class=flag-comment><strong>Comment:</strong> %s</p>" % e(x["counseling"])
    b += "<div class=flag-actions><a class=button href='/r/%s/i/%d'>Open finding</a>" % (r["id"], x["n"])
    b += "<a class=button href='/r/%s/preview?doc=%d&n=%d'>Show on page</a>" % (r["id"], x["doc"], x["n"])
    b += "<button type=button data-email=%d>Email</button>" % x["n"]
    nxt = "Open" if st == "Resolved" else "Resolved"
    b += ("<form method=post action='/r/%s/i/%d'><input type=hidden name=go value=client>"
          "<button name=state value=%s>%s</button></form>") % (r["id"], x["n"], nxt, "Reopen" if st == "Resolved" else "Resolve")
    b += "<a class=more href='/r/%s/i/%d'>Comment</a></div></article>" % (r["id"], x["n"])
    return b


def flag_key(r, x):
    d = r["documents"][x["doc"]]
    return (x["item_id"], d.get("url") or d["path"].split("/")[-1])


def changes(prev, cur):
    """(new, gone) flags between two checks, matched by checklist item and page. Dismissed flags were still found."""
    a = {flag_key(prev, x) for x in prev["issues"]}
    b = {flag_key(cur, x) for x in cur["issues"]}
    return len(b - a), len(a - b)


def new_check_box(c, pending=None):
    b = ("<div class=newcheck><button type=button class=newcheck-open id=newcheck-open "
         "aria-haspopup=dialog aria-controls=newcheck-dialog><span class=plus aria-hidden=true>+</span>"
         "<span class=newcheck-title>New check</span><span class=newcheck-hint>Add website link</span></button>")
    if pending:
        what = "%d pages fetched" % len(pending["documents"]) if pending.get("url") else \
            "%d uploaded documents" % len(pending["documents"])
        b += ("<form method=post action='/c/%s/start/%s' class=pending><span class=small>%s waiting to be checked.</span> "
              "<button>Check them</button></form>") % (c["id"], pending["id"], what)
    b += "</div>"
    return b


def new_check_dialog(c):
    return """<dialog id=newcheck-dialog class=newcheck-dialog aria-labelledby=newcheck-title aria-describedby=newcheck-help>
<form method=post action='/c/%s/check' class='form newcheck-form'>
<h2 id=newcheck-title>Start a new check</h2>
<p id=newcheck-help>Enter a website link to check for red flags.</p>
<label for=url>Website address</label>
<input id=url name=url type=text inputmode=url autocomplete=url value='%s'
placeholder='www.example.com' required autofocus>
<p class=actions><button type=button id=newcheck-cancel>Cancel</button>
<button class=primary>Start check</button></p></form></dialog>""" % (c["id"], e(c.get("url", "")))


def client_page(c, q):
    rs = clients.reviews_of(c["id"])
    done = [r for r in rs if r["status"] in ("Done", "Failed")]
    live = next((r for r in rs if r["status"] in LIVE), None)
    newest_done = done[0]["created"] if done else 0
    pending = next((r for r in rs if r["status"] == "Selecting" and r["documents"] and r["created"] > newest_done), None)
    failed_fetch = next((r for r in rs if r["status"] == "Selecting" and not r["documents"] and r.get("error")
                         and r["created"] > newest_done), None)
    cur = next((r for r in done if r["id"] == q.get("run")), done[0] if done else None)

    b = "<p class=crumb><a href='/'>Clients</a></p>"
    b += "<div class=client-head><h1>%s <span class=matter>%s</span></h1>" % (e(c["name"]), e(c["matter"]))
    b += "<p class=lastcheck>Last flag check: <strong>%s</strong></p></div>" % (
        day(done[0].get("finished") or done[0]["created"]) if done else "None yet")
    if cur and cur.get('coverage'):
        cov = cur['coverage']
        b += '<p class="panel scope-summary">%d captured pages · %d research areas · %d inventory questions. <a href="/r/%s/coverage">View review coverage and follow-up questions</a></p>' % (len(cur['documents']), len(cov['groups']) - 1, sum(len(g['items']) for g in cov['groups']), cur['id'])
        needed = sum(x.get('finding_type') == 'Information needed' for x in cur['issues'])
        b += '<p class=help>%d potential red flags · %d information requests. Severity and review status are separate.</p>' % (len(cur['issues']) - needed, needed)
    b += "<div class=client-grid><section class=main-col>"

    if live:
        total = live.get("tasks") or 0
        b += "<div class='panel running' id=running data-rid='%s'>" % live["id"]
        if live["status"] == "Capturing":
            b += "<p class=lead>Fetching pages from %s</p><p class=small id=run-text>This usually takes under a minute.</p>" % e(live["url"])
        else:
            b += "<p class=lead>Checking %s</p>" % e(live.get("url") or "uploaded documents")
            b += "<p class=small id=run-text>%d of %d checks done</p>%s" % (live["done"], total, bar(live["done"], total))
        b += "<p class=small>The dashboard opens here when it is done.</p></div>"
    if failed_fetch:
        b += "<p class=error>%s</p>" % e(failed_fetch["error"])
    if cur and done and cur["id"] != done[0]["id"]:
        b += "<p class=notice>Showing the check from %s. <a href='/c/%s'>Show the current check</a></p>" % (
            when(cur.get("finished") or cur["created"]), c["id"])
    if cur and cur.get("error"):
        b += "<p class=error>%s</p>" % e(cur["error"])

    flags = cur["issues"] if cur else []
    areas = list(dict.fromkeys(item['area'] for item in checklist.ITEMS))
    areas += sorted({checklist.item_of(x)["area"] for x in flags} - set(areas))
    ags = [a for a in agents.BY_ID if any(x.get("agent") == a for x in flags)]

    # Toolbar: view, filters, sort, email and download.
    b += "<div class=toolbar id=toolbar>"
    b += "<div class=seg role=group aria-label=View><button type=button data-view=all aria-pressed=true>All</button>" \
         "<button type=button data-view=area aria-pressed=false>By category</button>" \
         "<button type=button data-view=sev aria-pressed=false>By severity</button></div>"
    b += "<label>Severity<select data-f=sev><option value=''>All</option>%s</select></label>" % opts(checklist.SEVERITIES, "")
    b += "<label>Category<select data-f=area><option value=''>All</option>%s</select></label>" % opts(areas, "")
    b += '<label>Result type<select data-f=kind><option value="">All</option><option>Potential red flag</option><option>Information needed</option></select></label>'
    b += ("<label>Status<select data-f=state><option value='active'>Open and resolved</option><option>Open</option>"
          "<option>Resolved</option><option>Dismissed</option><option value=''>All</option></select></label>")
    b += "<label>Agent<select data-f=agent><option value=''>All</option>%s</select></label>" % "".join(
        "<option value='%s'>%s</option>" % (a, e(agents.BY_ID[a]["name"])) for a in ags)
    b += ("<label>Sort<select id=sortby><option value=rank>Severity</option><option value=area>Category</option>"
          "<option value=page>Page</option><option value=state>Status</option><option value=n>Number</option></select></label>")
    if cur:
        b += "<div class=tb-actions><span class=small id=shown></span><button type=button id=email-all>Email</button>" \
             "<button type=button id=download>Download</button></div>"
    b += "</div>"

    b += "<div class=dash id=dash>"
    b += "<div class=grid id=grid0>%s" % new_check_box(c, pending)
    for x in flags:
        b += flag_box(cur, x, c["id"])
    b += "</div></div>"
    if cur and not flags:
        b += "<p class=empty>No flags in this check.</p>"
    if not done and not live:
        b += "<p class=empty>No flag checks yet. Select New check to add a website link.</p>"

    # Previous checks.
    b += "<h2>Previous checks</h2>"
    if not done:
        b += "<p class=empty>None yet.</p>"
    else:
        b += "<ul class=checks>"
        for k, r in enumerate(done):
            t = r.get("finished") or r["created"]
            kept = len([x for x in r["issues"] if review.state(x) != "Dismissed"])
            label = ("<strong>Current:</strong> %s" if k == 0 else "%s") % e(when(t))
            diff = ""
            if k + 1 < len(done):
                n_new, n_gone = changes(done[k + 1], r)
                diff = "<span class=small>Since the check before: %d new, %d gone</span>" % (n_new, n_gone)
            extra = ""
            if r.get("answer_key"):
                extra = " <a class=small href='/r/%s/score'>Score</a>" % r["id"]
            b += ("<li%s><a href='/c/%s?run=%s'>%s</a><span class=small>%s</span><span class=small>%d flags</span>%s%s</li>") % (
                " class=on" if cur and r["id"] == cur["id"] else "", c["id"], r["id"], label,
                e(r.get("url") or "Uploaded documents"), kept, diff, extra)
        b += "</ul>"
    b += ("<form method=post action='/c/%s/delete' onsubmit=\"return confirm('Delete this client and all its checks?')\">"
          "<p class=end><button class='quiet danger'>Delete client</button></p></form>") % c["id"]
    b += "</section>"

    # Chat.
    b += "<aside class=chat id=chat><h2>Ask about these checks</h2><div class=chatlog id=chatlog>"
    b += "<p class=small>Ask about the flags, or what changed between checks.</p></div>"
    b += "<form id=chatform><label class=sr for=ask>Question</label><textarea id=ask rows=3 placeholder='Ask me something'></textarea>"
    b += "<button class=primary>Send</button></form></aside></div>"

    b += new_check_dialog(c) + MAIL_HTML
    b += "<script>var CL = %s;</script>" % json.dumps({
        "cid": c["id"], "rid": cur["id"] if cur else None, "areas": areas, "sevs": checklist.SEVERITIES,
        "chat": [[m[0], gemini.plain(m[1]) if m[0] == "model" else m[1]] for m in c.get("chat", [])
                 if isinstance(m, list) and len(m) == 2]})
    b += MAIL_JS + CLIENT_JS
    return page(c["name"], b, wide=True)


MAIL_HTML = """<dialog id=mail><form method=dialog class=mail-form>
<h2>Email</h2>
<label for=mail-to>To</label><input id=mail-to type=email autocomplete=off>
<label for=mail-subject>Subject</label><input id=mail-subject>
<label for=mail-body>Message</label><textarea id=mail-body rows=16></textarea>
<fieldset class=mail-documents><legend>Attachments</legend>
<label for=mail-files>Add documents</label><input id=mail-files type=file multiple aria-describedby=mail-file-limit>
<p id=mail-file-limit class=help>Up to 20 MB total.</p><ul id=mail-attachments></ul>
<label class=inline><input id=mail-memo type=checkbox> Attach review memo (.docx)</label>
<p id=mail-attachment-help class=help hidden>Download the email draft (.eml), then open it in your email app to review and send. Some mail apps open it as a message; use Forward to send it with its attachments.</p>
</fieldset>
<p class=actions><button type=button class=primary id=mail-open>Open in mail app</button>
<button type=button id=mail-copy>Copy message</button><span class=small id=mail-note></span><span class=grow></span>
<button value=close>Close</button></p></form></dialog>"""

MAIL_JS = '<script src="/static/email-draft.js"></script>'


CLIENT_JS = """<script>
(function () {
  var dash = document.getElementById('dash');
  var grid0 = document.getElementById('grid0');
  var newbox = grid0.querySelector('.newcheck');
  var checkDialog = document.getElementById('newcheck-dialog');
  document.getElementById('newcheck-open').addEventListener('click', function () { checkDialog.showModal(); });
  document.getElementById('newcheck-cancel').addEventListener('click', function () { checkDialog.close(); });
  var boxes = Array.prototype.slice.call(dash.querySelectorAll('.flag'));
  var key = 'clarity-view-' + CL.cid, st = {view: 'all', sev: '', area: '', state: 'active', agent: '', kind: '', sort: 'rank'};
  try { var saved = JSON.parse(sessionStorage.getItem(key) || 'null'); if (saved) st = Object.assign(st, saved); } catch (err) {}
  var hv = location.hash.match(/view=(all|area|sev)/);
  if (hv) st.view = hv[1];

  var tb = document.getElementById('toolbar');
  tb.querySelectorAll('select[data-f]').forEach(function (s) {
    s.value = st[s.dataset.f];
    if (s.value !== st[s.dataset.f]) s.value = '';
    s.addEventListener('change', function () { st[s.dataset.f] = s.value; render(); });
  });
  var sortby = document.getElementById('sortby');
  sortby.value = st.sort;
  sortby.addEventListener('change', function () { st.sort = sortby.value; render(); });
  tb.querySelectorAll('[data-view]').forEach(function (btn) {
    btn.addEventListener('click', function () { st.view = btn.dataset.view; render(); });
  });

  function visible(b) {
    var d = b.dataset;
    if (st.kind && b.querySelector('.result-type').textContent !== st.kind) return false;
    if (st.sev && d.sev !== st.sev) return false;
    if (st.area && d.area !== st.area) return false;
    if (st.agent && d.agent !== st.agent) return false;
    if (st.state === 'active' && d.state === 'Dismissed') return false;
    if (st.state && st.state !== 'active' && d.state !== st.state) return false;
    return true;
  }
  function cmp(a, b) {
    var k = st.sort, x, y;
    if (k === 'n') return a.dataset.n - b.dataset.n;
    if (k === 'rank') { x = +a.dataset.rank; y = +b.dataset.rank; }
    else { x = a.dataset[k] || ''; y = b.dataset[k] || ''; }
    if (x < y) return -1;
    if (x > y) return 1;
    return a.dataset.rank - b.dataset.rank || a.dataset.n - b.dataset.n;
  }
  function render() {
    try { sessionStorage.setItem(key, JSON.stringify(st)); } catch (err) {}
    tb.querySelectorAll('[data-view]').forEach(function (btn) { btn.setAttribute('aria-pressed', btn.dataset.view === st.view); });
    var shown = boxes.filter(visible).sort(cmp);
    boxes.forEach(function (b) { b.hidden = shown.indexOf(b) < 0; });
    grid0.appendChild(newbox);
    dash.querySelectorAll('.group').forEach(function (g) { g.remove(); });
    if (st.view === 'all') {
      grid0.hidden = false;
      shown.forEach(function (b) { grid0.appendChild(b); });
    } else {
      var names = st.view === 'sev' ? CL.sevs : CL.areas, first = true;
      grid0.hidden = true;
      names.forEach(function (name) {
        if (st.view === 'area' && st.area && name !== st.area) return;
        var mine = shown.filter(function (b) { return (st.view === 'sev' ? b.dataset.sev : b.dataset.area) === name; });
        if (!mine.length && st.view !== 'area') return;
        var g = document.createElement('section'); g.className = 'group';
        var h = document.createElement('h3'); h.textContent = name + ' (' + mine.length + ')';
        var grid = document.createElement('div'); grid.className = 'grid';
        if (first && mine.length) { grid.appendChild(newbox); first = false; }
        mine.forEach(function (b) { grid.appendChild(b); });
        if (!mine.length) {
          var empty = document.createElement('p'); empty.className = 'empty';
          empty.textContent = boxes.some(function (b) { return b.dataset.area === name; }) ? 'No cards match the current filters.' : 'No cards in this category.';
          grid.appendChild(empty);
        }
        g.appendChild(h); g.appendChild(grid); dash.appendChild(g);
      });
      boxes.forEach(function (b) { if (b.hidden) grid0.appendChild(b); });
      if (first) grid0.hidden = false;
    }
    var s = document.getElementById('shown');
    if (s) s.textContent = shown.length + ' of ' + boxes.length + ' items shown';
  }
  render();

  function nums() {
    return boxes.filter(function (b) { return !b.hidden; }).map(function (b) { return b.dataset.n; }).join(',');
  }

  dash.addEventListener('click', function (ev) {
    var b = ev.target.closest('[data-email]');
    if (b) openMail(CL.rid, b.dataset.email);
  });
  var ea = document.getElementById('email-all');
  if (ea) ea.addEventListener('click', function () { openMail(CL.rid, nums()); });
  if (ea && /mail=all/.test(location.hash)) openMail(CL.rid, nums());
  var dl = document.getElementById('download');
  if (dl) dl.addEventListener('click', function () { location.href = '/r/' + CL.rid + '/memo.docx?n=' + encodeURIComponent(nums()); });

  // Progress of a running check.
  var run = document.getElementById('running');
  if (run) {
    var poll = setInterval(function () {
      fetch('/r/' + run.dataset.rid + '/status.json').then(function (r) { return r.json(); }).then(function (s) {
        if (s.status === 'Done' || s.status === 'Failed' || s.status === 'Selecting') { clearInterval(poll); location.reload(); return; }
        var t = document.getElementById('run-text');
        if (s.status !== 'Capturing' && t) {
          if (!run.querySelector('.progress')) { location.reload(); return; }
          t.textContent = s.done + ' of ' + s.tasks + ' checks done';
          run.querySelector('.progress span').style.width = (s.tasks ? Math.round(100 * s.done / s.tasks) : 0) + '%';
        }
      });
    }, 3000);
  }

  // Chat
  var log = document.getElementById('chatlog'), form = document.getElementById('chatform'), ask = document.getElementById('ask');
  var hkey = 'clarity-chat-' + CL.cid, hist = [];
  try { hist = JSON.parse(sessionStorage.getItem(hkey) || 'null') || CL.chat; } catch (err) { hist = CL.chat; }
  function add(role, text) {
    var p = document.createElement('div'); p.className = 'msg ' + role; p.textContent = text;
    log.appendChild(p); log.scrollTop = log.scrollHeight; return p;
  }
  hist.forEach(function (m) { add(m[0], m[1]); });
  log.scrollTop = 0;  // open at the first question
  ask.addEventListener('keydown', function (ev) {
    if (ev.key === 'Enter' && !ev.shiftKey) { ev.preventDefault(); form.requestSubmit ? form.requestSubmit() : form.submit(); }
  });
  form.addEventListener('submit', function (ev) {
    ev.preventDefault();
    var qtext = ask.value.trim();
    if (!qtext) return;
    ask.value = '';
    add('user', qtext);
    var wait = add('model pending', 'Waiting for Gemini');
    fetch('/c/' + CL.cid + '/chat', {method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({q: qtext, history: hist})})
      .then(function (r) { return r.json(); })
      .then(function (m) {
        wait.className = 'msg model' + (m.error ? ' err' : '');
        wait.textContent = m.answer || m.error;
        if (!m.error) {
          hist.push(['user', qtext], ['model', m.answer]);
          hist = hist.slice(-16);
          try { sessionStorage.setItem(hkey, JSON.stringify(hist)); } catch (err) {}
        }
      })
      .catch(function () { wait.className = 'msg model err'; wait.textContent = 'No answer. Check the connection and try again.'; });
  });
})();
</script>"""


def chat_context(c):
    done = list(reversed(clients.checks(c["id"])))
    out = ["Client: %s. Client-matter number: %s." % (c["name"], c["matter"] or "none")]
    if not done:
        out.append("No flag checks have been run for this client yet.")
    prev = None
    for r in done:
        out.append("")
        out.append("CHECK of %s. Website: %s. Pages checked: %s." % (
            when(r.get("finished") or r["created"]), r.get("url") or "uploaded documents",
            ", ".join(page_name(d) for d in r["documents"])))
        if prev:
            a = {flag_key(prev, x): x for x in prev["issues"]}
            b = {flag_key(r, x): x for x in r["issues"]}
            out.append("New since the check before: %s." % (
                "; ".join("#%d %s" % (b[k]["n"], checklist.item_of(b[k])["title"]) for k in b if k not in a) or "none"))
            out.append("Gone since the check before: %s." % (
                "; ".join("%s on %s" % (checklist.item_of(a[k])["title"], k[1]) for k in a if k not in b) or "none"))
        for x in r["issues"]:
            it = checklist.item_of(x)
            out.append("#%d [%s] %s. Category: %s. Status: %s. Page: %s. Language: \"%s\"%s" % (
                x["n"], x["severity"], it["title"], it["area"], review.state(x), page_name(r["documents"][x["doc"]]),
                x["quote"][:300], (" Comment: " + x["counseling"]) if x.get("counseling") else ""))
        if not r["issues"]:
            out.append("No flags.")
        prev = r
    return "\n".join(out)[:120000]




def head(r, here):
    c = client_of(r)
    links = [("Dashboard", "/c/%s?run=%s" % (c["id"], r["id"]) if c else "/"), ("Pages", "/r/%s/preview" % r["id"])]
    if r.get("answer_key"):
        links.append(("Score", "/r/%s/score" % r["id"]))
    links.append(("Log", "/r/%s/log" % r["id"]))
    tabs = "".join('<a href="%s"%s>%s</a>' % (u, ' aria-current="page"' if n == here else "", n) for n, u in links)
    name = c["name"] if c else r["company"]
    matter = c["matter"] if c else r.get("matter", "")
    return ('<p class=crumb><a href="/">Clients</a> / <a href="%s">%s</a></p><div class="titlebar"><h1>%s '
            '<span class=matter>%s</span></h1><span class=small>Checked %s</span></div><nav class="tabs">%s</nav>') % (
        links[0][1], e(name), e(name), e(matter), e(when(r.get("finished") or r["created"])), tabs)


def preview_page(r, q):
    if r["status"] not in ("Done", "Failed") or not r["documents"]:
        return None
    docs = r["documents"]
    try:
        cur = max(0, min(len(docs) - 1, int(q.get("doc", ""))))
    except ValueError:
        cur = next((x["doc"] for x in r["issues"]), 0)
    focus = q.get("n", "")
    rank = {s: n for n, s in enumerate(checklist.SEVERITIES)}
    b = head(r, "Pages")
    b += "<div class=viewer>"
    b += "<nav class=doclist aria-label='Pages and documents'>"
    for kind, label in [("website", "Website"), ("marketing", "Marketing"), ("contract", "Contracts"), ("entity", "Entity")]:
        group = [(i, d) for i, d in enumerate(docs) if d["kind"] == kind]
        if not group:
            continue
        b += "<p class=doclist-head>%s</p><ul>" % label
        for i, d in group:
            mine = [x for x in r["issues"] if x["doc"] == i and review.state(x) != "Dismissed"]
            top = min((rank[x["severity"]] for x in mine), default=None)
            count = "<span class='cnt %s'>%d</span>" % (SEV_CLASS[checklist.SEVERITIES[top]], len(mine)) if mine else ""
            b += "<li><a href='/r/%s/preview?doc=%d'%s><span class=dn>%s</span>%s</a></li>" % (
                r["id"], i, " aria-current=page" if i == cur else "", e(page_name(d)), count)
        b += "</ul>"
    b += "</nav>"
    d = docs[cur]
    b += "<section class=stage><div class=stage-bar><span class=stage-name>%s</span>" % e(d["path"])
    if d.get("url"):
        b += " <a class=small href='%s' target=_blank rel=noopener>Open the real page</a>" % e(d["url"])
    b += "<span class=small id=note></span></div>"
    b += ("<iframe id=frame title='Preview of %s' src='/r/%s/raw/%d' sandbox='allow-scripts allow-popups'></iframe></section>") % (
        e(d["path"]), r["id"], cur)
    mine = [x for x in r["issues"] if x["doc"] == cur]
    b += "<aside class=side><h2>Flags on this page (%d)</h2>" % len(mine)
    if not mine:
        b += "<p class=empty>None.</p>"
    for x in mine:
        it = checklist.item_of(x)
        st = review.state(x)
        quote = x["quote"] if len(x["quote"]) < 140 else x["quote"][:137] + "..."
        b += "<div class='card %s%s' id=c%d data-n=%d>" % (SEV_CLASS[x["severity"]], " dismissed" if st == "Dismissed" else "", x["n"], x["n"])
        b += "<p class=card-top><span class=num-tag>%d</span> %s <a class='state s-%s' href='/r/%s/i/%d'>%s</a></p>" % (
            x["n"], sev(x["severity"]), st.lower(), r['id'], x['n'], st)
        b += "<p class=card-title>%s</p><p class=card-quote>“%s”</p>" % (e(it["title"]), e(quote))
        b += ("<form method=post action='/r/%s/i/%d' class=quick><input type=hidden name=go value=preview>"
              "<button name=state value=%s>%s</button> <a href='/r/%s/i/%d'>Details</a></form></div>") % (
            r["id"], x["n"], "Open" if st == "Resolved" else "Resolved", "Reopen" if st == "Resolved" else "Resolve",
            r["id"], x["n"])
    b += "</aside></div>"
    b += """<script>
(function () {
  var frame = document.getElementById('frame'), note = document.getElementById('note');
  var rid = %s, focusN = %s;
  function select(n, scroll) {
    document.querySelectorAll('.card.active').forEach(function (c) { c.classList.remove('active'); });
    var c = document.getElementById('c' + n);
    if (c) { c.classList.add('active'); if (scroll) c.scrollIntoView({block: 'nearest'}); }
  }
  document.querySelectorAll('.card').forEach(function (c) {
    c.addEventListener('click', function (ev) {
      if (ev.target.closest('form, a, button')) return;
      var n = +c.getAttribute('data-n');
      select(n, false);
      frame.contentWindow.postMessage({rf: 'focus', n: n}, '*');
    });
  });
  window.addEventListener('message', function (ev) {
    if (ev.source !== frame.contentWindow || !ev.data) return;
    var m = ev.data;
    if (m.rf === 'issue') select(m.n, true);
    if (m.rf === 'open') location.href = '/r/' + rid + '/preview?doc=' + m.doc;
    if (m.rf === 'outside') note.textContent = 'That link goes to a page outside this check.';
    if (m.rf === 'ready') {
      (m.missing || []).forEach(function (n) {
        var c = document.getElementById('c' + n);
        if (c && !c.querySelector('.miss')) {
          var p = document.createElement('p'); p.className = 'small miss';
          p.textContent = 'Not found on the rendered page. The flag page shows the text.';
          c.appendChild(p);
        }
      });
      if (focusN) { select(focusN, false); frame.contentWindow.postMessage({rf: 'focus', n: focusN}, '*'); }
    }
  });
})();
</script>""" % (json.dumps(r["id"]), json.dumps(int(focus)) if focus.isdigit() else "null")
    return page(r["company"], b, wide=True)


def issue_page(r, n):
    x = next((i for i in r["issues"] if i["n"] == n), None)
    if not x:
        return None
    c = client_of(r)
    it = checklist.item_of(x)
    d = r["documents"][x["doc"]]
    p = d["paragraphs"][x["paragraph"] - 1]
    nums = [i["n"] for i in r["issues"]]
    pos = nums.index(n)
    back = "/c/%s?run=%s" % (c["id"], r["id"]) if c else "/"
    b = "<p class=crumb><a href='/'>Clients</a> / <a href='%s'>%s</a></p>" % (back, e(c["name"] if c else r["company"]))
    b += "<div class=titlebar><h1>%d. %s</h1><span class=pager>" % (n, e(it["title"]))
    if pos > 0:
        b += "<a class=button href='/r/%s/i/%d'>Previous</a> " % (r["id"], nums[pos - 1])
    b += "<span class=small>%d of %d</span>" % (pos + 1, len(nums))
    if pos < len(nums) - 1:
        b += " <a class=button href='/r/%s/i/%d'>Next</a>" % (r["id"], nums[pos + 1])
    b += "</span></div>"
    b += "<div class=issue-grid><div class='panel flag-detail %s'>" % SEV_CLASS[x["severity"]]
    b += "<dl class=meta><dt>Severity</dt><dd>%s%s</dd>" % (
        sev(x["severity"]), " <span class=small>(checklist default: %s)</span>" % x["original_severity"]
        if x["severity"] != x["original_severity"] else "")
    b += "<dt>Category</dt><dd>%s</dd><dt>Status</dt><dd>%s</dd><dt>Detection</dt><dd>%s</dd>" % (
        e(it["area"]), review.state(x), e(x.get('detection_method', 'Model review')))
    b += "<dt>Checked on</dt><dd>%s</dd><dt>Page</dt><dd>%s</dd><dt>Jurisdiction</dt><dd>%s</dd></dl>" % (
        e(day(r.get("finished") or r["created"])),
        "<a href='%s' target=_blank rel=noopener>%s</a>" % (e(d["url"]), e(d["url"])) if d.get("url") else e(d["path"]),
        e(it["jurisdiction"]))
    b += "<p class=actions><a class='button primary' href='/r/%s/preview?doc=%d&n=%d'>Show on page</a> " \
         "<button type=button onclick=\"openMail('%s', '%d')\">Email</button></p>" % (
             r["id"], x["doc"], n, r["id"], n)
    b += "<h2>Language</h2><figure class=excerpt><figcaption>%s, paragraph %d%s</figcaption>" % (
        e(page_name(d)), x["paragraph"], ", under “%s”" % e(p["heading"]) if p["heading"] else "")
    b += "<blockquote>%s</blockquote></figure>" % highlight(p["text"], [(x["quote"], "#")])
    b += "<h2>Why it matters</h2><p>%s</p>" % e(it["why"])
    if checklist.suggested_fix(x):
        b += "<h2>Attorney-entered fix</h2><p>%s</p>" % e(checklist.suggested_fix(x))
    if it.get('evidence'):
        b += '<h2>Review basis</h2><p>%s · %s · %s</p><p>%s</p>' % (e(it['id']), e(it['evidence']), e(x.get('finding_type', 'Potential red flag')), e(it.get('owner', '')))
        b += '<p>Research default for an adverse answer: %s. Missing client facts remain information requests.</p>' % e(it.get('research_default', it['severity']))

    b += "<h2>Authority</h2><p>%s</p>" % e(it["authority"])
    if it.get('sources'):
        b += '<ul class=legal-sources>'
        for source in it['sources']:
            b += '<li><a href="%s" target="_blank" rel="noopener">%s</a><p>%s</p></li>' % (e(source['url']), e(source['title']), e(source['summary']))
        b += '</ul><p class=help>%s</p>' % e(it.get('authority_status', ''))
    elif not checklist.CITATIONS_CHECKED:
        b += "<p class=help>From the firm checklist. An attorney has yet to confirm these citations.</p>"
    b += "<h2>%s</h2><p class=model-note>%s</p>" % ('Rule explanation' if x.get('detection_method') == 'Website rule' else "Gemini's note", e(x["reason"] or "None."))
    b += "</div><aside><form class='panel form' method=post><h2>Your review</h2>"
    b += "<fieldset><legend>Status</legend>%s</fieldset>" % "".join(
        "<label class=inline><input type=radio name=state value='%s'%s> %s</label>" % (
            v, " checked" if v == review.state(x) else "", v) for v in review.STATES)
    b += "<label for=severity>Severity</label><select id=severity name=severity>%s</select>" % opts(checklist.SEVERITIES, x["severity"])
    b += "<label for=counseling>Comment</label><textarea id=counseling name=counseling rows=5>%s</textarea>" % e(x["counseling"])
    b += "<label for=remediation>Attorney-entered fix (optional)</label><textarea id=remediation name=remediation rows=3>%s</textarea>" % e(x.get('remediation', ''))
    b += "<p class=actions><button name=go value=stay>Save</button> <button class=primary name=go value=client>Save and go back</button></p>"
    b += "</form></aside></div>" + MAIL_HTML + MAIL_JS
    return page("Flag %d" % n, b, wide=True)


def score_page(r):
    s = score.score(r)
    b = head(r, "Score")
    b += "<p>Compared with the answer key for this test company (%s set). A found flag matches a key entry when the " \
         "checklist item and document match and the paragraph or quoted language matches. Your status changes are " \
         "ignored here.</p>" % ("held-out" if s["held_out"] else "development")
    crit = s["critical"]
    met = crit[1] and crit[0] * 10 >= crit[1] * 9
    b += "<div class=scroll><table class=list><thead><tr><th>Measure</th><th class=num>Result</th><th class=num>Count</th></tr></thead>"
    b += "<tr><td>Critical issues found (target 90%%)</td><td class=num><strong>%s</strong> %s</td><td class=num>%d of %d</td></tr>" % (
        score.pct(crit), '<span class="status ok">Met</span>' if met else '<span class="status bad">Below</span>', *crit)
    b += "<tr><td>All key issues found</td><td class=num>%s</td><td class=num>%d of %d</td></tr>" % (score.pct(s["all"]), *s["all"])
    b += "<tr><td>Found flags that are in the key (precision)</td><td class=num>%s</td><td class=num>%d of %d</td></tr>" % (
        score.pct(s["precision"]), *s["precision"])
    b += "<tr><td>Flags on the %d clean documents</td><td class=num></td><td class=num>%d</td></tr></table></div>" % (
        s["clean_docs"], s["on_clean"])
    if s["unchecked"]:
        b += "<p class=error>Some documents with key issues were not checked: %s</p>" % e(", ".join(s["unchecked"]))
    b += "<h2>Missed (%d)</h2>" % len(s["missed"])
    if s["missed"]:
        b += "<div class=scroll><table class=list><thead><tr><th>Key</th><th>Severity</th><th>Issue</th><th>Document</th><th>Trigger language</th></tr></thead>"
        for k in s["missed"]:
            b += "<tr><td class=mono>%s</td><td>%s</td><td>%s</td><td>%s<br><span class=small>Paragraph %d</span></td><td class=quote>“%s”</td></tr>" % (
                e(k["key_id"]), sev(k["severity"]), e(k["title"]), e(k["document"]), k["paragraph"], e(k["trigger"]))
        b += "</table></div>"
    b += "<h2>Reported but not in the key (%d)</h2>" % len(s["extra"])
    if s["extra"]:
        b += "<div class=scroll><table class=list><thead><tr><th class=num>No.</th><th>Issue</th><th>Document</th><th>Language</th></tr></thead>"
        for x in s["extra"]:
            b += "<tr><td class=num><a href='/r/%s/i/%d'>%d</a></td><td>%s</td><td>%s<br><span class=small>Paragraph %d</span></td><td class=quote>“%s”</td></tr>" % (
                r["id"], x["n"], x["n"], e(checklist.item_of(x)["title"]), e(r["documents"][x["doc"]]["path"]),
                x["paragraph"], e(x["quote"]))
        b += "</table></div>"
    return page("Score", b, wide=True)


def log_page(r):
    b = head(r, "Log")
    b += "<h2>Removed by the quote check (%d)</h2>" % len(r["dropped"])
    b += "<p>Gemini answers are kept only when the checklist id is valid and the quote appears word for word in the document.</p>"
    if r["dropped"]:
        b += "<div class=scroll><table class=list><thead><tr><th>Document</th><th>Item</th><th>Quote given</th><th>Reason removed</th></tr></thead>"
        for x in r["dropped"]:
            b += "<tr><td>%s</td><td class=mono>%s</td><td class=quote>%s</td><td>%s</td></tr>" % (
                e(r["documents"][x["doc"]]["path"]), e(str(x["raw"].get("item_id", ""))),
                e(str(x["raw"].get("quote", ""))), e(x["why"]))
        b += "</table></div>"
    b += "<h2>Run log</h2><div class=scroll><table class='list log'><thead><tr><th>Time</th><th>Event</th></tr></thead>%s</table></div>" % "".join(
        "<tr><td class=mono>%s</td><td>%s</td></tr>" % (e(t), e(m)) for t, m in r["log"])
    return page("Log", b, wide=True)


def settings_page(msg="", err=""):
    if settings_locked():
        return page('Settings', '<h1>Settings</h1><p>Model settings are managed by the demo host.</p><p><a href="/">Back to clients</a></p>')
    s = settings.load()
    b = "<p class=crumb><a href='/'>Clients</a></p><h1>Settings</h1>"
    if msg:
        b += '<p class="notice">%s</p>' % e(msg)
    if err:
        b += '<p class="error">%s</p>' % e(err)
    b += "<form class='panel form narrow' method=post action='/settings'><label for=key>Gemini API key</label>"
    b += "<input id=key name=key type=password autocomplete=new-password placeholder='%s'>" % (
        'Key configured; leave blank to keep it' if s.get('key') else 'Paste a Gemini API key')
    b += "<p class=help>Stored on the machine running Clarity. Leave blank to keep the current key. Pages are sent to Google's Gemini API when a check runs.</p>"
    models = s.get("models", []) or [gemini.DEFAULT_MODEL]
    b += "<label for=model>Model</label><input id=model name=model list=models value='%s'>" % e(s.get("model") or gemini.DEFAULT_MODEL)
    b += "<datalist id=models>%s</datalist>" % "".join("<option value='%s'>" % e(m) for m in models)
    b += "<input type=hidden name=parallel value='%s'>" % e(str(s.get("parallel", 8)))
    b += "<p class=actions><button class=primary>Save and test</button></p></form>"
    return page("Settings", b)


def framework_page(r=None):
    coverage = r.get('coverage') if r else None
    groups = coverage['groups'] if coverage else inventory.GROUPS
    b = '<p class=crumb><a href="/">Clients</a></p><h1>Review framework</h1>'
    b += '<p class=lead>%d research areas plus shared intake, covering %d questions.</p>' % (len(groups) - 1, sum(len(g['items']) for g in groups))
    b += '<p>The team’s master issue inventory supplies the questions, specialist ownership, evidence requirements and authority leads. Cookie banner and preference checks are excluded. Non-cookie tracking and interception questions remain in scope.</p>'
    b += '<p>W: website evidence · WC: website signal plus client follow-up · WT: authorized technical testing · C: client facts required.</p>'
    if r:
        if not coverage:
            b += '<p>This saved review predates the expanded inventory. Start a new check to use the current framework.</p>'
        else:
            b += '<h2>Captured pages</h2><ul>'
            for d in coverage['pages']:
                b += '<li>%s</li>' % e(d.get('url') or d['path'])
            b += '</ul><p>Review: %s. The coverage below describes the available evidence; it is not a compliance determination.</p>' % e(r['status'])
            for skipped in r.get('skipped', []):
                b += '<p class=notice>Capture gap: %s</p>' % e(str(skipped))
    b += '<p class=help>Research revision: %s. Primary authorities and current applicability require attorney verification. Automatic suggested fixes are omitted; attorneys can enter a reviewed fix.</p>' % e(coverage['source_date'] if coverage else inventory.DATA['source_date'])
    for group in groups:
        b += '<details class="panel research-group"><summary>%s (%d questions)</summary><p>%s</p>' % (e(group['name']), len(group['items']), e(group['context']))
        b += '<table><thead><tr><th>Item</th><th>Evidence</th><th>Question and follow-up</th><th>Review basis</th></tr></thead><tbody>'
        for item in group['items']:
            evidence = item['evidence']
            status = {'C': 'Information needed: client facts', 'WT': 'Not assessed: technical testing required',
                      'WC': 'Text signal review; client verification required', 'W': 'Website text review'}.get(evidence, '')
            if not coverage:
                status = {'C': 'Client facts required', 'WT': 'Technical testing required', 'WC': 'Website signal and client facts', 'W': 'Website evidence'}.get(evidence, '')
            elif r['status'] != 'Done' or r.get('error'):
                if evidence in ('W', 'WC'):
                    status = 'Text review incomplete; inspect run status'
            if group['id'] in ('IN', 'QC'):
                status = 'Intake and coverage checklist; verify facts and reviewed assets'
            if item['id'] == 'MA-21':
                status = 'Source-quotation quality control; exact quote validation'
            b += '<tr><td>%s<br>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>' % (e(item['id']), e(item['severity']), e(evidence), e(item['question']), e(status))
        b += '</tbody></table></details>'
    return page('Review framework', b, wide=True)


def rehearsal_page(origin=None):
    """Recording setup; checking the website here never substitutes for model review."""
    url = demo_url(origin)
    c = next((c for c in clients.all_clients() if c.get("demo_site")), None)
    b = '<p class=crumb><a href="/">Clients</a></p><h1>Ready for the demo</h1>'
    b += '<p class=lead>Use Lanternway Health, a fictional company with deliberately planted review issues.</p>'
    b += '<section class="panel form narrow"><h2>Website to review</h2>'
    b += '<p><a href="%s" target="_blank" rel="noopener">Open Lanternway Health fictional site</a></p>' % e(url)
    b += '<label for=demo-url>Copy this URL into a new check</label><input id=demo-url readonly value="%s">' % e(url)
    b += '<p class=help>Nine linked HTML pages, no real patient data, and no external trackers. The assessment runs in your browser.</p>'
    b += '<form method=post action="/rehearsal/client"><button class=primary>%s</button></form></section>' % (
        'Open demo client' if c else 'Create demo client')
    b += '<section class="panel form narrow"><h2>Before recording</h2><ol>'
    b += '<li>Open the fictional website and try its assessment.</li>'
    model_note = ('A model key is configured.' if settings.load().get('key') else 'The demo host needs to configure the review model.') \
        if settings_locked() else ('A Gemini key is configured. Use Settings to test the connection.' if settings.load().get('key')
                                  else 'Add and test a Gemini API key in Settings.')
    b += '<li>%s</li>' % model_note
    b += '<li>Open the demo client, choose New check, and start a check using the URL above.</li>'
    b += '<li>Show severity filters, open a flag, and use Show on page to highlight its exact source.</li>'
    b += '<li>Add a comment, resolve a flag, download the Word memo, and show previous checks.</li></ol>'
    b += '<p>Each new check uses the real Gemini pipeline. Findings and timing depend on the model. Existing saved checks remain available if the API is unavailable.</p></section>'
    return page('Demo setup', b)


# ---------- server ----------

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, body, status=200, ctype="text/html; charset=utf-8", extra=None):
        data = body.encode() if isinstance(body, str) else body
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def send_json(self, obj, status=200):
        self.send(json.dumps(obj), status, "application/json; charset=utf-8")

    def redirect(self, url):
        self.send_response(303)
        self.send_header("Location", url)
        self.end_headers()

    def not_found(self):
        self.send(page("Not found", "<h1>Not found</h1><p><a href='/'>Back to clients</a></p>"), 404)

    def signed_in(self):
        c = http.cookies.SimpleCookie(self.headers.get("Cookie", ""))
        v = c.get("clarity_user")
        return bool(v and v.value == SESSION)

    def gate(self, path):
        """Start screen first: Get started opens the app. Returns True when the request may go on."""
        if os.environ.get('CLARITY_SITE_ONLY') == '1' or not REQUIRE_LOGIN or path in ("/login", "/healthz", "/demo") or path.startswith(("/static/", "/demo/")) or self.signed_in():
            return True
        self.redirect("/login?next=" + urllib.parse.quote(self.path))
        return False

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        if os.environ.get('CLARITY_SITE_ONLY') == '1' and u.path != '/healthz':
            u = u._replace(path='/demo/' + u.path.lstrip('/'))
        q = dict(urllib.parse.parse_qsl(u.query))
        path = u.path.rstrip("/") or "/"
        if not self.gate(path):
            return
        try:
            if path == '/framework':
                return self.send(framework_page())
            if path == "/healthz":
                return self.send_json({"status": "ok"})
            if path == "/demo" or path.startswith("/demo/"):
                if u.path == "/demo":
                    return self.redirect('/demo/')
                base = os.path.realpath(DEMO_ROOT)
                name = urllib.parse.unquote(u.path[len('/demo/'):]) or 'index.html'
                target = os.path.realpath(os.path.join(base, name))
                if not target.startswith(base + os.sep) or not os.path.isfile(target):
                    return self.not_found()
                with open(target, 'rb') as f:
                    return self.send(f.read(), ctype=mimetypes.guess_type(target)[0] or 'application/octet-stream')
            if path == "/login":
                return self.send(start_page(q.get("next", "/")))
            if path == "/logout":
                self.send_response(303)
                self.send_header("Set-Cookie", "clarity_user=; Path=/; Max-Age=0; HttpOnly; SameSite=Lax")
                self.send_header("Location", "/login")
                self.end_headers()
                return
            if path == "/":
                return self.send(home())
            if path == "/new":
                return self.send(new_form())
            if path == "/settings":
                return self.send(settings_page())
            if path == "/rehearsal":
                return self.send(rehearsal_page(self.origin()))
            if path.startswith("/static/"):
                base = os.path.realpath(os.path.join(ROOT, "static"))
                p = os.path.realpath(os.path.join(base, path[len("/static/"):]))
                if not p.startswith(base + os.sep) or not os.path.isfile(p):
                    return self.not_found()
                with open(p, "rb") as f:
                    return self.send(f.read(), ctype=mimetypes.guess_type(p)[0] or "application/octet-stream",
                                     extra={"Cache-Control": "no-cache"})
            m = re.match(r"^/c/(\w+)$", path)
            if m:
                c = clients.get(m.group(1))
                return self.send(client_page(c, q)) if c else self.not_found()
            m = re.match(r"^/r/(\w+)(/.*)?$", path)
            if m:
                r = review.load(m.group(1))
                if not r:
                    return self.not_found()
                rest = m.group(2) or ""
                nums = None
                if "n" in q:
                    nums = [int(v) for v in q["n"].split(",") if v.strip().isdigit()]
                out = None
                if rest == "":
                    c = client_of(r)
                    return self.redirect("/c/%s?run=%s" % (c["id"], r["id"]) if c else "/")
                elif rest == '/coverage':
                    return self.send(framework_page(r))
                elif rest == "/status.json":
                    return self.send_json({"status": r["status"], "done": r["done"], "tasks": r.get("tasks") or 0})
                elif rest == "/email":
                    subject, body = memo.email(r, client_of(r), nums)
                    if q.get("format") == "text":
                        return self.send("Subject: %s\n\n%s" % (subject, body), ctype="text/plain; charset=utf-8")
                    return self.send_json({"subject": subject, "body": body})
                elif rest.startswith("/i/") and rest[3:].isdigit():
                    out = issue_page(r, int(rest[3:]))
                elif rest == "/preview":
                    out = preview_page(r, q)
                elif rest.startswith("/raw/") and rest[5:].isdigit():
                    got = preview.render(r, int(rest[5:]))
                    if not got:
                        return self.not_found()
                    return self.send(got[0], extra={"Content-Security-Policy": preview.csp(got[1]),
                                                    "X-Content-Type-Options": "nosniff"})
                elif rest == "/memo.docx":
                    c = client_of(r)
                    name = re.sub(r"[^A-Za-z0-9]+", "-", c["name"] if c else r["company"]).strip("-") or "client"
                    stamp = time.strftime("%Y-%m-%d", time.localtime(r.get("finished") or r["created"]))
                    return self.send(memo.docx(r, c, nums),
                                     ctype="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                                     extra={"Content-Disposition": 'attachment; filename="%s-flags-%s.docx"' % (name, stamp)})
                elif rest == "/score" and r.get("answer_key"):
                    out = score_page(r)
                elif rest == "/log":
                    out = log_page(r)
                return self.send(out) if out else self.not_found()
            return self.not_found()
        except Exception as ex:
            import traceback
            traceback.print_exc()
            return self.send(page("Error", "<h1>Error</h1><p class=error>%s</p>" % e(repr(ex))), 500)

    def origin(self):
        if os.environ.get('PUBLIC_URL') or os.environ.get('RAILWAY_PUBLIC_DOMAIN'):
            return public_origin()
        # Without a configured deployment origin, use the address serving this request.
        scheme = 'http'
        if os.environ.get('CLARITY_TRUST_PROXY') == '1':
            forwarded = self.headers.get('X-Forwarded-Proto', '').split(',')[0].strip()
            if forwarded in ('http', 'https'):
                scheme = forwarded
        host = self.headers.get('Host', '127.0.0.1:%d' % PORT)
        if not re.fullmatch(r'[A-Za-z0-9.\-:\[\]]+', host):
            return public_origin()
        return scheme + '://' + host

    def form(self):
        n = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(n)
        ctype = self.headers.get("Content-Type", "")
        if ctype.startswith("application/json"):
            try:
                return json.loads(raw.decode("utf-8", "replace") or "{}"), []
            except ValueError:
                return {}, []
        if ctype.startswith("multipart/form-data"):
            msg = email.parser.BytesParser(policy=email.policy.HTTP).parsebytes(
                b"Content-Type: " + ctype.encode() + b"\r\n\r\n" + raw)
            fields, files = {}, []
            for part in msg.iter_parts():
                name = part.get_param("name", header="content-disposition")
                fname = part.get_filename()
                data = part.get_payload(decode=True) or b""
                if fname:
                    if data:
                        files.append((fname, data))
                else:
                    fields[name] = data.decode("utf-8", "replace")
            return fields, files
        return dict(urllib.parse.parse_qsl(raw.decode("utf-8", "replace"), keep_blank_values=True)), []

    def do_POST(self):
        if os.environ.get('CLARITY_SITE_ONLY') == '1':
            return self.send('This fictional website does not accept submissions.', 405, 'text/plain; charset=utf-8')
        path = urllib.parse.urlparse(self.path).path.rstrip("/")
        if not self.gate(path or "/"):
            return
        try:
            fields, files = self.form()
            if path == "/login":
                import secrets
                password = os.environ.get('CLARITY_PASSWORD')
                if password and not secrets.compare_digest(str(fields.get('password', '')), password):
                    return self.send(start_page(), 401)
                nxt = fields.get("next", "/")
                if not nxt.startswith("/") or nxt.startswith("//"):
                    nxt = "/"
                self.send_response(303)
                self.send_header("Set-Cookie", "clarity_user=%s; Path=/; HttpOnly; SameSite=Lax" % SESSION)
                self.send_header("Location", nxt)
                self.end_headers()
                return
            if path == "/rehearsal/client":
                url = demo_url(self.origin())
                c = next((c for c in clients.all_clients() if c.get('demo_site')), None)
                if not c:
                    c = clients.create('Lanternway Health', 'DEMO-001', url)
                clients.update(c['id'], url=url, demo_site=True)
                return self.redirect('/c/' + c['id'])
            if path == "/clients":
                try:
                    c = clients.create(fields.get("name", ""), fields.get("matter", ""))
                except ValueError as ex:
                    return self.send(new_form(str(ex), fields.get("name", ""), fields.get("matter", "")))
                return self.redirect("/c/" + c["id"])
            if path == "/settings":
                if settings_locked():
                    return self.send(page('Settings', '<h1>Settings</h1><p>Model settings are managed by the demo host.</p>'), 403)
                s = settings.load()
                if fields.get("parallel", "").isdigit():
                    s["parallel"] = max(1, min(8, int(fields["parallel"])))
                s["key"] = fields.get("key", "").strip() or s.get("key", "")
                s["model"] = fields.get("model", "").strip() or gemini.DEFAULT_MODEL
                settings.save(s)
                if not s["key"]:
                    return self.send(settings_page(err="Enter a Gemini API key."))
                notes = []
                try:
                    working = gemini.Chain(s["key"], s["model"], notes.append).start()
                except gemini.GeminiError as ex:
                    return self.send(settings_page(err="Saved, but the test failed. " + str(ex)))
                try:
                    s["models"] = gemini.list_models(s["key"])
                except gemini.GeminiError:
                    pass
                msg = "Saved. Test call to %s worked." % working
                if working != s["model"]:
                    msg = "Saved. %s is busy right now, so checks will use %s." % (s["model"], working)
                    s["model"] = working
                settings.save(s)
                return self.send(settings_page(msg=msg))
            m = re.match(r"^/c/(\w+)(/.*)?$", path)
            if m:
                c = clients.get(m.group(1))
                if not c:
                    return self.not_found()
                rest = m.group(2) or ""
                if rest == "/check":
                    url = fields.get("url", "").strip()
                    if not url:
                        return self.redirect("/c/" + c["id"])
                    clients.update(c["id"], url=url)
                    review.create(c["name"], url=url, matter=c["matter"], auto_start=True, client_id=c["id"])
                    return self.redirect("/c/" + c["id"])
                mm = re.match(r"^/start/(\w+)$", rest)
                if mm:
                    r = review.load(mm.group(1))
                    if r and r.get("client_id") == c["id"] and r["status"] == "Selecting" and r["documents"]:
                        review.start_default(r["id"])
                    return self.redirect("/c/" + c["id"])
                if rest == "/chat":
                    question = str(fields.get("q", "")).strip()[:2000]
                    if not question:
                        return self.send_json({"error": "Type a question."})
                    s = settings.load()
                    if not s.get("key"):
                        return self.send_json({"error": "No Gemini API key. Add one in Settings."})
                    hist = [(str(h[0]), str(h[1])) for h in fields.get("history", []) if isinstance(h, list) and len(h) == 2]
                    try:
                        answer = gemini.ask(s["key"], s.get("model", ""), chat_context(c), hist, question, timeout=120)
                    except Exception as ex:
                        return self.send_json({"error": "Gemini did not answer (%s). Try again." % ex})
                    return self.send_json({"answer": gemini.plain(answer)})
                if rest == "/delete":
                    clients.delete(c["id"])
                    return self.redirect("/")
                return self.not_found()
            m = re.match(r"^/r/(\w+)/i/(\d+)$", path)
            if m:
                rid, n = m.group(1), int(m.group(2))

                def f(r):
                    for x in r["issues"]:
                        if x["n"] == n:
                            if fields.get("state") in review.STATES:
                                x["state"] = fields["state"]
                                x["decision"] = "Dismissed" if x["state"] == "Dismissed" else "Confirmed"
                            if fields.get("severity") in checklist.SEVERITIES:
                                x["severity"] = fields["severity"]
                            if "counseling" in fields:
                                x["counseling"] = fields["counseling"].strip()
                            if "remediation" in fields:
                                x["remediation"] = fields["remediation"].strip()
                if not review.load(rid):
                    return self.not_found()
                r = review.update(rid, f)
                go = fields.get("go")
                if go == "preview":
                    x = next(i for i in r["issues"] if i["n"] == n)
                    return self.redirect("/r/%s/preview?doc=%d&n=%d" % (rid, x["doc"], n))
                if go == "client" and r.get("client_id"):
                    return self.redirect("/c/%s?run=%s#f%d" % (r["client_id"], rid, n))
                return self.redirect("/r/%s/i/%d" % (rid, n))
            return self.not_found()
        except Exception as ex:
            import traceback
            traceback.print_exc()
            return self.send(page("Error", "<h1>Error</h1><p class=error>%s</p>" % e(repr(ex))), 500)


def populate_presentation_clients():
    """Fictional client records for the presentation, without websites or fabricated checks."""
    for c in clients.all_clients():
        if c['name'] in RETIRED_PRESENTATION_CLIENTS:
            clients.delete(c['id'])
    existing = {(c['name'], c['matter']) for c in clients.all_clients()}
    for name, matter in PRESENTATION_CLIENTS:
        if (name, matter) not in existing:
            clients.create(name, matter)


def setup():
    """Example and test clients, added once; reviews from before clients existed get a client."""
    s = settings.load()
    if os.environ.get('CLARITY_DEMO_ONLY') == '1':
        populate_presentation_clients()
        return
    if not s.get("examples_added"):
        have = {r.get("matter") for r in review.all_reviews()} | {r["company"] for r in review.all_reviews()}
        for slug, key in samples():
            if key.get("matter") not in have and key["company"] not in have:
                review.create(key["company"], read_folder(os.path.join(TESTBED, slug)), key, matter=key.get("matter", ""))
        s["examples_added"] = True
        settings.save(s)
    clients.migrate({key["company"]: key.get("matter", "") for _, key in samples()})


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "eval":
        import evaluate
        return evaluate.main(sys.argv[2:])
    port = PORT
    # A hosting provider expects exactly PORT; local use can try another port.
    for p in range(PORT, PORT + (1 if HOST != '127.0.0.1' else 20)):
        try:
            server = ThreadingHTTPServer((HOST, p), Handler)
            port = p
            break
        except OSError:
            continue
    else:
        sys.exit("No free port found.")
    setup()
    # Update this source-supported finding in saved reviews without renumbering
    # records or calling a model, so existing presentation links stay valid.
    for saved in review.all_reviews():
        if website_rules.apply(saved):
            review.save(saved)
    # Checks cut off when the app was closed start again (saved Gemini answers make this fast).
    for r in review.all_reviews():
        if r["status"] in ("Queued", "Running"):
            def reset(rv):
                rv.update(issues=[], dropped=[], done=0, status="Queued", error="")
                for d in rv["documents"]:
                    d["status"] = "Waiting"
            review.update(r["id"], reset)
            threading.Thread(target=review.run, args=(r["id"],), daemon=True).start()
    url = "http://127.0.0.1:%d" % port
    print("Clarity is running at %s  (Ctrl+C to stop)" % url)
    if "--no-browser" not in sys.argv:
        webbrowser.open(url + "/login")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
