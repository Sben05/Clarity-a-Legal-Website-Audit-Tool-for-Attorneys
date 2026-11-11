from pathlib import Path
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE, MSO_CONNECTOR
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR

ROOT=Path(__file__).resolve().parent
prs=Presentation(); prs.slide_width=Inches(13.333); prs.slide_height=Inches(7.5)
BG='F7F5EF'; INK='192D35'; MUTED='607077'; TEAL='23675F'; GOLD='B38A45'; WHITE='FFFFFF'; LINE='DADFD8'
PASTELS=['F9E2E8','E1EDF9','E0EEE3','EAE4FA','FFF0CD']
def rect(s,x,y,w,h,fill,line=None,radius=True):
 sh=s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE if radius else MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h)); sh.fill.solid();sh.fill.fore_color.rgb=RGBColor.from_string(fill)
 if line:sh.line.color.rgb=RGBColor.from_string(line)
 else:sh.line.fill.background()
 if radius:
  try:sh.adjustments[0]=.12
  except:pass
 return sh
def text(s,x,y,w,h,content,size=20,color=INK,bold=False,font='Aptos',align=None):
 sh=s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h)); tf=sh.text_frame;tf.word_wrap=True;tf.margin_left=0;tf.margin_right=0;tf.margin_top=0;tf.margin_bottom=0
 for i,line in enumerate(content.split('\n')):
  p=tf.paragraphs[0] if i==0 else tf.add_paragraph();p.text=line;p.font.name=font;p.font.size=Pt(size);p.font.bold=bold;p.font.color.rgb=RGBColor.from_string(color);p.space_after=Pt(8)
  if align is not None:p.alignment=align
 return sh
def base(k,title,sub=None,dark=False):
 s=prs.slides.add_slide(prs.slide_layouts[6]);s.background.fill.solid();s.background.fill.fore_color.rgb=RGBColor.from_string(INK if dark else BG)
 fg=BG if dark else INK
 text(s,.6,.28,8,.25,'CLARITY   /   TEAM WALKTHROUGH',10,GOLD,True)
 if title:text(s,.6,.85,12,1,title,34,fg,True)
 if sub:text(s,.62,1.7,12,.65,sub,17,'B9CEC8' if dark else MUTED)
 rect(s,.6,7.05,12.1,.012,'42565C' if dark else LINE,radius=False)
 text(s,.6,7.17,11,.18,'DIGITAL HEALTH WEBSITE REVIEW  •  DEMO & TESTING',9,'B9CEC8' if dark else MUTED)
 text(s,12,7.13,.65,.25,f'{k:02}',10,GOLD,align=PP_ALIGN.RIGHT)
 return s
def notes(s,t):s.notes_slide.notes_text_frame.text=t
def card(s,x,y,w,h,num,title,body,fill=WHITE):
 rect(s,x,y,w,h,fill);text(s,x+.23,y+.2,w-.46,.4,num,12,TEAL,True);text(s,x+.23,y+.8,w-.46,.8,title,23,INK,True);text(s,x+.23,y+1.7,w-.46,h-1.8,body,18,MUTED)
def connector(s,x1,y1,x2,y2):
 sh=s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2));sh.line.color.rgb=RGBColor.from_string('AFB9BA');sh.line.width=Pt(1)

s=base(1,None,dark=True)
text(s,.7,1.65,7.8,1.9,'From website\nto review leads.',51,BG,True)
text(s,.75,4.0,7.1,.95,'A simple introduction to Clarity —\nand how we’ll test it together.',24,'B9CEC8')
rect(s,9.1,1.8,3.4,3.9,'29444B');text(s,9.45,2.25,2.7,.55,'Clarity',33,BG,True,font='Georgia');text(s,9.45,3.15,2.7,1.4,'Read the words.\nObserve the browser.\nKeep the evidence.',21,BG)
text(s,.75,6.15,10,.4,'Public website → selected pages → evidence → human review',18,'C9D5CE')
notes(s,'Audience: nontechnical teammates. Clarity helps a reviewer find questions worth investigating. Findings are leads for attorney review, not a legal verdict. Approximate presentation time: 8–10 minutes.')

