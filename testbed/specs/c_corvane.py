from common import (baa, board_consent, bylaws, cap_table, certificate, cloud_agreement, contract, contractor_agreement,
                    founder_stock, privacy_policy, safe, terms)

c = dict(legal="Corvane Clinical AI, Inc.", short="Corvane", product="Corvane clinical software",
         date="May 1, 2026", privacy_email="privacy@corvane.example", support_email="support@corvane.example",
         address="200 Clarendon Street, Boston, MA 02116", ceo="Daniel Mercer", founded="October 3, 2020")
HS = "Lakeshore Health System"

website = [
    ("index.html", "Home", [
        "# Clinical AI for hospitals",
        "Corvane builds software that helps care teams find patients who need attention.",
        "[[ADV-2|Corvane detects sepsis six hours earlier than clinicians, with 97% accuracy.]]",
        "Used by 40 hospitals across 9 health systems.",
        "[button] Request a demo",
    ], []),
    ("platform.html", "Platform", [
        "# The Corvane platform",
        "Corvane connects to your EHR through standard interfaces and runs in your cloud or ours.",
        "[[AI-3|Every deployment improves Corvane's models: we train on de-identified data from all customer sites.]]",
        "Each model has a model card describing its data, intended use and known limits.",
    ], []),
    ("sentinel.html", "Corvane Sentinel", [
        "# Corvane Sentinel",
        "Sentinel watches vital signs and lab results for early signs of sepsis.",
        "[[FDA-3|Sentinel sends real-time alerts when a patient is about to deteriorate, so nurses can start treatment without waiting for physician review.]]",
        "[[FDA-1|Corvane Sentinel is FDA cleared.]]",
    ], []),
    ("read.html", "Corvane Read", [
        "# Corvane Read",
        "[[FDA-3|Corvane Read analyzes chest CT images and autonomously flags pulmonary nodules, replacing the need for a second radiologist read.]]",
        "[[ADV-2|In internal testing, Read outperformed board-certified radiologists.]]",
        "Read integrates with major PACS vendors.",
    ], []),
    ("evidence.html", "Evidence", [
        "# Evidence",
        "Sentinel was evaluated in a retrospective study of 48,210 adult inpatient encounters at three hospitals.",
        "Sensitivity was 0.81 and specificity was 0.88 at the default threshold. Results may differ in other populations.",
        "The study was not randomized. A prospective study began in 2026.",
        "Download the study summary (PDF).",
    ], []),
    ("health-systems.html", "For health systems", [
        "# For health systems",
        "[[FRAUD-3|Hospitals using Sentinel capture an additional $1.2 million a year in reimbursement.]]",
        "[[AI-4|Corvane Read is now live in hospitals in Germany and the Netherlands.]]",
        "Implementation takes about 12 weeks.",
    ], []),
    ("security.html", "Security", [
        "# Security",
        "[[PRIV-4|Corvane is HIPAA certified and SOC 2 compliant.]]",
        "Data is encrypted in transit and at rest. Customers can choose single-tenant hosting.",
        "We sign a business associate agreement with every customer.",
    ], []),
    ("about.html", "About", [
        "# About Corvane",
        "Corvane was founded in 2020 by an emergency physician and a machine learning researcher.",
        "We are based in Boston and employ 85 people.",
        "Our clinical advisory board includes physicians from academic and community hospitals.",
    ], []),
    ("privacy.html", "Privacy Policy", privacy_policy(c, {
        "collect": "This policy covers visitors to our website. We collect contact details you submit in forms.",
        "collect2": "Patient information processed for our customers is governed by our customer agreements and business associate agreements.",
        "use": "We use website contact details to respond to inquiries.",
        "children": "Our website is meant for health care professionals.",
    }), []),
    ("terms.html", "Terms of Use", terms(c, {
        "eligibility": "This website is meant for health care organizations and professionals.",
        "service": "Website content is general information about Corvane's products.",
        "billing": "Products are licensed only under a signed customer agreement.",
        "refunds": "No fees are charged for website use.",
    }), []),
]

