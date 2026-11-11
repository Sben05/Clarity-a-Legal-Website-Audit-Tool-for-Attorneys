from io import BytesIO
import re
from pypdf import PdfReader
from fastapi.testclient import TestClient
from backend import memo, storage
from backend.app import app


def review_record():
    return {
        'id': 'report-example', 'company_name': 'Bloom Health Demo', 'url': 'https://bloom.example',
        'created_at': '2026-11-10T18:00:00+00:00', 'status': 'completed', 'sample': True,
        'analysis_mode': 'Rules-only review', 'agent_mode': True, 'warnings': ['Only selected public pages were checked.'],
        'sources': [{'id': 's1', 'title': 'Services', 'url': 'https://bloom.example/services', 'extracted_at': '2026-11-10T18:00:00+00:00', 'kind': 'html', 'method': 'HTML extraction'}],
        'findings': [{
            'id': 'f1', 'title': 'Treatment claim requires supporting evidence', 'severity': 'High',
            'category': 'Marketing claims', 'source_kind': 'html', 'source_id': 's1',
            'source_url': 'https://bloom.example/services', 'quote': 'Our program cures anxiety in 14 days\u2014guaranteed.',
            'questions': ['What clinical evidence supports the treatment claim?'],
            'explanation': 'This is not a minor concern, but a serious one.',
        }],
        'agents': [], 'tracking': {'pages': [{'url': 'https://bloom.example', 'states': ['before choice', 'reject']}], 'recipients': [
            {'company': 'Example Analytics', 'category': 'analytics', 'states': {'reject': {'requests': 2}}, 'disclosure': {'status': 'not named'}}
        ]},
    }


def test_report_has_summary_findings_evidence_and_limits(tmp_path, monkeypatch):
    monkeypatch.setenv('CLARITY_DATA_DIR', str(tmp_path))
    review = review_record()
    text = memo.markdown(review)
    pdf = memo.pdf(review)
    reader = PdfReader(BytesIO(pdf))
    extracted = re.sub(r'\s+', ' ', '\n'.join(page.extract_text() for page in reader.pages))
    assert 'WEBSITE REVIEW REPORT' in extracted
    assert 'DRAFT FOR ATTORNEY REVIEW' in extracted
    assert 'I. EXECUTIVE SUMMARY' in extracted
    assert 'V. RECOMMENDED FOLLOW-UP' in extracted
    assert 'VI. LIMITATIONS' in extracted
    assert 'Case No.' not in extracted
    assert 'affiant' not in extracted.lower()
    assert 'affidavit' not in extracted.lower()
    assert 'FICTIONAL SAMPLE' in extracted
    assert 'APPENDIX A. SOURCE REGISTER' in extracted and 'APPENDIX B. QUOTED WEBSITE MATERIAL' in extracted
    assert 'S-001' in extracted and 'T-001' in extracted and 'R-001' in extracted
    assert 'guaranteed.' in extracted and '[dash]' in extracted
    assert 'Example Analytics' in extracted
    assert '\u2014' not in text and '\u2014' not in extracted
    assert not re.search(r'\bnot\b[^.!?\n]{0,180}\bbut\b', text, re.I)
    assert len(reader.pages) >= 2
    assert all(f'Page {i}' in page.extract_text() for i, page in enumerate(reader.pages, 1))
    assert review['findings'][0]['quote'].endswith('\u2014guaranteed.')


def test_source_markup_is_rendered_as_text(tmp_path, monkeypatch):
    monkeypatch.setenv('CLARITY_DATA_DIR', str(tmp_path))
    review = review_record()
    review['findings'][0]['quote'] = '<b>Literal source markup</b> & a quotation'
    extracted = ''.join(page.extract_text() for page in PdfReader(BytesIO(memo.pdf(review))).pages)
    assert '<b>Literal source markup</b>' in extracted


def test_pdf_endpoint_supports_inline_viewing_and_explicit_download(tmp_path, monkeypatch):
    monkeypatch.setenv('CLARITY_DATA_DIR', str(tmp_path))
    storage.save_review(review_record())
    with TestClient(app) as client:
        inline = client.get('/api/reviews/report-example/memo?format=pdf')
        assert inline.status_code == 200 and inline.content.startswith(b'%PDF')
        assert inline.headers['content-disposition'].startswith('inline;')
        download = client.get('/api/reviews/report-example/memo?format=pdf&download=true')
        assert download.status_code == 200
        assert download.headers['content-disposition'].startswith('attachment;')
