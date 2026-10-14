import asyncio
import json
from unittest.mock import patch

import httpx
import pytest
from fastapi.testclient import TestClient

from backend import analysis
from backend.app import app, sample_sources
from backend.schemas import CATEGORIES, AnalysisOutput, ClaimsOutput


@pytest.fixture
def mock_groq(monkeypatch):
    monkeypatch.setenv('GROQ_API_KEY', 'test-placeholder-not-a-real-key')
    original = httpx.AsyncClient
    def install(handler):
        monkeypatch.setattr(httpx, 'AsyncClient', lambda **kwargs: original(**{**kwargs, 'transport': httpx.MockTransport(handler)}))
    return install


def test_strict_schema_requires_every_field():
    schema=analysis.strict_schema(AnalysisOutput)
    def check(node):
        if isinstance(node,dict):
            if node.get('type')=='object':
                assert node['additionalProperties'] is False
                assert set(node['required'])==set(node['properties'])
            assert 'default' not in node
            for v in node.values():check(v)
        elif isinstance(node,list):
            for v in node:check(v)
    check(schema)


def test_groq_structured_request_and_provider_metadata(mock_groq):
    def handler(request):
        assert request.headers['authorization']=='Bearer test-placeholder-not-a-real-key'
        if request.url.path.endswith('/models'):
            return httpx.Response(200,json={'data':[{'id':'openai/gpt-oss-20b','active':True},{'id':'whisper-large-v3','active':True}]})
        payload=json.loads(request.content)
        assert payload['response_format']['type']=='json_schema'
        assert payload['response_format']['json_schema']['strict'] is True
        return httpx.Response(200,json={'choices':[{'finish_reason':'stop','message':{'content':'{"claims":[]}'}}]})
    mock_groq(handler)
    result=asyncio.run(analysis.structured_call('openai/gpt-oss-20b',ClaimsOutput,'Evidence data',provider='groq'))
    assert result.claims==[]
    state=asyncio.run(analysis.models('groq'))
    assert state['available'] and state['models']==['openai/gpt-oss-20b']
    assert 'test-placeholder-not-a-real-key' not in json.dumps(state)


def test_groq_json_mode_and_invalid_payload(mock_groq):
    def handler(request):
        payload=json.loads(request.content)
        assert payload['response_format']=={'type':'json_object'}
        return httpx.Response(200,json={'choices':[{'finish_reason':'stop','message':{'content':'{"claims":"wrong type"}'}}]})
    mock_groq(handler)
    with pytest.raises(analysis.ProviderError,match='invalid structured output'):
        asyncio.run(analysis.structured_call('another/model',ClaimsOutput,'Evidence',provider='groq'))


def test_groq_auth_error_is_sanitized(mock_groq):
    mock_groq(lambda request:httpx.Response(401,json={'error':'test-placeholder-not-a-real-key'}))
    with pytest.raises(analysis.ProviderError) as exc:
        asyncio.run(analysis.structured_call('openai/gpt-oss-20b',ClaimsOutput,'Evidence',provider='groq'))
    assert 'test-placeholder-not-a-real-key' not in str(exc.value)
    state=asyncio.run(analysis.models('groq'))
    assert not state['available'] and state['configured']


def test_groq_truncated_output_is_rejected(mock_groq):
    mock_groq(lambda request:httpx.Response(200,json={'choices':[{'finish_reason':'length','message':{'content':'{"claims":[]}'}}]}))
    with pytest.raises(analysis.ProviderError,match='truncated'):
        asyncio.run(analysis.structured_call('openai/gpt-oss-20b',ClaimsOutput,'Evidence',provider='groq'))


def test_two_stage_groq_rejects_invented_quotes(mock_groq):
    sources=sample_sources()
    quote=analysis.claims_from_rules(sources)[0]
    expected=analysis.rules_analysis(sources,CATEGORIES)[0][0].model_dump()
    for key in ['id','source_url','verification_status','legal_authority','confidence_label','source_kind','agent_id','inventory_ids','evidence_type','outcome','evidence_group','occurrences','evidence_level','detail']:expected.pop(key)
    expected.update(source_id=quote.source_id,quote=quote.quote)
    unsupported={**expected,'quote':'An invented claim not found in any reviewed website.'}
    def handler(request):
        payload=json.loads(request.content)
        name=payload['response_format']['json_schema']['name']
        content={'claims':[quote.model_dump(),{'source_id':sources[0].id,'quote':'A fabricated stage A claim with no evidence.'}]} if name=='ClaimsOutput' else {'findings':[expected,unsupported]}
        return httpx.Response(200,json={'choices':[{'finish_reason':'stop','message':{'content':json.dumps(content)}}]})
    mock_groq(handler)
    async def progress(*args,**kwargs):pass
    findings,count,rejected,_=asyncio.run(analysis.ai_analysis(sources,CATEGORIES,'openai/gpt-oss-20b',progress,provider='groq'))
    assert count==10 and len(findings)==1 and rejected==2
    assert findings[0].quote in next(s.text for s in sources if s.id==findings[0].source_id)


def test_missing_key_rejected_before_review(tmp_path,monkeypatch):
    monkeypatch.setenv('CLARITY_DATA_DIR',str(tmp_path))
    monkeypatch.setenv('GROQ_API_KEY','')
    with TestClient(app) as client:
        assert client.post('/api/reviews',json={'sample':True,'provider':'groq','model':'openai/gpt-oss-20b'}).status_code==422
        assert client.post('/api/reviews',json={'sample':True,'provider':'rules','force_rules':True}).status_code==202


def test_groq_failure_reports_explicit_fallback(tmp_path,monkeypatch):
    monkeypatch.setenv('CLARITY_DATA_DIR',str(tmp_path))
    async def model_state(provider='ollama'):
        return {'models':['openai/gpt-oss-20b'],'available':True}
    async def fail(*args,**kwargs):
        raise analysis.ProviderError('Groq analysis timed out. Try again with fewer pages.')
    monkeypatch.setattr(analysis,'models',model_state)
    monkeypatch.setattr(analysis,'structured_call',fail)
    with TestClient(app) as client:
        response=client.post('/api/reviews',json={'sample':True,'provider':'groq','model':'openai/gpt-oss-20b'})
        assert response.status_code==202
        result=client.get('/api/reviews/'+response.json()['id']).json()
        assert result['status']=='completed'
        assert result['provider_used']=='rules'
        assert result['analysis_mode']=='Rule-Based Demo Analysis'
        assert any('Groq analysis timed out' in w for w in result['warnings'])
