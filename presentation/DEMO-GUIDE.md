# Clarity recording guide

The fictional company has its own public address. Open **Demo setup** to copy its complete URL.
Public Clarity: https://clarity-production-e6f6f8fa.up.railway.app/

Public Lanternway: https://lanternway-fictional-site-production.up.railway.app/
Do not use the localhost app URL as a link for remote presentation viewers.

## Before recording

1. Open https://clarity-production-e6f6f8fa.up.railway.app/rehearsal. The hosted app runs independently of this Mac.
2. Press **Get started** if the welcome screen appears.
3. Open Lanternway and click **Get started**. Choose a demo pathway and continue. No real booking or health-data submission occurs.
4. The host has configured the model key. Public visitors cannot edit model settings.
5. Open **Demo setup → Open demo client**. This reuses a dedicated client and fills in the public website address.
6. Run `python3 scripts/demo_preflight.py "$PUBLIC_URL/demo/"` if you want a capture check before the session.

## Recording sequence

| Segment | Show | Suggested explanation |
|---|---|---|
| Introduction | Fictional Lanternway homepage | “We're reviewing a fictional digital health company's website, with deliberately planted issues.” |
| Start review | Clarity demo client → New check → Start check | “Clarity captures the website and reviews all captured pages against the team’s research inventory.” |
| Findings | Dashboard, then severity and category views | “The output links each potential issue to the source language and a firm checklist item.” |
| Evidence | Open the unsupported advertising claim → Show on page | “The quote is checked against the captured text. Here it is highlighted on the page.” |
| Attorney judgment | Comment and status | “The attorney decides what needs attention, records a comment, and tracks the issue.” |
| Deliverable | Download | “Clarity exports the currently filtered findings into a Word draft for attorney review.” |
| Follow-up | Previous checks and chat | “Saved checks support follow-up. New chat answers require the model to be available.” |

Run the check once before recording. If showing a second check, use the same dedicated demo client so both appear
in **Previous checks**. Unchanged website content may reuse saved Gemini answers. Do not describe a cached response
as a fresh model request. Results and timing can vary on a new model run.

## Verified rehearsal

The first live rehearsal completed on November 26, 2026 (America/Chicago), using `gemini-3-flash-preview`.
It reviewed the homepage, privacy policy and how-it-works page and returned these six findings, with no pipeline errors:

| Checklist ID | Severity | Source |
|---|---|---|
| ADV-1 | Critical | Homepage: unsupported clinical outcome claim |
| CPOM-1 | Critical | How it works: company control over treatment plans |
| PRIV-2 | Critical | Privacy: assessment answers shared with advertising partners |
| TELE-1 | Critical | How it works: controlled-substance prescribing statement |
| PRIV-9 | Major | How it works: substance-use treatment confidentiality issue |
| TELE-3 | Minor | Homepage: all-state clinician availability claim |

All six quotes were verified against their captured paragraphs. These are preliminary checklist findings, not verified
legal conclusions. One synthetic company cannot establish general accuracy, recall or production readiness.

The local demo client has a saved real model check (`ba6fab7ff18c`). It remains usable if Gemini is unavailable.
That check used the local copy of Lanternway, so its captured source URLs point to this machine.
Open Demo setup again to fill the client's website address with the public URL for subsequent checks.

## Recording fallback

If the API is unavailable, open the saved completed check and explicitly say that it is a previously completed review.
Filters, evidence, comments, status updates and memo export work from saved data. New questions in chat need Gemini.
If the hosted fictional website is unavailable, use http://127.0.0.1:8765/demo/ as the check URL while Clarity runs locally.
The local website is not a shareable presentation link.

## Verification artifacts

Desktop and mobile layouts, the assessment flow, creating the demo client, and starting a real review were checked in Chrome.
The findings views, severity filter, persistent comment/status changes, highlighted source, Word export and email draft
were also checked. The automated suite contains 28 passing tests. No email was sent.

- `demo-lanternway-desktop.png` and `demo-lanternway-mobile.png`
- `demo-setup.png`
- `demo-live-results.png` and `demo-source-highlight.png`
- `Demo-live-review.docx`

## Public hosting

Clarity and Lanternway run together on Railway with persistent storage at `/data`. Public startup health and the website capture preflight passed on November 27, 2026. The model key is configured server-side. The public client list contains five fictional companies with matter numbers and no website URLs or fabricated reviews. Lanternway client entries and their checks have been removed. Local clients, saved reviews and recordings are excluded from the deployment.

## Railway rehearsal, November 27, 2026

The public deployment completed a fresh review of its own Lanternway website and returned six findings. Public browser checks passed for the assessment, demo client setup, model submission, severity/category views, highlighted source, Word export, and locked settings. The website preflight captured all 10 pages and all 14 planted passages. All 21 automated tests passed.

The rehearsal check was removed with the Lanternway client when the presentation client list was refreshed. To record a new review, open a fictional client, choose New check, and enter the public Lanternway website URL. The public model key is managed by the host.

Artifacts: `railway-live-results.png`, `railway-source-highlight.png`, and `Clarity-public-review.docx`.

## Expanded framework, November 28, 2026

Public fictional site: https://lanternway-fictional-site-production.up.railway.app/

The app now uses the complete supplied website inventory: 16 research areas plus intake, with 233 retained questions and four explicit cookie-check exclusions. Each website check includes all captured pages. The Review framework screen preserves the full questions, ownership, evidence requirements and authority leads.

Intake and coverage questions remain in the framework. Client-only and technical questions are shown as follow-up or Not assessed. Missing client facts alone are labeled Information needed with Informational severity. Concrete adverse website statements can be labeled Potential red flag, with the underlying facts still requiring specialist verification. Focused passes keep each practice area’s questions together. A research default for an adverse answer is retained in each finding’s details. Automatic suggested fixes are omitted from the interface and exports; attorneys may enter a fix after reviewing the facts and law.

Clarity’s logo reads Clarity. The card status links and Open finding links open finding details. The standalone fictional site does not use Clarity in its domain or banner. A full public browser rehearsal and the 28-test suite verify the updated flows. Earlier six-finding rehearsals above describe the former three-page configuration.

The final public rehearsal completed all 10 page tasks with no partial-review errors. It returned 21 potential red flags and 16 information requests. The saved review is available at https://clarity-production-e6f6f8fa.up.railway.app/c/877e13b0bf?run=b1c54f04cfeb. These counts describe this rehearsal, not established precision or recall. The model cache may be used for identical subsequent inputs. The browser verified both Open status links, source highlighting, filters, the 233-question coverage report and the Word export.

The pipeline retries per-minute quota responses instead of prematurely exhausting all fallback models, and defaults to two concurrent website pages. Larger website reviews can take longer than the earlier three-page demo.
