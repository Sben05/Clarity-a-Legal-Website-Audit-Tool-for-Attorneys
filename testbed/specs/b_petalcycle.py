from common import (board_consent, bylaws, cap_table, certificate, cloud_agreement, contract, contractor_agreement,
                    founder_stock, privacy_policy, safe, terms)

c = dict(legal="Petalcycle, Inc.", short="Petalcycle", product="Petalcycle period and cycle tracking app",
         date="July 12, 2026", privacy_email="privacy@petalcycle.example", support_email="support@petalcycle.example",
         address="88 Brannan Street, San Francisco, CA 94107", ceo="Priya Natarajan", founded="May 9, 2021")

website = [
    ("index.html", "Home", [
        "# Know your cycle",
        "Track your period, symptoms and moods in one private place.",
        "[[ADV-2|Petalcycle's AI predicts your fertile window with 99% accuracy.]]",
        "[[PRIV-3|Your cycle data never leaves your phone.]]",
        "Free to download. Petalcycle Plus is $7.99 per month.",
        "[button] Download the app",
    ], ["https://connect.facebook.net/en_US/fbevents.js"]),
    ("features.html", "Features", [
        "# Features",
        "- Period and ovulation predictions",
        "- Symptom and mood logging",
        "- Reminders for pills and appointments",
        "- Reports you can share with your doctor",
        "[[FDA-2|Our symptom checker screens for PCOS and endometriosis and tells you when to see a doctor.]]",
        "[[FDA-2|Petalcycle Plus can be used as natural birth control, with no hormones and no side effects.]]",
    ], ["https://analytics.tiktok.com/i18n/pixel/events.js"]),
    ("teens.html", "Petalcycle Teen", [
        "# Petalcycle Teen",
        "[[PRIV-7|Petalcycle Teen is made for girls ages 12 and up, with a free plan for middle schoolers.]]",
        "Learn what is normal, track your first periods, and get reminders before your period starts.",
        "Teen accounts include articles reviewed by pediatric nurses.",
    ], []),
    ("science.html", "Our science", [
        "# Our science",
        "Petalcycle's predictions use the dates you log and, if you choose, your basal body temperature.",
        "[[ADV-1|Clinically proven to reduce period pain by 45% in three cycles.]]",
        "Petalcycle is not a medical device and has not been cleared or approved by the FDA. It should not be used as contraception.",
        "Our advisory board includes two gynecologists and a reproductive epidemiologist.",
    ], []),
    ("pricing.html", "Pricing", [
        "# Pricing",
        "Petalcycle is free. Petalcycle Plus adds detailed reports and partner sharing.",
        "[[ADV-4|Your 7-day free trial converts to an annual plan at $59.99. Cancellation requests must be emailed at least 10 days before renewal.]]",
        "Prices include VAT for customers in the EU.",
    ], []),
    ("eu.html", "Petalcycle in Europe", [
        "# Petalcycle in Europe",
        "Petalcycle is available in Germany, France, Spain, Ireland and the Netherlands.",
        "[[PRIV-5|By continuing to browse this site, you consent to our use of cookies and the processing of your health data.]]",
        "[[PRIV-6|Data from users in the EU is stored on our servers in the United States.]]",
        "Our EU representative is Petal Rep GmbH, Berlin.",
    ], []),
    ("blog-tracking-tips.html", "Blog", [
        "# Five tips for tracking your cycle",
        "Log your period on the first day of bleeding. Consistent logging makes predictions more useful.",
        "Cycle length often varies by a few days. Talk to a doctor if your cycles change a lot or stop.",
        "Predictions are estimates. They are not a substitute for medical advice.",
        "Written by the Petalcycle content team and reviewed by Dr. Hannah Cole, OB-GYN.",
    ], []),
    ("privacy.html", "Privacy Policy", privacy_policy(c, {
        "collect": "We collect account details and the cycle, symptom, sexual activity and mood information you log.",
        "share": "[[PRIV-2|We may share de-identified cycle and symptom data with advertising partners and data brokers.]]",
        "share2": "We may also share information with our corporate affiliates.",
        "children": "[[PRIV-7|Users aged 12 to 17 may create an account without a parent's permission.]]",
        "storage": "We store data on servers operated by our cloud provider.",
    }), []),
    ("terms.html", "Terms of Service", terms(c, {
        "eligibility": "You must be old enough to agree to these terms where you live.",
        "service": "Petalcycle provides information and tracking tools. It does not provide medical care. In an emergency, call your local emergency number.",
    }), []),
]

