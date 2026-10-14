import json

import pytest
from bs4 import BeautifulSoup
from fastapi.testclient import TestClient

from backend.app import app
from backend.preview import render_preview


def source(html="", text=""):
    return {"id": "source-1", "url": "https://health.example/product", "title": "Health product", "html": html, "text": text, "extracted_at": "2026-10-13T12:00:00Z"}


def finding(quote, identifier="finding-1", severity="High"):
    return {"id": identifier, "source_id": "source-1", "quote": quote, "title": "Verify the clinical claim", "severity": severity}


def document(value):
    return BeautifulSoup(value, "html.parser")


def test_snapshot_removes_executable_markup_and_external_assets():
    captured = source('''<html><head><base href="https://evil.example"><style>@import url(https://evil.example/style)</style></head>
        <body onload="alert(1)"><main style="background:url(https://evil.example)"><h1>Clinical results</h1>
        <p onclick="alert(1)">Our results are public.</p><script src="https://evil.example/run">alert(1)</script>
        <iframe src="https://evil.example"></iframe><object data="https://evil.example"></object><svg onload="alert(1)"><script>alert(2)</script></svg>
        <form action="https://evil.example/send"><input name="secret"><p>Read the submission terms.</p></form>
        <img src="https://evil.example/image" onerror="alert(1)" alt="Original product image"><p hidden>Invisible source text</p></main></body></html>''')
    result = document(render_preview(captured, [captured], [], "test-token"))
    content = result.select_one(".clarity-captured-content")
    assert content.select_one("h1").get_text() == "Clinical results"
    assert "Read the submission terms." in content.get_text()
    assert "Original product image" in content.get_text()
    assert "Invisible source text" not in content.get_text()
    assert not content.select("script,style,iframe,object,svg,form,input,img,base,link,meta")
    assert all(not attribute.startswith("on") and attribute not in {"style", "src", "srcset", "action"} for tag in content.find_all(True) for attribute in tag.attrs)
    scripts = result.select("script")
    assert len(scripts) == 1 and scripts[0].get("nonce")
    policy = result.find("meta", attrs={"http-equiv": "Content-Security-Policy"})["content"]
    assert "default-src 'none'" in policy and "connect-src 'none'" in policy and "form-action 'none'" in policy
    assert f"'nonce-{scripts[0]['nonce']}'" in policy


def test_cross_node_quote_highlights_exact_original_text_and_whitespace():
    captured = source('<h1>Product</h1><p>Our AI <strong>detects cancer</strong> with\n  99.8% <em>accuracy.</em></p>')
    quote = "Our AI detects cancer with 99.8% accuracy."
    result = document(render_preview(captured, [captured], [finding(quote)], "token"))
    paragraph = result.select_one(".clarity-captured-content p")
    assert paragraph.get_text() == "Our AI detects cancer with\n  99.8% accuracy."
    marks = paragraph.select("mark[data-finding-id=finding-1]")
    assert len(marks) == 4
    assert "".join(mark.get_text() for mark in marks) == paragraph.get_text()
    assert all(mark["data-severity"] == "high" and mark["tabindex"] == "0" for mark in marks)
    assert '"matched_ids": ["finding-1"]' in result.script.string


def test_multiple_overlapping_findings_preserve_source_text():
    captured = source("<p>Validated diagnostic accuracy is 99.8%.</p>")
    findings = [finding("diagnostic accuracy is 99.8%", "a"), finding("accuracy is 99.8%", "b", "Medium")]
    result = document(render_preview(captured, [captured], findings, "token"))
    paragraph = result.select_one(".clarity-captured-content p")
    assert paragraph.get_text() == "Validated diagnostic accuracy is 99.8%."
    shared = [mark for mark in paragraph.select("mark") if json.loads(mark["data-finding-ids"]) == ["a", "b"]]
    assert len(shared) == 1 and shared[0].get_text() == "accuracy is 99.8%"


def test_links_only_navigate_between_captured_sources_by_message():
    captured = source('''<h2 id="details">Details</h2><a href="#details">This section</a>
        <a href="/privacy#policy">Captured privacy</a><a href="https://outside.example/info">Uncaptured source</a>
        <a href="javascript:alert(1)">Dangerous</a><a href="data:text/html,boom">Data URL</a>
        <a href="https://name:password@outside.example">Credentials</a>''')
    privacy = {"id": "source-2", "url": "https://health.example/privacy"}
    result = document(render_preview(captured, [captured, privacy], [], "token"))
    content = result.select_one(".clarity-captured-content")
    anchors = content.select("a")
    assert len(anchors) == 3
    assert all(anchor["href"] == "#" for anchor in anchors)
    assert anchors[0]["data-anchor"] == content.h2["id"]
    assert anchors[1]["data-source-id"] == "source-2"
    assert anchors[2]["data-external-url"] == "https://outside.example/info"
    assert "Dangerous" in content.get_text() and "Credentials" in content.get_text()
    assert "clarity-preview-navigate" in result.script.string
    assert "clarity-preview-external" in result.script.string


