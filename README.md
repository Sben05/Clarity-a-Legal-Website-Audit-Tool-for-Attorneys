# Clarity

**Red flag review of digital health websites, for Wilson Sonsini attorneys.**

Clarity reads a client's website and returns a dashboard of possible compliance issues. Each issue carries the exact
quote, the page it came from and the legal area. Attorneys decide what each one means.

Made for the Wilson Sonsini Digital Health red flag compliance project, Northwestern Pritzker School of Law Innovation Lab, fall 2026.

<p align="center">
  <img src="presentation/expanded-public-results.png" alt="Client dashboard: one box per finding, colored by severity, with a chat panel on the right" width="900">
</p>

| | |
|---|---|
| **Hosted demo** | Taken down in December 2026. For a demo or to have it hosted again, contact Shreeniket Bendre ([github.com/Sben05](https://github.com/Sben05)). |
| **Run locally** | `python3 app.py`, then open http://127.0.0.1:8765 |
| **Needs** | Python 3 (standard library only) and a Gemini API key |

## Contents

- [The problem](#the-problem)
- [Quick start](#quick-start)
- [What you can do](#what-you-can-do)
- [How it works](#how-it-works)
- [How it is validated](#how-it-is-validated)
- [Deployment](#deployment)
- [Limits](#limits)
- [Repository map](#repository-map)
- [Further documentation](#further-documentation)

## The problem

A red flag review of a digital health company's website, marketing, contracts and entity documents takes attorneys
weeks. Most of that time goes to reading. The goal of this project: within two hours of receiving the documents,
produce a severity-ranked list of issues, each tied to the exact source language and the legal authority. Attorneys
then spend their time on judgment and counseling.

## Quick start

```bash
git clone https://github.com/Sben05/LegalWebsiteAuditerforWilsonSonsini.git
cd LegalWebsiteAuditerforWilsonSonsini
python3 app.py
```

On a Mac you can double-click `start.command` instead. Then:

1. Open http://127.0.0.1:8765 and press **Get started**.
2. Open **Settings** (top right), paste a Gemini API key and press **Save and test**.
3. Press **New client**, enter a name and client-matter number.
4. On the client page, press **New check**, paste a website address and press **Start check**.

Nothing needs installing. Checks and settings stay in `data/` on your computer, created on first run.

To rehearse the demo, open http://127.0.0.1:8765/rehearsal. It creates a separate demo client pointed at the
Lanternway site. See the [demo guide](presentation/DEMO-GUIDE.md).

## What you can do

<table>
  <tr>
    <td width="50%"><img src="presentation/public-fictional-clients.png" alt="Clients page with one box per client"></td>
    <td width="50%"><img src="presentation/demo-source-highlight.png" alt="A captured page with each finding highlighted in place"></td>
  </tr>
  <tr>
    <td><b>Clients.</b> One box per client with its client-matter number. Search and sort by last check, name or number.</td>
    <td><b>Pages.</b> The client's pages as captured, with each finding highlighted where it appears.</td>
  </tr>
</table>

| Screen | What it shows |
|---|---|
| Dashboard | One box per finding, colored by severity, with category, agent, page and quoted language. View by category or severity. Filter by severity, category, status or agent. |
| Finding | The source paragraph with the quote highlighted, the legal area and the authority. Set status and severity, add a comment. |
| Email | A draft listing the findings on screen, with any local documents and the review memo attached as a `.eml` file. Clarity never sends email itself. |
| Download | A short Word memo of the findings on screen. |
| Previous checks | Every check of the client. Each shows how many findings are new or gone since the one before. |
| Ask about these checks | Questions to Gemini about this client's stored checks, such as what changed between two of them. |
| Review framework | All 233 inventory questions and which ones each check covered. |
| Log | Model answers that were dropped and the reason. |

Light mode is the default. Dark mode is at the top right. The full walkthrough is in the [user guide](docs/USER-GUIDE.md).

## How it works

Clarity is a fixed pipeline. The code decides every step; each agent is one prompt sent to the model with the page text.

```mermaid
flowchart LR
    A[Website address] --> B[Capture<br/>up to 40 pages,<br/>robots.txt respected]
    B --> C[Reader<br/>numbered paragraphs]
    C --> D[Agents<br/>Gemini, one prompt<br/>per practice area]
    D --> E[Quote check<br/>word-for-word match<br/>against the source]
    E --> F[Dashboard]
    E --> G[Memo and email]
    E --> H[Chat over<br/>stored checks]
```

| Part | What it does | Code |
|---|---|---|
| Capture | Fetches the home page, the pages it links to and the sitemap. Same site only, robots.txt respected, 40 pages at most. | `redflag/capture.py` |
| Reader | Splits each page and document into numbered paragraphs. | `redflag/reader.py` |
| Checklist | 268 issue types in 20 areas, each with severity, jurisdiction, authority and why it matters. Jurisdictions: federal, CA, NY, TX, WA, CO, IL, plus GDPR and the EU AI Act where they apply. | `redflag/checklist.py` |
| Research inventory | 233 questions across 16 practice areas plus intake, from the master issue inventory of Oct 21, 2026. | `redflag/research_inventory.json` |
| Agents | 21 prompts: a Generalist (the default for website checks) and 20 specialists such as Advertising, FDA, Privacy, Telehealth and AI. Each holds written knowledge for its area plus the checklist items it owns. Attorneys pick which run. | `redflag/agents.py` |
| Gemini calls | Temperature 0, JSON output. Website text goes in focused batches by practice area. If a model is busy or out of quota the next one is used. Answers are cached in `data/cache`, so a rerun gives the same result. | `redflag/gemini.py` |
| Quote check | Keeps an answer only if its checklist id is real and its quote appears word for word in the source. Dropped answers go to the Log page. | `redflag/gemini.py` |
| Results | Separates a potential red flag the website supports from an information request for the client. Severity and authority come from the checklist, never from the model. | `app.py`, `redflag/review.py` |
| Memo | Word export of the findings on screen. | `redflag/memo.py` |
| Preview | Shows stored pages with the site's scripts removed (content security policy, sandboxed frame). | `redflag/preview.py` |

If there is no API key or Gemini cannot answer, the check shows Failed with the reason. Pages Gemini could not finish
are marked Not checked. Results are never filled in from earlier runs.

There is no retrieval index, so this is not RAG. More on the question set and how results are classified is in
[the review framework notes](docs/REVIEW-FRAMEWORK.md).

## How it is validated

Five fictional companies were written with known issues planted in their documents. Each has an answer key, so
results can be scored.

| Company | Business | Website pages | Other documents | Planted issues | Clean files |
|---|---|---:|---:|---:|---:|
| Lanternway Health | Online behavioral health, MSO and friendly PC, prescribing, AI companion | 9 | 18 | 25 | 9 |
| Petalcycle | Consumer women's health app, teen users, EU site | 9 | 18 | 20 | 11 |
| Corvane Clinical AI | AI decision support sold to health systems | 10 | 18 | 22 | 12 |
| Tidemark Remote Care | Remote monitoring marketed to Medicare patients | 9 | 18 | 18 | 12 |
| Larkspur Wellness (held out) | GLP-1 weight care telehealth with an AI coach | 9 | 18 | 21 | 11 |

- **Answer keys.** Each company is generated from a spec in `testbed/specs/`. A planted issue is written
  `[[ITEM-ID|exact text]]`. `python3 testbed/build.py` writes the files and an `answer_key.json` with the issue,
  domain, jurisdiction, severity, authority, location, trigger text and remediation.
- **Matching.** A finding counts as correct when the checklist id and document match the key and either the
  paragraph matches or the quote overlaps the trigger.
- **Held-out company.** Larkspur Wellness was written separately and kept aside from prompt changes.
- **Made-up quotes and citations.** Quotes are checked word for word against the source. Citations come only from the
  checklist.
- **Score.** Recall on critical issues, overall recall, precision, and findings on clean documents
  (`redflag/score.py`). Run it with the real model:

  ```bash
  python3 app.py eval
  ```

- **Pipeline tests.** 36 tests run the whole app with a stand-in for Gemini. All pass as of Dec 7, 2026.

  ```bash
  python3 -m unittest discover tests
  ```

## Deployment

The demo was hosted on Railway as two services until December 2026: the Clarity app and the fictional Lanternway site. `Dockerfile` and
`railway.json` define the app service, with a persistent volume at `/data` and a `/healthz` check. A `render.yaml`
blueprint is also included.

Keys and settings go in the host's environment variables, never in source. The main ones:

| Variable | Use |
|---|---|
| `GEMINI_API_KEY` | Key for reviews and chat. |
| `GEMINI_MODEL` | Model to use when none is saved. Default `gemini-3-flash-preview`. |
| `CLARITY_DATA_DIR` | Where checks are stored. `/data` in the container. |
| `CLARITY_PASSWORD` | Optional shared password. |
| `CLARITY_LOCK_SETTINGS` | `1` hides the model settings from visitors. |

The full list, the demo-only settings and a temporary sharing script are in the [deployment guide](docs/DEPLOYMENT.md).

## Limits

- Checklist citations have not been confirmed by an attorney. Check them before relying on the memo.
- The test documents are short and were written alongside the checklist, so scores on them will be higher than on
  real company documents.
- Gemini reads text only. Images and PDFs are skipped, so convert PDFs to .docx or text first. Pages built entirely
  in JavaScript may show little text when captured.
- Cookie and tracker behavior is out of scope. Inventory checks TR-06, TR-07, TR-10 and TR-12 are excluded.
- Documents go to Google's Gemini API. Confirm that is allowed before using real client documents.

## Repository map

```
app.py                    web app (Python standard library only)
start.command             double-click launcher for macOS
evaluate.py               scoring run, also available as: python3 app.py eval
redflag/                  capture, reader, checklist, agents, Gemini calls, memo, score
static/                   styles and the email draft script
testbed/                  fictional companies with their issue specs and answer keys
tests/                    end-to-end and unit tests
research/                 master issue inventory and implementation notes
demo-site/                Lanternway fictional website used in the demo
scripts/                  demo preflight, public sharing, walkthrough recording and rendering
presentation/             final demo guide, screenshots, review exports and walkthrough video
screenshots/              screen-by-screen captures of the app
docs/                     user guide, deployment guide, review framework notes
clarity-prototype/        first version (Next.js and a Python backend), kept for reference
Dockerfile, railway.json  Railway deployment
render.yaml               Render deployment (alternative)
```

## Further documentation

| Document | For |
|---|---|
| [Project documentation (PDF)](docs/Clarity-Documentation.pdf) | Full technical and user documentation in one 52-page document, with screenshots |
| [User guide](docs/USER-GUIDE.md) | Every screen, step by step, including email attachments |
| [Deployment guide](docs/DEPLOYMENT.md) | Railway, Render, environment variables, temporary public sharing |
| [Review framework](docs/REVIEW-FRAMEWORK.md) | The 233-question inventory and how results are classified |
| [Demo guide](presentation/DEMO-GUIDE.md) | Recording sequence and checked results for the final demo |
| [Walkthrough video](presentation/walkthrough-v2/Clarity-walkthrough-v2.mp4) | Narrated tour of the app |
| [Prototype README](clarity-prototype/README.md) | The first version and what it did |

---

Findings are leads for a lawyer to check.
