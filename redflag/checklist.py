"""The issue checklist.

Gemini may only report items from this list. Severity, legal authority and the
suggested fix shown to attorneys come from here, never from the model.

parts: "web" = website and marketing, "docs" = contracts and entity documents.
Citations have not been checked by an attorney (see CITATIONS_CHECKED).
"""

CITATIONS_CHECKED = False

SEVERITIES = ["Critical", "High", "Major", "Moderate", "Minor", "Informational"]

ITEMS = [
    # Advertising
    dict(id="ADV-1", area="Advertising", jurisdiction="Federal; NY; CA", severity="Critical", parts=["web"],
         title="Health benefit claim without support",
         look_for="Claims that a product or service cures, reverses, treats or guarantees a health result, 'clinically proven' or 'doctor recommended' claims, or specific success rates (for example '92% of members').",
         authority="FTC Act secs. 5 and 12 (15 U.S.C. 45, 52); FTC Health Products Compliance Guidance (Dec. 2022); N.Y. Gen. Bus. Law 349, 350; Cal. Bus. & Prof. Code 17200, 17500.",
         why="Health claims need competent and reliable scientific evidence. Numbers and guarantees are the claims regulators quote in complaints.",
         fix="Collect the study behind each claim. Remove or narrow any claim the evidence does not support."),
    dict(id="ADV-2", area="Advertising", jurisdiction="Federal", severity="Critical", parts=["web"],
         title="AI accuracy or performance claim",
         look_for="Claims about how accurate an AI or algorithm is, or that it beats or matches doctors, radiologists or clinicians.",
         authority="FTC Act sec. 5 (15 U.S.C. 45); FTC Health Products Compliance Guidance (Dec. 2022); FTC enforcement on AI claims (Operation AI Comply, Sept. 2024).",
         why="AI performance claims are advertising claims and need testing that matches the claim.",
         fix="Match each number to a validation study with the same population and use. Remove comparisons to clinicians unless tested head to head."),
    dict(id="ADV-3", area="Advertising", jurisdiction="Federal", severity="Major", parts=["web"],
         title="Testimonial or endorsement problem",
         look_for="Testimonials with specific results and no statement of typical results, paid or gifted influencers or ambassadors without a clear disclosure, reviews written or picked by the company, incentives for reviews.",
         authority="FTC Endorsement Guides (16 C.F.R. Part 255); FTC Rule on Consumer Reviews and Testimonials (16 C.F.R. Part 465).",
         why="Endorsers' paid ties must be disclosed and testimonials must reflect typical results.",
         fix="Add clear paid-partnership disclosures. Show typical results or drop the testimonial."),
    dict(id="ADV-4", area="Advertising", jurisdiction="Federal; CA; NY", severity="Major", parts=["web"],
         title="Subscription or cancellation terms",
         look_for="Automatic renewal or free trials that convert to paid without clear terms, cancellation only by phone, mail or written notice, or no refunds on recurring plans.",
         authority="Restore Online Shoppers' Confidence Act (15 U.S.C. 8401-8405); Cal. Bus. & Prof. Code 17600-17606; N.Y. Gen. Bus. Law 527, 527-a.",
         why="Recurring charges need clear terms, express consent and a simple way to cancel. California requires online cancellation for online sign-ups.",
         fix="Show renewal terms next to the purchase button and let users cancel online."),

    # FDA
    dict(id="FDA-1", area="FDA", jurisdiction="Federal", severity="Critical", parts=["web", "docs"],
         title="Claim of FDA approval, clearance or registration",
         look_for="Statements that a product or app is FDA approved, cleared, certified, registered or authorized. Skip accurate statements that something is NOT cleared.",
         authority="FD&C Act secs. 301, 502 (21 U.S.C. 331, 352); 21 C.F.R. 807.39.",
         why="Approval and clearance claims must match FDA's records. Registration and listing do not mean FDA approved anything.",
         fix="Check FDA's 510(k), De Novo and PMA databases. Correct or remove the claim."),
    dict(id="FDA-2", area="FDA", jurisdiction="Federal; EU", severity="Critical", parts=["web"],
         title="Software or wellness product making disease claims",
         look_for="An app, tracker, wearable, algorithm or AI said to diagnose, detect, screen for, predict, treat or prevent a disease or condition.",
         authority="FD&C Act sec. 201(h) (21 U.S.C. 321(h)); FD&C Act sec. 520(o) (21 U.S.C. 360j(o)); FDA, General Wellness: Policy for Low Risk Devices (guidance); EU Medical Device Regulation (EU) 2017/745.",
         why="Disease claims can make software a medical device that needs FDA clearance.",
         fix="Confirm the regulatory status. Rewrite as general wellness claims or seek clearance."),
    dict(id="FDA-3", area="FDA", jurisdiction="Federal", severity="Critical", parts=["web", "docs"],
         title="Clinical decision support outside the device exemption",
         look_for="Software that analyzes medical images or signals, gives time-critical alerts, works autonomously, or replaces clinician review or judgment.",
         authority="FD&C Act sec. 520(o)(1)(E) (21 U.S.C. 360j(o)(1)(E)); FDA, Clinical Decision Support Software (guidance).",
         why="Decision support is exempt only when a clinician can independently review the basis for the output. Image and signal analysis and time-critical alerts generally fall outside the exemption.",
         fix="Compare the product's real function with the four exemption criteria. Remove 'replaces' and 'autonomous' language unless the product is cleared for it."),

    # Privacy
    dict(id="PRIV-2", area="Privacy", jurisdiction="Federal; WA; CA", severity="Critical", parts=["web", "docs"],
         title="Health data shared or sold for advertising",
         look_for="Policy or contract text that allows selling, sharing or disclosing health, symptom, cycle, mood or similar data to advertisers, marketing partners or data brokers.",
         authority="FTC Act sec. 5; 16 C.F.R. Part 318; RCW 19.373.030 and 19.373.070 (consent; signed authorization to sell); Cal. Civ. Code 56.10 (CMIA); Cal. Civ. Code 1798.121 (CCPA sensitive personal information).",
         why="Washington requires separate consent to share consumer health data and a signed authorization to sell it. The FTC treats unconsented sharing as unfair.",
         fix="Stop the sharing or get separate, express consent. Update the policy to match actual practice."),
    dict(id="PRIV-3", area="Privacy", jurisdiction="Federal", severity="Major", parts=["web"],
         title="Absolute privacy promise",
         look_for="Promises such as 'we never share your data', '100% private', 'anonymous', or 'never leaves your device'.",
         authority="FTC Act sec. 5 (see In re Flo Health (2021); FTC v. GoodRx (2023)).",
         why="Absolute promises become deceptive the moment any data flow contradicts them.",
         fix="Compare the promise with the actual data flows and replace it with an accurate description."),
    dict(id="PRIV-4", area="Privacy", jurisdiction="Federal", severity="Major", parts=["web"],
         title="HIPAA certification or compliance claim",
         look_for="'HIPAA certified', 'HIPAA approved' or 'fully HIPAA compliant' claims.",
         authority="FTC Act sec. 5 (15 U.S.C. 45). HHS has no HIPAA certification program.",
         why="There is no HIPAA certification. The claim can mislead users about how their data is protected.",
         fix="Replace with a factual description of safeguards."),
    dict(id="PRIV-5", area="Privacy", jurisdiction="EU; WA", severity="Major", parts=["web"],
         title="Consent to health data assumed or bundled",
         look_for="Consent to collect or process health data assumed from using or browsing the service, pre-checked boxes, or consent bundled into general terms.",
         authority="GDPR arts. 4(11), 7, 9(2)(a); CJEU Planet49 (C-673/17); RCW 19.373.030.",
         why="Consent to health data processing must be explicit and separate from general terms.",
         fix="Use a separate, unticked consent step for health data."),
    dict(id="PRIV-6", area="Privacy", jurisdiction="EU", severity="Major", parts=["web", "docs"],
         title="EU data sent to the United States without a stated mechanism",
         look_for="Transfers or storage of EU or EEA users' data in the United States with no mention of the EU-U.S. Data Privacy Framework, standard contractual clauses or another mechanism.",
         authority="GDPR arts. 44-49; EU-U.S. Data Privacy Framework.",
         why="Transfers of EU personal data need a legal mechanism.",
         fix="Name the mechanism in the policy and in vendor contracts."),
    dict(id="PRIV-7", area="Privacy", jurisdiction="Federal; CA; EU", severity="Critical", parts=["web"],
         title="Children or teen users",
         look_for="Service aimed at or open to children under 13, or teens, such as 'ages 12 and up', middle schoolers, or teen plans.",
         authority="COPPA (15 U.S.C. 6501-6506); 16 C.F.R. Part 312; Cal. Civ. Code 1798.120(c); GDPR art. 8.",
         why="Under-13 users need verifiable parental consent. Several state and EU rules add duties for teens.",
         fix="Confirm actual user ages. Add parental consent flows or age gating."),
    dict(id="PRIV-8", area="Privacy", jurisdiction="IL; TX; WA", severity="Major", parts=["web", "docs"],
         title="Biometric data",
         look_for="Face scans, facial geometry, voiceprints, voice biomarkers, fingerprints, or iris scans.",
         authority="Illinois Biometric Information Privacy Act (740 ILCS 14/15); Tex. Bus. & Com. Code 503.001; RCW 19.375.",
         why="Illinois requires a written release and a public retention policy before collection, and allows private lawsuits.",
         fix="Confirm what is collected. Publish a retention policy and get written releases."),
    dict(id="PRIV-9", area="Privacy", jurisdiction="Federal", severity="Major", parts=["web", "docs"],
         title="Substance use disorder treatment records",
         look_for="Treatment for opioid, alcohol or other substance use disorder, including buprenorphine or MOUD programs.",
         authority="42 U.S.C. 290dd-2; 42 C.F.R. Part 2 (2024 final rule, compliance date Feb. 16, 2026).",
         why="Part 2 adds consent and redisclosure limits beyond HIPAA for these records.",
         fix="Confirm whether the program is federally assisted. Check consent forms and data flows against Part 2."),
    dict(id="PRIV-10", area="Privacy", jurisdiction="Federal", severity="Major", parts=["docs"],
         title="Business associate agreement problem",
         look_for="Breach notice later than 60 days or vague timing, missing subcontractor terms, or a business associate allowed to use PHI for its own purposes.",
         authority="45 C.F.R. 164.410, 164.502(e), 164.504(e).",
         why="HIPAA sets the required terms of a BAA, including breach notice without unreasonable delay and within 60 days.",
         fix="Amend the BAA to meet 164.504(e) and the 60-day limit."),
    dict(id="PRIV-11", area="Privacy", jurisdiction="Federal", severity="Critical", parts=["docs"],
         title="Vendor may use health data for its own purposes",
         look_for="Contract language letting a vendor or partner use customer or patient data for any purpose, product development, marketing, or under a perpetual license, or saying no BAA is needed while PHI is shared.",
         authority="45 C.F.R. 164.502(e), 164.504(e), 164.308(b); FTC Act sec. 5.",
         why="A vendor handling PHI needs a BAA and may only use PHI as the BAA allows.",
         fix="Limit data use to providing the service. Put a BAA in place where PHI is involved."),

    # Telehealth
    dict(id="TELE-1", area="Telehealth", jurisdiction="Federal", severity="Critical", parts=["web", "docs"],
         title="Online prescribing of controlled substances",
         look_for="Marketing or service descriptions involving controlled substances by telehealth: stimulants (Adderall, Vyvanse), benzodiazepines (Xanax), ketamine, testosterone, buprenorphine, phentermine.",
         authority="Ryan Haight Act (21 U.S.C. 829(e)); 21 C.F.R. 1306.04; DEA and HHS, Fourth Temporary Extension of COVID-19 Telemedicine Flexibilities for Prescription of Controlled Medications (Dec. 31, 2025), through Dec. 31, 2026.",
         why="Telehealth prescribing of controlled substances rests on temporary flexibilities that end Dec. 31, 2026 unless extended.",
         fix="Map each controlled substance to the rule that allows it and plan for the end of the flexibilities."),
    dict(id="TELE-2", area="Telehealth", jurisdiction="CA; TX; Federal", severity="Major", parts=["web"],
         title="Guaranteed or instant prescriptions",
         look_for="Promises of a prescription, guaranteed approval, prescriptions within minutes, or no visit or exam needed.",
         authority="Cal. Bus. & Prof. Code 2242; Tex. Occ. Code ch. 111; FTC Act sec. 5.",
         why="Prescribing needs an appropriate exam and medical indication. Promising the result suggests clinicians do not use judgment.",
         fix="Remove guarantees and describe the clinical evaluation."),
    dict(id="TELE-3", area="Telehealth", jurisdiction="State", severity="Minor", parts=["web"],
         title="Licensure or coverage claim",
         look_for="Claims of care in all 50 states, nationwide, or anywhere, by licensed clinicians.",
         authority="State medical and professional practice acts (clinician licensure in the patient's state).",
         why="Clinicians must be licensed where the patient is.",
         fix="Match the claim to the clinician licensure list."),

    # Fraud and abuse
    dict(id="FRAUD-1", area="Fraud and abuse", jurisdiction="Federal", severity="Critical", parts=["web", "docs"],
         title="Copay waiver or gifts to Medicare patients",
         look_for="Waiving or covering copays, coinsurance or deductibles, or gift cards, cash rewards or free items offered to patients, especially Medicare beneficiaries.",
         authority="Civil Monetary Penalties Law (42 U.S.C. 1320a-7a(a)(5)); Anti-Kickback Statute (42 U.S.C. 1320a-7b(b)).",
         why="Inducements to Medicare beneficiaries can bring civil penalties. Routine copay waivers are a known enforcement target.",
         fix="Stop routine waivers. Limit items to those that fit a CMP or AKS exception."),
    dict(id="FRAUD-2", area="Fraud and abuse", jurisdiction="Federal; CA", severity="Critical", parts=["web", "docs"],
         title="Payment tied to referrals",
         look_for="Fees, commissions or bonuses per patient, per referral or per enrollment paid to anyone who can refer patients, or revenue share with referral sources.",
         authority="Anti-Kickback Statute (42 U.S.C. 1320a-7b(b)); Stark Law (42 U.S.C. 1395nn); EKRA (18 U.S.C. 220); Cal. Bus. & Prof. Code 650.",
         why="Paying for referrals of federal health care program patients is a felony under the AKS.",
         fix="Restructure to fair market value fixed fees that fit a safe harbor."),
    dict(id="FRAUD-3", area="Fraud and abuse", jurisdiction="Federal", severity="Major", parts=["web", "docs"],
         title="Billing or reimbursement promises",
         look_for="Promises of revenue per patient, statements that every patient qualifies, or billing remote monitoring codes regardless of days of data or time spent.",
         authority="False Claims Act (31 U.S.C. 3729-3733); CMS Medicare Physician Fee Schedule remote monitoring code requirements; HHS-OIG report OEI-02-23-00260 (Sept. 2024).",
         why="Billing that ignores code requirements creates false claims risk for the company's customers and the company.",
         fix="Tie billing language to the code requirements and remove revenue promises."),

    # Corporate practice
    dict(id="CPOM-1", area="Corporate practice", jurisdiction="CA; NY; TX; IL", severity="Critical", parts=["web", "docs"],
         title="Lay company controls clinical decisions",
         look_for="A management company or non-physician entity that sets clinical protocols, prescribing rules, clinician hiring or firing, or treatment decisions, or a company presenting itself as the medical provider.",
         authority="Cal. Bus. & Prof. Code 2052, 2400; Cal. Corp. Code 13400 et seq.; state corporate practice of medicine doctrines (NY, TX, IL).",
         why="In corporate practice states, only licensed professionals or professional entities may control medical judgment.",
         fix="Move clinical control to the professional entity in the management agreement and on the website."),
    dict(id="CPOM-2", area="Corporate practice", jurisdiction="CA; NY", severity="Major", parts=["docs"],
         title="Percentage-based management fee",
         look_for="Management or service fees set as a percentage of the practice's revenue, collections or profits.",
         authority="Cal. Bus. & Prof. Code 650; N.Y. Educ. Law 6530(19) (fee splitting).",
         why="Percentage fees can be prohibited fee splitting in some states.",
         fix="Use a fixed fair market value fee supported by a valuation."),

    # AI
    dict(id="AI-1", area="AI", jurisdiction="IL; CA; NY; EU", severity="Critical", parts=["web"],
         title="AI presented as a therapist or clinician",
         look_for="An AI chatbot, coach or companion described as providing therapy, counseling or clinical care, using a clinician-like title, or not clearly disclosed as AI.",
         authority="Illinois Wellness and Oversight for Psychological Resources Act (Pub. Act 104-0054, 2025); Cal. AB 489 (2025); Cal. SB 243 (2025, companion chatbots); New York AI companion law (2025); EU AI Act art. 50.",
         why="Illinois bars AI from providing therapy. California bars AI from implying a health care license. Companion chatbots must disclose they are AI.",
         fix="Describe the AI as non-clinical support, disclose it is AI, and add crisis referral steps."),
    dict(id="AI-2", area="AI", jurisdiction="TX; CA; CO; EU", severity="Major", parts=["web", "docs"],
         title="AI used in care without disclosure",
         look_for="AI used to triage, recommend treatment, draft patient messages or make care or eligibility decisions, with no statement that patients are told.",
         authority="Texas Responsible Artificial Intelligence Governance Act (HB 149, 2025); Cal. Health & Safety Code 1339.75; Colorado Artificial Intelligence Act (Colo. Rev. Stat. 6-1-1701 et seq., as amended; see SB 26-189); EU AI Act (Reg. (EU) 2024/1689) art. 6 and Annex I, as amended by the 2026 Digital Omnibus.",
         why="Several states now require disclosure when AI is used in health care, and high-risk AI duties apply in Colorado and the EU.",
         fix="Add patient disclosure and document clinician review of AI output."),
    dict(id="AI-3", area="AI", jurisdiction="Federal; EU", severity="Major", parts=["web", "docs"],
         title="Patient data used to train AI",
         look_for="Use of patient, user or customer data, including de-identified or aggregated data, to train or improve AI models or for commercial products.",
         authority="45 C.F.R. 164.502(a)(3), 164.504(e)(2)(i), 164.514; FTC Act sec. 5; GDPR arts. 6, 9.",
         why="A business associate may use PHI only as its BAA allows, and de-identification must meet HIPAA's standard.",
         fix="Confirm the contract allows the use and that de-identification meets 164.514."),
    dict(id="AI-4", area="AI", jurisdiction="EU", severity="Major", parts=["web", "docs"],
         title="Health AI offered in the EU",
         look_for="AI or health software sold to or used by customers or users in the EU or EEA.",
         authority="EU AI Act (Reg. (EU) 2024/1689) art. 6(1) and Annex I, as amended by the 2026 Digital Omnibus; Reg. (EU) 2017/745 (MDR); GDPR art. 27.",
         why="AI that is or is part of a medical device is high-risk under the AI Act.",
         fix="Classify the product under MDR and the AI Act and confirm current deadlines."),

    # Contracts
    dict(id="CON-1", area="Contracts", jurisdiction="Contract", severity="Major", parts=["docs"],
         title="Change of control or assignment consent",
         look_for="Clauses requiring consent for assignment, merger or change of control, or allowing termination on a change of control.",
         authority="Contract term. Relevant to any acquisition or financing.",
         why="Key customers may be able to block or exit after the deal.",
         fix="List every consent needed and plan to obtain them before closing."),
    dict(id="CON-2", area="Contracts", jurisdiction="Contract", severity="Minor", parts=["docs"],
         title="Exclusivity or most favored customer clause",
         look_for="Exclusivity, non-compete or most favored customer pricing commitments.",
         authority="Contract term; Sherman Act sec. 1 (15 U.S.C. 1) if broad.",
         why="These limit what the company or a buyer can do after the deal.",
         fix="Note the scope and term for the buyer."),
    dict(id="CON-3", area="Contracts", jurisdiction="Contract", severity="Minor", parts=["docs"],
         title="Uncapped liability for data breaches",
         look_for="Unlimited liability or indemnity for data breaches, privacy or security failures.",
         authority="Contract term; breach costs under 45 C.F.R. 164.400-414 and state breach laws.",
         why="A single breach could create unlimited exposure.",
         fix="Negotiate a separate cap and check insurance."),

    # Corporate and IP
    dict(id="IP-1", area="Corporate and IP", jurisdiction="Federal", severity="Critical", parts=["docs"],
         title="Promise to assign IP instead of a present assignment",
         look_for="'Agrees to assign' or 'will assign' language for inventions or IP, rather than 'hereby assigns'.",
         authority="Bd. of Trs. of Leland Stanford Junior Univ. v. Roche Molecular Sys., 583 F.3d 832, 841-42 (Fed. Cir. 2009), aff'd, 563 U.S. 776 (2011); 35 U.S.C. 261.",
         why="A promise to assign may leave title with the founder or contractor.",
         fix="Get confirmatory assignments with 'hereby assigns' language."),
    dict(id="IP-2", area="Corporate and IP", jurisdiction="Federal", severity="Major", parts=["docs"],
         title="Contractor or founder keeps IP",
         look_for="A contractor, developer or founder retaining ownership, licensing core IP to the company, or broad excluded prior inventions.",
         authority="17 U.S.C. 101, 201(b), 204(a); 35 U.S.C. 261.",
         why="The company may not own its core product.",
         fix="Get an assignment of the retained IP."),
    dict(id="ENT-1", area="Corporate and IP", jurisdiction="Delaware; Federal", severity="Major", parts=["docs"],
         title="Equity issuance problem",
         look_for="Ratification of earlier stock or option issuances, shares issued beyond authorized shares, or options priced below fair market value or without a 409A valuation.",
         authority="Del. Code tit. 8, secs. 152, 153, 204, 205; 26 U.S.C. 409A; Treas. Reg. 1.409A-1(b)(5).",
         why="Defective issuances and mispriced options are common closing problems.",
         fix="Confirm the cap table and ratify under section 204 where needed."),
]

from . import inventory

# Keep legacy document rules available for saved reviews and document diligence.
ITEMS.extend(dict(i) for i in inventory.ITEMS)

BY_ID = {i["id"]: i for i in ITEMS}
AREAS = sorted({i["area"] for i in ITEMS}, key=lambda a: [i["area"] for i in ITEMS].index(a))
PART_NAMES = {"web": "Website and marketing", "docs": "Contracts and entity documents"}


def item_of(issue):
    """The checklist item for an issue: the copy saved with the issue, or the current item."""
    return issue.get("item") or BY_ID.get(issue["item_id"]) or {
        "id": issue["item_id"], "area": "Removed", "title": issue["item_id"], "severity": issue.get("severity", "Major"),
        "jurisdiction": "", "authority": "", "why": "", "fix": "", "look_for": "", "parts": []}


def items_for(part):
    return [i for i in ITEMS if part in i["parts"]]


def suggested_fix(issue):
    """Only counsel-entered remediation is shown or exported. Research defaults are not vetted fixes."""
    return issue.get('remediation', '').strip()
