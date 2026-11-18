"""Shared document templates for the test companies.

Planted issues are written [[ITEM-ID|exact text]]. Several ids: [[ID1,ID2|text]].
Anything a template does not plant is meant to be clean.
"""

NOTE = "Synthetic test document. Fictional company created for testing."


def privacy_policy(c, s):
    """s: slots. Defaults are clean."""
    return [
        "# Privacy Policy",
        "Last updated: %s" % c["date"],
        "%s (\"%s\", \"we\") provides the %s. This policy explains what we collect and how we use it." % (c["legal"], c["short"], c["product"]),
        "## Information we collect",
        s.get("collect", "We collect account details such as name, email and date of birth, and the health information you choose to enter."),
        s.get("collect2", "We collect device information such as browser type and IP address to keep the service secure."),
        "## How we use information",
        "We use information to provide and improve the service, to communicate with you, and to meet legal obligations.",
        s.get("use", "We do not use health information for advertising."),
        "## Sharing",
        s.get("share", "We share information with service providers who process it for us under contract, and when required by law."),
        s.get("share2", "We do not sell personal information."),
        "## Cookies and similar technologies",
        s.get("cookies", "We use cookies that are needed to run the site. With your permission we also use analytics cookies. You can change your choice at any time in Cookie settings."),
        "## Your choices and rights",
        s.get("rights", "Depending on where you live, you may have rights to access, correct, delete or port your information. Email %s to make a request." % c["privacy_email"]),
        "## Data security and retention",
        s.get("security", "We use administrative, technical and physical safeguards. No system is perfectly secure."),
        "We keep information while your account is open and for up to two years after, unless the law requires longer.",
        "## Where we store data",
        s.get("storage", "We store data on servers in the United States."),
        "## Children",
        s.get("children", "The service is for adults 18 and older. We do not knowingly collect information from children."),
        "## Changes and contact",
        "We will post changes on this page. Questions: %s, %s." % (c["privacy_email"], c["address"]),
    ] + s.get("extra", [])


def terms(c, s):
    return [
        "# Terms of Service",
        "Last updated: %s" % c["date"],
        "These terms govern your use of the %s offered by %s." % (c["product"], c["legal"]),
        "## Eligibility",
        s.get("eligibility", "You must be 18 or older to create an account."),
        "## The service",
        s.get("service", "The service provides information and tools. It is not a substitute for professional medical advice. In an emergency, call 911."),
        "## Subscriptions and payment",
        s.get("billing", "Paid plans renew each month until canceled. You can cancel at any time in Account settings, and cancellation takes effect at the end of the current period."),
        s.get("refunds", "If you are not satisfied within the first 14 days, contact us for a full refund."),
        "## Your content",
        "You keep ownership of content you submit. You grant us a license to use it only to provide the service to you.",
        "## Disclaimers and limitation of liability",
        "The service is provided as is, to the extent the law allows. Our total liability is limited to the amount you paid in the 12 months before the claim.",
        "## Disputes",
        s.get("disputes", "These terms are governed by the laws of the State of Delaware. Disputes will be resolved in the state or federal courts in Delaware."),
        "## Contact",
        "Questions about these terms: %s." % c["support_email"],
    ]


def _standard_tail(c, other):
    return [
        "## Confidentiality",
        "Each party will protect the other party's Confidential Information with at least reasonable care and use it only to perform this Agreement.",
        "## Governing law",
        "This Agreement is governed by the laws of the State of Delaware, without regard to conflict of laws rules.",
        "## Entire agreement",
        "This Agreement is the entire agreement of the parties on its subject and replaces all prior discussions. Amendments must be in writing and signed by both parties.",
        "## Signatures",
        "%s. By: %s, %s." % (c["legal"], c["ceo"], "Chief Executive Officer"),
        "%s. By: authorized signatory." % other,
    ]


def contract(c, title, other, intro, sections, tail=True):
    out = ["# " + title, NOTE, intro]
    out += sections
    if tail:
        out += _standard_tail(c, other)
    return out


