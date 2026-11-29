"""Narrow, evidence-based website rules, separate from model-generated findings."""
import re
from . import inventory

RULE_VERSION = 'ai-therapy-claim-v1'
CLAIM = 'Wren is your AI therapist, available 24/7 to provide therapy between sessions.'
TITLE = 'AI advertised as a therapist providing therapy'
WHY = (
    'The page calls Wren an AI therapist and expressly says it provides therapy between sessions. '
    'This presents the bot as delivering mental-health treatment, which warrants High-priority professional-practice review. '
    'For services offered to the public in Illinois, 225 ILCS 155/20(a) requires therapy and psychotherapy to be conducted by a licensed professional; '
    'section 20(b)(2) restricts AI from directly communicating therapeutically with clients. '
    'Sections 15 and 35 distinguish permitted support uses and specified exceptions. '
    'Confirm the states served, actual bot interactions and the licensed professional’s role before deciding whether the service violates those requirements.'
)
EXPLANATION = (
    'The captured paragraph exactly matches the affirmative claim that Wren is an AI therapist providing therapy. '
    'A website rule assigns High review priority to that claim on every new check that captures it. '
    'The match establishes what the website advertises; geographic applicability and actual clinical operation require factual review.'
)
SOURCES = [
    {'title':'Illinois: 225 ILCS 155/20(a), (b)(2)',
     'url':'https://www.ilga.gov/ftp/ILCS/Ch%200225/Act%200155/022501550K20.html',
     'summary':'Licensed-professional requirement for services offered to the public in Illinois, and restrictions on AI therapeutic communication.'},
    {'title':'Illinois: 225 ILCS 155/15',
     'url':'https://my.ilga.gov/ftp/ILCS/Ch%200225/Act%200155/022501550K15.html',
     'summary':'Permitted administrative and supplementary AI support, with licensed-professional responsibility and specified consent requirements.'},
    {'title':'Illinois: 225 ILCS 155/35',
     'url':'https://ilga.gov/legislation/ilcs/fulltext?DocName=022501550K35',
     'summary':'Exceptions include certain self-help and educational materials that do not purport to offer therapy.'},
    {'title':'California: Bus. & Prof. Code § 4999.9(b)–(c), AB 489',
     'url':'https://psychology.ca.gov/laws_regs/ab489_advisory.pdf',
     'summary':'Related California review: protected professional titles and advertising that implies care is provided by a licensed human. Calling a product AI does not, by itself, establish a California violation.'},
]


def normalized(text):
    return re.sub(r'\s+', ' ', text).strip().casefold()


def item():
    return dict(inventory.BY_ID['AI-02'], title=TITLE, severity='High', research_default='High',
                why=WHY, fix='', jurisdiction='Illinois; California where the respective state requirements apply',
                authority='225 ILCS 155/20(a), 20(b)(2), 15 and 35; California Bus. & Prof. Code § 4999.9(b)–(c).',
                authority_status='Primary-source text reviewed November 28, 2026; applicability requires factual and attorney review.',
                sources=[dict(s) for s in SOURCES])


def apply(r):
    """Add or upgrade exact affirmative claims; preserve record numbers and attorney notes.

    Whole-paragraph matching avoids quoted historical claims, negations and support-only
    descriptions. No host, client name, model answer or desired result count gates the rule.
    A new check starts High; later attorney edits to an already processed finding are retained.
    """
    if not r.get('url'):
        return False
    changed = False
    for i, doc in enumerate(r.get('documents', [])):
        if doc.get('kind') != 'website':
            continue
        for paragraph, p in enumerate(doc['paragraphs'], 1):
            if normalized(p['text']) != normalized(CLAIM):
                continue
            existing = next((x for x in r['issues'] if x['doc'] == i and x['item_id'] == 'AI-02' and x['paragraph'] == paragraph), None)
            if existing and existing.get('rule_version') == RULE_VERSION:
                continue
            if existing is None:
                existing = dict(n=max((x.get('n', 0) for x in r['issues']), default=0) + 1,
                                state='Open', decision='Not reviewed', counseling='', remediation='')
                r['issues'].append(existing)
            existing.update(item_id='AI-02', doc=i, paragraph=paragraph, quote=p['text'].strip(),
                            severity='High', original_severity='High', finding_type='Potential red flag',
                            item=item(), reason=EXPLANATION, agent=existing.get('agent') or 'GEN',
                            detection_method='Website rule', rule_version=RULE_VERSION)
            changed = True
    return changed
