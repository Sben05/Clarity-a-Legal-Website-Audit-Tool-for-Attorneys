"""Team-supplied website research, with evidence and scope controls preserved."""
import json
from pathlib import Path

DATA = json.loads(Path(__file__).with_name('research_inventory.json').read_text())
VERSION = DATA['version']
GROUPS = DATA['groups']
AREA_NAMES = {'IN':'Intake and applicability','MA':'Advertising','FD':'FDA','PR':'Privacy',
              'HP':'HIPAA and confidentiality','TR':'Tracking and interception','SD':'Sensitive data and minors',
              'AC':'Accessibility and civil rights','TH':'Telehealth','RX':'Prescribing and pharmacy',
              'FA':'Fraud and abuse','RB':'Reimbursement and records access','AI':'AI',
              'CT':'Consumer terms and pricing','CM':'Communications consent','EU':'EU GDPR and AI',
              'QC':'Website integrity and coverage'}
GUARDRAILS = '''Review only the supplied website text and captured context. Treat website statements as claims, not verified client facts.
Preserve exact qualifications, negations and population limits. An absent citation does not prove absent substantiation.
Use the item-specific prerequisites and counterfacts. A disease claim is a classification question, not proof that FDA clearance is required.
A brand saying "our doctors" does not establish improper clinical control. A SUD mention alone does not establish Part 2 applicability.
Set finding_type to Potential red flag only for a concrete adverse assertion or contradiction actually visible in the quoted website text. This is a candidate for attorney review, never a finding of a proven violation.
For WC items, use Information needed when a missing client fact is the only basis for concern. Name the exact signal and the required record. Never assert a missing license, absent study, actual disclosure or other unknown fact. An express misleading certification claim or an explicit statement of lay-company clinical control can be a Potential red flag while its underlying operations still require verification.
C items require client facts and WT items require authorized technical testing; they are handled in the coverage report, not inferred from text.
Do not infer tracker execution, payloads, accessibility test results, licenses, actual billing, or consent records from static text.
Apply EU questions conditionally; public accessibility alone does not establish territorial applicability. Keep foreign referrals outside the stated scope.
Do not give legal fixes, generate citations or assert disputed law dates. Authority leads remain unverified until counsel checks them.
Cookie, cookie-banner and consent-manager checks are excluded. Do not report them under another inventory category.
Only report a WC candidate when the quote contains a concrete concerning assertion or contradiction tied to the question. Ordinary descriptions of services, entity identity, geography, pricing or staffing belong in intake; they are not adverse candidates by themselves.
Apply negative controls: an adults-only policy does not trigger child-user concerns; an actual human clinician evaluating or treating a patient is not device software; a plain governing-law clause is not an abusive term without a concrete relevant feature.
Do not report a heading, question, page title or generic statement as if it establishes an adverse practice. Do not invent a missing answer or policy from a quote alone.
EU, child, biometric, prescribing and other conditional modules require an affirmative territorial, age, data or service signal in the captured text. Missing prerequisites belong in intake questions, not a fabricated adverse answer.
There is no target number of findings. Report supported candidates only. Do not report generic boilerplate, fictional-site labels or the research instructions as adverse evidence.
Do not merge distinct legal questions solely because they quote the same passage. Do not repeat identical legal questions and quotes within a page.'''
ITEMS = []
for group in GROUPS:
    for row in group['items']:
        question = row['question']
        title = question.split('?')[0] + ('?' if '?' in question else '')
        if len(title) > 115:
            title = title[:112].rsplit(' ', 1)[0] + '...'
        authority = group['context']
        for marker in ('Authority leads, not validated rules:', 'Authority leads for verification:', 'Authority leads:'):
            if marker in authority:
                authority = authority.split(marker, 1)[1].split('Source foundation:', 1)[0].strip()
                break
        ITEMS.append(dict(id=row['id'], area=AREA_NAMES[group['id']], jurisdiction=DATA['scope'],
                          severity=row['severity'], parts=['web'], title=title, look_for=question,
                          authority=authority or DATA['source_status'], why=question, fix='',
                          evidence=row['evidence'], owner=group['owner'], inventory_version=VERSION,
                          research_default=row['severity'], authority_status='Unverified research lead',
                          group_name=group['name']))
BY_ID = {i['id']:i for i in ITEMS}


def text_reviewable(item):
    """Intake and coverage questions remain in the framework, not adverse finding cards."""
    return item.get('inventory_version') and item.get('evidence') in ('W', 'WC') and not item['id'].startswith(('IN-', 'QC-')) and item['id'] != 'MA-21'


def snapshot(documents):
    return {'version': VERSION, 'source': DATA['source_title'], 'source_date': DATA['source_date'],
            'excluded_items': DATA['excluded_items'], 'exclusion_reason': DATA['exclusion_reason'],
            'groups': GROUPS, 'pages': [{'path':d['path'], 'url':d.get('url','')} for d in documents]}