files = [
    ("marketing/influencer-posts.txt", [
        "# TikTok creator posts, summer campaign",
        "Creator @lila.cycles, video 1: [[ADV-3|Petalcycle literally fixed my cramps. Link in bio for a free month!]]",
        "Creator @lila.cycles, video 2: My morning routine, featuring my Petalcycle streak.",
        "Agency note: creators are paid $2,000 per video and receive Petalcycle Plus for free. No disclosure language was provided to creators.",
    ]),
    ("marketing/newsletter-email.html", [
        "# Cramps? We can help.",
        "This month: foods that support your cycle and a new pain log.",
        "[[ADV-1|Say goodbye to cramps for good, guaranteed with Petalcycle Plus.]]",
        "[button] Try Plus free",
        "Petalcycle, Inc., 88 Brannan Street, San Francisco, CA 94107. Unsubscribe.",
    ]),
    ("marketing/app-store-listing.txt", [
        "# Google Play listing: Petalcycle",
        "Short description: Period tracker and cycle predictions.",
        "[[PRIV-8|New: face scan tracks skin changes across your cycle using your facial geometry.]]",
        "Content rating: Everyone 12+.",
    ]),
    ("marketing/eu-press-release.txt", [
        "# Petalcycle launches in five European countries",
        "SAN FRANCISCO, March 4, 2026. Petalcycle, Inc. today launched its app in Europe.",
        "[[AI-4|Petalcycle's AI cycle predictions are now available to women in Germany, France, Spain, Ireland and the Netherlands.]]",
        "The app is available in English, German, French and Spanish.",
    ]),
    ("marketing/partner-one-pager.txt", [
        "# Partner with Petalcycle",
        "Brands can sponsor educational content in the Petalcycle app.",
        "Sponsored articles are labeled \"Sponsored\" and are reviewed by our medical advisors.",
        "Sponsors receive aggregate impression counts only.",
    ]),
    ("contracts/ad-network-data-sharing-agreement.txt", contract(c, "Data Sharing Agreement", "AdLattice Inc.",
        "This Agreement is between Petalcycle, Inc. (\"Publisher\") and AdLattice Inc. (\"Partner\"), effective February 1, 2025.", [
            "## 1. Shared data",
            "[[PRIV-2|Publisher will send Partner device identifiers together with cycle phase and pregnancy status so Partner can target ads across its network.]]",
            "## 2. Revenue share",
            "Partner will pay Publisher 30% of net ad revenue from Publisher audiences.",
            "## 3. Term",
            "The term is two years.",
        ])),
    ("contracts/cloud-services-agreement.txt", cloud_agreement(c, {
        "hosting": "[[PRIV-6|Provider will host Customer's applications and data, including data of users in the European Union, in Provider's data centers in Virginia and Oregon.]]",
    })),
    ("contracts/contractor-agreement.txt", contractor_agreement(c, {})),
    ("contracts/research-collaboration-agreement.txt", contract(c, "Research Collaboration Agreement", "Westbrook University",
        "This Agreement is between Petalcycle, Inc. and Westbrook University (\"University\"), effective September 15, 2025.", [
            "## 1. Purpose",
            "The parties will study patterns in cycle length and symptoms.",
            "## 2. Data",
            "[[AI-3|University may use de-identified user data to train machine learning models and may commercialize the resulting models.]]",
            "## 3. Publications",
            "University may publish results after giving Petalcycle 30 days to review for confidential information.",
        ])),
    ("contracts/telehealth-referral-agreement.txt", contract(c, "Referral Partnership Agreement", "ClearPath Telehealth, P.C.",
        "This Agreement is between Petalcycle, Inc. and ClearPath Telehealth, P.C. (\"Clinic\"), effective January 20, 2026.", [
            "## 1. Referrals",
            "Petalcycle will show a link to Clinic for users who want a birth control prescription.",
            "## 2. Fees",
            "[[FRAUD-2@Major|Clinic will pay Petalcycle $25 for each referred user who books a visit.]]",
            "## 3. Independence",
            "Clinic clinicians decide whether to prescribe.",
        ])),
    ("contracts/eu-representative-agreement.txt", contract(c, "EU Representative Agreement", "Petal Rep GmbH",
        "This Agreement is between Petalcycle, Inc. and Petal Rep GmbH (\"Representative\"), effective December 1, 2025.", [
            "## 1. Appointment",
            "Petalcycle appoints Representative as its representative in the Union under Article 27 of the GDPR.",
            "## 2. Duties",
            "Representative will keep the record of processing and respond to supervisory authorities and data subjects.",
        ])),
    ("contracts/analytics-data-processing-agreement.txt", contract(c, "Data Processing Agreement", "Countwise Analytics Ltd.",
        "This Data Processing Agreement is between Petalcycle, Inc. (\"Controller\") and Countwise Analytics Ltd. (\"Processor\"), effective April 2, 2025.", [
            "## 1. Processing",
            "Processor will process app usage events only to provide product analytics to Controller and only on Controller's documented instructions.",
            "## 2. Restrictions",
            "Processor will not receive cycle, symptom or other health information and will not use Controller data for its own purposes.",
            "## 3. Transfers",
            "Transfers of EU personal data are made under the Standard Contractual Clauses, Module Two, attached as Annex 1.",
        ])),
    ("entity/certificate-of-incorporation.txt", certificate(c)),
    ("entity/bylaws.txt", bylaws(c)),
    ("entity/board-consent-2025.txt", board_consent(c, {
        "options": "[[ENT-1|RESOLVED, that the Board grants the stock options on Exhibit A at an exercise price of $0.10 per share, without obtaining a current 409A valuation.]]",
    })),
    ("entity/founder-stock-purchase.txt", founder_stock(c, {})),
    ("entity/safe-granite-bay.txt", safe(c, {})),
    ("entity/cap-table.txt", cap_table(c, {
        "plan": "[[ENT-1|2021 Equity Incentive Plan: 2,000,000 shares reserved; 2,300,000 subject to outstanding options.]]",
    })),
]

COMPANY = dict(matter="1045-002", slug="petalcycle", prefix="PET", company="Petalcycle",
               business="Consumer women's health app with teen users and an EU-facing site",
               facts=c, website=website, files=files)
