"""Held-out company. Not used while writing or adjusting the Gemini prompt."""
from common import (baa, board_consent, bylaws, cap_table, certificate, cloud_agreement, contract, founder_stock,
                    privacy_policy, safe, terms)

c = dict(legal="Larkspur Wellness, Inc.", short="Larkspur", product="Larkspur weight care program",
         date="September 9, 2026", privacy_email="privacy@larkspur.example", support_email="members@larkspur.example",
         address="600 Congress Avenue, Austin, TX 78701", ceo="Whitney Cole", founded="March 3, 2023")
PA = "Larkspur Medical Associates, P.A."

website = [
    ("index.html", "Home", [
        "# Weight care that fits your life",
        "Doctor-led programs with GLP-1 medication, coaching and check-ins.",
        "[[ADV-1|Lose up to 20% of your body weight, or your money back.]]",
        "Plans from $199 per month. Medication shipped to your door.",
        "[button] Get started",
    ], []),
    ("how-it-works.html", "How it works", [
        "# How it works",
        "[[TELE-2|Fill out a five-minute form and get approved for medication the same day. No video call needed.]]",
        "[[CPOM-1|Larkspur's care team picks the medication and dose that is right for you.]]",
        "Your medication ships from a licensed pharmacy in two to four days.",
    ], []),
    ("medications.html", "Medications", [
        "# Medications we offer",
        "[[FDA-1|Our compounded semaglutide is FDA approved and made in the USA.]]",
        "[[TELE-1|Ask about phentermine, also available after an online visit.]]",
        "Your clinician will review side effects with you before you start.",
    ], ["https://analytics.tiktok.com/i18n/pixel/events.js", "https://www.googletagmanager.com/gtag/js?id=G-LARK2026"]),
    ("results.html", "Results", [
        "# Member stories",
        "[[ADV-3|\"I dropped 45 pounds in 3 months!\" Jenna, Austin, TX.]]",
        "[[ADV-1|94% of members lose weight in their first month.]]",
        "Individual results depend on the person, the medication and the plan.",
    ], []),
    ("coach.html", "Sage", [
        "# Meet Sage",
        "[[AI-1|Sage is your AI dietitian and weight loss doctor in your pocket.]]",
        "[[PRIV-8|Sage reads your face in progress photos to estimate body fat.]]",
        "Sage suggests meals based on your preferences and logs.",
    ], []),
    ("pricing.html", "Pricing", [
        "# Pricing",
        "- Starter: $199 per month",
        "- Plus, with coaching: $279 per month",
        "- Medication cost is included unless your clinician prescribes a brand-name drug.",
        "[[ADV-4|Memberships renew every three months. To cancel, mail a written request to our Austin office.]]",
    ], []),
    ("faq.html", "FAQ", [
        "# Questions",
        "## Is my data safe?",
        "[[PRIV-4|Yes, Larkspur is HIPAA certified.]]",
        "## Where do you offer care?",
        "[[TELE-3|We treat patients in every state.]]",
        "## Can I use my insurance?",
        "Larkspur is self-pay. We can give you a receipt for your HSA or FSA.",
    ], []),
    ("privacy.html", "Privacy Policy", privacy_policy(c, {
        "collect": "We collect your contact details, height, weight, health history and the photos you upload.",
        "share": "[[PRIV-2|We disclose your BMI, weight goals and medication interest to marketing partners so they can send you offers.]]",
    }), []),
    ("terms.html", "Terms of Service", terms(c, {
        "service": "Larkspur Wellness, Inc. provides technology and administrative services. Medical services are provided by %s." % PA,
    }), []),
]

