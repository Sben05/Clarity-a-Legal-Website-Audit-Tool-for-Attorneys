import asyncio
import json

from backend import analysis, cookies, specialists as sp, trackers
from backend.schemas import Finding
from backend.app import sample_sources
from backend.blocks import segment
from backend.crawler import extract_html
from backend.retrieval import Index, select


def test_blocks_keep_footer_banner_and_offsets():
    html = ('<html><body><nav>Menu</nav><header><h1>Clinic</h1></header><main><h2>Plans</h2><p>Join for $20 per month.</p>'
            '<ul><li>Visit one</li><li>Visit two</li></ul><table><tr><th>Plan</th><td>$20</td></tr></table></main>'
            '<div class="cookie-banner">We use cookies.</div><footer><a href="/privacy">Privacy policy</a></footer>'
            '<img alt="Before and after photo"><script>x()</script></body></html>')
    blocks, text = segment(html, 's1')
    kinds = {b['text']: (b['kind'], b['region']) for b in blocks}
    assert 'Menu' not in text and 'x()' not in text
    assert kinds['Privacy policy'][1] == 'footer'
    assert kinds['We use cookies.'][1] == 'banner'
    assert kinds['Before and after photo'][0] == 'alt'
    assert kinds['Plan | $20'][0] == 'table'
    assert next(b for b in blocks if b['text'] == 'Join for $20 per month.')['headings'] == ['Clinic', 'Plans']
    for b in blocks:
        assert text[b['start']:b['end']] == b['text']


def test_retrieval_selects_by_pattern_and_region():
    sources = sample_sources()
    index = Index([b for s in sources for b in s.blocks])
    ma = select(sp.BY_ID['MA'], index)
    texts = ' '.join(c['block']['text'] for c in ma)
    assert '99.8% accuracy' in texts and 'FDA approved' in texts
    assert any(r['via'] == 'pattern' for c in ma for r in c['reasons'])


def test_agent_rejects_unverifiable_quotes_and_foreign_ids(monkeypatch):
    sources = sample_sources()

    async def fake(model, schema, prompt, provider='x'):
        blocks = json.loads(prompt.split('BLOCKS:\n')[1])
        out = []
        for b in blocks:
            hit = '99.8%' in b['text']
            out.append(dict(block_id=b['block_id'], outcome='Potential red flag' if hit else 'Not applicable', inventory_ids=['MA-02'] if hit else [],
                            quote='A quote that is not in the block.' if hit else '', severity='Critical' if hit else 'Informational', title='Numerical claim' if hit else 'n/a',
                            explanation='A numerical accuracy claim needs support.' if hit else 'n/a', questions=['What study supports it?'] if hit else [], next_step='Request the substantiation file.' if hit else 'n/a'))
        return sp.BlockDecisions.model_validate({'assessments': out})
    monkeypatch.setattr(analysis, 'structured_call', fake)

    async def notify(*a):
        pass

    async def run():
        review = sp.SpecialistReview(['MA'], 'm', 'x', notify)
        for s in sources:
            await review.submit(s)
        return review, await review.finish()
    review, findings = asyncio.run(run())
    # An invented quote is replaced by the verified block text and marked as adjusted. It is never kept as written.
    assert findings and all(f.quote in next(s.text for s in sources if s.id == f.source_id) for f in findings)
    assert all(f.detail['quote_adjusted'] and 'not in the block' not in f.quote for f in findings)
    assert all(f.severity.value != 'Critical' for f in findings)


def test_tracker_classification_and_policy_names():
    assert trackers.classify('connect.facebook.net')[0] == 'Meta'
    assert trackers.classify('www.google-analytics.com')[1] == 'analytics'
    assert trackers.classify('static.hotjar.com')[1] == 'session replay'
    assert trackers.classify('unknown-vendor.example') is None
    assert trackers.mentioned(('meta', 'facebook pixel'), 'We use the Facebook Pixel for ads.')
    assert not trackers.mentioned(('meta',), 'Metadata is stored securely.')


