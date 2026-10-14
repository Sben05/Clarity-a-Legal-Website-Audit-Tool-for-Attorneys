from fastapi.testclient import TestClient
from backend.app import app, sample_sources
from backend.analysis import rules_analysis
from backend.schemas import CATEGORIES
from backend.statements import ranked_statements


def test_sample_top_ten_keeps_real_risks_and_adds_distinct_source_context():
    sources=sample_sources()
    findings,_=rules_analysis(sources,CATEGORIES)
    rows=ranked_statements([s.model_dump() for s in sources],[f.model_dump(mode='json') for f in findings])
    assert len(rows)==10
    assert rows[0]['severity']=='Critical'
    assert len([s for s in rows if s['statement_kind']=='Context only'])==3
    assert len(set(s['quote'] for s in rows))==10
    assert all(s['quote'] in next(p.text for p in sources if p.id==s['source_id']) for s in rows)
    assert [s['rank'] for s in rows]==list(range(1,11))
    assert all(rows[i]['attention_score']>=rows[i+1]['attention_score'] for i in range(9))


def test_ordinary_site_still_returns_top_ten_without_inventing_legal_concerns():
    sentences=[f'Our health platform provides wellness information about everyday topic number {i}.' for i in range(12)]
    sources=[{'id':'s','url':'https://example.com','text':'\n'.join(sentences),'kind':'website'}]
    rows=ranked_statements(sources,[])
    assert len(rows)==10
    assert all(r['severity']=='Informational' and r['statement_kind']=='Context only' for r in rows)
    assert all(r['quote'] in sentences for r in rows)


def test_sparse_text_is_not_padded_and_unsupported_assessments_are_rejected():
    quote='Our platform provides educational health information for interested users.'
    sources=[{'id':'s','url':'https://example.com','text':quote}]
    rows=ranked_statements(sources,[{'source_id':'s','quote':'Invented medical claim.','severity':'Critical'}])
    assert len(rows)==1 and rows[0]['quote']==quote
    assert rows[0]['severity']=='Informational'


def test_sample_api_separates_statements_from_risks_and_highlights_both(tmp_path,monkeypatch):
    monkeypatch.setenv('CLARITY_DATA_DIR',str(tmp_path))
    with TestClient(app) as client:
        created=client.post('/api/reviews',json={'sample':True,'force_rules':True}).json()
        review=client.get('/api/reviews/'+created['id']).json()
        assert len(review['findings'])==7 and len(review['statements'])==10
        assert len(review['diligence_items'])>=10
        context=next(s for s in review['statements'] if s['statement_kind']=='Suggested diligence')
        preview=client.get(f"/api/reviews/{review['id']}/sources/{context['source_id']}/preview?token=statement-test-session")
        assert preview.status_code==200
        assert context['id'] in preview.text and f'data-severity="{context["severity"].lower()}"' in preview.text
        memo=client.get('/api/reviews/'+created['id']+'/memo').text
        assert 'Top statements' in memo and 'not AI risk-scored' in memo


def test_ordinary_health_site_gets_questions_but_no_fabricated_risk_findings():
    from backend.diligence import diligence_items
    sentences=[f'Our health platform provides wellness information about everyday topic number {i}.' for i in range(12)]
    sources=[{'id':'s','url':'https://example.com','text':'\n'.join(sentences),'kind':'website'}]
    statements=ranked_statements(sources,[])
    questions=diligence_items(sources,[],statements)
    assert len(questions)==12
    assert all(q['issue_type']=='Diligence question' and q['statement_kind']=='Suggested diligence' for q in questions)
    assert all(q['severity']=='Low' and q['quote'] in sentences for q in questions)
    assert all('No violation' in q['explanation'] for q in questions)
    assert all(q['questions'] and q['next_step'] for q in questions)


def test_diligence_topic_is_tied_to_the_actual_quote():
    from backend.diligence import diligence_items
    quote='Our virtual clinicians provide convenient access to medication consultations.'
    sources=[{'id':'s','url':'https://example.com','text':quote,'kind':'website'}]
    items=diligence_items(sources,[],ranked_statements(sources,[]))
    assert len(items)==1 and items[0]['category']=='Telehealth'
    assert 'licensure' in items[0]['questions'][0]


