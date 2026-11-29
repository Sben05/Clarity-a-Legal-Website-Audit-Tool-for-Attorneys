import base64
import email.policy
from email.parser import BytesParser
import json
from pathlib import Path
import shutil
import subprocess
import unittest


@unittest.skipUnless(shutil.which('node'), 'Node is needed to validate the browser MIME generator')
class EmailDraft(unittest.TestCase):
    def draft(self, message):
        script=Path(__file__).resolve().parents[1]/'static/email-draft.js'
        code="const fs=require('fs');const draft=require(process.argv[1]);process.stdout.write(draft.buildDraft(JSON.parse(fs.readFileSync(0,'utf8'))));"
        output=subprocess.run(['node','-e',code,str(script)],input=json.dumps(message).encode(),capture_output=True,check=True).stdout
        return BytesParser(policy=email.policy.default).parsebytes(output),output

    def test_message_and_binary_documents_round_trip_through_mime_parser(self):
        binary=bytes(range(256))*10
        message={'to':'reviewer@example.com','subject':'Résumé: Clarity. review 🩺','body':'Please review the attached documents.\nThank you,\nJenna',
                 'attachments':[{'name':'Notes – résumé.pdf','type':'application/pdf','bytes':list(binary)},
                                {'name':'memo.docx','type':'application/vnd.openxmlformats-officedocument.wordprocessingml.document','bytes':[80,75,3,4,0,255]}]}
        parsed,raw=self.draft(message)
        self.assertEqual(str(parsed['To']),message['to'])
        self.assertEqual(str(parsed['Subject']),message['subject'])
        self.assertEqual(parsed['X-Unsent'],'1')
        self.assertEqual(parsed.get_body(preferencelist=('plain',)).get_content().splitlines(),message['body'].splitlines())
        files=list(parsed.iter_attachments())
        self.assertEqual([f.get_filename() for f in files],['Notes – résumé.pdf','memo.docx'])
        self.assertEqual(files[0].get_payload(decode=True),binary)
        self.assertEqual(files[1].get_payload(decode=True),bytes([80,75,3,4,0,255]))
        self.assertFalse(parsed.defects)

    def test_header_injection_is_not_interpreted_as_an_additional_recipient(self):
        parsed,_=self.draft({'to':'reviewer@example.com\r\nBcc: attacker@example.com','subject':'Subject\r\nBcc: attacker@example.com','body':'Body',
                            'attachments':[{'name':'note\r\nBcc: attacker.txt','type':'text/plain\r\nBcc: attacker@example.com','bytes':[1,2]}]})
        self.assertIsNone(parsed['Bcc'])
        part=next(parsed.iter_attachments())
        self.assertIsNone(part['Bcc'])
        self.assertEqual(part.get_content_type(),'application/octet-stream')

    def test_long_unicode_subject_has_valid_folded_encoded_words(self):
        subject='Review 🩺 résumé ' * 20
        parsed,raw=self.draft({'to':'','subject':subject,'body':'','attachments':[]})
        self.assertEqual(str(parsed['Subject']),subject.strip())
        import re
        self.assertTrue(all(len(word)<=75 for word in re.findall(rb'=\?UTF-8\?B\?[^?]+\?=',raw)))
