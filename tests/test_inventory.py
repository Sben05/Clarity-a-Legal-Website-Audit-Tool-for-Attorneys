import re
import unittest
from pathlib import Path
from unittest.mock import patch
from redflag import agents, checklist, gemini, inventory, memo, review
import app
REAL_CHECK_DOCUMENT = gemini.check_document


class ResearchCoverage(unittest.TestCase):
    def test_every_supplied_question_is_preserved_except_explicit_cookie_exclusions(self):
        text = (Path(__file__).resolve().parents[1] / 'research/master-issue-inventory.txt').read_text()
        source_ids = set(re.findall(r'^([A-Z]+-\d+) \|', text, re.M))
        self.assertEqual(set(inventory.BY_ID), source_ids - set(inventory.DATA['excluded_items']))
        self.assertEqual(len(inventory.GROUPS), 17)
        for group in inventory.GROUPS:
            for row in group['items']:
                self.assertEqual(inventory.BY_ID[row['id']]['look_for'], row['question'])
                self.assertTrue(inventory.BY_ID[row['id']]['owner'])
        for row in inventory.ITEMS:
            self.assertIn(row['area'], agents.BY_AREA)

    def test_static_review_cannot_claim_technical_or_client_only_findings(self):
        doc = {'paragraphs':[{'text':'All patient records are secure.'}]}
        for key in ('IN-09', 'TR-03', 'AC-02'):
            found, dropped = gemini.validate(doc, [{'item_id':key, 'paragraph':1, 'quote':'All patient records are secure.'}], {key})
            self.assertEqual(found, [])
            self.assertTrue(dropped)
        found, _ = gemini.validate(doc, [{'item_id':'PR-04', 'paragraph':1, 'quote':'All patient records are secure.'}], {'PR-04'})
        self.assertEqual(found[0]['finding_type'], 'Information needed')

    def test_real_website_prompt_uses_research_and_excludes_legacy_and_unobservable_rules(self):
        doc={'path':'website/index.html','url':'https://example.com','kind':'website','part':'web','paragraphs':[{'text':'Welcome to our service.'}]}
        with patch.object(gemini, '_call', return_value=({'issues':[]}, 'model')) as call:
            chain=gemini.Chain('test','model')
            REAL_CHECK_DOCUMENT(doc, chain, lambda _:None, agents.BY_ID['GEN'])
        self.assertGreater(call.call_count, 1)
        prompt='\n'.join(c.args[1] for c in call.call_args_list)
        self.assertIn('MA-01:', prompt)
        self.assertIn('CM-01:', prompt)
        self.assertIn('EU-01:', prompt)
        self.assertNotIn('ADV-1:', prompt)
        self.assertNotIn('TR-03:', prompt)
        self.assertNotIn('TR-07:', prompt)
        self.assertIn('An absent citation does not prove', prompt)
        self.assertNotIn('IN-05:', prompt)
        self.assertNotIn('QC-01:', prompt)
        for c in call.call_args_list:
            self.assertLessEqual(len(re.findall(r'^[A-Z]+-\d+:', c.args[1], re.M)), 45)

    def test_intake_headings_and_cookie_boilerplate_are_not_findings(self):
        for key, text, heading in [('IN-05', 'Care for adults', ''), ('TH-16', 'What if I am in crisis?', 'What if I am in crisis?'), ('TR-11', 'With your permission we use analytics cookies.', '')]:
            doc={'paragraphs':[{'text':text, 'heading':heading}]}
            found, dropped=gemini.validate(doc,[{'item_id':key,'quote':text,'paragraph':1}],{key})
            self.assertEqual(found,[])
            self.assertTrue(dropped)

    def test_per_minute_quota_retries_without_exhausting_model_chain(self):
        import json
        import tempfile
        reply={'candidates':[{'content':{'parts':[{'text':'{"issues":[]}'}]}}]}
        chain=gemini.Chain('test','rate-limited-model')
        with tempfile.TemporaryDirectory() as cache, patch.object(gemini,'CACHE',cache), \
                patch.object(gemini, '_post', side_effect=[(429,'{"error":{"message":"Quota exceeded: GenerateRequestsPerMinute","retryDelay":"2s"}}'),(200,json.dumps(reply))]), \
                patch.object(gemini.time,'sleep') as sleep:
            answer,model=gemini._call(chain,'quota retry regression',lambda _:None)
        self.assertEqual(answer,{'issues':[]})
        self.assertEqual(model,'rate-limited-model')
        self.assertEqual(chain.i,0)
        sleep.assert_called_once_with(3)

    def test_unverified_fixes_are_omitted_from_detail_and_exports(self):
        item=dict(checklist.BY_ID['ADV-1'],fix='Unverified generic fix')
        issue={'item_id':'ADV-1','item':item,'doc':0,'quote':'Clinically proven','state':'Open','remediation':''}
        r={'documents':[{'path':'website/home.html'}]}
        self.assertFalse(any(label.endswith('fix') or label=='Fix' for label,_ in memo._flag_lines(r,issue)))
        issue['remediation']='Counsel-approved next step'
        self.assertIn(('Attorney-entered fix','Counsel-approved next step'),memo._flag_lines(r,issue))

    def test_all_captured_pages_and_scope_questions_are_available(self):
        docs=[{'path':f'website/{i}.html','url':f'https://example.com/{i}','kind':'website'} for i in range(12)]
        self.assertEqual(review.default_docs({'documents':docs}),list(range(12)))
        coverage=inventory.snapshot(docs)
        page=app.framework_page({'coverage':coverage,'documents':docs,'skipped':[],'status':'Done'})
        self.assertIn('Information needed: client facts',page)
        self.assertIn('Not assessed: technical testing required',page)
        self.assertIn('TR-09',page)
        self.assertNotIn('TR-07',page)
        self.assertIn('Clarity.</a>',page)
