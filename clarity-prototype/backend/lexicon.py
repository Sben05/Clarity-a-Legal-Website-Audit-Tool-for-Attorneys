"""Cheap first tier: patterns that mark a block as worth an agent's attention.

A match is a candidate, never a finding. The agent still assesses it.
Each entry is (pattern, inventory ids, short label).
"""
import re

R = lambda p: re.compile(p, re.I)

PATTERNS = {
    "MA": [
        (R(r"\b(?:cures?|reverses?|eliminates?|prevents?|treats?|heals?)\b"), ["MA-01"], "treatment or cure wording"),
        (R(r"\b\d{1,3}(?:\.\d+)?\s?%"), ["MA-02"], "percentage claim"),
        (R(r"\b(?:clinically (?:proven|validated|tested)|doctor[- ]tested|evidence[- ]based|scientifically proven|validated)\b"), ["MA-03", "MA-04"], "evidence claim"),
        (R(r"\b(?:guarantee[sd]?|risk[- ]free|no side effects|always works|permanent(?:ly)?|100\s?%)\b"), ["MA-05"], "certainty wording"),
        (R(r"\b(?:safer|superior|better than|most accurate|first|only|#1|best)\b"), ["MA-06"], "comparative wording"),
        (R(r"\b(?:stop taking|no need (?:to see|for) (?:a )?doctor|instead of (?:your )?(?:doctor|medication)|replace[sd]? (?:your )?doctor)\b"), ["MA-07"], "substitute for care"),
        (R(r"\b(?:before and after|results may vary|testimonial|real patient|success stor)\w*"), ["MA-08", "MA-09"], "testimonial or results"),
        (R(r"\b(?:\d[\d,]*\+?\s+(?:stars?|reviews?)|rated \d|trustpilot|verified (?:review|patient))\b"), ["MA-12"], "review claim"),
        (R(r"\b(?:24/7|around the clock|continuous(?:ly)? monitor\w*|immediate(?:ly)? (?:response|clinician)|crisis|suicide)\b"), ["MA-17"], "monitoring or response claim"),
        (R(r"\b(?:free|\$0|no insurance needed|money[- ]back|save up to|discount)\b"), ["MA-19"], "price claim"),
        (R(r"\b(?:HIPAA[- ](?:compliant|certified|secure)|FDA[- ](?:approved|cleared|registered|authorized)|SOC ?2|HITRUST|ISO ?27001|CE[- ]marked)\b"), ["MA-20"], "badge or certification"),
    ],
    "FD": [
        (R(r"\b(?:diagnos\w+|detect\w*|screen\w*|predict\w*|monitor\w*|risk score|early[- ]stage)\b"), ["FD-01", "FD-09"], "diagnostic or monitoring function"),
        (R(r"\b(?:general wellness|not a medical device|not intended to diagnose|for informational purposes|research use only|investigational)\b"), ["FD-02", "FD-10", "FD-11"], "wellness or disclaimer"),
        (R(r"\b(?:clinical decision support|CDS|clinician[- ]facing|recommendations? to (?:the )?clinician)\b"), ["FD-03", "FD-05", "FD-06"], "decision support"),
        (R(r"\b(?:FDA[- ](?:approved|cleared|authorized|registered|listed)|510\(k\)|De Novo|PMA|breakthrough designation|CE mark)\b"), ["FD-07", "FD-08", "FD-18", "FD-19"], "regulatory status"),
        (R(r"\b(?:continuously learns?|self[- ]learning|updates? automatically)\b"), ["FD-12"], "adaptive software"),
        (R(r"\b(?:CLIA|lab[- ]developed test|genetic test|at-home test|test kit|sensitivity|specificity|AUC)\b"), ["FD-09", "FD-15", "FD-16"], "test or performance"),
        (R(r"\b(?:wearable|sensor|device|patch|monitor)\b"), ["FD-13"], "hardware"),
    ],
    "PR": [
        (R(r"\b(?:never (?:share|sell)|do not sell|not sold|anonymous|only (?:you|your doctor)|100\s?% (?:secure|private))\b"), ["PR-04"], "privacy promise"),
        (R(r"\b(?:train(?:ing|ed)?|improve our (?:models?|algorithms?)|machine learning)\b"), ["PR-05"], "model training"),
        (R(r"\b(?:de-?identified|aggregated|anonymi[sz]ed|hashed|pseudonymi[sz]ed)\b"), ["PR-06"], "deidentification"),
        (R(r"\b(?:access|delete|correct|portab\w+|opt[- ]out|appeal)\b.{0,60}\b(?:right|request|data|information)\b"), ["PR-07", "PR-08"], "rights language"),
        (R(r"\b(?:retain\w*|retention|delete[sd]? after|keep your)\b"), ["PR-09", "PR-10"], "retention"),
        (R(r"\b(?:end[- ]to[- ]end|encrypt\w+|unhackable|zero breaches?|SOC ?2|HITRUST|penetration test)\b"), ["PR-12"], "security claim"),
        (R(r"\b(?:data broker|sell (?:your )?(?:personal )?(?:information|data)|share (?:your )?(?:information|data) with)\b"), ["PR-16", "PR-08"], "sale or sharing"),
        (R(r"\b(?:hosted (?:in|on)|servers? (?:in|are)|outside the (?:U\.?S\.?|United States))\b"), ["PR-15"], "hosting"),
        (R(r"\b(?:service providers?|third part(?:y|ies)|partners?|affiliates?|analytics)\b"), ["PR-03"], "recipients"),
        (R(r"\b(?:security incident|breach|unauthorized access)\b"), ["PR-14"], "incident wording"),
    ],
    "HP": [
        (R(r"\bHIPAA\b"), ["HP-01", "HP-02", "HP-12"], "HIPAA wording"),
        (R(r"\b(?:notice of privacy practices|NPP)\b"), ["HP-03"], "privacy notice"),
        (R(r"\b(?:business associate|BAA|covered entity)\b"), ["HP-01", "HP-05"], "HIPAA role"),
        (R(r"\b(?:protected health information|PHI|medical records?|health records?)\b"), ["HP-04", "HP-06"], "health data"),
        (R(r"\b(?:patient (?:story|stories|testimonial)|reviews? (?:on|from)|responded to)\b"), ["HP-07"], "patient story"),
        (R(r"\b(?:text message|SMS|email|portal|proxy|caregiver|shared device)\b"), ["HP-08"], "communication channel"),
        (R(r"\b(?:request (?:your )?records|medical records? request|records fee|download your (?:data|records))\b"), ["HP-09"], "records access"),
        (R(r"\b(?:substance use|addiction|42 CFR|part 2|SUD|mental health|HIV|genetic)\b"), ["HP-10", "HP-11"], "special confidentiality"),
    ],
    "TR": [
        (R(r"\b(?:cookies?|pixels?|tracking|trackers?|web beacons?|session replay|analytics|advertising partners?)\b"), ["TR-01", "TR-07", "TR-11"], "tracking wording"),
        (R(r"\b(?:global privacy control|GPC|do not track|opt[- ]out preference signal)\b"), ["TR-08"], "preference signal"),
        (R(r"\b(?:cookie (?:settings|preferences)|manage (?:cookies|preferences)|accept all|reject all|only necessary)\b"), ["TR-07", "TR-12"], "consent control"),
        (R(r"\b(?:retarget\w*|lookalike|custom audience|geofenc\w+|remarketing)\b"), ["TR-13"], "audience targeting"),
        (R(r"\b(?:Meta|Facebook|Google|TikTok|LinkedIn|Pinterest|Hotjar|FullStory|Microsoft Clarity|HubSpot|Segment)\b"), ["TR-01"], "named vendor"),
    ],
    "SD": [
        (R(r"\b(?:consumer health data|My Health,? My Data|reproductive|pregnan\w+|fertility|period|menstrual|contracepti\w+)\b"), ["SD-01", "SD-02", "SD-03"], "consumer health data"),
        (R(r"\b(?:location|geolocation|nearby clinics?|geofenc\w+)\b"), ["SD-06"], "location"),
        (R(r"\b(?:biometric|face (?:scan|geometry|recognition)|voiceprint|fingerprint|selfie|facial)\b"), ["SD-07", "SD-08"], "biometric"),
        (R(r"\b(?:genetic|DNA|genom\w+)\b"), ["SD-09"], "genetic"),
        (R(r"\b(?:under 13|children|kids|minors?|teens?|ages? \d+|parent(?:al)? consent|18 or older|13\+)\b"), ["SD-10", "SD-11", "SD-12", "SD-13"], "children or teens"),
    ],
    "AC": [
        (R(r"\b(?:accessib\w+|ADA|WCAG|screen reader|assistive|disabilit\w+|alt text|captions?|transcripts?)\b"), ["AC-08", "AC-11"], "accessibility wording"),
        (R(r"\b(?:interpreter|language assistance|translation|se habla|español|nondiscrimination|section 1557)\b"), ["AC-09"], "language access"),
        (R(r"\b(?:not eligible|ineligible|we do not (?:treat|serve|accept)|exclusion criteria)\b"), ["AC-10"], "eligibility limits"),
    ],
    "TH": [
        (R(r"\b(?:all 50 states|nationwide|any(?:where)?|available in|licensed in|your state)\b"), ["TH-01", "TH-02"], "geographic reach"),
        (R(r"\b(?:our (?:doctors?|physicians?|clinicians?|providers?)|board[- ]certified|licensed|MD|DO|NP|PA-C|LCSW|psycholog\w+)\b"), ["TH-03", "TH-04"], "clinician claim"),
        (R(r"\b(?:coach\w*|wellness (?:program|guide)|health guide)\b"), ["TH-05"], "coaching label"),
        (R(r"\b(?:professional corporation|PC\b|management services|MSO|independent (?:contractor|clinician)|medical group)\b"), ["TH-06", "TH-08"], "entity structure"),
        (R(r"\b(?:asynchronous|audio[- ]only|video visit|questionnaire|intake form|no (?:video|visit))\b"), ["TH-09"], "modality"),
        (R(r"\b(?:telehealth consent|informed consent|consent to (?:treatment|telehealth))\b"), ["TH-10"], "consent"),
        (R(r"\b(?:emergency|911|988|crisis|not for emergencies)\b"), ["TH-11", "TH-12"], "emergency wording"),
        (R(r"\b(?:cancel(?:led|ing)? (?:your )?(?:subscription|membership)|discharge|continuity of care)\b"), ["TH-13"], "continuity"),
    ],
    "RX": [
        (R(r"\b(?:prescri\w+|medication|refill\w*|adderall|stimulant|ketamine|buprenorphine|suboxone|testosterone|controlled substance|Rx)\b"), ["RX-01", "RX-02", "RX-12"], "prescribing"),
        (R(r"\b(?:never need an? (?:in-person )?visit|no in-person|without (?:an )?in-person)\b"), ["RX-03"], "no in-person visit"),
        (R(r"\b(?:pharmacy|ships? (?:to|from)|delivered|dispens\w+|partner pharmacy)\b"), ["RX-05", "RX-06", "RX-13"], "pharmacy"),
        (R(r"\b(?:compounded?|503A|503B|semaglutide|tirzepatide|GLP-1|shortage)\b"), ["RX-07", "RX-08"], "compounding"),
        (R(r"\b(?:Ozempic|Wegovy|Zepbound|Mounjaro|Viagra|brand[- ]name)\b"), ["RX-09"], "branded drug"),
        (R(r"\b(?:membership|medication (?:is )?included|consultation fee|refund)\b"), ["RX-10"], "drug pricing terms"),
    ],
    "FA": [
        (R(r"\b(?:\$0 copay|zero copay|no copay|free (?:to|for) medicare|covered by medicare|no out[- ]of[- ]pocket)\b"), ["FA-01", "FA-07", "RB-01"], "copay or Medicare claim"),
        (R(r"\b(?:hardship|financial assistance|waive[sd]?|sliding scale)\b"), ["FA-02"], "waiver"),
        (R(r"\b(?:free (?:device|kit|tablet|blood pressure cuff|scale|gift)|gift card|reward|loyalty|sweepstakes|cash back)\b"), ["FA-03", "FA-04"], "free item or reward"),
        (R(r"\b(?:refer(?:ral)? (?:a friend|program|bonus|fee)|earn \$|affiliate|per[- ]patient)\b"), ["FA-05", "FA-09"], "referral payment"),
        (R(r"\b(?:Medicare|Medicaid|TRICARE|beneficiar\w+)\b"), ["FA-07", "FA-16"], "government program"),
        (R(r"\b(?:revenue (?:share|guarantee)|generate \$|bill(?:ing)? (?:up to|more)|increase revenue)\b"), ["FA-18", "RB-05"], "revenue promise"),
    ],
    "RB": [
        (R(r"\b(?:insurance (?:always|will) (?:pay|cover)|covered by (?:most )?insurance|in[- ]network|out[- ]of[- ]network|accepts? (?:most )?insurance)\b"), ["RB-01", "RB-02"], "coverage claim"),
        (R(r"\b(?:remote patient monitoring|RPM|CCM|chronic care management|CPT\s?\d{5}|reimburse\w*)\b"), ["RB-03", "RB-04", "RB-05"], "reimbursement"),
        (R(r"\b(?:good faith estimate|self[- ]pay|uninsured|no surprises?|balance bill\w*)\b"), ["RB-06", "RB-07"], "financial notice"),
        (R(r"\b(?:API|export (?:your )?(?:data|records)|interoperab\w+|FHIR|information blocking)\b"), ["RB-08", "RB-09"], "records access"),
        (R(r"\b(?:Medicare Advantage|enroll(?:ment)? in (?:a )?(?:Medicare )?plan|broker)\b"), ["RB-10"], "plan enrollment"),
    ],
    "AI": [
        (R(r"\b(?:AI|artificial intelligence|machine learning|chatbot|algorithm\w*|large language model|LLM|GPT|generative)\b"), ["AI-01", "AI-02", "AI-03"], "AI wording"),
        (R(r"\b(?:AI (?:therapist|doctor|clinician|nurse|coach)|virtual (?:therapist|doctor|nurse)|diagnos\w+ (?:with|using) AI)\b"), ["AI-02", "AI-05", "AI-11"], "AI as clinician"),
        (R(r"\b(?:human (?:review|oversight|in the loop|supervised)|clinician[- ]reviewed|override)\b"), ["AI-04", "AI-08"], "human oversight"),
        (R(r"\b(?:unbiased|hallucination[- ]free|eliminates? (?:human )?error|equal(?:ly)? (?:accurate|well))\b"), ["AI-13"], "absolute AI claim"),
        (R(r"\b(?:EU AI Act|ISO ?42001|AI audit|responsible AI)\b"), ["AI-12", "EU-11"], "AI certification"),
    ],
    "CT": [
        (R(r"\$\s?\d+(?:\.\d{2})?|\b\d+\s?(?:per|/)\s?(?:month|mo|year|yr|visit)\b"), ["CT-03"], "price"),
        (R(r"\b(?:free trial|trial period|auto[- ]?renew\w*|recurring|renews? (?:automatically|every)|billed (?:monthly|annually))\b"), ["CT-04", "CT-06"], "trial or renewal"),
        (R(r"\b(?:cancel(?:lation)?|how to cancel|refund\w*|no[- ]show|cancellation fee)\b"), ["CT-05", "CT-07"], "cancellation or refund"),
        (R(r"\b(?:arbitration|class action|waive\w*|governing law|limitation of liability|we may (?:change|modify) these)\b"), ["CT-09"], "legal terms"),
        (R(r"\b(?:I agree|by (?:clicking|continuing|signing up)|you agree to)\b"), ["CT-02", "CT-10"], "assent"),
        (R(r"\b(?:limited time|only \d+ left|countdown|ends (?:today|soon)|financing|buy now,? pay later|Affirm|Klarna)\b"), ["CT-11"], "urgency or financing"),
    ],
    "CM": [
        (R(r"\b(?:text(?:ing)? (?:message|you)|SMS|msg(?:\s|&)|message and data rates|reply STOP|call(?:s)? you|autodial\w*|robocall)\b"), ["CM-01", "CM-02", "CM-04"], "texts or calls"),
        (R(r"\b(?:newsletter|subscribe|unsubscribe|marketing emails?|email (?:updates|offers))\b"), ["CM-02", "CM-05"], "email marketing"),
        (R(r"\b(?:by submitting|you consent to (?:receive|be contacted)|express written consent|partners may contact)\b"), ["CM-01", "CM-03"], "consent language"),
        (R(r"\b(?:appointment reminders?|reminder (?:texts?|emails?))\b"), ["CM-06"], "reminders"),
    ],
    "EU": [
        (R(r"\b(?:GDPR|European Union|EU|EEA|United Kingdom|UK GDPR|data protection officer|DPO|EU representative)\b"), ["EU-01", "EU-02"], "EU wording"),
        (R(r"\b(?:legal basis|lawful basis|legitimate interests?|explicit consent|withdraw (?:your )?consent)\b"), ["EU-03", "EU-04"], "legal basis"),
        (R(r"\b(?:standard contractual clauses|SCCs?|data privacy framework|international transfers?|transferred (?:to|outside))\b"), ["EU-08"], "transfers"),
        (R(r"\b(?:automated decision\w*|profiling|solely automated)\b"), ["EU-07"], "automated decision"),
        (R(r"\b(?:supervisory authority|right to (?:erasure|object|restrict|portability))\b"), ["EU-05", "EU-06"], "rights"),
    ],
    "QC": [
        (R(r"\b(?:privacy (?:policy|notice)|terms (?:of (?:use|service)|and conditions)|cookie (?:policy|notice)|accessibility statement|contact us)\b"), ["QC-04", "CT-01", "PR-01"], "policy link"),
        (R(r"\b(?:partners?|as seen (?:in|on)|backed by|featured in|patented|patent[- ]pending|proprietary)\b"), ["QC-06"], "partner or proprietary claim"),
    ],
}

# Regions an agent should always read in full, whatever retrieval says.
ALWAYS = {
    "PR": {"banner", "footer"}, "HP": {"footer"}, "TR": {"banner", "footer"}, "CT": {"footer"},
    "CM": {"footer"}, "EU": {"banner", "footer"}, "QC": {"footer", "banner"}, "AC": {"footer"}, "SD": {"banner"},
}


def hits(agent_id, text):
    """Return [(inventory_ids, label)] for one block's text."""
    found = []
    for pattern, ids, label in PATTERNS.get(agent_id, []):
        if pattern.search(text):
            found.append((ids, label))
    return found
