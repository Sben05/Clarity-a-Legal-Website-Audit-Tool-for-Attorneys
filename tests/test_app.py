"""End-to-end tests with a stand-in for Gemini. Run: python3 -m unittest discover tests"""
import io
import json
import os
import shutil
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from redflag import agents, clients, gemini, knowledge, memo, preview, reader, review, score, settings  # noqa: E402
import app  # noqa: E402

TMP = os.environ.get('TEST_TMP') or tempfile.mkdtemp()
review.DIR = os.path.join(TMP, "reviews")
clients.FILE = os.path.join(TMP, "clients.json")
settings.FILE = os.path.join(TMP, "settings.json")
settings.save({"key": "test", "model": "fake-model", "parallel": 4})
knowledge.FILE = os.path.join(TMP, "knowledge.json")
knowledge.reset()
gemini.Chain.start = lambda self: self.current  # no network in tests
gemini.CACHE = os.path.join(TMP, "cache")
app.REQUIRE_LOGIN = False


def fake_from_key(key, bad=False):
    """A fake Gemini that answers with the answer key's triggers, plus one invented quote and one bad id."""
    by_doc = {}
    for k in key["issues"]:
        by_doc.setdefault(k["document"].split("/")[-1], []).append(k)

    def check(doc, chain, log, agent):
        mine = {i["id"] for i in agents.items(agent, doc["part"])}
        raw = [{"item_id": k["issue_id"], "paragraph": k["paragraph"], "quote": k["trigger"], "reason": "test"}
               for k in by_doc.get(doc["path"].split("/")[-1], []) if k["issue_id"] in mine]
        if bad:
            raw.append({"item_id": "ADV-1", "paragraph": 1, "quote": "This sentence is not in the document.", "reason": ""})
            raw.append({"item_id": "MADE-UP", "paragraph": 1, "quote": doc["paragraphs"][0]["text"], "reason": ""})
        allowed = mine
        return gemini.validate(doc, raw, allowed)
    return check


def wait(rid):
    r = review.load(rid)
    if r["status"] == "Selecting":
        review.start(rid, set(range(len(r["documents"]))), {a["id"] for a in agents.AGENTS})
    for _ in range(200):
        r = review.load(rid)
        if r["status"] not in ("Queued", "Running"):
            return r
        time.sleep(0.05)
    raise AssertionError("review did not finish")


