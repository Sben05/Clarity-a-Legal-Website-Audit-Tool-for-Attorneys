# Review framework

[Back to README](../README.md)

## Source

`research/master-issue-inventory.txt` is the master issue inventory for digital health website compliance, dated
Oct 21, 2026. `redflag/research_inventory.json` is the same inventory in structured form, keeping the original IDs,
questions, evidence labels, ownership and default ratings.

| | |
|---|---|
| Questions | 233 |
| Practice areas | 16, plus intake and applicability |
| Jurisdictions | Federal United States; CA, NY, TX, WA, CO, IL; EU GDPR and AI Act only where they apply |
| Excluded | Cookie checks TR-06, TR-07, TR-10, TR-12 |

Other tracking and interception questions stay in the framework.

## Practice areas

1. Marketing claims, substantiation and FTC
2. FDA regulatory, device software and diagnostic products
3. Privacy, data security and state privacy rights
4. HIPAA, PHI and healthcare confidentiality
5. Cookies, tracking, session replay and interception
6. Consumer health data, biometrics, genetics and minors
7. ADA, accessibility, nondiscrimination and language access
8. Telehealth, professional licensure and clinical practice
9. Prescribing, pharmacy and drug promotion
10. Fraud and abuse, referral economics and inducements
11. Reimbursement, patient financial notices and records access
12. Artificial intelligence, clinical substitution and transparency
13. Consumer terms, pricing, subscriptions and enrollment
14. Email, SMS, calls and lead-generation consent
15. EU GDPR and EU AI Act (conditional)
16. Website integrity, cross-page consistency and review coverage

## Question types

| Prefix | Meaning | How Clarity treats it |
|---|---|---|
| W, WC | Answerable from website text | Reviewed by the model. Every quote must match the page word for word. |
| C | Needs facts from the client | Listed as a client follow-up. |
| WT | Needs technical testing | Marked Not assessed until testing is authorized. |

## How results are classified

- A **potential red flag** is a concrete problem the website text supports.
- An **information request** is a question the website leaves open. It has Informational severity. The research
  rating for an adverse answer stays visible in the finding's detail.
- Intake and coverage questions stay in the framework and never appear as finding boxes.
- Headings and cookie-only boilerplate are filtered out.
- EU applicability and foreign referrals stay conditional.
- No result count or recall target is enforced.
- Exports and finding pages carry only remediation an attorney enters. Fixes suggested by the model are dropped.

## Where to see it

The **Review framework** screen in the app lists every question. Each new website check saves its framework and its
page inventory, so an attorney can see what was covered for that check and what still needs the client.

Website text is sent to the model in focused batches that keep practice areas separate.
