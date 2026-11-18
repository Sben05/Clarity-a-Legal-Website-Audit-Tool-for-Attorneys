from common import (baa, board_consent, bylaws, cap_table, certificate, cloud_agreement, contract, founder_stock,
                    privacy_policy, safe, terms)

c = dict(legal="Tidemark Remote Care, Inc.", short="Tidemark", product="Tidemark remote patient monitoring service",
         date="June 20, 2026", privacy_email="privacy@tidemark.example", support_email="care@tidemark.example",
         address="1500 Main Street, Dallas, TX 75201", ceo="Robert Haines", founded="January 11, 2021")
PRACTICE = "North Texas Family Medicine, P.A."

website = [
    ("index.html", "Home", [
        "# Care between visits",
        "Tidemark helps your doctor keep track of your blood pressure, weight and blood sugar at home.",
        "Your readings go to your doctor's care team, who call you if something changes.",
        "[button] See if you qualify",
    ], ["https://www.tidemark.example/static/site.js"]),
    ("for-patients.html", "For patients", [
        "# For patients",
        "You get a cellular blood pressure cuff that sends readings automatically. No Wi-Fi needed.",
        "[[FRAUD-1|Medicare covers it, and we waive your copay, so it costs you nothing.]]",
        "[[FRAUD-1|Enroll today and get a $50 gift card.]]",
        "[button] Enroll now",
    ], ["https://connect.facebook.net/en_US/fbevents.js"]),
    ("devices.html", "Devices", [
        "# Our devices",
        "- Blood pressure cuff",
        "- Weight scale",
        "- Glucose meter",
        "- Pulse oximeter",
        "[[FRAUD-1|Every member also gets a free tablet to keep.]]",
        "[[FDA-2|Tidemark's algorithm detects heart failure before symptoms appear.]]",
    ], []),
    ("for-practices.html", "For practices", [
        "# For practices",
        "Tidemark supplies devices, patient onboarding and a monitoring dashboard. Your clinicians review readings and decide on care.",
        "[[FRAUD-3|Earn up to $150 per patient per month with no extra staff.]]",
        "[[FRAUD-3|Bill 99454 every month regardless of how many days of readings the patient sends.]]",
    ], []),
    ("medicare.html", "Medicare", [
        "# Remote monitoring and Medicare",
        "Medicare Part B covers remote patient monitoring when your doctor orders it.",
        "[[ADV-1|Patients on Tidemark have 50% fewer hospital visits.]]",
        "Standard Part B cost sharing applies. Your doctor's office will explain your costs.",
    ], []),
    ("faq.html", "FAQ", [
        "# Questions",
        "## Who sees my readings?",
        "[[PRIV-3|We never share your health readings with anyone.]]",
        "## What if my cuff stops working?",
        "Call us and we will send a replacement.",
        "## Is this an emergency service?",
        "No. If you have chest pain or trouble breathing, call 911.",
    ], []),
    ("about.html", "About", [
        "# About Tidemark",
        "Tidemark was founded in Dallas in 2021 by a nurse and a software engineer.",
        "We work with more than 300 primary care practices in 12 states.",
    ], []),
    ("privacy.html", "Privacy Policy", privacy_policy(c, {
        "collect": "We collect contact details and the device readings your doctor asks us to collect.",
        "share": "We share readings with your doctor's practice. When we act for a practice, we follow our business associate agreement and HIPAA.",
        "children": "The service is for adults.",
    }), []),
    ("terms.html", "Terms of Service", terms(c, {
        "billing": "Monitoring is billed by your doctor's practice to Medicare or your insurer.",
        "refunds": "Return devices within 30 days after your monitoring ends.",
    }), []),
]

