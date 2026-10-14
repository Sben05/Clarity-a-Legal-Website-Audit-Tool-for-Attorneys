import asyncio
import socket
from io import BytesIO
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from pypdf import PdfReader
from bs4 import BeautifulSoup

from backend.app import app, sample_sources
from backend.analysis import claims_from_rules, rules_analysis, validate_findings
from backend.crawler import CrawlError, deduplicate, extract_html, internal_links, public_addresses, validate_url
from backend.schemas import AnalysisOutput, CATEGORIES, ReviewRequest


def test_extraction_and_deduplication():
    html='<html><head><title>Health</title></head><body><nav>Remove menu</nav><main><h1>Product</h1><p>Our proprietary AI detects early-stage cancer with 99.8% accuracy.</p></main><script>Never execute this</script></body></html>'
    source=extract_html(html,'https://example.com/')
    assert '99.8% accuracy' in source.text
    assert 'Remove menu' not in source.text
    assert 'Never execute' not in source.text
    assert source.html == html
    assert len(deduplicate([source,source])) == 1


def test_same_domain_discovery():
    soup=BeautifulSoup('<a href="/product#top">Product</a><a href="https://elsewhere.com/">Outside</a><a href="/brochure.pdf">PDF</a>','html.parser')
    assert internal_links(soup,'https://example.com/') == ['https://example.com/product']


@pytest.mark.parametrize('address',['127.0.0.1','10.0.0.1','169.254.169.254','::1','192.168.1.1','::ffff:127.0.0.1'])
def test_ssrf_blocks_private_addresses(address):
    with patch('socket.getaddrinfo',return_value=[(socket.AF_INET,socket.SOCK_STREAM,6,'',(address,443))]):
        with pytest.raises(CrawlError): asyncio.run(public_addresses('test.example'))


def test_bad_urls_and_ports():
    for url in ['file:///etc/passwd','https://user:pass@example.com','http://example.com:8000']:
        with pytest.raises(ValidationError): ReviewRequest(url=url)


def test_claim_extraction_and_quote_validation():
    sources=sample_sources()
    claims=claims_from_rules(sources)
    assert len(claims)==7
    findings,_=rules_analysis(sources,CATEGORIES)
    assert len(findings)==7
    assert all(f.quote in next(s.text for s in sources if s.id==f.source_id) for f in findings)
    forged=findings[0].model_dump()
    for key in ['id','source_url','verification_status','legal_authority','confidence_label','source_kind','agent_id','inventory_ids','evidence_type','outcome','evidence_group','occurrences','evidence_level','detail']: forged.pop(key)
    forged['quote']='Fabricated statement that is absent from every source.'
    output=AnalysisOutput.model_validate({'findings':[forged]})
    retained,rejected=validate_findings(output,sources,CATEGORIES)
    assert retained==[] and rejected==1


def test_reject_invalid_ai_output():
    with pytest.raises(ValidationError): AnalysisOutput.model_validate({'findings':[{'severity':'Very bad'}]})


def test_end_to_end_sample_api_and_pdf(tmp_path,monkeypatch):
    monkeypatch.setenv('CLARITY_DATA_DIR',str(tmp_path))
    with TestClient(app) as client:
        response=client.post('/api/reviews',json={'sample':True,'force_rules':True})
        assert response.status_code==202
        identifier=response.json()['id']
        review=client.get(f'/api/reviews/{identifier}').json()
        assert review['status']=='completed',review.get('error')
        assert review['analysis_mode']=='Rule-Based Demo Analysis'
        assert len(review['sources'])==5 and len(review['findings'])==7
        assert client.get(f'/api/reviews/{identifier}/status').json()['stage_index']==6
        assert len(client.get(f'/api/reviews/{identifier}/findings').json())==7
        pdf=client.get(f'/api/reviews/{identifier}/memo?format=pdf')
        assert pdf.status_code==200 and pdf.content.startswith(b'%PDF')
        reader=PdfReader(BytesIO(pdf.content))
        text=' '.join(p.extract_text() for p in reader.pages)
        assert 'FICTIONAL SAMPLE' in text and '99.8%' in text
        assert 'No privilege designation' in text
        assert len(client.get('/api/reviews').json())==1
        assert 'source' in client.get(f'/api/reviews/{identifier}/memo').text.lower()
        assert client.get('/api/reviews/not-real').status_code==404