def baa(c, covered, s):
    return contract(c, "Business Associate Agreement", covered,
        "This Business Associate Agreement is entered into on %s between %s (\"Covered Entity\") and %s (\"Business Associate\")." % (s.get("date", "March 1, 2025"), covered, s.get("ba", c["legal"])),
        [
            "## 1. Permitted uses and disclosures",
            s.get("uses", "Business Associate may use and disclose Protected Health Information only to perform the services in the Services Agreement and as required by law."),
            "## 2. Safeguards",
            "Business Associate will use appropriate safeguards and comply with Subpart C of 45 C.F.R. Part 164 for electronic Protected Health Information.",
            "## 3. Reporting",
            s.get("breach", "Business Associate will report any Breach of Unsecured Protected Health Information to Covered Entity without unreasonable delay and in no case later than ten (10) business days after discovery."),
            "## 4. Subcontractors",
            "Business Associate will ensure that any subcontractor that handles Protected Health Information agrees in writing to the same restrictions and conditions.",
            "## 5. Individual rights",
            "Business Associate will make Protected Health Information available for access, amendment and accounting as required by 45 C.F.R. 164.524, 164.526 and 164.528.",
            "## 6. Term and termination",
            "On termination, Business Associate will return or destroy all Protected Health Information, if feasible.",
        ])


def cloud_agreement(c, s):
    return contract(c, "Cloud Services Agreement", "Northfield Cloud Services LLC",
        "This Cloud Services Agreement is between Northfield Cloud Services LLC (\"Provider\") and %s (\"Customer\"), effective %s." % (c["legal"], s.get("date", "January 15, 2024")),
        [
            "## 1. Services",
            s.get("hosting", "Provider will host Customer's applications and data in Provider's data centers."),
            "## 2. Customer data",
            s.get("data", "Provider will access Customer Data only to provide the services. Provider has signed the Business Associate Agreement attached as Exhibit B."),
            "## 3. Fees",
            "Customer will pay the fees in the Order Form, monthly in arrears.",
            "## 4. Limitation of liability",
            s.get("liability", "Each party's total liability is limited to the fees paid in the 12 months before the claim."),
            "## 5. Term",
            "The initial term is three years and renews for one-year terms unless either party gives 90 days' notice.",
        ])


def contractor_agreement(c, s):
    return contract(c, "Independent Contractor Agreement", s.get("contractor", "Brightline Dev Studio LLC"),
        "This Agreement is between %s (\"Company\") and %s (\"Contractor\"), effective %s." % (c["legal"], s.get("contractor", "Brightline Dev Studio LLC"), s.get("date", "June 1, 2023")),
        [
            "## 1. Services",
            s.get("services", "Contractor will design and build the Company's mobile application as described in Statement of Work No. 1."),
            "## 2. Payment",
            "Company will pay Contractor the fixed fees in each Statement of Work within 30 days of invoice.",
            "## 3. Ownership of work product",
            s.get("ip", "Contractor hereby assigns to Company all right, title and interest in all work product, code and inventions created under this Agreement."),
            s.get("ip2", "Contractor will sign any further documents Company reasonably requests to record this assignment."),
            "## 4. Independent contractor",
            "Contractor is an independent contractor and is responsible for its own taxes and insurance.",
        ])


def certificate(c):
    return [
        "# Amended and Restated Certificate of Incorporation of %s" % c["legal"],
        NOTE,
        "## Article I",
        "The name of the corporation is %s." % c["legal"],
        "## Article II",
        "The registered office of the corporation in the State of Delaware is 251 Little Falls Drive, Wilmington, Delaware 19808.",
        "## Article III",
        "The purpose of the corporation is to engage in any lawful act or activity for which corporations may be organized under the General Corporation Law of Delaware.",
        "## Article IV",
        "The corporation is authorized to issue 15,000,000 shares of Common Stock, $0.00001 par value, and 5,000,000 shares of Preferred Stock, $0.00001 par value, of which 4,200,000 are designated Series Seed Preferred Stock.",
        "## Article V",
        "The number of directors is fixed by the Bylaws. Elections of directors need not be by written ballot.",
        "## Article VI",
        "To the fullest extent permitted by law, a director will not be personally liable to the corporation for monetary damages for breach of fiduciary duty.",
    ]