files = [
    ("marketing/postcard-mailer.txt", [
        "# Postcard to Medicare members, Dallas County",
        "Keep your blood pressure in check from home.",
        "[[FRAUD-1|Sign up and receive a free blood pressure monitor plus a $25 gift card.]]",
        "Call 1-800-555-0199.",
    ]),
    ("marketing/physician-email.html", [
        "# Grow your practice with remote monitoring",
        "Dr. Patel,",
        "[[FRAUD-2|Tidemark pays referring practices $40 for every patient they enroll.]]",
        "[button] Book a call",
    ]),
    ("marketing/radio-script.txt", [
        "# 30-second radio spot",
        "Announcer: Worried about your blood pressure?",
        "[[ADV-1|Doctors recommend Tidemark, and members lower their blood pressure in just 30 days.]]",
        "Call today to learn more.",
    ]),
    ("marketing/sales-one-pager.txt", [
        "# Tidemark for primary care",
        "[[FRAUD-3|Practices generate $1,800 per patient per year in new revenue.]]",
        "Tidemark handles device logistics and onboarding calls.",
    ]),
    ("marketing/facebook-ads.txt", [
        "# Facebook ads",
        "Ad 1: Ask your doctor if remote monitoring is right for you.",
        "Ad 2: Tidemark cuffs send readings to your doctor's team. No Wi-Fi needed.",
    ]),
    ("contracts/practice-services-agreement.txt", contract(c, "Practice Services Agreement", PRACTICE,
        "This Agreement is between Tidemark Remote Care, Inc. (\"Tidemark\") and %s (\"Practice\"), effective March 1, 2024." % PRACTICE, [
            "## 1. Services",
            "Tidemark will supply devices, onboard patients and provide monitoring software.",
            "## 2. Clinical responsibility",
            "Practice clinicians order monitoring and make all clinical decisions.",
            "## 3. Fees",
            "[[CPOM-2|Practice will pay Tidemark fifty percent (50%) of all remote monitoring reimbursement Practice collects.]]",
        ])),
    ("contracts/community-marketing-agreement.txt", contract(c, "Community Outreach Agreement", "Golden Years Insurance Agency LLC",
        "This Agreement is between Tidemark Remote Care, Inc. and Golden Years Insurance Agency LLC (\"Agent\"), effective May 1, 2025.", [
            "## 1. Outreach",
            "Agent will present Tidemark at senior centers and to Agent's Medicare clients.",
            "## 2. Compensation",
            "[[FRAUD-2|Tidemark will pay Agent $75 for each Medicare beneficiary who enrolls.]]",
        ])),
    ("contracts/baa-practice.txt", baa(c, PRACTICE, {"ba": "Tidemark Remote Care, Inc."})),
    ("contracts/device-supply-agreement.txt", contract(c, "Device Supply Agreement", "Vitalink Devices Co.",
        "This Agreement is between Tidemark Remote Care, Inc. (\"Buyer\") and Vitalink Devices Co. (\"Supplier\"), effective August 1, 2023.", [
            "## 1. Supply",
            "Supplier will supply cellular blood pressure cuffs, scales and glucose meters.",
            "## 2. Exclusivity",
            "[[CON-2|Buyer will purchase remote monitoring devices exclusively from Supplier for five years.]]",
            "## 3. Warranty",
            "Supplier warrants that each device has the FDA clearance listed in Schedule A.",
        ])),
    ("contracts/cloud-services-agreement.txt", cloud_agreement(c, {})),
    ("contracts/call-center-agreement.txt", contract(c, "Call Center Services Agreement", "Prairie Contact Solutions LLC",
        "This Agreement is between Tidemark Remote Care, Inc. and Prairie Contact Solutions LLC (\"Vendor\"), effective October 1, 2024.", [
            "## 1. Services",
            "Vendor will make onboarding and check-in calls to patients.",
            "## 2. Data",
            "[[PRIV-11|Vendor may use patient contact lists and call notes for its own marketing campaigns.]]",
        ])),
    ("contracts/health-plan-agreement.txt", contract(c, "Vendor Services Agreement", "Lone Star Advantage Health Plan",
        "This Agreement is between Tidemark Remote Care, Inc. and Lone Star Advantage Health Plan (\"Plan\"), effective January 1, 2026.", [
            "## 1. Services",
            "Tidemark will provide monitoring support for Plan members referred by their physicians.",
            "## 2. Assignment",
            "[[CON-1|Tidemark may not assign this Agreement, including by merger or change of control, without Plan's prior written consent.]]",
        ])),
    ("entity/certificate-of-incorporation.txt", certificate(c)),
    ("entity/bylaws.txt", bylaws(c)),
    ("entity/board-consent-2025.txt", board_consent(c, {"extra": [
        "## Ratification",
        "[[ENT-1|RESOLVED, that the Board ratifies the grant of options to purchase 150,000 shares to sales staff in 2024, which were granted before the Board approved them.]]",
    ]})),
    ("entity/founder-stock-purchase.txt", founder_stock(c, {})),
    ("entity/safe-granite-bay.txt", safe(c, {})),
    ("entity/cap-table.txt", cap_table(c, {})),
]

COMPANY = dict(matter="1045-004", slug="tidemark", prefix="TID", company="Tidemark Remote Care",
               business="Remote patient monitoring marketed to Medicare beneficiaries",
               facts=c, website=website, files=files)