def observation(url, title, state, host, phase='load', params=('id',)):
    return {'source_id': 'x', 'url': url, 'title': title, 'state': state, 'captured_at': 't', 'status': 'observed', 'cookies': [], 'blocked_requests': 0,
            'requests': [{'host': host, 'method': 'GET', 'resource_type': 'image', 'parameter_names': list(params), 'body_keys': [], 'body_bytes': 0, 'carries_page_url': True, 'carries_title': False,
                          'referer_has_path': False, 'has_identifier': False, 'phase': phase, 'delivered': False}]}


def test_tracking_findings_compare_with_policy():
    home = extract_html('<html><head><title>Clinic</title></head><body><p>Therapy online for adults.</p></body></html>', 'https://c.example/')
    policy = extract_html('<html><head><title>Privacy policy</title></head><body><p>We never share your health information. We use Google Analytics.</p></body></html>', 'https://c.example/privacy')
    obs = [observation('https://c.example/book-appointment', 'Book an appointment', 'reject', 'www.facebook.com'),
           observation('https://c.example/book-appointment', 'Book an appointment', 'before choice', 'www.google-analytics.com')]
    summary = cookies.summarize(obs, [home, policy])
    by_company = {r['company']: r for r in summary['recipients']}
    assert by_company['Meta']['disclosure']['status'] == 'not named'
    assert by_company['Google Analytics']['disclosure']['status'] == 'named'
    findings, technical = cookies.build_findings(summary, {}, 't')
    meta = next(f for f in findings if 'Meta' in f.title)
    assert meta.severity.value == 'High' and meta.evidence_level == 3 and 'TR-06' in meta.inventory_ids
    ga = next(f for f in findings if 'Google Analytics' in f.title)
    assert ga.severity.value == 'Informational'
    assert all(f.quote in next(t.text for t in technical if t.id == f.source_id) for f in findings)


def test_without_policy_disclosure_is_not_assessed():
    obs = [observation('https://c.example/', 'Clinic', 'before choice', 'www.facebook.com')]
    summary = cookies.summarize(obs, [])
    assert summary['recipients'][0]['disclosure']['status'] == 'no notice captured'
    findings, _ = cookies.build_findings(summary, {}, 't')
    assert findings[0].severity.value == 'Informational'