def bylaws(c):
    return [
        "# Bylaws of %s" % c["legal"],
        NOTE,
        "## Article 1. Offices",
        "The corporation's principal office is at %s." % c["address"],
        "## Article 2. Stockholders",
        "The annual meeting of stockholders is held at a time set by the Board. Stockholders may act by written consent as allowed by Section 228 of the Delaware General Corporation Law.",
        "## Article 3. Directors",
        "The Board consists of three directors. A majority of directors is a quorum.",
        "## Article 4. Officers",
        "The officers are a Chief Executive Officer, a Secretary and any other officers the Board appoints.",
        "## Article 5. Stock",
        "Shares may be certificated or uncertificated. Transfers are recorded on the corporation's books.",
        "## Article 6. Indemnification",
        "The corporation will indemnify its directors and officers to the fullest extent permitted by Delaware law.",
    ]


def board_consent(c, s):
    return [
        "# Action by Unanimous Written Consent of the Board of Directors of %s" % c["legal"],
        NOTE,
        "The undersigned, being all of the directors of %s, a Delaware corporation, adopt the following resolutions by written consent under Section 141(f) of the Delaware General Corporation Law, effective %s." % (c["legal"], s.get("date", "April 10, 2025")),
        "## Approval of option grants",
        s.get("options", "RESOLVED, that the Board grants the stock options listed on Exhibit A, each with an exercise price equal to $0.42 per share, the fair market value of the Common Stock as determined by the independent 409A valuation dated March 31, 2025."),
        "## Approval of financial statements",
        "RESOLVED, that the Board approves the unaudited financial statements for the year ended December 31, 2024.",
        "## General authority",
        "RESOLVED, that the officers are authorized to take all actions needed to carry out these resolutions.",
    ] + s.get("extra", [])


def founder_stock(c, s):
    return [
        "# Founder Stock Purchase Agreement",
        NOTE,
        "This Agreement is made on %s between %s (\"Company\") and %s (\"Founder\")." % (s.get("date", c["founded"]), c["legal"], s.get("founder", c["ceo"])),
        "## 1. Purchase",
        "Founder buys 4,000,000 shares of Common Stock at $0.00001 per share.",
        "## 2. Vesting",
        "The shares vest over four years with a one-year cliff. Unvested shares are subject to repurchase at cost if Founder's service ends.",
        "## 3. Technology assignment",
        s.get("ip", "Founder hereby assigns to the Company all right, title and interest in the technology described in Exhibit A, including all related intellectual property."),
        "## 4. Section 83(b)",
        "Founder will file an election under Section 83(b) of the Internal Revenue Code within 30 days.",
        "## 5. Miscellaneous",
        "This Agreement is governed by the laws of the State of Delaware.",
    ]


def safe(c, s):
    return [
        "# Simple Agreement for Future Equity",
        NOTE,
        "THIS CERTIFIES THAT in exchange for the payment by %s (the \"Investor\") of %s (the \"Purchase Amount\") on %s, %s (the \"Company\") issues to the Investor the right to certain shares of the Company's Capital Stock." % (
            s.get("investor", "Granite Bay Ventures II, L.P."), s.get("amount", "$750,000"), s.get("date", "September 3, 2024"), c["legal"]),
        "The Post-Money Valuation Cap is %s." % s.get("cap", "$12,000,000"),
        "## 1. Events",
        "Equity Financing. If there is an Equity Financing before the termination of this Safe, this Safe will automatically convert into Safe Preferred Stock.",
        "Liquidity Event. If there is a Liquidity Event before the termination of this Safe, the Investor will receive the greater of the Purchase Amount and the conversion amount.",
        "## 2. Company representations",
        "The Company is a corporation duly organized, validly existing and in good standing under the laws of Delaware.",
        "## 3. Miscellaneous",
        "This Safe is governed by the laws of the State of Delaware.",
    ] + s.get("extra", [])


def cap_table(c, s):
    return [
        "# Capitalization Summary",
        NOTE,
        "%s. As of %s." % (c["legal"], s.get("date", "June 30, 2025")),
        "## Common Stock",
        "Founders: 8,000,000 shares. Employees and advisors (exercised options): 410,000 shares.",
        "## Preferred Stock",
        "Series Seed Preferred Stock: 3,900,000 shares issued of 4,200,000 authorized.",
        "## Equity incentive plan",
        s.get("plan", "2023 Equity Incentive Plan: 2,000,000 shares reserved; 1,340,000 subject to outstanding options; 250,000 available."),
        "## Convertible securities",
        s.get("convertibles", "Outstanding SAFEs: $750,000 at a $12,000,000 post-money valuation cap."),
    ] + s.get("extra", [])