s=base(2,'What does Clarity do?','It turns website content and browser observations into questions a reviewer can investigate.')
card(s,.6,2.65,3.9,3.6,'01 / INPUT','A website address','Choose the public pages you want Clarity to read.')
card(s,4.72,2.65,3.9,3.6,'02 / REVIEW','Words + behavior','Check claims, disclosures, policies, and browser activity.')
card(s,8.84,2.65,3.9,3.6,'03 / OUTPUT','Evidence to inspect','See the exact quote, source page, and items not checked.')
notes(s,'Keep the explanation simple: give it a website, decide which pages matter, then inspect the evidence. Only selected pages are read. The model supports review; a person makes the judgment.')

s=base(3,'Sixteen areas. One connected review.','The review map from your diagram, recreated as editable PowerPoint shapes.')
labels=['Marketing &\nFTC Advertising','FDA Devices,\nSoftware & Diagnostics','Privacy, Security\n& State Privacy','HIPAA & Healthcare\nConfidentiality','Cookies, Pixels\n& Tracking','Sensitive Data,\nBiometrics & Minors','Accessibility &\nNondiscrimination','Telehealth, Licensure\n& Clinical Structure','Prescribing,\nPharmacy & Drugs','Fraud, Referrals\n& Inducements','Reimbursement\n& Patient Finances','AI &\nClinical Transparency','Consumer Terms\n& Subscriptions','Email, SMS\n& Lead Generation','EU GDPR & EU AI Act\n— Conditional','Website Consistency\n& Coverage']
for side in [0,1]:
 for row in range(8):
  i=(15-row) if side==0 else row
  x=.65 if side==0 else 8.92;y=2.35+row*.55
  connector(s,4.4 if side==0 else 8.92,y+.235,5.22 if side==0 else 8.12,4.38)
  rect(s,x,y,3.75,.49,PASTELS[i%5]);text(s,x+.12,y+.09,.35,.3,str(i+1),13,TEAL,True);text(s,x+.55,y+.035,3.07,.46,labels[i],12,INK,True)
c=s.shapes.add_shape(MSO_SHAPE.OVAL,Inches(5.18), Inches(3.02), Inches(2.98), Inches(2.98));c.fill.solid();c.fill.fore_color.rgb=RGBColor.from_string('EAE4FA');c.line.color.rgb=RGBColor.from_string('B5A3DD')
text(s,5.39,3.66,2.55,.6,'Clarity',33,INK,False,'Georgia',PP_ALIGN.CENTER);text(s,5.47,4.43,2.4,1.1,'Digital Health\nWebsite Red-Flag\nChecker',17,INK,align=PP_ALIGN.CENTER)
notes(s,'This slide recreates the content and hub-and-spoke concept of the supplied image using editable shapes. These are checklist areas. Applicability depends on the website and facts; this is not a guarantee that every issue in every area is checked.')

s=base(4,'Start with the website and the pages.','You decide the scope before the review starts.')
rect(s,.65,2.65,7.4,3.65,WHITE)
text(s,.95,2.95,6.8,.3,'WEBSITE ADDRESS',12,TEAL,True)
rect(s,.95,3.48,6.8,.6,'EEF2ED');text(s,1.15,3.62,6.4,.3,'https://your-username.github.io/bloom-health-demo/',16)
for i,t in enumerate(['Home / services','Privacy or cookie policy','Terms / subscription details']):
 text(s,1.03,4.43+i*.47,6.6,.35,'✓   '+t,19)
text(s,8.65,2.9,3.8,.7,'Include the policies.',27,TEAL,True)
text(s,8.65,3.85,3.8,1.8,'They give Clarity wording to compare with claims and browser observations.',22)
text(s,.95,6.5,11.6,.28,'Illustrative setup, not an exact interface screenshot.',11,MUTED)
notes(s,'Find pages from the website home page and sitemap, then select pages. A privacy or cookie policy is required before continuing; its URL can be added manually if discovery missed it. The hosted website URL is needed, not a GitHub repository URL or local file path.')

s=base(5,'What happens after you press Start?','In the step-by-step flow, you start each stage yourself.')
steps=[('Read','Fetch the pages\nyou selected.'),('Split','Break the text into\nsmall passages.'),('Check','Specialists review\nrelevant passages.'),('Verify','Check quotes and\nreread High flags.')]
for i,(a,b) in enumerate(steps):
 x=.65+i*3.17
 card(s,x,2.75,2.95,3.3,f'0{i+1}',a,b,PASTELS[i])