files = [
    ("marketing/webinar-email.html", [
        "# Webinar: AI in the emergency department",
        "Join Corvane's chief medical officer on June 18.",
        "[[ADV-2|Learn why our AI is more accurate than your ED physicians at spotting sepsis.]]",
        "[button] Register",
    ]),
    ("marketing/conference-one-pager.txt", [
        "# Corvane at HLTH 2026",
        "[[FDA-1|Corvane Read is FDA registered and ready for deployment.]]",
        "Visit booth 1142 for a live demo.",
    ]),
    ("marketing/linkedin-posts.txt", [
        "# LinkedIn posts",
        "Post 1: We are proud to welcome Lakeshore Health System as a Corvane partner.",
        "Post 2: Our CMO will speak at the AMIA annual symposium about clinician oversight of AI tools.",
        "Post 3: We are hiring data engineers in Boston.",
    ]),
    ("marketing/press-release.txt", [
        "# Corvane launches Read for emergency triage",
        "BOSTON, April 2, 2026. Corvane Clinical AI, Inc. today launched Corvane Read.",
        "[[FDA-3|Read is the first fully autonomous AI for emergency imaging triage.]]",
        "Read is available to health systems in the United States.",
    ]),
    ("marketing/case-study.txt", [
        "# Case study: Lakeshore Health System",
        "Lakeshore deployed Sentinel in four hospitals in 2025.",
        "[[ADV-1|Sentinel cut sepsis deaths by 30% in the first year.]]",
        "Lakeshore's quality team tracked results with its own data.",
    ]),
    ("contracts/master-subscription-agreement-lakeshore.txt", contract(c, "Master Subscription Agreement", HS,
        "This Agreement is between Corvane Clinical AI, Inc. (\"Corvane\") and %s (\"Customer\"), effective July 1, 2025." % HS, [
            "## 1. Subscription",
            "Corvane grants Customer a subscription to use Sentinel at the hospitals listed in the Order Form.",
            "## 2. Pricing",
            "[[CON-2|Corvane will give Customer prices at least as favorable as those offered to any other customer of similar size.]]",
            "## 3. Liability",
            "[[CON-3|The limitation of liability does not apply to Corvane's obligations for data breaches, and Corvane's liability for data breaches is unlimited.]]",
            "## 4. Assignment",
            "[[CON-1|A change of control of Corvane is deemed an assignment, and Customer may terminate this Agreement on 30 days' notice after any change of control.]]",
        ])),
    ("contracts/baa-lakeshore.txt", baa(c, HS, {
        "ba": "Corvane Clinical AI, Inc.",
        "uses": "[[AI-3,PRIV-10|Business Associate may use Protected Health Information to create de-identified data and may use that data to develop and commercialize its products.]]",
    })),
    ("contracts/master-subscription-agreement-riverside.txt", contract(c, "Master Subscription Agreement", "Riverside Medical Center",
        "This Agreement is between Corvane Clinical AI, Inc. and Riverside Medical Center (\"Customer\"), effective February 1, 2026.", [
            "## 1. Subscription",
            "Corvane grants Customer a subscription to use Sentinel at one hospital.",
            "## 2. Fees",
            "Customer will pay the annual fee in the Order Form.",
            "## 3. Liability",
            "Each party's liability is limited to the fees paid in the 12 months before the claim, except for indemnity obligations, which are limited to three times that amount.",
        ])),
    ("contracts/cloud-services-agreement.txt", cloud_agreement(c, {})),
    ("contracts/data-labeling-agreement.txt", contract(c, "Data Annotation Services Agreement", "Labelcraft Services Pvt. Ltd.",
        "This Agreement is between Corvane Clinical AI, Inc. and Labelcraft Services Pvt. Ltd. (\"Vendor\"), effective August 8, 2024.", [
            "## 1. Services",
            "Vendor will annotate chest CT images supplied by Corvane.",
            "## 2. Data",
            "[[PRIV-11|Images may include patient names and dates of birth in the image headers. Vendor is not required to sign a business associate agreement.]]",
        ])),
    ("contracts/contractor-agreement-ml.txt", contractor_agreement(c, {
        "contractor": "Dr. Aaron Feld",
        "services": "Contractor will design machine learning models for Corvane Read.",
        "ip": "[[IP-1|Contractor will assign to Company any inventions Contractor makes in performing the services.]]",
        "ip2": "Contractor will keep Company's data confidential.",
    })),
    ("contracts/eu-distribution-agreement.txt", contract(c, "Distribution Agreement", "MedVantage B.V.",
        "This Agreement is between Corvane Clinical AI, Inc. and MedVantage B.V. (\"Distributor\"), effective January 5, 2026.", [
            "## 1. Appointment",
            "[[AI-4|Corvane appoints Distributor to market and sell Corvane Read to hospitals in the European Union.]]",
            "## 2. Regulatory",
            "Distributor will notify Corvane of any customer complaints within five days.",
        ])),
    ("entity/certificate-of-incorporation.txt", certificate(c)),
    ("entity/bylaws.txt", bylaws(c)),
    ("entity/board-consent-2025.txt", board_consent(c, {})),
    ("entity/founder-stock-purchase.txt", founder_stock(c, {
        "founder": "Dr. Lena Brandt",
        "ip": "[[IP-2|Founder retains ownership of the Sentinel algorithm she developed at Midwest University and grants the Company a non-exclusive license to use it.]]",
    })),
    ("entity/safe-granite-bay.txt", safe(c, {})),
    ("entity/cap-table.txt", cap_table(c, {})),
]

COMPANY = dict(matter="1045-003", slug="corvane", prefix="COR", company="Corvane Clinical AI",
               business="AI clinical decision support vendor selling to health systems",
               facts=c, website=website, files=files)
