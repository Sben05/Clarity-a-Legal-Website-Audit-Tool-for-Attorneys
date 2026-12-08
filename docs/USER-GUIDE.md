# User guide

[Back to README](../README.md)

## Start

Run `python3 app.py`, or double-click `start.command` on a Mac. Open http://127.0.0.1:8765 and press
**Get started**. Before the first check, open **Settings** (top right), paste a Gemini API key and press
**Save and test**. A blank key field keeps the existing key. The key is never written into the settings page.

## Screens

### 1. Clients

The home page. One box per client with its client-matter number and name. Search, or sort by last check, name or
number. **New client** asks for the name and the client-matter number only.

### 2. Client page

The header shows the client and its number, with the last check date on the right.

- **New check** opens a popup for a website address. Press **Start check**. Clarity fetches the site, selects every
  captured page and runs the Generalist agent. The address is kept for the next check.
- With no API key, or when Gemini cannot answer, the check shows Failed with the reason. Pages Gemini could not
  finish are marked Not checked.
- Test companies, which use uploaded documents, show a **Check them** button instead.

### 3. Dashboard

![Dashboard](../presentation/expanded-public-results.png)

One box per finding, colored by severity, with:

| Field | Meaning |
|---|---|
| Severity | Red: Critical. Orange: High or Major. Green: Moderate or Minor. Blue: Informational, used for information requests. |
| Result type | Potential red flag, or information request for the client. |
| Category | The practice area. |
| Agent | The agent that found it, with its colored square. |
| Page | Where the quote is. |
| Quote | The exact language from the page. |
| Status | Open, Resolved or Dismissed. |

Switch between **All**, **By category** and **By severity**. Filter by severity, category, result type, status or
agent, and sort. Each box has **Open finding**, **Show on page**, **Email**, **Resolve** and **Comment**.

### 4. Finding

The source paragraph with the quote highlighted, the legal area and the authority. Set status and severity and write a
comment. Only remediation an attorney types here appears in exports.

### 5. Pages

![Pages](../presentation/demo-source-highlight.png)

The client's pages as captured, with each finding highlighted in place and listed on the right. Pages are shown with
the site's scripts removed and blocked. **Open the real page** goes to the live site.

### 6. Email and Download

Both act on the findings currently showing.

- **Download** saves a short Word memo in bullets.
- **Email** opens a draft with each finding, its comment, the check date and status.

The Email dialog can attach local documents and the review memo for the selected findings. Add or remove files, edit
the message and recipient, then choose **Download email draft**. Your browser builds a `.eml` file with the files
inside it. Local documents stay on your computer. The combined limit is 20 MB.

Open the `.eml` file in a mail app to review and send. Some mail apps open it as a received message; use **Forward**
to send it with its attachments. Without attachments, **Open in mail app** uses an ordinary mail link.
**Copy message** copies the text only. Clarity never sends email itself.

### 7. Previous checks

Every check of the client, newest marked Current, with how many findings are new or gone since the one before. Click
a date to see that check's dashboard.

### 8. Ask about these checks

The panel on the right of the dashboard. Ask Gemini about this client's checks, such as what changed between two of
them. It answers from the stored check data only: findings, statuses, comments and what is new or gone. If Gemini
cannot answer, the panel says so.

### 9. Review framework

Lists all 233 inventory questions and shows which ones a check covered. See [Review framework](REVIEW-FRAMEWORK.md).

### 10. Score and Log

**Score** appears for test companies only. It compares the check with the company's answer key. **Log** lists every
model answer that was dropped, with the reason, such as a quote missing from the source.

## Demo setup

Open http://127.0.0.1:8765/rehearsal, or **Demo setup** in the header. It creates a separate demo client pointed at
the Lanternway fictional site without touching existing clients. A local copy of the site is at `/demo/`.

Lanternway has nine pages and an interactive assessment, all ordinary HTML, with 14 planted passages. Its answer key
sits outside the published folder and is never given to Gemini. Check the site before a session:

```bash
python3 scripts/demo_preflight.py                     # local copy, while Clarity is running
python3 scripts/demo_preflight.py "$PUBLIC_URL/demo/" # deployed copy
```

The preflight checks capture, the logo, every planted passage and the default page selection. It makes no Gemini
calls. The recording sequence and checked results are in the [demo guide](../presentation/DEMO-GUIDE.md).

## Changing what it checks

Agent knowledge and the checklist live in code: `redflag/agents.py` and `redflag/checklist.py`. The website question
set is `redflag/research_inventory.json`.
