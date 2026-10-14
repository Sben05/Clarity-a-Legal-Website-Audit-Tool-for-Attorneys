"""Source-backed first-pass questions, distinct from identified risk findings."""
import re
from .statements import ATTENTION, RELEVANT, ranked_statements

VERSION = 3


def review_priority(quote):
    """Materiality of the quoted activity, not evidence of noncompliance."""
    checks = [
        ('High', r'\b(?:FDA|regulatory)\b.{0,50}\b(?:approved|cleared|authorized|approval|clearance)\b', 'An authorization representation needs a product-specific scope check.'),
        ('High', r'\b(?:guarantee\w*|clinically proven|no side effects|risk.free)\b|\b100\s*%', 'A strong assurance needs evidence and clear limitations.'),
        ('High', r'\b(?:AI|algorithm\w*|automat\w*)\b.{0,70}\b(?:diagnos\w*|prescrib\w*|treat\w*)\b', 'Automated clinical decisions need validation and an oversight check.'),
        ('Medium', r'\b(?:diagnos\w*|prescrib\w*|medication\w*|pharmacy|pharmacist\w*|treatment\w*|treating|telehealth|virtual care|primary care|medical care)\b', 'Check who provides the care, where they may practice, and what the service covers.'),
        ('Medium', r'\b(?:AI|algorithm\w*|automat\w*|clinical\w*|patient\w*|HIPAA|privacy|secure\w*|health data|personal data|insurance|price\w*|cost\w*)\b', 'The wording raises a specific evidence, scope, privacy, or disclosure question.'),
    ]
    for severity, pattern, reason in checks:
        if re.search(pattern, quote, re.I):
            return severity, reason
    return 'Low', 'An ordinary public representation merits a scope and context check.'

TOPICS = [
    (r'\b(?:FDA|approved|cleared|authorization)\b', 'FDA', 'Confirm the scope of the regulatory representation', 'Which product, intended use, and authorization record support this representation?', 'Request the applicable regulatory record and compare its scope with the exact website wording.'),
    (r'\b(?:AI|algorithm|automated|diagnos)\w*\b', 'AI / Clinical Claims', 'Verify intended use, validation, and human oversight', 'How is this functionality validated, and who reviews or can override its output?', 'Request product specifications, validation materials, and the clinical oversight workflow.'),
    (r'\b(?:privacy|personal|data|secure|HIPAA)\b', 'HIPAA / Privacy', 'Clarify health-data handling and applicable privacy roles', 'What data is involved, how is it used or shared, and which privacy obligations apply to this service?', 'Request a data-flow map, privacy disclosures, and an assessment of the relevant legal roles.'),
    (r'\b(?:prescrib|medication|virtual|telehealth|doctor|clinician|provider|pharmacy|pharmacist)\w*\b', 'Telehealth', 'Confirm provider qualifications and service coverage', 'Who provides this service, where is it available, and how are licensure and eligibility verified?', 'Request the clinician/service coverage matrix and applicable operating policies.'),
    (r'\b(?:accurac|effective|proven|clinical|research|treat|cure|prevent|improv)\w*\b', 'FTC advertising', 'Request the basis and limitations of the health claim', 'What evidence supports this statement, and what qualifications or limitations should a user understand?', 'Request supporting studies or documentation and compare them with the marketing representation.'),
    (r'\b(?:price|cost|afford|free|insurance|subscription|membership)\w*\b', 'Consumer protection', 'Check pricing, eligibility, and consumer disclosures', 'What conditions, exclusions, or additional costs affect this representation?', 'Review the full pricing, coverage, eligibility, and cancellation disclosures.'),
    (r'\b(?:health|wellness|care|patient|service|platform|product)\w*\b', 'General / Context', 'Clarify the scope and limits of the health offering', 'What does the offering actually deliver, who is it intended for, and what limitations apply?', 'Request a product/service description and compare it with the public representation.'),
]


def diligence_items(sources, findings, statements):
    by_id = {s['id']: s for s in sources}
    items, existing = [], set()
    for f in sorted(findings, key=lambda item: -ATTENTION.get(item['severity'], 8)):
        key = re.sub(r'\s+', ' ', f['quote']).strip().casefold()
        if key in existing:
            continue
        existing.add(key)
        items.append({**f, 'statement_kind': f.get('statement_kind', 'Identified potential issue')})
    # Look beyond the prior top-ten list so material wording on later pages is not missed.
    candidates = list(statements) + ranked_statements(sources, [], limit=1000)
    for statement in candidates:
        source = by_id.get(statement['source_id'])
        quote = statement['quote']
        key = re.sub(r'\s+', ' ', quote).strip().casefold()
        if key in existing or not source or quote not in source['text'] or not RELEVANT.search(quote):
            continue
        existing.add(key)
        topic = next((t for t in TOPICS if re.search(t[0], quote, re.I)), None)
        category, title, question, step = topic[1:] if topic else ('General / Context', 'Clarify the scope of this public representation', 'What factual context, qualifications, or supporting materials are needed to understand this statement?', 'Read the surrounding material and request clarification of the representation as appropriate.')
        severity, reason = review_priority(quote)
        items.append({**statement, 'title': title, 'category': category, 'severity': severity, 'attention_score': ATTENTION[severity],
            'priority_reason': reason,
            'issue_type': 'Diligence question', 'statement_kind': 'Suggested diligence', 'confidence': 0,
            'confidence_label': 'Source-backed follow-up question; not an AI-identified violation',
            'assessment_note': statement.get('explanation', ''),
            'explanation': question + ' No violation or absence of supporting evidence is established.',
            'attorney_reason': 'Verify the facts and applicable scope before relying on this representation in diligence.',
            'questions': [question, 'Are there material qualifications in other company documents or linked disclosures?'],
            'next_step': step})
    items.sort(key=lambda item: (-ATTENTION.get(item['severity'], 8), item.get('issue_type') == 'Diligence question', item.get('source_url', ''), item['quote']))
    return items