def test_reader_fallback_is_exact_text_and_does_not_invent_quotes():
    exact = "<script>plain source text</script>\nAI detects cancer with 99.8% accuracy.\nSource details."
    captured = source(text=exact)
    findings = [finding("AI detects cancer with 99.8% accuracy."), finding("Fabricated claim absent from source.", "absent")]
    result = document(render_preview(captured, [captured], findings, "</script><script>injected()</script>"))
    content = result.select_one(".clarity-captured-content")
    assert content.get_text() == exact
    assert not content.select("script")
    assert len(result.select("script")) == 1
    assert result.select_one("mark[data-finding-id=finding-1]").get_text() == findings[0]["quote"]
    assert not result.select("mark[data-finding-id=absent]")
    assert "\\u003c/script\\u003e" in result.script.string


def test_block_boundaries_and_source_filtering():
    captured = source("<h2>Clinically validated</h2><p>Results published in 2024.</p><table><tr><th>Study</th><th>Accuracy</th></tr><tr><td>Clinical study</td><td>99.8%</td></tr></table>")
    cross_block = finding("Clinically validated Results published in 2024.")
    other_source = {**finding("Clinical study 99.8%", "foreign"), "source_id": "source-2"}
    result = document(render_preview(captured, [captured], [cross_block, other_source], "token"))
    content = result.select_one(".clarity-captured-content")
    assert len(content.select("mark[data-finding-id=finding-1]")) == 2
    assert not content.select("mark[data-finding-id=foreign]")
    assert content.select_one("table th").get_text() == "Study"


@pytest.mark.parametrize("url", [
    "http://localhost/", "http://localhost./", "http://dev.localhost/", "https://workstation.local/",
    "https://metadata.google.internal/", "http://127.0.0.1/", "http://10.0.0.1/",
    "http://169.254.169.254/", "http://192.168.1.1/", "http://0.0.0.0/", "http://224.0.0.1/",
    "http://[::1]/", "http://[::ffff:127.0.0.1]/", "http://[fc00::1]/", "http://[2001:db8::1]/",
    "http://127.1/", "http://2130706433/", "http://0x7f000001/", "http://0177.0.0.1/",
    "http://127%2e0%2e0%2e1/", "http://１２７.０.０.１/",
])
def test_snapshot_does_not_offer_local_or_private_link_destinations(url):
    captured = source(f'<p>Source statement.</p><a href="{url}">Restricted destination</a>')
    result = document(render_preview(captured, [captured], [], "token"))
    content = result.select_one(".clarity-captured-content")
    assert "Restricted destination" in content.get_text()
    assert not content.select("a,[data-external-url],[data-source-id]")


def test_preview_api_returns_linked_evidence_and_rejects_bad_source_or_token(tmp_path, monkeypatch):
    monkeypatch.setenv("CLARITY_DATA_DIR", str(tmp_path))
    with TestClient(app) as client:
        response = client.post("/api/reviews", json={"sample": True, "force_rules": True})
        assert response.status_code == 202
        identifier = response.json()["id"]
        review = client.get(f"/api/reviews/{identifier}").json()
        assert review["status"] == "completed"
        first_finding = review["findings"][0]
        source_id = first_finding["source_id"]
        endpoint = f"/api/reviews/{identifier}/sources/{source_id}/preview"
        preview = client.get(endpoint, params={"token": "valid-preview-token-2026"})
        assert preview.status_code == 200
        assert preview.headers["content-type"].startswith("text/html")
        assert preview.headers["cache-control"] == "no-store"
        assert preview.headers["x-content-type-options"] == "nosniff"
        parsed = document(preview.text)
        marks = parsed.select(f'mark[data-finding-id="{first_finding["id"]}"]')
        assert marks
        assert first_finding["quote"] in " ".join(parsed.select_one(".clarity-captured-content").get_text().split())
        assert first_finding["id"] in parsed.script.string
        assert client.get(f"/api/reviews/{identifier}/sources/missing/preview", params={"token": "valid-preview-token-2026"}).status_code == 404
        assert client.get(endpoint, params={"token": "short"}).status_code == 422
        assert client.get(endpoint, params={"token": "invalid-token-<script>"}).status_code == 422
