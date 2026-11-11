import importlib
from fastapi.testclient import TestClient
from backend import storage
from backend.app import app
from backend.crawler import extract_html
from backend.site_identity import website_name


def test_homepage_metadata_wins_even_when_policy_finishes_first():
    sources = [
        {'url': 'https://bloom.example/privacy', 'title': 'Legal', 'kind': 'website'},
        {'url': 'https://bloom.example/', 'title': 'Bloom | Care online', 'kind': 'website', 'html': '<meta property="og:site_name" content="Bloom Health">'},
    ]
    assert website_name('https://bloom.example/', 'Old discovery title', sources) == 'Bloom Health'
    assert website_name('https://bloom.example/', '', list(reversed(sources))) == 'Bloom Health'


def test_discovery_title_is_used_when_homepage_is_not_selected():
    assert website_name('https://bloom.example/', 'Bloom Health - Online care', [{'url': 'https://bloom.example/legal', 'title': 'Legal'}]) == 'Bloom Health'


def test_policy_titles_supply_explicit_brand_and_generic_titles_fall_back_to_domain():
    assert website_name('https://bloom.example/', '', [{'url': 'https://bloom.example/privacy', 'title': 'Privacy Policy | Bloom Health'}]) == 'Bloom Health'
    for title in ('Legal', 'Privacy Policy', 'Terms of Service', 'Home'):
        assert website_name('https://bloom.example/', title) == 'bloom.example'
    assert website_name('https://demo.github.io/bloom-health/index.html', 'Home') == 'demo.github.io/bloom-health'


def test_new_review_uses_discovery_title_immediately(tmp_path, monkeypatch):
    monkeypatch.setenv('CLARITY_DATA_DIR', str(tmp_path))
    module = importlib.import_module('backend.app')
    async def no_worker(identifier): pass
    monkeypatch.setattr(module, 'run_review', no_worker)
    with TestClient(app) as client:
        response = client.post('/api/reviews', json={'url': 'https://bloom.example/', 'site_title': 'Bloom Health | Online care', 'force_rules': True, 'inspect_cookies': False})
        assert response.status_code == 202
        assert response.json()['company_name'] == 'Bloom Health'


def test_completed_review_keeps_entry_url_and_site_name_with_policy_first(tmp_path, monkeypatch):
    monkeypatch.setenv('CLARITY_DATA_DIR', str(tmp_path))
    module = importlib.import_module('backend.app')
    policy = extract_html('<title>Legal</title><main><p>Privacy policy and terms for the website.</p></main>', 'https://bloom.example/privacy')
    home = extract_html('<title>Bloom Health | Care online</title><meta property="og:site_name" content="Bloom Health"><main><p>Virtual care for adults.</p></main>', 'https://bloom.example/')
    async def fetch(pages, on_page, submit):
        for source in (policy, home): await on_page(source.url, 'parsed', source=source)
        return [policy, home], []
    monkeypatch.setattr(module, 'fetch_pages', fetch)
    with TestClient(app) as client:
        response = client.post('/api/reviews', json={'url': home.url, 'pages': [policy.url, home.url], 'force_rules': True, 'inspect_cookies': False})
        result = client.get('/api/reviews/' + response.json()['id']).json()
        assert result['status'] == 'completed'
        assert result['company_name'] == 'Bloom Health'
        assert result['url'] == 'https://bloom.example/'
        report = client.get('/api/reviews/' + result['id'] + '/memo').text
        assert 'Subject: Bloom Health' in report


def test_existing_generic_review_titles_are_corrected_on_read(tmp_path, monkeypatch):
    monkeypatch.setenv('CLARITY_DATA_DIR', str(tmp_path))
    storage.save_review({'id': 'old-legal', 'status': 'completed', 'created_at': '2026-11-11', 'agent_mode': True, 'company_name': 'Legal', 'url': 'https://bloom.example/privacy', 'sources': [], 'request': {'url': 'https://bloom.example/', 'site_title': 'Bloom Health'}})
    with TestClient(app) as client:
        record = client.get('/api/reviews/old-legal').json()
        assert record['company_name'] == 'Bloom Health'
        assert record['url'] == 'https://bloom.example/'
        assert storage.get_review('old-legal')['company_name'] == 'Bloom Health'