class Pipeline(unittest.TestCase):
    def test_every_company_scores_full_when_answers_match_key(self):
        for slug, key in app.samples():
            gemini.check_document = fake_from_key(key, bad=True)
            r = wait(review.create(key["company"], app.read_folder(os.path.join(app.TESTBED, slug)), key)["id"])
            self.assertEqual(r["status"], "Done", r["error"])
            s = score.score(r)
            self.assertEqual(s["all"][0], s["all"][1], (slug, s["missed"]))
            self.assertEqual(s["precision"][0], s["precision"][1])
            self.assertEqual(s["on_clean"], 0)
            # The invented quote and the made-up id were removed on every agent check.
            self.assertEqual(len(r["dropped"]), 2 * len(review.tasks_for(r)))
            self.assertNotIn("answer_key.json", [d["path"] for d in r["documents"]])

    def test_validate_rules(self):
        doc = {"paragraphs": [{"text": "We are “FDA cleared”  for adults.", "heading": ""}]}
        kept, dropped = gemini.validate(doc, [
            {"item_id": "FDA-1", "paragraph": 9, "quote": 'We are "FDA cleared" for adults.', "reason": ""},
            {"item_id": "FDA-1", "paragraph": 1, "quote": "We are FDA approved", "reason": ""},
            {"item_id": "IP-1", "paragraph": 1, "quote": "FDA cleared", "reason": ""},
        ], {"FDA-1"})
        self.assertEqual(len(kept), 1)
        self.assertEqual(kept[0]["paragraph"], 1)
        self.assertEqual([d[1][:5] for d in dropped], ["Quote", "Check"])

    def test_busy_model_falls_back(self):
        calls = []

        def fake_post(url, key, body, timeout=180):
            model = url.split("/models/")[1].split(":")[0]
            calls.append(model)
            if model == "busy-model":
                return 503, '{"error": {"message": "high demand"}}'
            return 200, json.dumps({"candidates": [{"content": {"parts": [{"text": '{"issues": []}'}]}}]})
        real = gemini._post
        gemini._post = fake_post
        try:
            chain = gemini.Chain("k", "busy-model")
            out, used = gemini._call(chain, "unique prompt %f" % time.time(), lambda m: None)
        finally:
            gemini._post = real
        self.assertEqual(out, {"issues": []})
        self.assertNotEqual(used, "busy-model")
        self.assertEqual(calls[:2], ["busy-model", gemini.FALLBACKS[0]])

    def test_reader_formats(self):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("word/document.xml", '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
                       '<w:body><w:p><w:r><w:t>Founder agrees to assign</w:t></w:r></w:p></w:body></w:document>')
        doc, _ = reader.read_file("contracts/a.docx", buf.getvalue())
        self.assertEqual(doc["paragraphs"][0]["text"], "Founder agrees to assign")
        doc, why = reader.read_file("x.pdf", b"%PDF")
        self.assertIsNone(doc)
        doc, _ = reader.read_file("website/a.html", b"<script src='https://connect.facebook.net/x.js'></script><p>Hi <b>there</b></p>")
        self.assertEqual(doc["paragraphs"][0]["text"], "Hi there")
        self.assertEqual(len(doc["paragraphs"]), 1)  # scripts are not read

    def test_memo_docx_opens(self):
        slug, key = app.samples()[0]
        gemini.check_document = fake_from_key(key)
        r = wait(review.create("Memo Co", app.read_folder(os.path.join(app.TESTBED, slug)), key)["id"])
        r["issues"][0]["state"] = "Dismissed"
        r["issues"][1]["state"] = "Resolved"
        r["issues"][1]["counseling"] = "Talk to the CEO."
        with zipfile.ZipFile(io.BytesIO(memo.docx(r))) as z:
            xml = z.read("word/document.xml").decode()
        self.assertIn("Draft for attorney review", xml)
        self.assertIn("Talk to the CEO.", xml)
        self.assertIn("Resolved", xml)
        self.assertEqual(xml.count("\u2022"), len(r["issues"]) - 1)  # one bullet per flag; dismissed left out
        # Only the chosen flags.
        with zipfile.ZipFile(io.BytesIO(memo.docx(r, nums=[2, 3]))) as z:
            self.assertEqual(z.read("word/document.xml").decode().count("\u2022"), 2)
        subject, body = memo.email(r, {"name": "Memo Co", "matter": "9-1"}, [2])
        self.assertIn("Memo Co (9-1)", subject)
        self.assertIn("Checked on:", body)
        self.assertIn("Status: Resolved", body)
        self.assertIn("Comment: Talk to the CEO.", body)


