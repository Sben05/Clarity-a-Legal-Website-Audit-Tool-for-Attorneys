"""Specialist agents.

An agent here is a specialist prompt: a written body of legal background (the knowledge it draws on), the
checklist items it owns, and the document types it reads. For each selected document it reads, it makes one
Gemini call. Agents do not plan their own steps or call tools; the pipeline runs them in a fixed order.

Knowledge notes reflect the law as of late 2026 as best known when written, and have not been checked by an
attorney. Edit them here.
"""
from . import checklist

AGENTS = [
    dict(id="GEN", name="Generalist", area="Generalist", all_items=True,
         focus="Covers every area on the checklist in one pass. The default, and the fastest.",
         knowledge="""
- Advertising: health claims need competent and reliable scientific evidence (FTC Health Products Compliance Guidance, 2022). Numbers, guarantees and "clinically proven" are express claims. Paid endorsers must disclose; testimonials must reflect typical results. Subscriptions need clear terms and easy cancellation (ROSCA; California's automatic renewal law).
- FDA: software that diagnoses, detects, treats or prevents a disease can be a medical device. Decision support is exempt only if it skips image and signal analysis and a clinician can independently review the basis. "FDA approved", "cleared" and "registered" claims must match FDA records (21 C.F.R. 807.39). Compounded drugs are not FDA approved.
- Privacy: many health apps sit outside HIPAA but under the FTC Act and Health Breach Notification Rule. Sharing health data for advertising, and absolute privacy promises, drive FTC cases (GoodRx, BetterHelp, Flo). Washington's My Health My Data Act needs separate consent to share and signed authorization to sell. COPPA covers under-13 users. Illinois BIPA covers face and voice data. 42 C.F.R. Part 2 covers substance use treatment records. GDPR needs explicit consent for health data and a mechanism for U.S. transfers. Business associate agreements must meet 45 C.F.R. 164.504(e), with breach notice within 60 days.
- Telehealth: controlled substances by telehealth rely on DEA flexibilities that run through Dec. 31, 2026. Promising prescriptions or speed suggests no clinical judgment. Clinicians must be licensed where the patient is.
- Fraud and abuse: paying per patient, per referral or a percentage to anyone who can refer federal program patients raises Anti-Kickback Statute risk. Copay waivers and gifts to Medicare patients raise beneficiary inducement risk. Billing promises for remote monitoring can create False Claims Act exposure.
- Corporate practice: in California, New York, Texas and Illinois a lay company may not control clinical decisions; the professional corporation must. Percentage management fees can be fee splitting.
- AI: Illinois bars AI therapy. California bars AI from implying a health care license and requires companion chatbots to disclose they are AI. Texas requires disclosure of AI use in care. Using patient data to train models must be allowed by the BAA and meet HIPAA de-identification. Health AI in the EU may be high-risk under the AI Act.
- Contracts and corporate: change of control consents, most favored customer and exclusivity terms, and uncapped breach liability matter in a deal. "Agrees to assign" IP language is only a promise to assign. Ratifications, options below fair market value and contractor-retained IP are closing problems.
"""),
    dict(id="ADV", name="Advertising", area="Advertising",
         focus="FTC and state rules on health claims, endorsements and subscriptions.",
         knowledge="""
- Health claims need "competent and reliable scientific evidence". The FTC's Health Products Compliance Guidance (Dec. 2022) says this usually means well-controlled human clinical trials, on the same product and population, with results that are meaningful in size.
- The net impression of an ad controls. Fine print and "results may vary" do not cure a misleading headline claim. Specific numbers ("92% of members", "cut symptoms by 60%") and guarantees are express claims that need matching proof.
- "Clinically proven" requires actual clinical proof for that exact claim. "Doctor recommended" requires a real basis, such as a survey of doctors.
- Testimonials are treated as the advertiser's own claims. If a testimonial shows results that are not typical, the ad must show what typical results are (Endorsement Guides, 16 C.F.R. Part 255, revised 2023).
- Paid or gifted influencers, employees and affiliates must clearly disclose the connection. "Use my code" posts without a disclosure are a common problem. Telling creators not to disclose is a serious problem.
- The Consumer Reviews and Testimonials Rule (16 C.F.R. Part 465, effective Oct. 2024) bars fake reviews, buying positive reviews and suppressing negative ones, with civil penalties.
- Subscriptions: ROSCA requires clear terms before billing, express informed consent and a simple way to stop recurring charges. California's Automatic Renewal Law requires online cancellation for online sign-ups (expanded July 2025). FTC v. Cerebral (2024) included cancellation failures.
- State law (N.Y. Gen. Bus. Law 349 and 350; Cal. Bus. & Prof. Code 17200 and 17500) adds parallel claims.
"""),
    dict(id="FDA", name="FDA", area="FDA",
         focus="When software or products become medical devices, and claims about FDA status.",
         knowledge="""
- Software is a device under FD&C Act 201(h) when its intended use is to diagnose, cure, mitigate, treat or prevent disease. Intended use is shown by marketing claims, so website and app store language matters.
- General wellness products (FDA guidance) are low risk and outside active oversight when they only support general health, or relate healthy lifestyle choices to reducing the risk of well-understood chronic conditions. Naming a specific disease the product detects or treats moves it out of wellness.
- Clinical decision support is excluded from the device definition (FD&C Act 520(o)(1)(E)) only if all four criteria hold: it does not analyze medical images or signals; it displays or analyzes medical information; it supports a clinician's recommendation; and the clinician can independently review the basis. FDA's CDS guidance treats time-critical alerts and outputs that replace clinician judgment as device functions. Check the current guidance version.
- "FDA approved" applies to PMA devices and drugs. "FDA cleared" applies to 510(k). "Granted" applies to De Novo. Registration and listing are not approval, and 21 C.F.R. 807.39 says implying approval from registration or clearance is misleading. Claims beyond the cleared indication are misbranding.
- Compounded drugs are not FDA approved. Saying they are, or that they are the same as a branded drug, has drawn FDA warning letters (2025 letters to telehealth sellers of compounded GLP-1 drugs).
- AI-enabled device software: FDA expects a clear intended use and validation that matches the claims, and supports predetermined change control plans for model updates.
- In the EU, software with a medical purpose is regulated under MDR (EU) 2017/745.
"""),
    dict(id="PRIV", name="Privacy", area="Privacy",
         focus="Health data laws: HIPAA, FTC, Washington, California, COPPA, biometrics, Part 2 and GDPR.",
         knowledge="""
- HIPAA applies only to covered entities (providers who bill electronically, plans, clearinghouses) and their business associates. Many consumer health apps are outside HIPAA but are covered by the FTC Act and the Health Breach Notification Rule (16 C.F.R. Part 318, amended 2024), which treats an unauthorized disclosure as a breach.
- FTC cases (GoodRx, BetterHelp, Flo Health, Premom, Vitagene, Cerebral, Monument) turn on sharing health data for advertising and on privacy promises the company did not keep. Absolute promises ("never shared", "100% private", "anonymous") are risky.
- Washington's My Health My Data Act (RCW 19.373) covers "consumer health data" broadly. It requires a separate consumer health data privacy policy, consent to collect and separate consent to share, and a signed authorization to sell. It has a private right of action.
- California: CMIA (Civ. Code 56.10) bars disclosure of medical information without authorization, and Civ. Code 56.06 treats health apps as providers. CCPA limits use of sensitive personal information and requires opt-in to sell data of consumers under 16.
- COPPA (16 C.F.R. Part 312, amended 2025) requires verifiable parental consent for children under 13 and applies to services directed to children or with actual knowledge of child users.
- Biometrics: Illinois BIPA requires a written release and a public retention schedule before collecting face geometry or voiceprints, with statutory damages. Texas and Washington have similar laws.
- 42 C.F.R. Part 2 protects substance use disorder treatment records from federally assisted programs. The 2024 rule aligned parts with HIPAA, with compliance by Feb. 16, 2026.
- HIPAA business associate agreements must meet 45 C.F.R. 164.504(e). Business associates must report breaches to the covered entity without unreasonable delay and within 60 days (164.410).
- GDPR: health data is special category data (art. 9) and needs explicit consent or another art. 9 basis. Consent cannot be inferred from browsing. Transfers to the U.S. need the Data Privacy Framework, standard contractual clauses or another art. 46 mechanism. Non-EU companies serving EU users usually need an EU representative (art. 27).
"""),
    dict(id="TELE", name="Telehealth", area="Telehealth",
         focus="Prescribing by telehealth, controlled substances and licensure.",
         knowledge="""
- The Ryan Haight Act (21 U.S.C. 829(e)) requires an in-person exam before prescribing controlled substances by telemedicine, with exceptions. DEA and HHS have extended COVID-era flexibilities four times; the fourth extension runs through Dec. 31, 2026. Any business built on telehealth prescribing of Schedule II to V drugs needs a plan for when they end.
- Common controlled substances in digital health: stimulants for ADHD (Adderall, Vyvanse; Schedule II), benzodiazepines (Schedule IV), ketamine and testosterone (Schedule III), phentermine (Schedule IV), and buprenorphine for opioid use disorder (Schedule III; DEA's 2025 telemedicine buprenorphine rule).
- DOJ prosecuted Done Global's founders (2024) for marketing easy stimulant prescriptions. Marketing that promises a prescription, or speed, suggests clinicians are not exercising judgment.
- Prescribing standards: California requires an appropriate prior exam and medical indication (Bus. & Prof. Code 2242). Texas requires a valid practitioner-patient relationship for telemedicine (Tex. Occ. Code ch. 111). Asynchronous questionnaire-only prescribing is restricted in some states and for some drugs.
- Clinicians must be licensed where the patient is located. "All 50 states" claims must match the licensure roster. Interstate compacts help but do not replace licensure.
- Compounded GLP-1 drugs: the semaglutide and tirzepatide shortages ended in 2025, which limits compounding of copies. FDA has warned telehealth sellers about claims that compounded drugs are approved or the same as brand drugs.
"""),
    dict(id="FRAUD", name="Fraud and abuse", area="Fraud and abuse",
         focus="Kickbacks, beneficiary inducements, referral payments and billing.",
         knowledge="""
- The Anti-Kickback Statute (42 U.S.C. 1320a-7b(b)) makes it a felony to pay or receive anything of value to induce referrals of federal health care program business. One purpose is enough. Safe harbors protect some arrangements, usually fixed, fair market value payments not tied to referral volume.
- Per-patient, per-referral, per-enrollment or percentage payments to anyone who can refer or arrange for Medicare or Medicaid patients are high risk, including payments to marketers and insurance agents.
- The beneficiary inducement CMP (42 U.S.C. 1320a-7a(a)(5)) bars offering Medicare or Medicaid beneficiaries remuneration likely to influence their choice of provider. OIG allows items of nominal value (about $15 per item, $75 a year). Gift cards and free devices to keep are problems. Routine copay waivers are a problem; waivers after an individual financial need check can be allowed.
- The Stark Law (42 U.S.C. 1395nn) bars physician referrals for designated health services to entities with which the physician has a financial relationship, unless an exception applies.
- EKRA (18 U.S.C. 220) covers all payers for labs, recovery homes and clinical treatment facilities.
- State all-payer laws, such as Cal. Bus. & Prof. Code 650, reach commercial patients too.
- Remote patient monitoring: device supply codes (99454) require enough days of data in a 30-day period (16 days, with the 2026 fee schedule adding a shorter-day code); management codes require time spent and an established relationship. HHS-OIG (Sept. 2024) found billing without these elements. Revenue promises to practices can lead to False Claims Act exposure.
"""),
    dict(id="CPOM", name="Corporate practice", area="Corporate practice",
         focus="MSO and friendly PC structures, control of clinical decisions, fee splitting.",
         knowledge="""
- Corporate practice of medicine laws in states such as California, New York, Texas and Illinois bar lay companies from practicing medicine or controlling physicians' clinical judgment. Digital health companies use a management services organization (MSO) that contracts with a physician-owned professional corporation (the friendly PC).
- The MSO may provide non-clinical services: technology, billing, space, staffing support, marketing. Red flags are MSO control over clinical protocols, prescribing rules, choice of medications, clinician hiring and firing, patient records, or professional fees.
- Websites and marketing should present the PC and its clinicians as the providers. "Our doctors" or "we decide your treatment" from the lay company undercuts the structure.
- California (Bus. & Prof. Code 2052 and 2400; Corp. Code 13400 et seq.) is strict, and SB 351 (2025) limits private equity and hedge fund control over practices. California Medical Board guidance lists decisions only physicians may make.
- Fee splitting: New York bars sharing professional fees (Educ. Law 6530(19)). Percentage-of-revenue management fees are a common problem; fixed fair market value fees are safer. Cal. Bus. & Prof. Code 650 also applies.
- Stock transfer restriction and succession agreements that let the MSO replace the PC owner are common. Regulators look at the overall degree of control.
"""),
    dict(id="AI", name="AI", area="AI",
         focus="State and EU AI laws for health care, chatbots and use of data to train models.",
         knowledge="""
- Illinois Wellness and Oversight for Psychological Resources Act (Pub. Act 104-0054, Aug. 2025): AI may not provide therapy or psychotherapy, make therapeutic decisions, or detect emotions for therapy. Licensed professionals may use AI for administrative or supplementary support with consent. Fines up to $10,000 per violation.
- California AB 489 (2025) bars AI systems from using terms or titles that imply a licensed health care professional. SB 243 (2025, effective Jan. 1, 2026) requires companion chatbots to disclose they are AI and keep suicide and self-harm protocols. AB 3030 (Health & Safety Code 1339.75) requires a disclaimer on generative AI patient communications not reviewed by a clinician.
- New York's AI companion law (effective Nov. 2025) requires disclosure and crisis referral protocols. Utah and Nevada also regulate mental health chatbots.
- Texas TRAIGA (HB 149, effective Jan. 1, 2026) requires health care providers to disclose AI use to patients. Texas SB 1188 (2025) requires practitioners who use AI for diagnosis to review its output and disclose its use.
- Colorado's AI Act (SB 24-205) imposes duties on developers and deployers of high-risk AI in consequential decisions, including health care. Its effective date was delayed to June 30, 2026 and amended again in 2026 (SB 26-189); confirm current status.
- EU AI Act (Reg. 2024/1689): AI that is a medical device or safety component under MDR is high-risk (art. 6(1), Annex I). Chatbots must disclose that users are interacting with AI (art. 50). The 2026 Digital Omnibus changed some timelines; confirm current dates.
- Training on patient data: a HIPAA business associate may use PHI only as its BAA allows. De-identification must meet 45 C.F.R. 164.514. Vendor terms that let the vendor train on customer data for all customers are a common gap. The FTC has required deletion of models built on improperly used data.
"""),
    dict(id="CON", name="Contracts", area="Contracts",
         focus="Deal terms in customer, vendor and health system contracts.",
         knowledge="""
- Anti-assignment and change of control clauses decide whether key contracts survive an acquisition. Some contracts say a merger or change of control counts as an assignment or allows termination. List each consent the buyer will need.
- Most favored customer clauses force price cuts for one customer when another gets a better price. Exclusivity and non-compete terms limit the buyer after closing.
- Health system contracts often require uncapped liability or uncapped indemnity for data breaches. Compare these with the company's cyber insurance limits.
- Vendor agreements: check who owns customer data, whether the vendor can use it for its own purposes, and whether a BAA is in place where PHI is involved (45 C.F.R. 164.502(e) and 164.504(e)).
- Termination for convenience, auto-renewal and long terms affect value. Note them for the buyer.
"""),
    dict(id="CORP", name="Corporate and IP", area="Corporate and IP",
         focus="IP ownership, founder and contractor assignments, equity issuances.",
         knowledge="""
- Present assignment: "hereby assigns" transfers future inventions when made; "agrees to assign" or "will assign" is only a promise and may leave title with the inventor (Stanford v. Roche, 583 F.3d 832 (Fed. Cir. 2009), aff'd, 563 U.S. 776 (2011); FilmTec v. Allied-Signal, 939 F.2d 1568 (Fed. Cir. 1991)).
- Software written by contractors is not work made for hire unless the contractor is an employee or the work fits one of nine statutory categories (17 U.S.C. 101). A written assignment is needed (17 U.S.C. 204(a)).
- Founders often bring IP from a university or a prior employer. University policies and Bayh-Dole may give the university rights. A non-exclusive license of core technology from a founder is a gap.
- Equity: Delaware law requires board approval of stock issuances with proper consideration (DGCL 152, 153) and enough authorized shares. Defective issuances can be fixed by ratification under DGCL 204 or court validation under 205; a ratification resolution signals an earlier defect.
- Options must be priced at or above fair market value to avoid 409A penalties. An independent appraisal within 12 months gives a safe harbor (Treas. Reg. 1.409A-1(b)(5)(iv)(B)).
- Check that option grants fit within the plan reserve, that SAFEs and side letters (pro rata, most favored nation) are listed, and that founders filed 83(b) elections.
"""),
]

from . import inventory
for group in inventory.GROUPS:
    area = inventory.AREA_NAMES[group['id']]
    if not any(a['area'] == area for a in AGENTS):
        AGENTS.append(dict(id='WEB_' + group['id'], name=area, area=area,
                           focus=group['name'], knowledge=group['context']))

BY_ID = {a["id"]: a for a in AGENTS}
BY_AREA = {a["area"]: a for a in AGENTS}
DEFAULT = "GEN"
assert set(checklist.AREAS) <= set(BY_AREA), set(checklist.AREAS) - set(BY_AREA)


def items(agent, part=None):
    """Checklist items an agent may report. The generalist may report every item."""
    return [i for i in checklist.ITEMS if (agent.get("all_items") or i["area"] == agent["area"])
            and (part is None or part in i["parts"])]


def parts(agent):
    return [p for p in ("web", "docs") if items(agent, p)]


def for_item(item_id):
    it = checklist.BY_ID.get(item_id)
    return BY_AREA.get(it["area"]) if it else None