text(s,.8,6.38,11.8,.38,'The live review shows progress, page coverage, and model calls.',20,TEAL,True)
notes(s,'A passage can be a heading, paragraph, button, footer, or other region. Returned quotes must match their source passage word for word. A second check rereads High findings and lowers those whose wording does not support that level. This does not guarantee completeness.')

s=base(6,'The browser checks what the site does.','Text review asks what the site says. Browser checks add observations about its behavior.')
for i,(a,b) in enumerate([('Before a choice','Load a fresh browser.'),('Reject / accept','Compare both choices.'),('Privacy signal','Try Global Privacy Control.'),('Test typing','Use fictional field text.')]):
 x=.65+(i%2)*6.15;y=2.65+(i//2)*1.65
 rect(s,x,y,5.93,1.4,WHITE);text(s,x+.23,y+.2,5.45,.4,a,23,TEAL,True);text(s,x+.23,y+.8,5.45,.4,b,19)
text(s,.8,6.3,11.7,.45,'It records outside requests and compares companies observed with the privacy wording.',19,TEAL,True)
notes(s,'The browser can observe code references, outside contacts/cookies, and request details. It does not establish the full purpose or downstream use of data. Some request types are blocked, so the session is constrained. Actual data use needs client facts; legal conclusions need counsel.')

s=base(7,'A useful finding points back to evidence.','Every lead should let the reviewer return to the original words.')
rect(s,.65,2.65,7.6,3.65,WHITE)
text(s,.95,2.95,6.9,.3,'ILLUSTRATIVE FINDING • BLOOM DEMO',12,TEAL,True)
text(s,.95,3.55,6.9,1.2,'“Our clinically proven program\ncures anxiety in 14 days.”',28,INK,False,'Georgia')
text(s,.95,5.05,6.8,.7,'Source: services.html\nReview question: What evidence supports this claim?',18,MUTED)
text(s,8.8,2.95,3.8,.5,'Read it in context.',26,TEAL,True)
text(s,8.8,3.8,3.8,1.8,'Open the source.\nReview coverage.\nInvestigate the facts.',22)
text(s,.9,6.5,11.7,.3,'This is an example of a review lead, not an actual Clarity result.',12,MUTED)
notes(s,'This card is illustrative and does not claim the app generated this particular finding. Check exact words and surrounding context. Review what was read, what was not checked, and why. No legal authority is verified by the app.')

s=base(8,'Meet Bloom: our fictional test website.','A polished wellness site with deliberately planted review leads.')
s.shapes.add_picture(str(ROOT/'assets/bloom-demo.png'), Inches(.65), Inches(2.35), width=Inches(6.6))
text(s,8.75,2.7,3.9,.7,'Four linked pages',27,TEAL,True)
text(s,8.75,3.6,3.9,1.4,'Home\nServices\nPrivacy\nTerms',21)
text(s,8.75,5.45,3.8,.9,'Demo only: no real services, tracking, or form submissions.',16,MUTED)
notes(s,'Switch to examples/bloom-health/index.html for the live screen share, or open the deployed GitHub Pages URL. The screenshot is from the actual local example. The site is explicitly fictional. The cookie buttons dismiss the banner; no tracking occurs.')

s=base(9,'What should we look for in Bloom?','The answer key gives us known examples to compare with the review.')
rows=[('Health claims','“Cures anxiety in 14 days”','Ask what supports the claim.'),('Privacy','“Never share” vs sharing with advertisers','Look for conflicting wording.'),('Pricing','$19 headline → $79 renewal','Read the subscription terms.'),('Cancellation','Account settings vs phone-only cancellation','Compare Services with Terms.')]
for i,(a,b,c) in enumerate(rows):
 y=2.55+i*.91;rect(s,.65,y,12.05,.77,WHITE);text(s,.9,y+.2,2.05,.35,a,18,TEAL,True);text(s,3.1,y+.18,5.15,.42,b,18);text(s,8.7,y+.2,3.8,.4,c,16,MUTED)
text(s,.85,6.45,11.8,.35,'Also check the baseline: no real trackers should be observed on Bloom.',18,TEAL,True)
notes(s,'These are planted issues, not established violations. Keep examples/bloom-answer-key.md outside the published website. A claim about sharing is not proof that sharing happened. Some cross-page contradictions may be missed; record misses as part of testing.')

s=base(10,'Publish a test site for free.','For this static example, GitHub Pages needs no terminal or build step.')
items=[('Create a public repository','Example name: bloom-health-demo'),('Upload the six website files','Put index.html directly at the repository root.'),('Turn on GitHub Pages','Settings → Pages → Deploy from a branch → main → / (root) → Save'),('Use the published website URL','https://YOUR-USERNAME.github.io/bloom-health-demo/')]
for i,(a,b) in enumerate(items):
 y=2.5+i*1.0;rect(s,.7,y,.52,.52,TEAL);text(s,.7,y+.1,.52,.3,str(i+1),17,WHITE,True,align=PP_ALIGN.CENTER);text(s,1.5,y-.03,10.9,.38,a,21,INK,True);text(s,1.5,y+.43,10.9,.4,b,17,MUTED)
notes(s,'Files: index.html, services.html, privacy.html, terms.html, style.css, script.js. Upload the extracted files, not a ZIP. Create a public repository for GitHub Free. Wait up to 10 minutes and use Visit site. Official instructions: https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site and https://docs.github.com/en/pages/getting-started-with-github-pages/creating-a-github-pages-site. Keep the answer key separate.')

s=base(11,'Give every teammate a different scenario.','Use a shared template, then vary the content and keep an answer key.')
scenarios=[('01','Telehealth clinic','Clear wording and restrained claims.'),('02','Mental health app','Strong claims + policy conflicts.'),('03','Supplement store','Cure claims + renewal pricing.'),('04','Health quiz','Sensitive questions + unclear data use.'),('05','Wellness platform','Missing disclosures + scattered claims.')]
for i,(num,a,b) in enumerate(scenarios):
 y=2.45+i*.75;rect(s,.7,y,11.95,.62,PASTELS[i]);text(s,.9,y+.14,.5,.3,num,15,TEAL,True);text(s,1.65,y+.12,3.6,.36,a,19,INK,True);text(s,5.5,y+.14,6.7,.35,b,17)
notes(s,'Have GPT create plain HTML/CSS with linked pages and no build step. Use fictional brands and non-submitting forms. Each teammate should record exact planted wording and page names, plus some benign content to test false positives. Real browser tracking tests need separate technical fixtures.')

s=base(12,'Our test loop is simple.',dark=True)
text(s,.75,2.45,11.8,.9,'Publish → Run Clarity → Compare → Improve',32,BG,True)
for i,(a,b) in enumerate([('What did it find?','Check the quote and source.'),('What did it miss?','Compare with the answer key.'),('What did it overflag?','Keep benign examples, too.')]):
 x=.75+i*4.15;rect(s,x,4.05,3.88,1.65,'29444B');text(s,x+.2,4.3,3.45,.45,a,23,BG,True);text(s,x+.2,5.0,3.45,.5,b,17,'B9CEC8')
text(s,.8,6.25,11.7,.45,'Clarity provides review leads. A person evaluates the evidence and the law.',20,'D7D9B3')
notes(s,'Finish by assigning a scenario and agreeing on how to record outcomes. A useful shared sheet has site URL, source page, planted issue, found/missed/overflagged, and notes. Coverage is not completeness. Logged-in pages, server-side behavior, mobile/regional variations, and verified legal analysis are outside the current review.')

out=ROOT/'Clarity-Team-Walkthrough.pptx';prs.save(out)
# Reopen the package and confirm all expected slide parts and notes are readable.
check=Presentation(out)
assert len(check.slides)==12
for slide in check.slides:
 assert slide.has_notes_slide
 for sh in slide.shapes:
  assert sh.left>=0 and sh.top>=0
  assert sh.left+sh.width<=prs.slide_width+Inches(.02)
  assert sh.top+sh.height<=prs.slide_height+Inches(.02)
print(f'Created and validated {out} ({len(check.slides)} slides).')