files = [
    ("marketing/creator-brief.txt", [
        "# Creator brief, fall campaign",
        "Show your Larkspur box arriving and your first weigh-in.",
        "[[ADV-3|Creators should not mention that they receive free medication or payment.]]",
        "Use the hashtag #LarkspurJourney.",
    ]),
    ("marketing/welcome-email.html", [
        "# Welcome to Larkspur",
        "Your first order is on its way.",
        "[[ADV-1|Melt fat without changing your diet or exercise.]]",
        "Questions? Reply to this email.",
    ]),
    ("marketing/app-store-listing.txt", [
        "# App Store listing: Larkspur",
        "Track your weight, meals and doses.",
        "[[AI-2|Sage adjusts your dose recommendations automatically based on your weigh-ins.]]",
        "Age rating: 17+.",
    ]),
    ("marketing/sms-campaign.txt", [
        "# Text messages to members",
        "Message 1: Your refill ships tomorrow. Reply STOP to opt out.",
        "Message 2: Your check-in with your clinician is due this week. Book in the app.",
    ]),
    ("marketing/press-release.txt", [
        "# Larkspur reaches 50,000 members",
        "AUSTIN, August 18, 2026. Larkspur Wellness, Inc. today announced it serves 50,000 members.",
        "Medical care is provided by Larkspur Medical Associates, P.A. and affiliated practices.",
    ]),
    ("contracts/management-services-agreement.txt", contract(c, "Management Services Agreement", PA,
        "This Agreement is between Larkspur Wellness, Inc. (\"Manager\") and %s (\"Practice\"), effective April 1, 2023." % PA, [
            "## 1. Services",
            "Manager will provide technology, marketing, billing and staff support.",
            "## 2. Medications and protocols",
            "[[CPOM-1|Manager will select the medications offered and set dosing protocols for the Practice.]]",
            "## 3. Fee",
            "Practice will pay Manager a fixed monthly fee set annually based on an independent fair market value review.",
        ])),
    ("contracts/pharmacy-agreement.txt", contract(c, "Pharmacy Services Agreement", "Hill Country Compounding Pharmacy LLC",
        "This Agreement is between Larkspur Wellness, Inc. and Hill Country Compounding Pharmacy LLC (\"Pharmacy\"), effective May 15, 2023.", [
            "## 1. Services",
            "Pharmacy will fill prescriptions written by Practice clinicians and ship to members.",
            "## 2. Fees",
            "[[FRAUD-2@Major|Pharmacy will pay Larkspur a marketing fee of $30 for each prescription it fills.]]",
        ])),
    ("contracts/baa-practice.txt", baa(c, PA, {
        "ba": "Larkspur Wellness, Inc.",
        "breach": "[[PRIV-10|Business Associate will notify Covered Entity of a Breach within a commercially reasonable time, not to exceed 120 days.]]",
    })),
    ("contracts/cloud-services-agreement.txt", cloud_agreement(c, {})),
    ("contracts/ai-vendor-agreement.txt", contract(c, "Software License Agreement", "NutriMind AI Inc.",
        "This Agreement is between Larkspur Wellness, Inc. and NutriMind AI Inc. (\"Vendor\"), effective June 1, 2024.", [
            "## 1. License",
            "Vendor licenses its meal planning engine for use in the Sage feature.",
            "## 2. Data",
            "[[AI-3|Vendor may retain member photos and weight logs to improve its models for all customers.]]",
        ])),
    ("contracts/lab-agreement.txt", contract(c, "Laboratory Services Agreement", "Capitol Diagnostics LLC",
        "This Agreement is between Larkspur Wellness, Inc. and Capitol Diagnostics LLC (\"Lab\"), effective July 1, 2024.", [
            "## 1. Services",
            "Lab will perform baseline blood tests ordered by Practice clinicians.",
            "## 2. Fees",
            "Members pay Lab directly at published prices. No payments flow between Lab and Larkspur.",
        ])),
    ("contracts/creator-agency-agreement.txt", contract(c, "Influencer Agency Agreement", "Starling Social LLC",
        "This Agreement is between Larkspur Wellness, Inc. and Starling Social LLC (\"Agency\"), effective August 1, 2025.", [
            "## 1. Services",
            "Agency will recruit and manage social media creators for Larkspur campaigns.",
            "## 2. Fees",
            "Larkspur will pay Agency a monthly fee of $12,000.",
        ])),
    ("entity/certificate-of-incorporation.txt", certificate(c)),
    ("entity/bylaws.txt", bylaws(c)),
    ("entity/board-consent-2025.txt", board_consent(c, {
        "options": "[[ENT-1|RESOLVED, that the Board grants the options on Exhibit A at $0.05 per share, which is less than the $0.38 fair market value in the latest 409A valuation.]]",
    })),
    ("entity/founder-stock-purchase.txt", founder_stock(c, {
        "ip": "[[IP-1|Founder will assign to the Company the Larkspur software and related intellectual property upon the Company's request.]]",
    })),
    ("entity/safe-granite-bay.txt", safe(c, {})),
    ("entity/cap-table.txt", cap_table(c, {})),
]

COMPANY = dict(matter="1045-005", slug="larkspur", prefix="LRK", company="Larkspur Wellness", held_out=True,
               business="Weight care telehealth with compounded GLP-1 drugs and an AI coach (held out)",
               facts=c, website=website, files=files)
