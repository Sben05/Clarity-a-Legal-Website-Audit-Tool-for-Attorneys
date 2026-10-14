"""Rank real source statements without manufacturing legal concerns."""
import hashlib
import re

ATTENTION = {"Critical": 95, "High": 75, "Medium": 50, "Low": 25, "Informational": 8}
RELEVANT = re.compile(r"\b(?:health|patient\w*|medical|clinical|clinician\w*|medication\w*|prescrib\w*|pharmacy|telehealth|privacy|data|platform|product|service|treatment|diagnosis|AI|care|security|research|information|wellness|FDA|HIPAA)\b", re.I)
BOILERPLATE = re.compile(r"fictional|demonstration|copyright|all rights reserved|accept cookies|sign up for|subscribe to|cookie settings", re.I)


def ranked_statements(sources, assessments, ai_used=False, limit=10):
    statements, seen = [], set()
    assessed = sorted(assessments, key=lambda item: (-ATTENTION.get(item.get('severity'), 8), item.get('issue_type') == 'Diligence question', item.get('source_url', ''), item.get('quote', '')))
    by_id = {s['id']: s for s in sources}
    for item in assessed:
        source = by_id.get(item['source_id'])
        quote = item.get('quote', '')
        key = re.sub(r'\s+', ' ', quote).strip()
        if not source or not quote or quote not in source['text'] or key in seen:
            continue
        seen.add(key)
        kind = item.get('statement_kind') or ('AI-assessed' if ai_used else 'Rule match')
        statements.append({**item, 'attention_score': ATTENTION.get(item['severity'], 8), 'statement_kind': kind})
    candidates = []
    for source in sources:
        for sentence in re.split(r'(?<=[.!?])\s+|\n+', source.get('text', '')):
            quote = sentence.strip()
            key = re.sub(r'\s+', ' ', quote)
            if len(quote) < 40 or len(quote) > 1000 or len(quote.split()) < 6 or BOILERPLATE.search(quote) or key in seen:
                continue
            relevance = len(RELEVANT.findall(quote))
            candidates.append((relevance, source, quote, key))
    for _, source, quote, key in sorted(candidates, key=lambda item: -item[0]):
        if key in seen:
            continue
        seen.add(key)
        identifier = 'statement-' + hashlib.sha256((source['id'] + quote).encode()).hexdigest()[:20]
        words = quote.split()
        statements.append({
            'id': identifier, 'title': ' '.join(words[:10]) + ('…' if len(words) > 10 else ''),
            'severity': 'Informational', 'category': 'General / Context', 'source_id': source['id'],
            'source_url': source['url'], 'source_kind': source.get('kind', 'website'), 'quote': quote,
            'explanation': 'Included as source context to broaden the review. This statement was not given an AI risk assessment or matched to a screening rule.',
            'attorney_reason': 'Read this statement in context and decide whether further diligence is appropriate.',
            'questions': ['Does this statement describe the actual product or service?', 'Is additional context or supporting documentation needed?'],
            'next_step': 'Read the surrounding source text. Escalate if its context introduces a material claim or inconsistency.',
            'issue_type': 'Context statement', 'confidence': 0,
            'confidence_label': 'Source context only; no AI risk score',
            'verification_status': 'Source quotation verified', 'legal_authority': 'Legal authority requires attorney verification.',
            'attention_score': 8, 'statement_kind': 'Context only',
        })
    selected = sorted(statements, key=lambda item: -item['attention_score'])[:limit]
    return [{**item, 'rank': index + 1} for index, item in enumerate(selected)]


def annotations(review):
    """Keep additional real findings accessible beyond the top-ten shortlist."""
    statements = review.get('statements', [])
    ids = {s['id'] for s in statements}
    return statements + [f for f in review.get('diligence_items', review.get('findings', [])) if f['id'] not in ids]
