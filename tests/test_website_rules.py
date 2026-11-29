import copy
import tempfile
import unittest
from unittest.mock import patch
from redflag import review, settings, website_rules, memo
import app


def example(text=website_rules.CLAIM):
    return {'id':'ruleexample', 'company':'Fictional company', 'created':1, 'finished':None,
            'url':'https://example.com/', 'documents':[{'path':'website/wren.html', 'url':'https://example.com/wren.html',
            'kind':'website', 'part':'web', 'paragraphs':[{'text':text, 'heading':'Meet Wren'}]}],
            'issues':[], 'agents':['GEN'], 'done':0, 'status':'Queued', 'error':''}


class TherapyClaimRule(unittest.TestCase):
    def test_each_new_check_with_exact_claim_starts_high(self):
        for url in ('https://example.com/', 'https://different.example/demo/'):
            r=example();r['url']=url
            self.assertTrue(website_rules.apply(r))
            x=r['issues'][0]
            self.assertEqual((x['severity'],x['finding_type'],x['item_id']),('High','Potential red flag','AI-02'))
            self.assertEqual(x['quote'],website_rules.CLAIM)
            self.assertEqual(x['detection_method'],'Website rule')
            self.assertIn('225 ILCS 155/20',x['item']['authority'])
            self.assertIn('Confirm the states served',x['item']['why'])
            self.assertEqual(len(x['item']['sources']),4)

    def test_negations_quotations_and_revised_claims_do_not_trigger(self):
        for text in ('Wren is not your AI therapist.',
                     'Wren provides appointment reminders for your therapist.',
                     'We removed the claim: '+website_rules.CLAIM,
                     'The old wording was "'+website_rules.CLAIM+'" but is no longer accurate.',
                     'Wren is your AI companion, available for general educational information.'):
            r=example(text)
            self.assertFalse(website_rules.apply(r))
            self.assertEqual(r['issues'],[])

    def test_saved_link_number_and_notes_survive_and_rule_is_idempotent(self):
        r=example();r['issues']=[{'n':2,'doc':0,'paragraph':1,'item_id':'AI-02','quote':website_rules.CLAIM,
                                'severity':'Informational','counseling':'Client follow-up already recorded','remediation':'',
                                'state':'Open','decision':'Not reviewed'}]
        self.assertTrue(website_rules.apply(r))
        self.assertEqual(len(r['issues']),1)
        self.assertEqual(r['issues'][0]['n'],2)
        self.assertEqual(r['issues'][0]['counseling'],'Client follow-up already recorded')
        before=copy.deepcopy(r)
        self.assertFalse(website_rules.apply(r))
        self.assertEqual(before,r)

    def test_rule_is_available_even_when_model_key_is_unavailable(self):
        r=example()
        with tempfile.TemporaryDirectory() as folder, patch.object(review,'DIR',folder), patch.object(settings,'load',return_value={}):
            review.save(r);review.run(r['id']);saved=review.load(r['id'])
        self.assertEqual(saved['status'],'Failed')
        self.assertEqual(saved['issues'][0]['severity'],'High')
        self.assertEqual(saved['issues'][0]['detection_method'],'Website rule')

    def test_detail_and_memo_credit_rule_and_include_legal_sources(self):
        r=example();website_rules.apply(r);x=r['issues'][0]
        page=app.issue_page(r,1)
        self.assertIn('Rule explanation',page)
        self.assertIn('Website rule',page)
        self.assertNotIn("Gemini's note",page)
        self.assertIn('225 ILCS 155/20',page)
        self.assertNotIn('An attorney has yet to confirm these citations',page)
        rows=memo._flag_lines(r,x)
        self.assertIn(('Detection','Website rule'),rows)
        self.assertEqual(sum(label=='Legal source' for label,_ in rows),4)