class Server(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = app.ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        cls.base = "http://127.0.0.1:%d" % cls.srv.server_port
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()

    def get(self, path):
        with urllib.request.urlopen(self.base + path) as r:
            return r.status, r.read().decode()

    def post(self, path, data=b"", ctype="application/x-www-form-urlencoded"):
        req = urllib.request.Request(self.base + path, data=data, method="POST", headers={"Content-Type": ctype})
        with urllib.request.urlopen(req) as r:
            return r.geturl(), r.read().decode()

    def test_client_check_and_flags(self):
        slug, key = app.samples()[1]
        gemini.check_document = fake_from_key(key)
        url, body = self.post("/clients", b"name=Petal&matter=1045-002")
        cid = url.rstrip("/").split("/")[-1]
        self.assertIn("New check", body)
        self.assertIn("Last flag check: <strong>None yet", body)
        r = review.create("Petal", app.read_folder(os.path.join(app.TESTBED, slug)), key, client_id=cid)
        _, body = self.get("/c/" + cid)
        self.assertIn("Check them", body)  # uploaded documents wait for one click
        self.post("/c/%s/start/%s" % (cid, r["id"]))
        r = wait(r["id"])
        self.assertEqual(r["agents"], ["GEN"])
        self.assertEqual(len(r["documents"]), len(key["documents"]))
        _, body = self.get("/c/" + cid)
        self.assertIn("class='flag red", body)
        self.assertIn("Previous checks", body)
        self.assertIn("<strong>Current:</strong>", body)
        for p in ["/", "/new", "/settings", "/c/%s?run=%s" % (cid, r["id"]), "/r/%s/i/1" % r["id"],
                  "/r/%s/preview" % r["id"], "/r/%s/score" % r["id"], "/r/%s/log" % r["id"]]:
            status, page = self.get(p)
            self.assertEqual(status, 200, p)
        for gone in ["/agents", "/about"]:
            with self.assertRaises(urllib.error.HTTPError):
                self.get(gone)
        url, _ = self.post("/r/%s/i/1" % r["id"], b"state=Resolved&severity=Minor&counseling=Call+client&go=client")
        self.assertIn("/c/%s?run=%s#f1" % (cid, r["id"]), url)
        x = review.load(r["id"])["issues"][0]
        self.assertEqual((x["state"], x["severity"], x["counseling"]), ("Resolved", "Minor", "Call client"))
        _, mail = self.get("/r/%s/email?n=1" % r["id"])
        mail = json.loads(mail)
        self.assertIn("Petal (1045-002)", mail["subject"])
        self.assertIn("Comment: Call client", mail["body"])
        self.assertIn("Status: Resolved", mail["body"])
        with urllib.request.urlopen(self.base + "/r/%s/memo.docx?n=1,2" % r["id"]) as resp:
            data = resp.read()
            self.assertIn("Petal-flags-", resp.headers["Content-Disposition"])
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            self.assertEqual(z.read("word/document.xml").decode().count("\u2022"), 2)
        # A second check shows the first as a previous check, with what changed.
        r2 = wait(review.create("Petal", app.read_folder(os.path.join(app.TESTBED, slug)), key, client_id=cid)["id"])
        _, body = self.get("/c/" + cid)
        self.assertIn("Since the check before: 0 new, 0 gone", body)
        self.assertIn("?run=%s" % r["id"], body)
        self.assertIn("?run=%s" % r2["id"], body)
        self.post("/c/%s/delete" % cid)
        self.assertIsNone(clients.get(cid))
        self.assertIsNone(review.load(r["id"]))

    def test_chat(self):
        c = clients.create("Chat Co", "1-1")
        seen = {}

        def fake_post(url, key, body, timeout=60):
            seen["body"] = body
            return 200, json.dumps({"candidates": [{"content": {"parts": [{"text": "Two flags are new."}]}}]})
        real = gemini._post
        gemini._post = fake_post
        try:
            _, out = self.post("/c/%s/chat" % c["id"], json.dumps({"q": "What changed?", "history": [["user", "hi"], ["model", "hello"]]}).encode(),
                               "application/json")
        finally:
            gemini._post = real
        self.assertEqual(json.loads(out), {"answer": "Two flags are new."})
        texts = [p["text"] for m in seen["body"]["contents"] for p in m["parts"]]
        self.assertIn("Chat Co", texts[0])
        self.assertEqual(texts[-1], "What changed?")
        self.assertIn("hello", texts)

    def test_chat_reports_gemini_failure(self):
        c = clients.create("Chat Error Co", "1-2")

        def broken_post(url, key, body, timeout=60):
            raise OSError("network down")
        real = gemini._post
        gemini._post = broken_post
        try:
            _, out = self.post("/c/%s/chat" % c["id"], json.dumps({"q": "What changed?", "history": []}).encode(),
                               "application/json")
        finally:
            gemini._post = real
        reply = json.loads(out)
        self.assertNotIn("answer", reply)
        self.assertIn("Gemini did not answer", reply["error"])

    def test_check_without_key_fails_with_no_substitute_results(self):
        slug, key = app.samples()[0]
        r = review.create(key["company"], app.read_folder(os.path.join(app.TESTBED, slug)), key)
        review.update(r["id"], lambda rv: rv.update(agents=[a["id"] for a in review.agents.AGENTS]))
        original = settings.load()
        settings.save(dict(original, key=""))
        try:
            review.run(r["id"])
        finally:
            settings.save(original)
        done = review.load(r["id"])
        self.assertEqual(done["status"], "Failed")
        self.assertIn("No Gemini API key", done["error"])
        self.assertFalse([x for x in done["issues"] if x.get("detection_method") != "Website rule"])

    def test_only_chosen_agents_run(self):
        slug, key = app.samples()[0]
        gemini.check_document = fake_from_key(key)
        r = review.create(key["company"], app.read_folder(os.path.join(app.TESTBED, slug)), key)
        review.start(r["id"], set(range(len(r["documents"]))), {"FDA", "CORP"})
        r = wait(r["id"])
        self.assertEqual({agents.for_item(x["item_id"])["id"] for x in r["issues"]}, {"FDA", "CORP"})
        # The FDA agent reads website and marketing and contracts; Corporate and IP reads only contracts and entity.
        self.assertTrue(all(r["documents"][i]["part"] == "docs" for i, a in review.tasks_for(r) if a == "CORP"))

    def test_capture_live_website(self):
        import functools
        import http.server
        site = os.path.join(app.TESTBED, "lanternway", "website")
        handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=site)
        handler.log_message = lambda *a: None
        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            r = review.create("Live Co", [], url="http://127.0.0.1:%d/index.html" % srv.server_port)
            for _ in range(200):
                if review.load(r["id"])["status"] != "Capturing":
                    break
                time.sleep(0.05)
            r = review.load(r["id"])
        finally:
            srv.shutdown()
        self.assertEqual(r["status"], "Selecting", r["error"])
        names = sorted(d["path"] for d in r["documents"])
        self.assertEqual(len(names), len(os.listdir(site)), names)
        self.assertTrue(all(d["kind"] == "website" and d.get("url") for d in r["documents"]))
        self.assertIn("website/privacy.html", names)

    def test_old_review_survives_item_deletion(self):
        slug, key = app.samples()[0]
        gemini.check_document = fake_from_key(key)
        r = wait(review.create(key["company"], app.read_folder(os.path.join(app.TESTBED, slug)), key)["id"])
        gone = r["issues"][0]["item_id"]
        knowledge.delete_item(gone)
        try:
            for p in ["/r/%s/i/1" % r["id"], "/r/%s/preview" % r["id"], "/r/%s/email?n=1" % r["id"]]:
                self.assertEqual(self.get(p)[0], 200, p)
        finally:
            knowledge.reset()

    def test_preview_blocks_site_scripts(self):
        slug, key = app.samples()[0]
        gemini.check_document = fake_from_key(key)
        files = app.read_folder(os.path.join(app.TESTBED, slug))
        files.append(("website/evil.html", b"<html><head><script>alert(1)</script></head><body onload='x()'><p>Clinically proven.</p></body></html>"))
        r = wait(review.create(key["company"], files, key)["id"])
        i = next(n for n, d in enumerate(r["documents"]) if d["path"] == "website/evil.html")
        with urllib.request.urlopen(self.base + "/r/%s/raw/%d" % (r["id"], i)) as resp:
            csp = resp.headers["Content-Security-Policy"]
            html = resp.read().decode()
        self.assertIn("script-src 'nonce-", csp)
        self.assertNotIn("alert(1)", html)
        self.assertNotIn("onload", html)
        self.assertEqual(html.count("<script"), 1)
        # A page with planted issues carries them to the highlighter.
        j = next(x["doc"] for x in r["issues"] if r["documents"][x["doc"]]["kind"] == "website")
        _, page_html = self.get("/r/%s/raw/%d" % (r["id"], j))
        self.assertIn('"quote"', page_html)
        _, viewer = self.get("/r/%s/preview?doc=%d" % (r["id"], j))
        self.assertIn("<iframe", viewer)
        self.assertIn("Flags on this page", viewer)
        _, home = self.get("/")
        self.assertIn("class=clients", home)

    def test_start_screen(self):
        app.REQUIRE_LOGIN = True
        try:
            opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor())
            with opener.open(self.base + "/settings") as r:
                self.assertIn("/login", r.geturl())
                page = r.read().decode()
                self.assertIn("Get started", page)
                self.assertIn("Wilson Sonsini x NLaw Innovation Lab", page)
                self.assertIn("Disclaimer", page)
                self.assertNotIn("type=email", page)
            with opener.open(self.base + "/login", b"next=%2Fsettings") as r:
                self.assertTrue(r.geturl().endswith("/settings"))
            with opener.open(self.base + "/logout") as r:
                self.assertIn("/login", r.geturl())
            # A session from an earlier start of the app is not accepted.
            with opener.open(self.base + "/login", b"next=%2F") as r:
                pass
            app.SESSION = "new-start"
            with opener.open(self.base + "/") as r:
                self.assertIn("/login", r.geturl())
        finally:
            app.REQUIRE_LOGIN = False

    def test_home_shows_name_and_number_only(self):
        c = clients.create("Home Co", "7777-001")
        _, body = self.get("/")
        self.assertIn("<span class=client-matter>7777-001</span><span class=client-name>Home Co</span>", body)
        self.assertIn("New client", body)
        self.assertNotIn("<img", body)
        url, body = self.post("/clients", b"name=&matter=1")
        self.assertIn("Enter the client name.", body)
        clients.delete(c["id"])

    def test_demo_is_public_crawlable_and_selects_home_under_subpath(self):
        from redflag import capture
        app.REQUIRE_LOGIN = True
        try:
            files, urls, problems, logo = capture.capture(self.base + '/demo/')
            self.assertEqual(len(files), 10)
            self.assertFalse(problems)
            self.assertIsNotNone(logo)
            docs = []
            for path, raw in files:
                doc, why = reader.read_file(path, raw)
                self.assertIsNotNone(doc, why)
                doc['url'] = urls[path]
                docs.append(doc)
            r = {'url': self.base + '/demo/', 'documents': docs}
            selected = [docs[i]['path'] for i in review.default_docs(r)]
            self.assertEqual(len(selected), 10)
            self.assertEqual(set(selected), {d['path'] for d in docs})
            self.assertNotIn('answer_key.json', ' '.join(urls.values()))
            with urllib.request.urlopen(self.base + '/healthz') as response:
                self.assertEqual(json.load(response), {'status': 'ok'})
            for path in ['/demo/../app.py', '/demo/%2e%2e/app.py', '/demo/expected-issues.json']:
                with self.assertRaises(urllib.error.HTTPError) as raised:
                    urllib.request.urlopen(self.base + path)
                self.assertEqual(raised.exception.code, 404)
        finally:
            app.REQUIRE_LOGIN = False

    def test_demo_setup_reuses_its_client_and_does_not_expose_api_key(self):
        original = settings.load()
        settings.save(dict(original, key='secret-key-that-must-not-be-rendered'))
        try:
            _, body = self.get('/settings')
            self.assertNotIn('secret-key-that-must-not-be-rendered', body)
            first, body = self.post('/rehearsal/client')
            second, _ = self.post('/rehearsal/client')
            self.assertEqual(first, second)
            self.assertIn('Lanternway Health', body)
            self.assertEqual(clients.get(first.rsplit('/', 1)[1])['url'], self.base + '/demo/')
        finally:
            settings.save(original)
            for c in clients.all_clients():
                if c.get('demo_site'):
                    clients.delete(c['id'])

    def test_hosted_demo_links_use_the_deployed_origin(self):
        from unittest.mock import patch
        with patch.dict(os.environ, {'PUBLIC_URL': 'https://clarity.example', 'DEMO_SITE_URL': ''}):
            _, body = self.get('/rehearsal')
            self.assertIn('https://clarity.example/demo/', body)
            self.assertNotIn('chatgpt.site', body)
            address, body = self.post('/rehearsal/client')
            c = clients.get(address.rsplit('/', 1)[1])
            self.assertEqual(c['url'], 'https://clarity.example/demo/')
            clients.delete(c['id'])

    def test_public_settings_cannot_replace_the_server_key(self):
        from unittest.mock import patch
        before = settings.load()
        with patch.dict(os.environ, {'CLARITY_LOCK_SETTINGS': '1'}):
            _, body = self.get('/settings')
            self.assertIn('managed by the demo host', body)
            self.assertNotIn('name=key', body)
            with self.assertRaises(urllib.error.HTTPError) as error:
                self.post('/settings', b'key=replacement-key&model=changed-model')
            self.assertEqual(error.exception.code, 403)
            self.assertEqual(settings.load(), before)

    def test_presentation_clients_are_added_once_and_keep_existing_clients(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as folder:
            with patch.object(clients, 'FILE', os.path.join(folder, 'clients.json')), \
                    patch.object(review, 'DIR', os.path.join(folder, 'reviews')), \
                    patch.object(settings, 'FILE', os.path.join(folder, 'settings.json')), \
                    patch.dict(os.environ, {'CLARITY_DEMO_ONLY': '1', 'PUBLIC_URL': 'https://clarity.example', 'DEMO_SITE_URL': ''}):
                old = clients.create('Lanternway Health', 'DEMO-001', 'https://old.example')
                review.create(old['name'], client_id=old['id'])
                app.setup()
                app.setup()
                cs = [c for c in clients.all_clients() if c['id'] != old['id']]
                self.assertEqual({(c['name'], c['matter']) for c in cs}, set(app.PRESENTATION_CLIENTS))
                self.assertTrue(all(c['url'] == '' for c in cs))
                # Existing clients and their checks stay; no finished check is invented.
                self.assertIn(old['id'], {c['id'] for c in clients.all_clients()})
                rs = review.all_reviews()
                self.assertEqual([r['client_id'] for r in rs], [old['id']])
                self.assertNotEqual(rs[0]['status'], 'Done')
                clients.create('A client added later', '002')
                app.setup()
                self.assertEqual(len(clients.all_clients()), len(app.PRESENTATION_CLIENTS) + 2)
                self.assertEqual(len(review.all_reviews()), 1)

    def test_railway_domain_and_explicit_demo_override(self):
        from unittest.mock import patch
        with patch.dict(os.environ, {'PUBLIC_URL': '', 'RAILWAY_PUBLIC_DOMAIN': 'clarity.example.up.railway.app', 'DEMO_SITE_URL': ''}):
            self.assertEqual(app.demo_url(), 'https://clarity.example.up.railway.app/demo/')
            with patch.dict(os.environ, {'PUBLIC_URL': 'https://app.example/path/'}):
                self.assertEqual(app.demo_url(), 'https://app.example/demo/')
            with patch.dict(os.environ, {'DEMO_SITE_URL': 'https://lanternway.example/'}):
                self.assertEqual(app.demo_url(), 'https://lanternway.example/')
            with patch.dict(os.environ, {'DEMO_SITE_URL': 'javascript:alert(1)'}):
                with self.assertRaises(ValueError):
                    app.demo_url()

    def test_optional_hosted_password(self):
        from unittest.mock import patch
        with patch.dict(os.environ, {'CLARITY_PASSWORD': 'recording-only-password'}):
            app.REQUIRE_LOGIN = True
            try:
                with self.assertRaises(urllib.error.HTTPError) as raised:
                    self.post('/login', b'next=%2Frehearsal&password=wrong')
                self.assertEqual(raised.exception.code, 401)
                opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor())
                with opener.open(self.base + '/login', b'next=%2Frehearsal&password=recording-only-password') as r:
                    self.assertTrue(r.geturl().endswith('/rehearsal'))
            finally:
                app.REQUIRE_LOGIN = False

    def test_one_click_website_check(self):
        import functools
        import http.server
        slug, key = next(s for s in app.samples() if s[0] == "lanternway")
        gemini.check_document = fake_from_key(key)
        site = os.path.join(app.TESTBED, slug, "website")
        handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=site)
        handler.log_message = lambda *a: None
        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        c = clients.create("Lanternway", "1045-001")
        site_url = "http://127.0.0.1:%d/index.html" % srv.server_port
        try:
            url, _ = self.post("/c/%s/check" % c["id"], ("url=" + urllib.parse.quote(site_url, safe="")).encode())
            self.assertTrue(url.endswith("/c/" + c["id"]))
            for _ in range(300):
                rs = clients.reviews_of(c["id"])
                if rs and rs[0]["status"] in ("Done", "Failed"):
                    break
                time.sleep(0.05)
        finally:
            srv.shutdown()
        r = rs[0]
        self.assertEqual(r["status"], "Done", r["error"])
        self.assertEqual(r["agents"], ["GEN"])
        self.assertEqual(sorted(d["path"].split("/")[-1] for d in r["documents"]),
                         ["adhd.html", "clinicians.html", "faq.html", "how-it-works.html", "index.html", "pricing.html", "privacy.html", "terms.html", "wren.html"])
        self.assertTrue(r["issues"])
        self.assertEqual(clients.get(c["id"])["url"], site_url)
        _, body = self.get("/c/" + c["id"])
        self.assertIn("value='%s'" % site_url, body)  # the next check starts from the same address


if __name__ == "__main__":
    unittest.main()
