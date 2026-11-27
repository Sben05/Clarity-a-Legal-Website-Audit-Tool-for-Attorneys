"""Build the public demo from the existing fictional Lanternway issue specification.

No third party scripts, fonts, trackers or services are loaded. The answer key stays
outside dist so it is never published or passed to the review model.
"""
import html
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'testbed'))
sys.path.insert(0, str(ROOT / 'testbed' / 'specs'))
from a_lanternway import COMPANY

OUT = ROOT / 'demo-site' / 'dist'
MARK = re.compile(r'\[\[([A-Z0-9,@\-]+)\|(.+?)\]\]')
e = html.escape
NAV = [('index.html', 'Home'), ('how-it-works.html', 'How it works'),
       ('adhd.html', 'ADHD care'), ('wren.html', 'Meet Wren'),
       ('pricing.html', 'Pricing'), ('clinicians.html', 'Our clinicians'), ('faq.html', 'FAQ')]


def build():
    OUT.mkdir(parents=True, exist_ok=True)
    expected = []
    for filename, title, blocks, _scripts in COMPANY['website']:
        content = []
        for block in blocks:
            for match in MARK.finditer(block):
                for item in match[1].split(','):
                    expected.append(dict(page=filename, item_id=item, quote=match[2]))
            block = MARK.sub(lambda m: m[2], block)
            if block.startswith('# '):
                content.append('<h1>' + e(block[2:]) + '</h1>')
            elif block.startswith('## '):
                content.append('<h2>' + e(block[3:]) + '</h2>')
            elif block.startswith('- '):
                content.append('<p class="price">' + e(block[2:]) + '</p>')
            elif block.startswith('[button] '):
                content.append('<p><a class="button" href="assessment.html">' + e(block[9:]) + '</a></p>')
            elif block == 'Book an evaluation':
                content.append('<p><a class="button" href="assessment.html">Book a demo evaluation</a></p>')
            elif '988' not in block:  # Avoid publishing unverified crisis contact details from old fixtures.
                content.append('<p>' + e(block) + '</p>')
        inner = '\n'.join(content)
        if filename == 'index.html':
            first = inner.index('</h1>') + len('</h1>')
            inner = '<section class="hero"><div><p class="eyebrow">A little support. A lighter tomorrow.</p>' + inner[:first] + inner[first:] + '</div><div class="scene" aria-label="Illustration of a calm space"><div class="sun"></div><div class="arch"></div><div class="plant"></div><span class="note">Make room<br>for yourself.</span><div class="appointment"><span class="avatar">LW</span><div><strong>Your space to feel better</strong><br><span>Video sessions · Ongoing support</span></div></div></div></section>'
            inner += '<section class="path"><p class="eyebrow">Support that fits your life</p><h2>Start wherever you are.</h2><div class="cards"><a href="how-it-works.html"><h3>Talk it through</h3><p>Learn about video therapy and your care team.</p></a><a href="adhd.html"><h3>Find your focus</h3><p>Explore our adult ADHD care pathway.</p></a><a href="wren.html"><h3>Meet Wren</h3><p>Get to know our digital companion.</p></a></div></section>'
        elif filename == 'clinicians.html':
            inner += '<aside class="callout">All people and services on this site are fictional. No care is provided.</aside>'
        (OUT / filename).write_text(shell(title, inner, filename), encoding='utf-8')
    assessment = '''<p class="eyebrow">Try the experience</p><h1>A small first step.</h1>
<p>This fictional assessment demonstrates the website flow. It does not collect health information or book real care.</p>
<form id="assessment" class="assessment"><fieldset><legend>Which demo pathway would you like to explore?</legend>
<label><input type="radio" name="pathway" value="therapy" required> Video therapy</label>
<label><input type="radio" name="pathway" value="adhd"> ADHD care</label>
<label><input type="radio" name="pathway" value="wren"> Wren companion</label></fieldset>
<button class="button">Continue</button></form><div id="result" class="callout" role="status" hidden></div>
<script src="assessment.js" defer></script>'''
    (OUT / 'assessment.html').write_text(shell('Demo assessment', assessment, 'assessment.html'))
    (OUT / 'assessment.js').write_text('''document.querySelector('#assessment').addEventListener('submit', function(event) {
event.preventDefault(); const value = new FormData(this).get('pathway');
const targets = {therapy: ['how-it-works.html', 'Explore video therapy'], adhd: ['adhd.html', 'Explore ADHD care'], wren: ['wren.html', 'Meet Wren']};
const result = document.querySelector('#result'); result.replaceChildren();
const text = document.createElement('p'); text.textContent = 'Your demo pathway is ready. No appointment has been booked and no answers have been sent.';
const link = document.createElement('a'); link.href = targets[value][0]; link.textContent = targets[value][1];
result.append(text, link); result.hidden = false; result.scrollIntoView({behavior: 'smooth', block: 'nearest'});
});''')
    (OUT / 'robots.txt').write_text('User-agent: *\nAllow: /\n')
    (OUT / 'logo.svg').write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48"><rect width="48" height="48" rx="14" fill="#203f36"/><path d="M16 12v24h18" fill="none" stroke="#e8efbf" stroke-width="5"/><circle cx="32" cy="16" r="5" fill="#e8efbf"/></svg>')
    (ROOT / 'demo-site' / 'expected-issues.json').write_text(json.dumps(expected, indent=2))
    print('Built %d fictional company pages and an interactive assessment.' % len(COMPANY['website']))


def shell(title, inner, current):
    nav = ''.join('<a href="%s"%s>%s</a>' % ('./' if p == 'index.html' else p, ' aria-current="page"' if p == current else '', t) for p, t in NAV)
    return '''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex"><meta property="og:site_name" content="Lanternway Health"><meta name="description" content="Lanternway Health fictional digital health website.">
<title>%s | Lanternway Health</title><link rel="icon" href="logo.svg"><link rel="stylesheet" href="style.css"></head><body>
<a class="skip" href="#main">Skip to content</a><div class="demo-banner">Fictional site · Lanternway Health · No medical services</div>
<header><a class="brand" href="./"><img src="logo.svg" width="36" height="36" alt="Lanternway logo">lanternway<span>HEALTH</span></a><nav aria-label="Main navigation">%s</nav><a class="button small" href="assessment.html">Get started</a></header>
<main id="main"%s>%s</main><footer><div><strong>lanternway health</strong><p>A fictional company created for a website review demonstration.<br>Statements include deliberately planted review issues.</p></div><nav aria-label="Footer"><a href="privacy.html">Privacy Policy</a><a href="terms.html">Terms of Service</a><a href="faq.html">Questions</a></nav><p>No real appointments, payments or personal information.</p></footer></body></html>''' % (e(title), nav, '' if current == 'index.html' else ' class="article"', inner)


if __name__ == '__main__':
    build()