def test_first_pass_enriches_an_existing_zero_risk_review(tmp_path,monkeypatch):
    from backend import storage
    monkeypatch.setenv('CLARITY_DATA_DIR',str(tmp_path))
    quote='Our health platform provides educational wellness information for interested users.'
    source={'id':'s','url':'https://example.com','title':'Health','text':quote,'kind':'website','html':'<p>'+quote+'</p>'}
    record={'id':'old','created_at':storage.now(),'status':'completed','sources':[source],'findings':[],'analysis_mode':'Local AI','statements':ranked_statements([source],[])}
    storage.save_review(record)
    with TestClient(app) as client:
        result=client.get('/api/reviews/old').json()
        assert result['findings']==[]
        assert len(result['diligence_items'])==1
        assert result['statements'][0]['statement_kind']=='Suggested diligence'
        assert len(client.get('/api/reviews/old/diligence').json())==1


def test_material_clinical_statement_outside_old_shortlist_gets_early_review():
    from backend.diligence import diligence_items
    ordinary=[f'Our health platform provides wellness resources for everyday topic number {i}.' for i in range(14)]
    clinical='Our clinicians prescribe medication following a virtual consultation with the patient.'
    sources=[{'id':'s','url':'https://example.com','text':'\n'.join(ordinary+[clinical]),'kind':'website'}]
    items=diligence_items(sources,[],ranked_statements(sources,[],limit=10))
    assert items[0]['quote']==clinical and items[0]['severity']=='Medium'
    assert items[0]['issue_type']=='Diligence question'
    assert 'care' in items[0]['priority_reason']
    assert len(items)==15
    assert all('No violation' in item['explanation'] for item in items)


def test_diligence_priority_is_stable_and_distinguishes_health_data_from_wellness():
    from backend.diligence import diligence_items
    quotes=['Our health platform offers educational wellness resources for interested readers.',
            'Our privacy policy describes how we handle personal data and patient information.',
            'Our FDA cleared device supports a specific intended use described in its labeling.']
    sources=[{'id':'s','url':'https://example.com','text':'\n'.join(quotes),'kind':'website'}]
    statements=ranked_statements(sources,[])
    first=diligence_items(sources,[],statements)
    assert [item['severity'] for item in first]==['High','Medium','Low']
    assert first==diligence_items(sources,[],list(reversed(statements)))


def test_previous_flat_priority_review_is_migrated_consistently(tmp_path,monkeypatch):
    from backend import storage
    monkeypatch.setenv('CLARITY_DATA_DIR',str(tmp_path))
    quote='Our virtual care service offers access to primary care through licensed clinicians.'
    source={'id':'s','url':'https://example.com','text':quote,'kind':'website'}
    storage.save_review({'id':'flat','created_at':storage.now(),'status':'completed','sources':[source],
                        'findings':[],'statements':ranked_statements([source],[]),'diligence_version':1})
    with TestClient(app) as client:
        listed=client.get('/api/reviews').json()[0]
        detail=client.get('/api/reviews/flat').json()
        assert listed['diligence_items']==detail['diligence_items']
        assert detail['diligence_version']==3
        assert detail['findings']==[]
        assert detail['statements'][0]['severity']=='Medium'
        assert detail['statements'][0]['statement_kind']=='Suggested diligence'


def test_same_statement_repeated_across_pages_is_counted_once():
    from backend.diligence import diligence_items
    quote='Our clinicians prescribe medication after reviewing the patient history and consultation.'
    sources=[{'id':str(i),'url':f'https://example.com/page-{i}','text':quote,'kind':'website'} for i in range(10)]
    items=diligence_items(sources,[],ranked_statements(sources,[]))
    assert len(items)==1
    assert items[0]['quote']==quote
    assert items[0]['severity']=='Medium'


def test_routine_care_does_not_become_high_but_strong_assurances_do():
    from backend.diligence import diligence_items
    routine='Our doctors provide diagnosis and prescription decisions following a consultation.'
    strong='Our AI product guarantees accurate diagnosis without any human oversight.'
    text=routine+'\n'+strong
    sources=[{'id':'s','url':'https://example.com','text':text,'kind':'website'}]
    items=diligence_items(sources,[],ranked_statements(sources,[]))
    assert [(i['quote'],i['severity']) for i in items]==[(strong,'High'),(routine,'Medium')]
    assert all(i['issue_type']=='Diligence question' for i in items)