def test_full_review_with_agents_through_api(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from backend.app import app
    monkeypatch.setenv('CLARITY_DATA_DIR', str(tmp_path))
    monkeypatch.setenv('GROQ_API_KEY', 'test')

    async def model_state(provider='ollama'):
        return {'models': ['openai/gpt-oss-20b'], 'available': True, 'configured': True}

    async def fake(model, schema, prompt, provider='x'):
        blocks = json.loads(prompt.split('BLOCKS:\n')[1])
        out = []
        for b in blocks:
            hit = 'FDA approved' in b['text']
            shared = {'agent_id': 'MA' if 'MA' in b.get('check_for', ['MA']) else b['check_for'][0]} if schema is sp.SharedDecisions else {}
            out.append(dict(block_id=b['block_id'], outcome='Potential red flag' if hit else 'Not applicable', inventory_ids=['MA-20'] if hit else [], quote='fully FDA approved' if hit else '',
                            severity='High' if hit else 'Informational', title='FDA claim to verify' if hit else 'n/a', explanation='An approval claim needs the product decision and identifier.' if hit else 'n/a',
                            questions=['Which FDA decision applies?'] if hit else [], next_step='Request the FDA decision letter for this product.' if hit else 'n/a', **shared))
        return schema.model_validate({'assessments': out})
    monkeypatch.setattr(analysis, 'models', model_state)
    monkeypatch.setattr(analysis, 'structured_call', fake)
    with TestClient(app) as client:
        response = client.post('/api/reviews', json={'sample': True, 'provider': 'groq', 'model': 'openai/gpt-oss-20b'})
        assert response.status_code == 202
        result = client.get('/api/reviews/' + response.json()['id']).json()
    assert result['status'] == 'completed' and result['agent_mode']
    ma = next(a for a in result['agents'] if a['id'] == 'MA')
    assert ma['blocks_selected'] > 0 and ma['findings_count'] >= 1 and ma['calls'] >= 1
    assert any(f['agent_id'] == 'MA' and 'FDA approved' in f['quote'] for f in result['findings'])
    assert all(f['quote'] in next(s['text'] for s in result['sources'] if s['id'] == f['source_id']) for f in result['findings'])


def test_short_fragments_merge_and_bad_items_do_not_abort():
    blocks, text = segment('<html><body><main><div>70%</div><div>of users reported improvement in two weeks</div></main></body></html>', 's')
    assert any(b['text'] == '70% of users reported improvement in two weeks' for b in blocks)
    assert all(len(b['text']) >= 8 for b in blocks)


def test_verifier_downgrades_unsupported_high_findings(monkeypatch):
    sources = sample_sources()

    async def fake(model, schema, prompt, provider='x'):
        if schema is sp.Verdicts:
            items = json.loads(prompt.split('FINDINGS:\n')[1])
            return sp.Verdicts.model_validate({'verdicts': [dict(finding_id=i['finding_id'], supported=False, reason='It only describes a practice.') for i in items]})
        blocks = json.loads(prompt.split('BLOCKS:\n')[1])
        out = [dict(block_id=b['block_id'], outcome='Potential red flag' if '99.8%' in b['text'] else 'Not applicable', inventory_ids=['MA-02'] if '99.8%' in b['text'] else [], quote=b['text'] if '99.8%' in b['text'] else '',
                    severity='High' if '99.8%' in b['text'] else 'Informational', title='Numerical claim' if '99.8%' in b['text'] else 'n/a', explanation='A numerical accuracy claim needs support.' if '99.8%' in b['text'] else 'n/a',
                    questions=['What study?'] if '99.8%' in b['text'] else [], next_step='Request the substantiation file.' if '99.8%' in b['text'] else 'n/a') for b in blocks]
        return sp.BlockDecisions.model_validate({'assessments': out})
    monkeypatch.setattr(analysis, 'structured_call', fake)

    async def notify(*a):
        pass

    async def run():
        review = sp.SpecialistReview(['MA'], 'm', 'x', notify)
        for s in sources:
            await review.submit(s)
        return await review.finish()
    findings = asyncio.run(run())
    assert findings and all(f.severity.value == 'Informational' and f.outcome == 'Information needed' and f.detail['verified'] is False for f in findings)


def test_unclassified_hosts_and_typing_state():
    obs = [observation('https://c.example/book', 'Book', 'typing', 'cdn.unknown-host.io', phase='load'),
           observation('https://c.example/book', 'Book', 'typing', 'www.facebook.com', phase='typing')]
    summary = cookies.summarize(obs, [])
    names = {r['company']: r for r in summary['recipients']}
    assert 'cdn.unknown-host.io' not in names  # load traffic in the typing run is counted elsewhere
    assert list(names['Meta']['states']) == ['typing'] and names['Meta']['typing_traffic']
    obs2 = [observation('https://c.example/', 'Home', 'before choice', 'cdn.unknown-host.io')]
    findings, _ = cookies.build_findings(cookies.summarize(obs2, []), {}, 't')
    assert findings == []


def test_blocks_left_out_of_a_valid_answer_are_read_not_failed(monkeypatch):
    sources = sample_sources()

    async def fake(model, schema, prompt, provider='x'):
        if schema is sp.Verdicts:
            return sp.Verdicts.model_validate({'verdicts': []})
        return sp.BlockDecisions.model_validate({'assessments': []})
    monkeypatch.setattr(analysis, 'structured_call', fake)

    async def notify(*a):
        pass

    async def run():
        review = sp.SpecialistReview(['MA'], 'm', 'x', notify)
        for s in sources:
            await review.submit(s)
        await review.finish()
        return review.states['MA']
    state = asyncio.run(run())
    assert state['blocks_failed'] == 0 and state['blocks_assessed'] == state['blocks_selected'] > 0


def test_every_model_call_is_logged_with_its_status(monkeypatch):
    sources = sample_sources()

    async def fake(model, schema, prompt, provider='x'):
        if schema is sp.Verdicts:
            raise analysis.ProviderError('Rate limit reached.')
        return sp.BlockDecisions.model_validate({'assessments': []})
    monkeypatch.setattr(analysis, 'structured_call', fake)
    seen = []

    async def notify(states, records, calls):
        seen.append([dict(c) for c in calls])

    async def run():
        review = sp.SpecialistReview(['MA'], 'm', 'x', notify)
        for s in sources:
            await review.submit(s)
        review.findings.append(Finding(id='f', title='Claim', severity='High', category='c', source_id=sources[0].id, source_url='u', quote='A quote long enough', explanation='An explanation here.',
                                       questions=['q'], next_step='A next step here.', attorney_reason='A reason that is long enough.', confidence=0, agent_id='MA', inventory_ids=['MA-02'], outcome='Potential red flag'))
        await review.finish()
        return review
    review = asyncio.run(run())
    assert [c['kind'] for c in review.calls].count('read') >= 1
    assert all(c['status'] in ('done', 'failed') and c['seconds'] is not None for c in review.calls)
    assert any(c['kind'] == 'check' and c['status'] == 'failed' and 'Rate limit' in c['note'] for c in review.calls)
    assert any(c['status'] == 'running' for snapshot in seen for c in snapshot)  # A call was visible while it ran.


def test_shared_calls_cover_several_agents_in_one_call(monkeypatch):
    sources = sample_sources()
    prompts = []

    async def fake(model, schema, prompt, provider='x'):
        if schema is sp.Verdicts:
            return sp.Verdicts.model_validate({'verdicts': []})
        prompts.append(prompt)
        blocks = json.loads(prompt.split('BLOCKS:\n')[1])
        out = [dict(block_id=b['block_id'], agent_id=b['check_for'][0], outcome='Potential red flag', inventory_ids=[sp.BY_ID[b['check_for'][0]]['items'][0]['id']], quote=b['text'][:40],
                    severity='Moderate', title='Claim to check', explanation='This wording needs support.', questions=['What supports it?'], next_step='Ask for the support file.')
               for b in blocks if '99.8%' in b['text']]
        return sp.SharedDecisions.model_validate({'assessments': out})
    monkeypatch.setattr(analysis, 'structured_call', fake)

    async def notify(*a):
        pass

    async def run():
        review = sp.SpecialistReview(['MA', 'FD', 'PR', 'AI'], 'm', 'x', notify, batch_size=40, shared=True)
        for s in sources:
            await review.submit(s)
        findings = await review.finish()
        return review, findings
    review, findings = asyncio.run(run())
    reads = [c for c in review.calls if c['kind'] == 'read']
    assert reads and all(len(c['agents']) >= 1 for c in reads)
    assert len(reads) < sum(1 for a in review.states.values() if a['blocks_selected'])  # fewer calls than agents
    assert all(a['blocks_assessed'] == a['blocks_selected'] for a in review.states.values())
    assert findings and all(f.quote in next(s.text for s in sources if s.id == f.source_id) for f in findings)


def test_missing_inventory_ids_are_inferred_from_the_agents_own_hits(monkeypatch):
    sources = sample_sources()

    async def fake(model, schema, prompt, provider='x'):
        if schema is sp.Verdicts:
            return sp.Verdicts.model_validate({'verdicts': []})
        blocks = json.loads(prompt.split('BLOCKS:\n')[1])
        out = [dict(block_id=b['block_id'], agent_id='MA', outcome='Potential red flag', inventory_ids=[], quote=b['text'][:60], severity='High',
                    title='Accuracy claim', explanation='An accuracy number needs a study behind it.', questions=['Which study?'], next_step='Ask for the study.')
               for b in blocks if '99.8%' in b['text'] and 'MA' in b['check_for']]
        return sp.SharedDecisions.model_validate({'assessments': out})
    monkeypatch.setattr(analysis, 'structured_call', fake)

    async def notify(*a):
        pass

    async def run():
        review = sp.SpecialistReview(['MA', 'FD'], 'm', 'x', notify, batch_size=40, shared=True)
        for s in sources:
            await review.submit(s)
        return await review.finish()
    findings = asyncio.run(run())
    assert findings and all(f.inventory_ids and f.detail['ids_inferred'] for f in findings)
