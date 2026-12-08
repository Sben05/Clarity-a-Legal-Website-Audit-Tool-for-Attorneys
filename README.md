<div align="center">

<br>

<sub>P R O J E C T &nbsp; D O C U M E N T A T I O N</sub>

# Clarity

*Red Flag Review of Digital Health Websites*

<br>

Technical and user documentation for an attorney-assist tool<br>
built for the Wilson Sonsini Digital Health red flag compliance project

**IT IS STRONGLY ADVISED TO VIEW THE [PDF VERSION](docs/Clarity-Documentation.pdf) OF THIS REPORT INSTEAD**

<br>

**Northwestern Pritzker School of Law Innovation Lab**<br>
Fall 2026

Version 1.0, December 7, 2026

<sub><i>Prepared by Shreeniket Bendre</i></sub>

<br>

[PDF version](docs/Clarity-Documentation.pdf) &nbsp;·&nbsp; [Installation](#4-installation-and-setup) &nbsp;·&nbsp; [Contact](https://github.com/Sben05)

<br>

</div>

---

## Table of Contents

| No. | Section |
|:---:|---|
|  | [About This Document](#about-this-document) |
| 1 | [Executive Summary](#1-executive-summary) |
| 2 | [Background and Goals](#2-background-and-goals) |
| 3 | [System Overview](#3-system-overview) |
| 4 | [Installation and Setup](#4-installation-and-setup) |
| 5 | [User Guide](#5-user-guide) |
| 6 | [How a Review Works](#6-how-a-review-works) |
| 7 | [The Legal Knowledge Base](#7-the-legal-knowledge-base) |
| 8 | [Research Inventory and Review Framework](#8-research-inventory-and-review-framework) |
| 9 | [Data and Storage](#9-data-and-storage) |
| 10 | [Security and Privacy](#10-security-and-privacy) |
| 11 | [Testing and Validation](#11-testing-and-validation) |
| 12 | [Deployment and Operations](#12-deployment-and-operations) |
| 13 | [Demonstration Materials](#13-demonstration-materials) |
| 14 | [Development History](#14-development-history) |
| 15 | [Limits and Known Issues](#15-limits-and-known-issues) |
| 16 | [Maintaining and Extending](#16-maintaining-and-extending) |
| A | [Routes](#appendix-a-routes) |
| B | [Module Reference](#appendix-b-module-reference) |
| C | [Repository Map](#appendix-c-repository-map) |
| D | [Glossary](#appendix-d-glossary) |

## About This Document

This document describes Clarity, a tool that reads a digital health company's public website and produces a list of passages for attorney review, each tied to an issue on a legal checklist. It is written for three readers: attorneys who will use the tool, engineers who will run or change it, and reviewers who need to judge what it does and how far its results can be trusted.

Sections 1 and 2 explain the problem and the goals. Section 4 covers installation and Section 5 is a screen-by-screen user guide. Sections 6 to 10 describe how a review works inside the code, the legal knowledge it uses, how data is stored and how it is protected. Section 11 covers testing and validation, Section 12 deployment, and Sections 14 to 16 the project history, known limits and how to maintain the system. The appendices list every route, module, setting and file.

Counts in this document (checklist items, questions, agents, tests) were read from the source code at the time the document was built. File paths are relative to the root of the repository.

| Item | Detail |
|---|---|
| Software | Clarity, version at commit of December 7, 2026 |
| Repository | [github.com/Sben05/LegalWebsiteAuditerforWilsonSonsini](https://github.com/Sben05/LegalWebsiteAuditerforWilsonSonsini) |
| Language | Python 3.10 or later, standard library only |
| Model provider | Google Gemini, through the Generative Language API |
| Hosted demo | Taken down in December 2026 |
| Contact | Shreeniket Bendre, [github.com/Sben05](https://github.com/Sben05) |

> **Hosted demo.** The hosted demo was taken down in December 2026. For a demonstration or to have it hosted again, contact Shreeniket Bendre ([github.com/Sben05](https://github.com/Sben05)). Section 12 explains how to redeploy it.

> **Use of output.** Clarity produces leads for a lawyer to check. Its output is a first-pass draft. Every finding, citation and severity must be reviewed by a qualified attorney before it is relied on or shared.

<br>

---

## 1. Executive Summary

A red flag review of a digital health company reads the company's website, marketing, contracts and entity documents and lists the legal risks a regulatory lawyer would raise: unsupported health claims, privacy statements that conflict with practice, telehealth and prescribing issues, fee-splitting and referral arrangements, AI that is presented as a clinician, and many more. Done by hand, the reading alone takes attorneys days to weeks.

Clarity does the first pass of that reading for a company's public website. An attorney creates a client, pastes the website address and presses Start check. Clarity fetches up to 40 pages, splits each into numbered paragraphs, and asks Google's Gemini model to find passages that match items on a fixed legal checklist. Every answer the model gives is checked against the source: the checklist id must exist and the quote must appear word for word on the page. Answers that fail are dropped and listed in a log. What remains is shown as a dashboard of findings, colored by severity, each with the exact quote, the page, the legal area and the authority from the checklist.

The attorney then does the legal work: opens each finding, sees the quote highlighted on the captured page, sets its status and severity, writes a comment and, where appropriate, a fix. The selected findings can be exported to a Word memo or an email draft. A chat panel answers questions about a client's past checks, such as what changed since the last one.

### 1.1 What Clarity is

- A **fixed pipeline** written in plain Python. The code decides every step; the model is called with one prompt per document part and agent and returns structured JSON.
- A **checklist-driven reviewer**. The model may only report issues that exist on the checklist (268 issue types in 20 areas), and severity and authority always come from the checklist.
- An **attorney-assist tool**. It ranks and organizes reading; it does not make legal conclusions.
- A **local application**. It runs on the attorney's own computer, stores everything in a local folder and needs no database or installation.

### 1.2 What Clarity is not

- It does not browse on its own, plan, or call other tools. There is no retrieval index, so it is not a RAG system.
- It does not test website behavior such as trackers, cookies or accessibility. Questions that need technical testing are marked Not assessed.
- It does not read images or PDFs, and pages built entirely in JavaScript may yield little text.
- It does not send email or share anything outside the computer it runs on, apart from the page text sent to Gemini.

### 1.3 Status at handoff

| Area | Status on December 7, 2026 |
|---|---|
| Application | Complete for website checks. Runs locally with `python3 app.py`. |
| Checklist | 268 issue types, including the 233-question research inventory. Citations have not been confirmed by an attorney. |
| Agents | 21 prompts: a Generalist and 20 specialists. |
| Validation | Five fictional companies with planted issues and answer keys; 38 automated tests, all passing. |
| Hosted demo | Ran on Railway in November 2026; taken down in December 2026. |
| Handoff changes | Silent use of saved results was removed: a check that cannot reach Gemini now fails visibly. A real-company example and firm brand files were removed from the public code. |

<br>

---

## 2. Background and Goals

### 2.1 The red flag review

Digital health companies sit under many overlapping regimes. A single homepage sentence such as "clinically proven to cut anxiety symptoms by 60%" can raise FTC substantiation questions, FDA device questions and state consumer protection questions at once. A privacy policy can promise that health data is never shared while the assessment page sends answers to an advertising partner. A telehealth company that says it "decides each member's treatment plan" may run into corporate practice of medicine rules.

A red flag review finds these statements early, so a deal team or a client can address them before they become findings in diligence, enforcement or litigation. The work is mostly careful reading against a mental checklist held by specialists in each area, followed by judgment about what matters.

### 2.2 Project goals

The project, set by the Wilson Sonsini Digital Health practice through the Northwestern Pritzker School of Law Innovation Lab, asked for a tool that shortens the reading without taking over the judgment. The working target was:

- Within two hours of receiving the documents, produce a severity-ranked list of issues: a dashboard and a draft memo.
- Tie each issue to the exact source language and to the legal authority.
- Find at least 90% of the critical issues a specialist team would find.
- Leave attorneys to spend their time on severity, counseling and remediation.

Feedback on an earlier version (Section 14) added four expectations that shaped the rebuild: be clear about the problem being solved, name components for what they are, have a validation story, and never improvise a demo.

### 2.3 Design principles

| Principle | How Clarity applies it |
|---|---|
| The attorney decides | Every finding starts as Open with the decision Not reviewed. Only attorney-entered remediation appears in exports. |
| Every finding has a source | A finding exists only if its quote is found word for word in a numbered paragraph of a captured page. |
| Law comes from the checklist | Severity, authority and why-it-matters text are copied from the checklist item. The model never writes citations. |
| Failures are visible | Pages the model could not finish are marked Not checked. A check that cannot reach the model shows Failed. Results are never filled in from earlier runs. |
| Names say what things are | An agent is a prompt. The pipeline is fixed. There is no retrieval index. |
| Data stays local | Clients, checks and captures are stored in a folder on the attorney's computer. |
| Nothing to install | Python standard library only, so the tool runs on a stock Mac. |

### 2.4 Scope

| In scope | Out of scope |
|---|---|
| Public website pages reachable from the home page and sitemap | Pages behind a login, forms that must be submitted, mobile apps |
| Text in HTML, plain text, Markdown and Word files | Images, PDFs, video and audio |
| Federal law; CA, NY, TX, WA, CO, IL; GDPR and EU AI Act where they apply | Other states and countries |
| Questions answerable from website text | Tracker execution, cookie banners, accessibility testing |
| Uploaded contracts and entity documents for the five test companies | Contract review for real clients (supported by the code, not validated) |

<br>

---

## 3. System Overview

Clarity is one Python program, `app.py`, which serves web pages to the attorney's browser and calls a set of modules in the `redflag/` package to capture websites, run reviews and produce exports. All state is kept in JSON files under `data/`. The only outside services are the client's website, which is fetched once per check, and the Gemini API.

```mermaid
flowchart TB
    browser["Attorney's browser"] <--> app["app.py<br/>HTTP server and screens"]
    app --> review
    subgraph pkg["redflag/ package"]
        capture["capture.py<br/>fetch pages"]
        reader["reader.py<br/>paragraphs"]
        review["review.py<br/>runs and storage"]
        gemini["gemini.py<br/>model calls"]
        memo["memo.py<br/>Word and email"]
        preview["preview.py<br/>safe page view"]
    end
    capture -.-> site["Client website<br/>public pages only"]
    review --> data[("data/ folder<br/>clients, reviews, cache, settings")]
    gemini --> api["Google Gemini API"]
```

*Figure 1. Components and the data each one touches.*

### 3.1 Components

| Component | Role | File |
|---|---|---|
| Web server and screens | Handles every request, renders each screen as HTML, and starts background work. | `app.py` |
| Website capture | Finds and fetches the pages of a site, respecting robots.txt. | `redflag/capture.py` |
| Reader | Turns HTML, text and Word files into numbered paragraphs with headings. | `redflag/reader.py` |
| Website rules | Deterministic rules that match exact language, run before the model. | `redflag/website_rules.py` |
| Checklist | Every issue type: area, jurisdiction, severity, what to look for, authority, why it matters. | `redflag/checklist.py` |
| Research inventory | The 233-question website inventory with evidence classes and guardrails. | `redflag/inventory.py` |
| Agents | Prompts with written knowledge for each area and the checklist items each one owns. | `redflag/agents.py` |
| Agent knowledge | Optional local overrides of agent text and reference material. | `redflag/knowledge.py` |
| Gemini calls | Builds prompts, calls the API, falls back between models, caches answers, checks quotes. | `redflag/gemini.py` |
| Reviews | Creates, stores and runs checks; tracks status and progress. | `redflag/review.py` |
| Clients | Client names, matter numbers and last website. | `redflag/clients.py` |
| Preview | Shows a stored page safely with findings highlighted in place. | `redflag/preview.py` |
| Memo and email | Word memo and email text for selected findings. | `redflag/memo.py` |
| Score | Compares a check of a test company with its answer key. | `redflag/score.py` |
| Settings | API key, model and parallel requests. | `redflag/settings.py` |
| Email draft | Builds a .eml file with attachments in the browser. | `static/email-draft.js` |

### 3.2 Life of a check

A website check moves through the states below. The dashboard polls `/r/<id>/status.json` to show progress while it runs.

```mermaid
flowchart LR
    Capturing --> Selecting --> Queued --> Running --> Done
    Running -.-> Failed
```

*Figure 2. Check states. A check that cannot run ends in Failed with the reason.*

1. The attorney presses **Start check** with a website address. The address is saved on the client, a new review record is created with status **Capturing**, and capture starts in a background thread.
2. Capture finds the site's pages (Section 6.1) and the reader turns each into a document of numbered paragraphs. Each page is saved under the check's folder exactly as fetched.
3. With every captured page selected and the Generalist agent chosen, the check is **Queued** and then **Running**. Website rules run first; then each pair of document and agent becomes a task.
4. Tasks run in parallel (two at a time for websites by default). Each task sends one or more prompts to Gemini and validates the answers against the page text.
5. When every task has finished, findings are merged, de-duplicated, sorted by severity and numbered. The check is **Done**. Pages with errors are marked Not checked with the reason.
6. If no API key is set, or Gemini fails for every model, the check is **Failed** with the reason shown.

### 3.3 Technology choices

| Choice | Reason |
|---|---|
| Python standard library only | No installation step on a firm laptop; fewer dependencies to approve and patch. |
| Server-rendered HTML | Every screen works without a JavaScript build. Small scripts handle polling, chat and email drafts. |
| JSON files, no database | Checks are easy to inspect, copy and delete. Writes go to a temporary file first and are then renamed, so a crash cannot leave half a file. |
| Threads for background work | Capture and model calls run while the attorney keeps working; a lock per check prevents conflicting writes. |
| Gemini through plain HTTPS | No SDK to install. Requests use JSON output with a fixed schema and temperature 0. |

<br>

---

## 4. Installation and Setup

### 4.1 Requirements

| Requirement | Detail |
|---|---|
| Operating system | macOS, Linux or Windows. Tested on macOS. |
| Python | 3.10 or later. The Docker image uses 3.12. |
| Network | Outbound HTTPS to the client's website and to generativelanguage.googleapis.com. |
| Gemini API key | From Google AI Studio. Billing and data terms are set by the Google account. |
| Browser | Any current browser. The app opens one automatically on start. |

### 4.2 Running locally

```text
git clone https://github.com/Sben05/LegalWebsiteAuditerforWilsonSonsini.git
cd LegalWebsiteAuditerforWilsonSonsini
python3 app.py
```

On a Mac, double-clicking `start.command` does the same. The server listens on `http://127.0.0.1:8765` and opens the start screen in the default browser. If port 8765 is busy it tries the next 19 ports. Pass `--no-browser` to skip opening a browser, as the Docker image does. Stop the server with Control-C.

### 4.3 Gemini key and model

Open **Settings** at the top right, paste the key, choose a model and press **Save and test**. The app makes one small test call. If the chosen model is busy, the test moves to the next model on the list and says which one checks will use. After a successful test the model list is filled from the account's available models.

| Setting | Meaning | Default |
|---|---|---|
| Gemini API key | Stored in `data/settings.json`. A blank field keeps the existing key. The key is never written into any page. | none |
| Model | First model tried for every call. | `gemini-3-flash-preview` |
| Parallel requests | How many tasks run at once, from 1 to 8. | 2 for websites, 8 for uploaded documents |

The key can also come from the `GEMINI_API_KEY` environment variable, and the model from `GEMINI_MODEL`. Values saved in Settings take priority.

### 4.4 The data folder

Everything the app stores lives under `data/` next to `app.py`, or under the folder named by `CLARITY_DATA_DIR`. The folder is created on first run and is excluded from git.

```text
data/
  clients.json              one entry per client
  settings.json             API key, model, parallel requests
  knowledge.json            optional overrides of agent text
  cache/                    saved model answers, one file per prompt
  reviews/<check id>/
    review.json             the check: documents, findings, log, status
    raw/                    each captured page exactly as fetched
```

To remove a client's data, delete the client in the app, or delete its check folders under `data/reviews/`. To start fresh, stop the app and delete the whole `data/` folder.

### 4.5 Troubleshooting

| Symptom | Cause and fix |
|---|---|
| Settings test fails with "out of quota" | The Google account has used its daily or per-minute limit for that model. Wait, choose another model, or raise the limit in Google AI Studio. |
| Check shows Failed: No Gemini API key | Add a key in Settings, then start a new check. |
| Check shows Failed with a Gemini error | Every model on the list returned an error. The message gives the last reason. Try again later or check the key. |
| Some pages say Not checked | The model failed on those pages. The reason is shown on the page list and in the Log. Run a new check to retry. |
| Few pages captured | The site blocks the reviewer in robots.txt, builds pages with JavaScript, or links few pages from the home page. Capture lists what it found in the Log. |
| A page has little text | The page is built in the browser by JavaScript. Clarity reads the HTML as served. |
| Port already in use | Another copy is running. The app tries the next ports automatically; read the address it prints. |
| Chat says Gemini did not answer | The model was unavailable. Ask again; nothing is substituted. |

<br>

---

## 5. User Guide

This section walks through every screen in the order an attorney meets them. Screenshots show fictional companies. Some were captured during development on the dates given and differ slightly from the final layout.

### 5.1 Start screen

The app opens at a start screen with a **Get started** button. A new session key is made every time the server starts, so the app always opens here. On a hosted copy, an optional shared password (`CLARITY_PASSWORD`) is asked for on this screen. The start screen carries a short notice that the output is a preliminary draft for attorney review.

### 5.2 Clients

The home page shows one box per client with its client-matter number and name. Search by name or number, and sort by last check, name or number. **New client** asks for the name and the client-matter number only; the name is required.

<p align="center"><img src="presentation/public-fictional-clients.png" alt="Figure 3. Clients page with five fictional clients." width="760"></p>

<p align="center"><em>Figure 3. Clients page with five fictional clients.</em></p>

### 5.3 Running a check

Open a client and press the **New check** tile. Paste the website address and press **Start check**. The address is kept for the next check. Progress is shown while the site is captured and reviewed; the attorney can leave the page and come back.

<p align="center"><img src="presentation/screenshots/06-new-check-popup.png" alt="Figure 4. The New check popup (captured November 20, 2026)." width="760"></p>

<p align="center"><em>Figure 4. The New check popup (captured November 20, 2026).</em></p>

### 5.4 Dashboard

When the check is done, the client page shows a dashboard: one box per finding. The header shows how many pages were captured, how many research areas and questions were in scope, and a link to the coverage report. A summary line gives the count of potential red flags and information requests.

<p align="center"><img src="presentation/expanded-public-results.png" alt="Figure 5. Dashboard for a fictional company: 21 potential red flags and 16 information requests." width="760"></p>

<p align="center"><em>Figure 5. Dashboard for a fictional company: 21 potential red flags and 16 information requests.</em></p>

#### Views, filters and sorting

| Control | Options |
|---|---|
| View | All; By category (grouped by practice area); By severity (grouped by level) |
| Severity filter | Any severity level |
| Category filter | Any practice area present in the check |
| Result type | Potential red flag or Information needed |
| Status | Open and resolved (default), Open, Resolved, Dismissed, All |
| Agent | Any agent that produced a finding |
| Sort | Severity, category, page or number |

#### What each box shows

Each box shows the severity with its color, the status, the checklist question or issue title, the result type, the category, the agent that found it, the page and the quoted language. Buttons open the finding, show it on the page, start an email for that finding, resolve it, or add a comment. **Email** and **Download** at the top act on every finding currently shown, so filters choose what goes into an export.

| Severity | Color | Typical use |
|---|---|---|
| Critical | Red | The most serious issues on the legacy checklist. |
| High, Major | Orange | Serious issues for early review. Most inventory questions default to High. |
| Moderate, Minor | Green | Lower-priority issues. |
| Informational | Blue | Information requests: open questions for the client. |

<p align="center"><img src="presentation/all-categories.png" alt="Figure 6. The By category view." width="760"></p>

<p align="center"><em>Figure 6. The By category view.</em></p>

### 5.5 Finding page

Opening a finding shows everything about it on one page. The attorney's review panel sits on the right.

| Field | Content |
|---|---|
| Severity, Category, Status | From the checklist item and the attorney's review. |
| Detection | Model (with the agent name) or Website rule. |
| Checked on | Date of the check. |
| Page | Address of the captured page, with Show on page. |
| Jurisdiction | From the checklist item. |
| Language | The paragraph, its location and heading, with the quote highlighted. |
| Why it matters | From the checklist, or the model's reason for research questions. |
| Review basis | Inventory question id, evidence class and result type; owner; research default severity. |
| Authority | Authority leads from the checklist, with sources where a rule supplies them. |
| Your review | Status (Open, Resolved, Dismissed), severity, comment and an optional attorney-entered fix. Save, or Save and go back. |

Changing the status records a decision: Dismissed marks the finding as dismissed; Open or Resolved marks it as confirmed. Severity can be raised or lowered; the original severity is kept on the record.

### 5.6 Pages

The Pages tab lists every captured page with the number of findings on it. Selecting a page shows it as it looked when captured, with each finding outlined in place and listed beside it. The page is shown with its scripts removed and blocked (Section 10.3). **Open the real page** goes to the live site.

<p align="center"><img src="presentation/demo-source-highlight.png" alt="Figure 7. A captured page with two findings highlighted." width="760"></p>

<p align="center"><em>Figure 7. A captured page with two findings highlighted.</em></p>

### 5.7 Email drafts

Email opens a dialog with the recipient, subject and a message listing the selected findings with their comments, check date and status. The attorney can attach local documents and the review memo. **Download email draft** builds a standard `.eml` file in the browser with the files inside it. Nothing is uploaded: the files never leave the computer. The combined size limit is 20 MB.

Open the file in a mail app to review and send. Some mail apps open `.eml` files as received messages; use Forward to send them with attachments. Without attachments, **Open in mail app** uses an ordinary mail link, and **Copy message** copies the text. Clarity never sends email itself.

<p align="center"><img src="presentation/email-attachments.png" alt="Figure 8. Email dialog with an attached document and the review memo." width="460"></p>

<p align="center"><em>Figure 8. Email dialog with an attached document and the review memo.</em></p>

### 5.8 Word memo

Download saves a Word file named after the client and check date. It begins with the line "Privileged and confidential. Draft for attorney review.", then the client, client-matter number, website, check date and a count of findings by severity. Findings follow, grouped by severity, each with its title, page, quote, status, the attorney's comment and any attorney-entered fix. Fixes suggested by the model are never included.

### 5.9 Previous checks and changes

Below the dashboard, Previous checks lists every check of the client, newest marked Current, with how many findings are new or gone since the one before. Clicking a date shows that check's dashboard. Findings are matched across checks by checklist item and quoted language.

### 5.10 Ask about these checks

The panel to the right of the dashboard sends a question to Gemini together with the stored data for every check of this client: findings, statuses, comments and what is new or gone. The instructions tell the model to use only that data, to name findings by number and date, to say so when the data does not answer the question, and to write plain text. If Gemini cannot answer, the panel shows the error; no answer is substituted.

<p align="center"><img src="presentation/screenshots/14-previous-checks-history.png" alt="Figure 9. Previous checks (bottom left) and the chat panel answering a question about changes (captured November 20, 2026)." width="760"></p>

<p align="center"><em>Figure 9. Previous checks (bottom left) and the chat panel answering a question about changes (captured November 20, 2026).</em></p>

### 5.11 Review framework and coverage

The Review framework screen lists all 233 inventory questions with their ids, evidence class, owner and default severity. From a check, View review coverage shows the same framework for that check: which questions were reviewed from website text, which need client follow-up, which were Not assessed, and the page inventory.

### 5.12 Log

The Log tab lists every step of the check with a time: pages found, the model used, each document and agent answered, model changes, and errors. A separate table lists every answer removed by the quote check, with the reason (Section 6.7).

<p align="center"><img src="presentation/screenshots/18-log.png" alt="Figure 10. The Log tab (captured November 20, 2026)." width="760"></p>

<p align="center"><em>Figure 10. The Log tab (captured November 20, 2026).</em></p>

### 5.13 Test companies and Score

The five fictional test companies (Section 11.2) appear as clients with uploaded documents instead of a website. Their client page shows a **Check them** button. Their checks have a Score tab that compares the findings with the company's answer key, lists every planted issue that was missed and every finding that did not match the key.

<p align="center"><img src="presentation/screenshots/17-score.png" alt="Figure 11. Score tab for a test company (captured November 20, 2026)." width="760"></p>

<p align="center"><em>Figure 11. Score tab for a test company (captured November 20, 2026).</em></p>

### 5.14 Settings, Demo setup and appearance

Settings holds the API key, model and parallel requests (Section 4.3). On a hosted copy started with `CLARITY_LOCK_SETTINGS=1`, the Settings link is hidden and changes are refused. Demo setup creates or reuses a client pointed at the Lanternway fictional site (Section 13). Light mode is the default; the Dark mode switch is in the header and is remembered by the browser.

### 5.15 Suggested workflow for attorneys

1. Create the client with its name and client-matter number.
2. Run a check on the company's main website address.
3. Read the coverage report first, to see what was and was not reviewed.
4. Work through the dashboard by severity. Open each finding, read the highlighted paragraph in context with Show on page, and decide.
5. Dismiss findings that are not issues, with a short comment. Raise or lower severity where judgment differs from the default.
6. Turn information requests into questions for the client.
7. Filter to the findings to send and use Download for a memo, or Email for a draft with attachments.
8. After the company changes its site, run a new check and use Previous checks and the chat panel to see what changed.

<br>

---

## 6. How a Review Works

This section follows a website check through the code. The same steps apply to uploaded documents, except that capture is replaced by reading the uploaded files.

```mermaid
flowchart LR
    A["Website address<br/>from the attorney"] --> B["Capture<br/>up to 40 pages"] --> C["Reader<br/>numbered paragraphs"]
    C --> D["Agents<br/>Gemini prompts"] --> E["Quote check<br/>word-for-word match"]
    E --> F["Dashboard"]
    E --> G2["Memo and email"]
    E --> H["Chat over stored checks"]
```

*Figure 12. The review pipeline.*

### 6.1 Website capture

`capture.py` turns a website address into documents. It identifies itself with the user agent "RedFlagReview/1.0; attorney review tool" and works as follows:

1. Normalize the address and fetch the home page, following redirects. The final address sets the site.
2. Read `robots.txt`. Pages the site disallows for this user agent are skipped.
3. Collect links from the home page and every address in `sitemap.xml`, including nested sitemaps.
4. Keep only pages on the same site, and drop files such as images, PDFs, scripts, fonts, documents and media.
5. Rank pages so those most likely to matter come first: privacy, terms, pricing, plans, FAQ, how it works, about, services, treatment, conditions, medication, clinical, results, reviews, security, HIPAA, providers, insurance, Medicare, AI and app pages.
6. Fetch the home page and up to 39 more pages, several at a time, reading at most 3 MB per page.
7. Save each page exactly as fetched, find the site's name and logo, and log what was found and skipped.

| Limit | Value |
|---|---|
| Pages per check | 40 including the home page |
| Bytes read per page | 3,000,000 |
| Page timeout | 20 seconds (10 for robots.txt and logos) |
| Site boundary | Same host; www is ignored |

### 6.2 Reading documents

`reader.py` splits each page or file into numbered paragraphs. For HTML it walks the page, skips scripts and styles, and records the most recent heading above each paragraph, so a finding can say "paragraph 6, under 'Meet Wren'". Plain text and Markdown are split on blank lines and Markdown headings; Word files are read from their XML. Each document is given a kind (website, marketing, contract or entity) from its folder or file name, and each kind belongs to one of two parts: Website and marketing, or Contracts and entity documents. Supported uploads are `.html`, `.htm`, `.txt`, `.md` and `.docx`.

### 6.3 Website rules

Before any model call, `website_rules.py` applies deterministic rules that match exact language. A rule creates or upgrades a finding with Detection set to Website rule, a fixed severity, its own explanation and primary sources. Rules match whole paragraphs, so quoted, negated or revised versions of a claim do not trigger. They run even when no API key is set. A rule keeps the finding's number and the attorney's notes when the check is updated.

> **Note.** The code currently contains one rule. It matches the exact sentence "Wren is your AI therapist, available 24/7 to provide therapy between sessions." from the fictional Lanternway site and cites Illinois 225 ILCS 155 and California AB 489. It shows how deterministic rules work and will not fire on other websites. New rules for real use should be written as patterns for a class of claims (Section 16.4).

### 6.4 Tasks

The check's documents are paired with its chosen agents. A pair becomes a task when the agent owns at least one checklist item for that document's part. A website check uses every captured page and the Generalist agent, which owns all 259 website items, so a 10-page site is 10 tasks. Website and marketing documents are queued first.

### 6.5 Prompts

`gemini.py` builds one prompt per task. Long documents are split into parts of about 60,000 characters at paragraph boundaries, with paragraph numbers kept. Every request carries a fixed system instruction:

> **System instruction.** You help a health care regulatory lawyer do a first-pass red flag review of a digital health company. You read one document and list passages that match items on the checklist. Rules: use only checklist ids given. Copy the quote exactly from the numbered paragraph, word for word, one or two sentences at most. Report a passage only when its words actually do what the item describes. Skip compliant language, such as accurate disclaimers. One passage may match more than one item. For website inventory items, preserve evidence limits and distinguish information requests from potential red flags. If nothing matches, return an empty list.

The prompt body then contains, in order:

- For research inventory items: a block of review guardrails (Section 8.4) and the context paragraph for each practice area included.
- For legacy checklist items: the agent's role, its written background knowledge, and any reference material added locally for that agent.
- The checklist: one line per item with its id, evidence class, title and what to look for.
- The document's path and kind, then every paragraph as "[n] text".

### 6.6 Model calls

| Setting | Value |
|---|---|
| Endpoint | Generative Language API, generateContent, over HTTPS |
| Temperature | 0 |
| Output | JSON matching a fixed schema |
| Thinking | Low, where the model supports it; turned off automatically for models that reject it |
| Timeout | 90 seconds per request |
| Cache | Each answer saved under `data/cache/`, keyed by model and full prompt. The same prompt on the same model returns the saved answer. |

Each answer is a list of issues with five required fields: `item_id`, `paragraph`, `quote`, `reason` and `finding_type`, which must be Potential red flag or Information needed.

#### Model fallback

Calls go through a chain of models: the chosen model first, then a fixed list (`gemini-3-flash-preview`, `gemini-3.5-flash-lite`, `gemini-3.8-flash`, `gemini-flash-latest` and others). If a model reports that it is busy, unavailable or out of daily quota, the chain moves to the next one and logs the change. Per-minute quota errors are retried after the delay Google asks for, without moving down the chain. When every model has failed, the task records the error.

### 6.7 Checking answers

Every answer is checked before it can become a finding. An answer is dropped, with its reason recorded for the Log, when:

- its checklist id is not on the list given for that document;
- its quote is empty or shorter than four characters;
- its quote does not appear word for word in the given paragraph or anywhere else in the document (spacing, quotation marks and case are normalized first);
- it is a research question that needs client facts (C) or technical testing (WT);
- it concerns cookies, cookie banners or consent managers without any health context;
- its quote is only a heading or a question;
- it uses the evidence-strength question (MA-03) without words such as "clinically proven", "validated", "evidence-based" or "doctor tested".

### 6.8 Classification and severity

A kept answer becomes a finding. Its severity, jurisdiction and authority are copied from the checklist item. An answer marked Information needed gets Informational severity; the item's research default severity stays visible on the finding page. Each finding starts with status Open, decision Not reviewed, and empty comment and fix.

### 6.9 Finishing

When all tasks finish, findings are merged and de-duplicated by document, checklist item and paragraph. They are sorted by severity, then website before other documents, then item and position, and numbered from 1. Each document is marked Checked, or Not checked with the first error that stopped it.

### 6.10 Failure handling

| Situation | Result |
|---|---|
| No API key | The check fails with "No Gemini API key. Add one in Settings, then start a new review." Website rule findings already added remain. |
| Gemini fails for every model | The check fails with the last error. |
| Some tasks fail | The check finishes. Affected pages are marked Not checked with the reason; later tasks stop after the first Gemini error. |
| Nothing to check | The check fails with "The selected agents have nothing to check in the selected documents." |
| Chat cannot reach Gemini | The panel shows "Gemini did not answer" with the reason. |

Results from earlier checks or saved files are never shown in place of a failed run.

<br>

---

## 7. The Legal Knowledge Base

### 7.1 Checklist structure

`checklist.py` holds 268 issue types. They combine an original checklist written for this project and the 233 questions of the research inventory (Section 8), which are loaded as checklist items. Every item has these fields:

| Field | Meaning |
|---|---|
| id | Short identifier, such as ADV-1 or MA-01. |
| area | Practice area, used for grouping and agent ownership. |
| jurisdiction | Where the rule applies, such as Federal; NY; CA. |
| severity | Default severity: Critical, High, Major, Moderate, Minor or Informational. |
| parts | Which documents it applies to: Website and marketing, Contracts and entity documents, or both. |
| title | Plain name of the issue, shown on the finding. |
| look_for | What language to look for. This is the text the model reads. |
| authority | Statutes, regulations and guidance cited for the issue. |
| why | Why it matters, shown on the finding. |
| fix | A suggested fix. Kept in the data but never shown in exports. |

### 7.2 Areas

| Area | Items | Area | Items |
|---|---:|---|---:|
| Privacy | 27 | Accessibility and civil rights | 12 |
| Advertising | 26 | Consumer terms and pricing | 12 |
| FDA | 22 | EU GDPR and AI | 12 |
| Fraud and abuse | 22 | Tracking and interception | 11 |
| Telehealth | 19 | Reimbursement and records access | 10 |
| AI | 17 | Website integrity and coverage | 8 |
| Intake and applicability | 16 | Communications consent | 7 |
| Sensitive data and minors | 14 | Contracts | 3 |
| Prescribing and pharmacy | 13 | Corporate and IP | 3 |
| HIPAA and confidentiality | 12 | Corporate practice | 2 |

### 7.3 Severity defaults

| Severity | Items | Meaning |
|---|---:|---|
| Critical | 14 | Most serious; mostly from the original checklist |
| High | 168 | Serious; the default for most inventory questions |
| Major | 18 | Significant, from the original checklist |
| Moderate | 42 | Lower priority |
| Minor | 3 | Low priority |
| Informational | 23 | Intake and coverage questions |

Example item: **ADV-1, Health benefit claim without support** (Advertising; Federal, NY, CA; Critical). Look for: claims that a product or service cures, reverses, treats or guarantees a health result. Authority: FTC Act sections 5 and 12 (15 U.S.C. 45, 52) and the FTC Health Products Compliance Guidance. Why it matters: health claims need competent and reliable scientific evidence.

### 7.4 Agents

An agent is a prompt: a name, a focus line, written background knowledge for its area, and the checklist items it owns. Attorneys choose which agents run on uploaded documents; website checks use the Generalist.

| Id | Agent | Focus | Web | Docs |
|---|---|---|---:|---:|
| GEN | Generalist | Covers every area on the checklist in one pass. The default, and the fastest. | 259 | 23 |
| ADV | Advertising | FTC and state rules on health claims, endorsements and subscriptions. | 26 | 0 |
| FDA | FDA | When software or products become medical devices, and claims about FDA status. | 22 | 2 |
| PRIV | Privacy | Health data laws: HIPAA, FTC, Washington, California, COPPA, biometrics, Part 2 and GDPR. | 25 | 6 |
| TELE | Telehealth | Prescribing by telehealth, controlled substances and licensure. | 19 | 1 |
| FRAUD | Fraud and abuse | Kickbacks, beneficiary inducements, referral payments and billing. | 22 | 3 |
| CPOM | Corporate practice | MSO and friendly PC structures, control of clinical decisions, fee splitting. | 1 | 2 |
| AI | AI | State and EU AI laws for health care, chatbots and use of data to train models. | 17 | 3 |
| CON | Contracts | Deal terms in customer, vendor and health system contracts. | 0 | 3 |
| CORP | Corporate and IP | IP ownership, founder and contractor assignments, equity issuances. | 0 | 3 |
| WEB_IN | Intake and applicability | Intake and applicability | 16 | 0 |
| WEB_HP | HIPAA and confidentiality | HIPAA, PHI & Healthcare Confidentiality | 12 | 0 |
| WEB_TR | Tracking and interception | Cookies, Tracking, Session Replay & Interception | 11 | 0 |
| WEB_SD | Sensitive data and minors | Consumer Health Data, Biometrics, Genetics & Minors | 14 | 0 |
| WEB_AC | Accessibility and civil rights | ADA, Accessibility, Nondiscrimination & Language Access | 12 | 0 |
| WEB_RX | Prescribing and pharmacy | Prescribing, Pharmacy & Drug Promotion | 13 | 0 |
| WEB_RB | Reimbursement and records access | Reimbursement, Patient Financial Notices & Records Access | 10 | 0 |
| WEB_CT | Consumer terms and pricing | Consumer Terms, Pricing, Subscriptions & Enrollment | 12 | 0 |
| WEB_CM | Communications consent | Email, SMS, Calls & Lead-Generation Consent | 7 | 0 |
| WEB_EU | EU GDPR and AI | EU GDPR & EU AI Act — Conditional Module | 12 | 0 |
| WEB_QC | Website integrity and coverage | Website Integrity, Cross-Page Consistency & Review Coverage | 8 | 0 |

Web and Docs give the number of checklist items each agent owns for each part.

### 7.5 Local changes to agent knowledge

`knowledge.py` reads an optional `data/knowledge.json` that can change an agent's name, focus and knowledge text, add or remove agents, add reference material for an agent, or change checklist items. Reference material is added to that agent's prompts under "Reference material supplied by the firm for your area". This version has no editing screen for these overrides; they are made by editing the file. Saved checks keep their findings if an item is later removed.

### 7.6 Citation status

The checklist sets `CITATIONS_CHECKED = False`. Authority text was drafted from public sources and has not been confirmed by an attorney. The research inventory describes its authorities as leads that require legal verification. Attorneys should check every citation before relying on a memo.

<br>

---

## 8. Research Inventory and Review Framework

### 8.1 Source and status

Website checks use the Digital Health Website Compliance Master Issue Inventory dated October 21, 2026 (version 2026-10-21-v1). The original text is kept in `research/master-issue-inventory.txt`; `redflag/research_inventory.json` is its structured form, keeping the original ids, questions, evidence labels, owners and default ratings. It is a research draft whose authority leads require legal verification. Of 237 questions in the inventory, 233 are kept. Four cookie checks (TR-06, TR-07, TR-10, TR-12) are excluded: Cookie banner, cookie purpose and preference-state checks excluded from this website-text review. Non-cookie tracking/interception research retained; technical tests marked Not assessed.

### 8.2 Practice areas

| Id | Practice area | Qs | W | WC | C | WT | Owner |
|---|---|---:|---:|---:|---:|---:|---|
| IN | Intake and applicability | 16 | 2 | 9 | 5 | 0 | Lead reviewing attorney |
| MA | Marketing Claims, Substantiation & FTC | 22 | 4 | 18 | 0 | 0 | advertising/consumer-protection counsel |
| FD | FDA Regulatory, Device Software & Diagnostic Products | 19 | 1 | 18 | 0 | 0 | FDA/product-regulatory counsel |
| PR | Privacy, Data Security & General State Privacy Rights | 17 | 1 | 14 | 0 | 2 | privacy/cybersecurity counsel |
| HP | HIPAA, PHI & Healthcare Confidentiality | 12 | 0 | 12 | 0 | 0 | healthcare privacy counsel |
| TR | Cookies, Tracking, Session Replay & Interception | 11 | 0 | 6 | 0 | 5 | privacy/ad-tech counsel, with authorized technical support |
| SD | Consumer Health Data, Biometrics, Genetics & Minors | 14 | 0 | 14 | 0 | 0 | sensitive-data/children’s privacy counsel with healthcare support |
| AC | ADA, Accessibility, Nondiscrimination & Language Access | 12 | 0 | 5 | 1 | 6 | accessibility/civil-rights counsel |
| TH | Telehealth, Professional Licensure & Clinical Practice | 16 | 0 | 15 | 0 | 1 | healthcare professional-regulation counsel |
| RX | Prescribing, Pharmacy & Drug Promotion | 13 | 0 | 13 | 0 | 0 | prescribing/pharmacy counsel with FDA support |
| FA | Fraud & Abuse, Referral Economics & Inducements | 19 | 1 | 18 | 0 | 0 | healthcare fraud-and-abuse counsel |
| RB | Reimbursement, Patient Financial Notices & Records Access | 10 | 0 | 10 | 0 | 0 | healthcare reimbursement counsel |
| AI | Artificial Intelligence, Clinical Substitution & Transparency | 13 | 0 | 13 | 0 | 0 | AI/healthcare counsel |
| CT | Consumer Terms, Pricing, Subscriptions & Enrollment | 12 | 3 | 8 | 0 | 1 | consumer-protection/technology-transactions counsel |
| CM | Email, SMS, Calls & Lead-Generation Consent | 7 | 0 | 7 | 0 | 0 | communications/consumer-privacy counsel |
| EU | EU GDPR & EU AI Act (conditional) | 12 | 0 | 12 | 0 | 0 | EU privacy/AI counsel |
| QC | Website Integrity, Cross-Page Consistency & Review Coverage | 8 | 5 | 2 | 0 | 1 | lead reviewing attorney/coverage coordinator |
|  | **Total** | **233** | **17** | **194** | **6** | **16** |  |

Owner is the specialist role the inventory assigns to the area, shortened to its first part.

### 8.3 Evidence classes

| Class | Meaning | How Clarity treats it | Count |
|---|---|---|---:|
| W | Answerable from website text alone | Reviewed by the model; quotes must match. | 17 |
| WC | Website text raises it; client facts settle it | Reviewed by the model. A missing fact alone gives an information request. | 194 |
| C | Needs facts from the client | Listed as a client follow-up in the coverage report. | 6 |
| WT | Needs authorized technical testing | Marked Not assessed in the coverage report. | 16 |

### 8.4 Guardrails

Prompts for inventory questions begin with guardrails that keep the model within what static text can show. In summary, the model is told to:

- treat website statements as claims, not verified facts, and keep exact qualifications, negations and population limits;
- use Potential red flag only for a concrete adverse statement or contradiction visible in the quoted text, and Information needed when a missing client fact is the only basis for concern;
- never assert a missing license, absent study, actual data flow or billing practice from text alone;
- leave C and WT questions to the coverage report, and never infer tracker execution, payloads, accessibility results, licenses or consent records from static text;
- apply EU, child, biometric and prescribing questions only when the text gives the needed territorial, age, data or service signal;
- give no legal fixes, generate no citations and assert no disputed dates;
- skip cookie, cookie-banner and consent-manager checks under every category;
- never report a heading, question, page title or generic statement as an adverse practice;
- apply negative controls, such as: an adults-only policy does not raise child-user concerns, and a human clinician treating a patient is not device software.

### 8.5 How results are classified

- A **potential red flag** is a concrete problem the website text supports.
- An **information request** is a question the website leaves open. It has Informational severity; the research rating for an adverse answer stays visible in the finding's detail.
- Intake and coverage questions stay in the framework and never appear as finding boxes.
- Headings and cookie-only boilerplate are filtered out.
- EU applicability and foreign referrals stay conditional.
- No result count or recall target is enforced.
- Exports and finding pages carry only remediation an attorney enters.

### 8.6 Coverage report

Each website check saves the framework it used and its page inventory. The coverage report for a check lists every question with how it was handled: reviewed from text, client follow-up, or Not assessed. Text questions are sent in focused passes that keep each practice area's questions together, up to 45 questions per pass.

<br>

---

## 9. Data and Storage

All data is stored as JSON in the data folder (Section 4.4). This section lists the fields, so the files can be read, audited or migrated.

### 9.1 Clients

| Field | Meaning |
|---|---|
| id | Ten-character random id |
| name | Client name |
| matter | Client-matter number |
| url | Last website checked |
| created | Creation time (Unix seconds) |
| demo_site | Set on the demo client created by Demo setup |

### 9.2 Checks

Each check is a folder `data/reviews/<id>/` with `review.json` and a `raw/` folder of captured pages.

| Field | Meaning |
|---|---|
| id, client_id | Twelve-character check id; the client it belongs to |
| company, matter, url | Client name, matter number and website at the time of the check |
| created, finished | Start and end times |
| status, error | Capturing, Selecting, Queued, Running, Done or Failed; the failure reason |
| model | The model that answered |
| documents | Captured pages or uploaded files: path, kind, part, status and numbered paragraphs |
| skipped | Pages or files that could not be read, with reasons |
| agents | Agents chosen for the check |
| tasks, done | Number of tasks and how many have finished, for the progress bar |
| issues | The findings (below) |
| dropped | Model answers removed by the quote check, with reasons |
| log | Time-stamped steps shown on the Log tab |
| answer_key | For test companies only |
| framework | The research framework and page inventory used |

### 9.3 Findings

| Field | Meaning |
|---|---|
| n | Finding number within the check |
| item_id, item | Checklist id and a copy of the checklist item at the time of the check |
| doc, paragraph, quote | Document index, paragraph number and the exact quoted text |
| reason | The model's short reason |
| finding_type | Potential red flag or Information needed |
| agent, detection_method | Agent that found it; Website rule for rule findings |
| severity, original_severity | Current severity and the default it started with |
| state, decision | Open, Resolved or Dismissed; Not reviewed, Confirmed or Dismissed |
| counseling, remediation | Attorney comment and attorney-entered fix |

### 9.4 Other files

| File | Content |
|---|---|
| `settings.json` | key, model, parallel, and the model list from the last test |
| `cache/*.json` | One saved model answer per model and prompt |
| `knowledge.json` | Optional agent and checklist overrides (Section 7.5) |

### 9.5 Writes and concurrency

Every write goes to a temporary file that is then renamed over the old one, so a crash cannot leave a partial file. Each check has its own lock, and updates read, change and save the record under that lock, so background tasks and the attorney's edits do not overwrite each other. The clients file has a single lock.

### 9.6 Retention

Clarity never deletes checks on its own. Deleting a client removes it from the client list. Captured pages, saved model answers and checks stay in the data folder until removed. Firms should apply their own retention policy to that folder.

<br>

---

## 10. Security and Privacy

### 10.1 Access

- The server listens on 127.0.0.1 by default, so only the same computer can reach it.
- Every page except the start screen, health check, static files and demo site needs a session cookie. A new random session value is made each time the server starts, and the cookie is HttpOnly and SameSite=Lax.
- An optional shared password (`CLARITY_PASSWORD`) is compared in constant time.
- After sign-in, the app only redirects to local paths, which prevents open redirects.

### 10.2 API key

- The key is stored in `data/settings.json` or read from the environment, and is never written into any page. A test checks that the settings page does not contain it.
- With `CLARITY_LOCK_SETTINGS=1`, visitors cannot see or change model settings; a test checks that a posted key is refused.

### 10.3 Captured pages

Captured pages are untrusted. When one is shown in the Pages view, Clarity removes script tags, inline event handlers, refresh tags and base tags, adds a random nonce for its own highlight script, and serves the page with a content security policy that allows only that script, blocks plugins, blocks form submission and only allows framing by Clarity. The page is shown in a sandboxed frame. A test confirms that a site's scripts do not run.

### 10.4 Files and paths

Requests for static files and the demo site are resolved to real paths and refused if they fall outside their folder, which blocks path traversal.

### 10.5 Email drafts

Email drafts are built in the browser. Header values are encoded so that a line break in a subject or address cannot add recipients; tests cover header injection, binary attachments and long non-ASCII subjects.

### 10.6 Data sent to Google

The text of every captured page or uploaded document in a check is sent to the Gemini API, together with the checklist text. Chat questions send the stored check data for that client. Whether this is allowed for a given client depends on the firm's agreement with Google and the client's instructions. Confirm before using real client documents, and prefer an enterprise account with data-use terms the firm has approved.

### 10.7 Recommendations for production use

1. Run locally, or host behind the firm's single sign-on over HTTPS. Set `CLARITY_PASSWORD` on any hosted copy.
2. Use a firm-owned Gemini key with approved data terms, and lock settings on shared copies.
3. Keep the data folder on encrypted storage and apply a retention policy.
4. Have an attorney confirm the checklist citations.
5. Review changes to prompts and rules like any other change to legal content.

<br>

---

## 11. Testing and Validation

### 11.1 Automated tests

Run the suite with `python3 -m unittest discover tests`. It starts the real server on a local port and replaces only the network call to Gemini, so every screen, route, file write and validation step is exercised. On December 7, 2026 all 38 tests passed in about 13 seconds.

| File | Tests | What they cover |
|---|---:|---|
| `tests/test_app.py` | 26 | The whole app with a stand-in for Gemini: start screen, clients, one-click website check, live capture of the demo site, quote validation, model fallback, agent selection, memo opens in Word format, chat and chat failure, check without key, preview script blocking, settings lock, password, demo setup, hosting addresses, presentation clients. |
| `tests/test_inventory.py` | 7 | Every supplied question is kept except the four cookie checks; text review cannot claim client-only or technical findings; prompts use the research guardrails; headings and cookie boilerplate are not findings; per-minute quota retries; fixes are left out of exports; all pages and scope questions are available. |
| `tests/test_website_rules.py` | 5 | The exact claim starts High; negations, quotations and revised claims do not trigger; numbers and notes survive re-runs; rules work without a key; detail and memo credit the rule. |
| `tests/test_email_draft.py` | 3 | Messages and binary attachments survive a MIME parser; header injection; long Unicode subjects. |

### 11.2 Test companies

Five fictional companies were written to measure recall and precision. Each is generated from a Python spec in `testbed/specs/`. Website pages, marketing materials, contracts and entity documents are written as lists of paragraphs. A planted issue is marked inline:

```text
"[[ADV-1|Our program is clinically proven to cut anxiety symptoms by 60% in eight weeks.]]"
"[[TELE-3|Licensed clinicians in all 50 states.]]"
```

`python3 testbed/build.py` removes the markers, writes the files under `testbed/companies/`, and writes an `answer_key.json` listing each planted issue with its checklist id, domain, jurisdiction, severity, authority, document, paragraph, trigger text and remediation. Files with nothing planted are listed as clean documents, so findings on them count against precision.

| Company | Business | Web | Docs | Planted | Clean |
|---|---|---:|---:|---:|---:|
| Lanternway Health | Online behavioral health, MSO and friendly PC, prescribing, AI companion | 9 | 18 | 25 | 9 |
| Petalcycle | Consumer women's health app, teen users, EU site | 9 | 18 | 20 | 11 |
| Corvane Clinical AI | AI decision support sold to health systems | 10 | 18 | 22 | 12 |
| Tidemark Remote Care | Remote monitoring marketed to Medicare patients | 9 | 18 | 18 | 12 |
| Larkspur Wellness (held out) | GLP-1 weight care telehealth with an AI coach | 9 | 18 | 21 | 11 |

Larkspur Wellness was written separately and kept aside from prompt changes, as a held-out check on overfitting.

### 11.3 Scoring

`score.py` compares a check with its answer key. A finding matches a planted issue when the checklist id and document are the same and either the paragraph is the same or the quote overlaps the trigger text. Scores use every finding the model reported, before any attorney decision.

| Measure | Definition |
|---|---|
| Critical recall | Planted Critical issues found, divided by planted Critical issues. Target: 90%. |
| Overall recall | Planted issues found, divided by all planted issues. |
| Precision | Findings that match a planted issue, divided by all findings. |
| Findings on clean documents | Findings in files with nothing planted. |
| Missed and extra | Lists of planted issues not found and findings not in the key. |
| Unchecked | Documents with planted issues that were not checked. |

Run every company with the real model using `python3 app.py eval`. Results depend on the model and date, and should be re-run after any change to prompts, the checklist or the model.

### 11.4 Demo rehearsals

The fictional Lanternway website (Section 13) was used for live rehearsals. These are single runs on one synthetic site and do not measure accuracy, but they show the system working end to end.

| Date | Configuration | Result |
|---|---|---|
| Nov 26, 2026 | Three default pages, original checklist | Six findings: four Critical, one Major, one Minor. All six quotes matched their captured paragraphs. |
| Nov 27, 2026 | Same, on the hosted copy | Six findings; preflight captured all 10 pages and all 14 planted passages. |
| Nov 28, 2026 | All captured pages, full 233-question inventory | All 10 page tasks completed with no errors: 21 potential red flags and 16 information requests. |

| Id | Severity | Finding from the November 26 rehearsal |
|---|---|---|
| ADV-1 | Critical | Homepage: unsupported clinical outcome claim |
| CPOM-1 | Critical | How it works: company control over treatment plans |
| PRIV-2 | Critical | Privacy: assessment answers shared with advertising partners |
| TELE-1 | Critical | How it works: controlled-substance prescribing statement |
| PRIV-9 | Major | How it works: substance-use treatment confidentiality issue |
| TELE-3 | Minor | Homepage: all-state clinician availability claim |

### 11.5 What the validation does not show

- The test documents are short and were written alongside the checklist, so scores on them will be higher than on real company documents.
- No comparison against a specialist team's review of a real company has been done. The 90% critical recall target has not been measured on real data.
- Rehearsal counts describe single runs and are not estimates of precision or recall.
- Model answers can change between model versions; cached answers make re-runs repeatable only for the same model and prompt.

<br>

---

## 12. Deployment and Operations

> **Hosted demo.** The hosted demo was taken down in December 2026. For a demonstration or to have it hosted again, contact Shreeniket Bendre ([github.com/Sben05](https://github.com/Sben05)).

### 12.1 Docker image

`Dockerfile` builds a small image from `python:3.12-slim` with the app, the `redflag/` package, static files, the testbed and the built demo site. It sets:

```text
HOST=0.0.0.0  PORT=8765  CLARITY_DATA_DIR=/data
CLARITY_DEMO_ONLY=1  CLARITY_LOCK_SETTINGS=1
CMD python3 app.py --no-browser
```

Demo mode adds five fictional clients once, with names and matter numbers and no checks, and keeps any clients already in the data folder. The image leaves out the developer's clients, reviews, API key, model cache, recordings and screenshots. Mount a persistent volume at `/data` to keep checks.

### 12.2 Railway

The demo ran on Railway as two services built from the same image. `railway.json` selects the Dockerfile, a `/healthz` health check with a 60-second timeout, and restart on failure up to five times. The app service has a volume at `/data`. The website service sets `CLARITY_SITE_ONLY=1`, which serves only the fictional site and refuses form submissions; the app links to it through `DEMO_SITE_URL`. Railway supplies the public host name in `RAILWAY_PUBLIC_DOMAIN`, which the app uses for demo links unless `PUBLIC_URL` is set.

### 12.3 Render

`render.yaml` describes the same app as a Render web service on a paid instance with a 1 GB disk at `/data`, a `/healthz` check, and `GEMINI_API_KEY` and `CLARITY_PASSWORD` entered in the Render dashboard.

### 12.4 Environment variables

| Variable | Use |
|---|---|
| `GEMINI_API_KEY` | Server-side key for reviews and chat. |
| `GEMINI_MODEL` | Model used when none is saved. |
| `PUBLIC_URL` | Explicit public origin, such as a custom HTTPS domain. |
| `RAILWAY_PUBLIC_DOMAIN` | Set by Railway; used when PUBLIC_URL is not set. |
| `CLARITY_DATA_DIR` | Data folder. /data in the container. |
| `CLARITY_DEMO_ONLY` | 1 adds the fictional presentation clients once and skips test-company seeding. |
| `CLARITY_LOCK_SETTINGS` | 1 hides model settings and refuses changes. |
| `CLARITY_PASSWORD` | Optional shared password on the start screen. |
| `CLARITY_SITE_ONLY` | 1 serves only the fictional website. |
| `CLARITY_TRUST_PROXY` | 1 trusts X-Forwarded-Proto when building links behind a proxy. |
| `DEMO_SITE_URL` | Address of the separate fictional website service. |
| `HOST` | Listen address. 127.0.0.1 locally, 0.0.0.0 in the container. |
| `PORT` | Listen port. Default 8765. |

### 12.5 Checks before a demonstration

```text
python3 scripts/demo_preflight.py                      # local copy
python3 scripts/demo_preflight.py "$PUBLIC_URL/demo/"   # hosted copy
```

The preflight captures the fictional site and confirms the logo, every planted passage and the default page selection, without calling Gemini. Then use Settings, Save and test (locally) to confirm the model key works.

### 12.6 Temporary sharing from a Mac

`scripts/share_public_demo.py` starts a separate demo instance on port 8877 with its own data folder and exposes it through a cloudflared or localhost.run tunnel. It passes the configured model key to that process, keeps local clients private, checks the public health address, and saves both addresses to `data/public-demo/share.json`. Temporary addresses change, so use a hosted service for links that must keep working.

### 12.7 Operations

| Task | How |
|---|---|
| Health check | GET /healthz returns {"status": "ok"}. |
| Logs | The server prints each request and any errors to standard output; each check keeps its own log. |
| Back up | Copy the data folder while the app is stopped. |
| Upgrade | Pull the new code and restart. Data files are read as they are; old checks keep their copied checklist items. |
| Take down | Stop the service and delete its volume. Delete or rotate the Gemini key. |

<br>

---

## 13. Demonstration Materials

### 13.1 Lanternway fictional website

`demo-site/` builds a realistic website for Lanternway Health, a made-up online therapy and psychiatry company, with nine pages (home, how it works, ADHD care, Wren AI companion, pricing, clinicians, FAQ, privacy and terms) and an interactive assessment. Fourteen passages were planted for the demo. The site's answer key is kept outside the published folder and is never given to Gemini. The site is served by Clarity at `/demo/` and was also hosted as a separate service so it could be checked like any public site. It takes no real bookings and stores no submitted data.

<p align="center"><img src="presentation/demo-setup.png" alt="Figure 13. Demo setup screen (captured November 26, 2026)." width="760"></p>

<p align="center"><em>Figure 13. Demo setup screen (captured November 26, 2026).</em></p>

### 13.2 Presentation files

| File | Content |
|---|---|
| `presentation/DEMO-GUIDE.md` | Recording sequence, checked results and rehearsal notes |
| `presentation/walkthrough-v2/` | Narrated walkthrough video, script, captions and memo |
| `presentation/walkthrough/` | First full walkthrough video with narration files |
| `presentation/*.docx` | Word memos exported from rehearsal checks of fictional companies |
| `presentation/screenshots/` | Screen-by-screen captures from November 20, 2026 |
| `screenshots/` | Earlier captures from November 19, 2026 |
| `scripts/record_walkthrough*.cjs` | Browser automation used to record the walkthrough |
| `scripts/render_walkthrough_v2.py` | Joins clips, narration and captions into the final video |

The exported memos carry the line "Privileged and confidential" because that is the memo template. They describe fictional companies only.

<br>

---

## 14. Development History

### 14.1 First version: Clarity prototype

The first version, kept in `clarity-prototype/`, was a Next.js web app with a Python backend. It discovered pages, let the user pick which to read, and split them into passages. Sixteen agents, one per inventory group, chose passages for their own questions using pattern lists and BM25 ranking, then sent batches to a model (Gemini, Groq or a local model). A browser check loaded pages in fresh browsers to observe trackers before and after consent. A second pass re-read every High finding. The interface showed each stage live and waited for the user at each step. A fictional site, Bloom Health, served as its test case.

It worked, but review feedback pointed to four problems: the problem it solved was not stated clearly; parts were called retrieval or agentic when they were simpler; there was no measured validation; and the demo relied on improvised steps. Installing it also needed Node, Python packages and a browser engine.

### 14.2 The rebuild

The rebuild, started on November 18, 2026, kept the goal and changed the approach:

- A checklist first: every finding must map to a written issue with authority, severity and why it matters.
- Whole documents sent to the model, so no retrieval step can hide a passage.
- Fictional companies with answer keys, so recall and precision can be measured.
- Python standard library only, so it runs anywhere without installation.
- A single dashboard designed around the attorney's decisions, as sketched by the project lead.

Later work added the website capture, client records, previous-check comparison, chat, the full research inventory, the fictional Lanternway site, email attachments, deployment, and the tests listed in Section 11.

### 14.3 Commit timeline

| Date | Change |
|---|---|
| Oct 13, 2026 | Start Clarity prototype: Next.js frontend, Python backend, crawler and memo |
| Oct 14, 2026 | Add statement extraction and diligence checks |
| Oct 22, 2026 | Add v2 master issue list |
| Nov 09, 2026 | Rework backend into specialist checks with retrieval and lexicon |
| Nov 09, 2026 | Add landing page imagery and display fonts |
| Nov 09, 2026 | Add findings view, disclosure helper and theme |
| Nov 10, 2026 | Add Bloom Health example site with answer key |
| Nov 10, 2026 | Add launch screen, request panel and walkthrough deck |
| Nov 10, 2026 | Add Playwright tests for setup, viewport, landing and results flows |
| Nov 11, 2026 | Add HTTP tracing, site identity and model usage tracking |
| Nov 11, 2026 | Add Gemini key settings and retrieval verification evidence |
| Nov 18, 2026 | Start red flag review rebuild |
| Nov 18, 2026 | Add stylesheet |
| Nov 18, 2026 | Add testbed: five fictional companies with planted issues and answer keys |
| Nov 19, 2026 | Add client list, demo builder and app screenshots |
| Nov 20, 2026 | Add presentation screenshots |
| Nov 26, 2026 | Add public demo site for the live walkthrough |
| Nov 26, 2026 | Add Docker and Render deployment config |
| Nov 26, 2026 | Add demo preflight and walkthrough recording scripts |
| Nov 26, 2026 | Add recording title card |
| Nov 26, 2026 | Add demo guide, live review export and walkthrough video |
| Nov 27, 2026 | Deploy on Railway and add public demo sharing script |
| Nov 28, 2026 | Add structured research issue inventory to website reviews |
| Nov 28, 2026 | Add website rules, AI therapy rule and email attachments |
| Dec 07, 2026 | Rewrite README and add user, deployment and review framework docs |
| Dec 07, 2026 | Note that the hosted demo was taken down and remove its links |
| Dec 07, 2026 | Update clone command for the renamed repository |
| Dec 07, 2026 | Add project documentation PDF |
| Dec 08, 2026 | Restyle documentation PDF in a formal layout |
| Dec 08, 2026 | Expand project documentation PDF |
| Dec 08, 2026 | Make the README the full project documentation |

### 14.4 Changes at handoff

- Removed a fallback that showed saved or earlier results when Gemini was slow or had no key. Checks and chat now fail visibly instead.
- Removed a seeded example client for a real company and its logo files.
- Removed Wilson Sonsini brand image files from the public code; the start page uses plain text.
- Took down the hosted demo and removed its links.

<br>

---

## 15. Limits and Known Issues

### 15.1 Legal content

- Checklist citations and research authority leads have not been confirmed by an attorney.
- Jurisdictions are limited to federal law; California, New York, Texas, Washington, Colorado and Illinois; and GDPR and the EU AI Act where they apply.
- Severity defaults are starting points. Attorneys should expect to raise or lower many of them.
- The single website rule is tied to the demo site's wording.

### 15.2 Coverage

- Text only: images, PDFs, video and audio are skipped. Convert PDFs to .docx or text to review them as uploads.
- Pages built in the browser by JavaScript may yield little or no text.
- At most 40 pages per check; pages not linked from the home page or sitemap are missed.
- Sites that block the user agent in robots.txt are not captured.
- Tracking, cookies, accessibility and other behavior need technical testing and are not assessed.

### 15.3 Model behavior

- The model can miss passages. The quote check removes invented quotes but cannot add missed ones.
- Results vary across model versions. The cache keeps re-runs stable only for the same model and prompt.
- Quota limits on the Google account can slow or stop large checks; pages affected are marked Not checked.

### 15.4 Validation

- Recall and precision have been measured only on fictional companies written alongside the checklist.
- No study against a specialist team on real companies has been done.

### 15.5 Operations

- No user accounts or audit trail of who changed a finding.
- No editing screen for agent knowledge or the checklist.
- No automatic data retention or deletion.
- Document contents are sent to Google's Gemini API.

<br>

---

## 16. Maintaining and Extending

### 16.1 Add or change a checklist item

1. Add an entry to the items list in `redflag/checklist.py` with every field in Section 7.1. Use a new id; never reuse an old one, because saved checks refer to items by id.
2. Give it to an agent by setting its area to that agent's area.
3. If it should be measured, plant it in a test company spec and rebuild the testbed.
4. Run the tests and `python3 app.py eval`, and compare scores with the previous run.

### 16.2 Add or change an agent

Agents are defined in `redflag/agents.py` with an id, name, area, focus line and knowledge text. Knowledge text should say what is and is not a problem in plain sentences, since the model reads it directly. Local changes can also be made in `data/knowledge.json` without editing code (Section 7.5).

### 16.3 Update the research inventory

Edit `redflag/research_inventory.json`, keeping ids, evidence classes and owners. Keep the original text in `research/`. The inventory tests check that every question is present except declared exclusions; update the exclusion list deliberately.

### 16.4 Add a website rule

Rules live in `redflag/website_rules.py`. A good rule matches a class of claims with a careful pattern, includes negation and quotation tests, cites primary sources, and states what the match does and does not establish. Add tests in `tests/test_website_rules.py` for positive matches, negations, quoted text and re-runs.

### 16.5 Add a test company

Copy a spec in `testbed/specs/`, write the pages and documents with planted issues in `[[ID|text]]` form, run `python3 testbed/build.py`, and confirm the answer key. Keep at least one company held out from prompt changes.

### 16.6 Change the model

Choose a model in Settings or set `GEMINI_MODEL`. To change the fallback order, edit `FALLBACKS` in `redflag/gemini.py`. Re-run the evaluation after any change, since answers and recall can shift.

### 16.7 Run the tests

```text
python3 -m unittest discover tests
python3 app.py eval
```

### 16.8 Suggested next steps

1. Have attorneys confirm every checklist citation and severity default.
2. Measure recall against a specialist review of two or three real companies, with permission.
3. Add PDF reading and an option to render JavaScript pages.
4. Write website rules for common claim types, with tests.
5. Add user accounts, an audit trail of decisions, and single sign-on for hosted use.
6. Add an editing screen for agent knowledge and checklist items, with change history.
7. Extend contract and entity document review and validate it on real documents.

<br>

---

## Appendix A. Routes

All routes are served by `app.py`. Except where noted, they require a session from the start screen.

| Method | Path | Purpose |
|---|---|---|
| GET | /login | Start screen (no session needed) |
| POST | /login | Start a session; checks the password if set |
| GET | /logout | End the session |
| GET | / | Clients |
| GET | /new | New client form |
| POST | /clients | Create a client |
| GET | /c/&lt;client&gt; | Client page and dashboard; ?run= selects a check |
| POST | /c/&lt;client&gt;/check | Start a website check |
| POST | /c/&lt;client&gt;/start/&lt;check&gt; | Start a captured check with default pages and agent |
| POST | /c/&lt;client&gt;/chat | Ask about this client's checks (JSON) |
| POST | /c/&lt;client&gt;/delete | Delete the client |
| GET | /r/&lt;check&gt;/i/&lt;n&gt; | Finding page |
| POST | /r/&lt;check&gt;/i/&lt;n&gt; | Save status, severity, comment and fix |
| GET | /r/&lt;check&gt;/preview | Pages view |
| GET | /r/&lt;check&gt;/raw/&lt;doc&gt; | One captured page, sanitized, with its security policy |
| GET | /r/&lt;check&gt;/status.json | Progress for the dashboard |
| GET | /r/&lt;check&gt;/email | Email subject and body (JSON, or text with ?format=text) |
| GET | /r/&lt;check&gt;/memo.docx | Word memo; ?n= selects findings |
| GET | /r/&lt;check&gt;/coverage | Coverage report for the check |
| GET | /r/&lt;check&gt;/score | Score (test companies only) |
| GET | /r/&lt;check&gt;/log | Log and dropped answers |
| GET | /framework | Review framework |
| GET, POST | /settings | Model settings; POST saves and tests |
| GET | /rehearsal | Demo setup |
| POST | /rehearsal/client | Create or reuse the demo client |
| GET | /demo/... | Fictional Lanternway site (no session needed) |
| GET | /static/... | Styles and scripts (no session needed) |
| GET | /healthz | Health check (no session needed) |

<br>

---

## Appendix B. Module Reference

| Module | Main functions |
|---|---|
| `app.py` | Screens (home, client_page, issue_page, preview_page, framework_page, settings_page, log_page, score_page), the request handler, setup of demo and test clients, and main(). |
| `redflag/capture.py` | discover() finds pages; capture() fetches and saves them; site_name() and find_logo() name the site. |
| `redflag/reader.py` | read_file() turns one file into numbered paragraphs; unpack() reads a folder or zip; guess_kind() assigns the document kind. |
| `redflag/review.py` | create(), start(), start_default(), run(), tasks_for(), load(), save(), update(), counts(). |
| `redflag/gemini.py` | Chain (model fallback), check_document(), validate(), ask() for chat, plain(), test(), list_models(). |
| `redflag/checklist.py` | ITEMS, BY_ID, AREAS, SEVERITIES, items_for(), item_of(). |
| `redflag/inventory.py` | GROUPS, GUARDRAILS, text_reviewable(), snapshot(). |
| `redflag/agents.py` | AGENTS, BY_ID, DEFAULT, items(), parts(), for_item(). |
| `redflag/knowledge.py` | load(), update_agent(), add_agent(), delete_agent(), add_reference(), save_item(), reset(). |
| `redflag/website_rules.py` | apply() adds or upgrades rule findings; item() builds the rule's checklist entry. |
| `redflag/clients.py` | all_clients(), get(), create(), update(), delete(), checks(), last_check(), migrate(). |
| `redflag/preview.py` | render() builds a sanitized page with highlights; csp() returns its security policy. |
| `redflag/memo.py` | blocks() and docx() build the memo; email() builds the email subject and body. |
| `redflag/score.py` | score() compares a check with its answer key; pct() formats results. |
| `redflag/settings.py` | load() and save() for the local settings file. |
| `static/email-draft.js` | Builds the .eml draft with attachments in the browser. |
| `evaluate.py` | Runs every test company with the real model and prints scores. |
| `testbed/build.py` | Builds test company files and answer keys from specs. |

<br>

---

## Appendix C. Repository Map

| Path | Contents |
|---|---|
| `app.py` | Web app, Python standard library only |
| `start.command` | Double-click launcher for macOS |
| `evaluate.py` | Scoring run, also python3 app.py eval |
| `redflag/` | Review engine (Appendix B) |
| `static/` | Stylesheet and email draft script |
| `testbed/` | Test company specs, generated files and answer keys |
| `tests/` | Automated tests |
| `research/` | Master issue inventory and implementation notes |
| `demo-site/` | Lanternway fictional website and its build script |
| `scripts/` | Demo preflight, public sharing, walkthrough recording and rendering |
| `presentation/` | Demo guide, screenshots, memo exports and walkthrough videos |
| `screenshots/` | Early app screenshots |
| `docs/` | User guide, deployment guide, review framework notes and this document |
| `clarity-prototype/` | First version (Next.js and a Python backend), kept for reference |
| `Dockerfile, railway.json, render.yaml` | Deployment configuration |

<br>

---

## Appendix D. Glossary

| Term | Meaning |
|---|---|
| Agent | A prompt with written knowledge for one area and the checklist items it owns. |
| Answer key | The list of issues planted in a test company, used for scoring. |
| Check | One review of a client's website or documents at a point in time. |
| Checklist item | A written issue type with area, jurisdiction, severity, authority and what to look for. |
| Coverage report | For a check, how each research question was handled. |
| Evidence class | W, WC, C or WT: what kind of evidence a research question needs. |
| Finding | A passage matched to a checklist item that passed the quote check. |
| Information request | A finding where the website leaves a question open for the client. |
| Not assessed | A question that needs technical testing and was not reviewed. |
| Not checked | A page or document the model could not finish, with the reason. |
| Potential red flag | A finding where the website text itself supports a concern. |
| Quote check | The rule that a finding's quote must appear word for word in the source. |
| Research inventory | The 233-question website inventory (Section 8). |
| Website rule | A deterministic rule that matches exact language without the model. |
| Red flag review | A first-pass legal risk review of a company's public statements and documents. |
| RAG | Retrieval-augmented generation. Clarity does not use it: whole documents are sent. |
| MSO, friendly PC | Management services organization and affiliated professional corporation, a common telehealth structure. |
| CPOM | Corporate practice of medicine: rules limiting lay control of clinical decisions. |
