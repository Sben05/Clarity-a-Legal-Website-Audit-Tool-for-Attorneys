# Clarity.: red flag review

Attorney-assist tool for the Wilson Sonsini red flag compliance review project (Northwestern Innovation Lab).

## Final demo

Start `python3 app.py`, then open http://127.0.0.1:8765/rehearsal and press **Get started**.
The **Demo setup** link is also in the app header. It creates a separate demo client without replacing existing clients.

Lanternway has its own public fictional-site address. **Demo setup** shows its complete URL. A local copy remains at `/demo/`.
Public Clarity: https://clarity-production-e6f6f8fa.up.railway.app/

Public Lanternway: https://lanternway-fictional-site-production.up.railway.app/

For a local rehearsal, use http://127.0.0.1:8765/demo/.

Lanternway has nine company pages and an interactive assessment, all served as ordinary HTML. It deliberately
contains 14 originally planted passages across its pages. Website reviews now select every captured page and use the supplied master inventory: 233 questions across 16 practice areas plus intake, excluding four cookie checks. The earlier six-finding rehearsal used the retired three-page default. Counts from that rehearsal do not represent current coverage.
The answer key is outside the published directory and is not given to Gemini.

After deployment, set `PUBLIC_URL` to the actual host origin and validate its website before recording:

    python3 scripts/demo_preflight.py "$PUBLIC_URL/demo/"

Or validate the local copy while Clarity is running:

    python3 scripts/demo_preflight.py

The preflight checks capture, the logo, all planted passages and the default page selection. It does not call Gemini.
Use **Settings → Save and test** to test the configured key. Blank key fields keep the existing key; the key itself
is not embedded in settings HTML. See [the recording guide](presentation/DEMO-GUIDE.md) for the sequence and verified results.

## Hosting the Clarity app

The app and fictional website are separate Railway services. The website-only service uses `CLARITY_SITE_ONLY=1`; Clarity links to it through `DEMO_SITE_URL`. The public demo is deployed to Railway with a persistent volume mounted at `/data`.

`Dockerfile` and `railway.json` are used by the live Railway deployment. Railway successfully built the container and passed its `/healthz` startup check. The alternative `render.yaml` blueprint remains available.

The supplied Docker image starts with five fictional client entries and locks the model settings form. These entries have names and matter numbers, with no website URLs or review results. Clients already in the data folder are kept. It excludes this machine's clients, reviews, API key, model cache, recordings, and screenshots. Saved checks need a persistent volume mounted at `/data`.

The Railway configuration uses the Dockerfile and `/healthz`. Railway supplies the public hostname through `RAILWAY_PUBLIC_DOMAIN`; the app turns that into the full demo URL. See the [Railway variables reference](https://docs.railway.com/variables/reference) and [volume documentation](https://docs.railway.com/volumes). The Render blueprint remains available and uses a paid compute plan and persistent disk.

Configure values in the provider, never in source:

| Variable | Use |
|---|---|
| `GEMINI_API_KEY` | Server-side key for real reviews and follow-up chat. |
| `GEMINI_MODEL` | Model used when no saved model setting exists. |
| `PUBLIC_URL` | Optional explicit app origin, such as a custom HTTPS domain; overrides the Railway hostname. |
| `CLARITY_DATA_DIR` | Persistent directory; `/data` in the container. |
| `CLARITY_DEMO_ONLY` | `1` adds the fictional presentation clients once and skips test-company seeding. |
| `CLARITY_LOCK_SETTINGS` | `1` hides editable model settings and rejects settings changes from visitors. |
| `CLARITY_PASSWORD` | Optional shared access password; omit for the public presentation demo. |
| `HOST` | `0.0.0.0` in the container. |
| `PORT` | Host-assigned listening port; default `8765`. |
| `DEMO_SITE_URL` | Fictional company website origin; configured to the separate Lanternway service. |
| `CLARITY_SITE_ONLY` | `1` serves only the fictional website and rejects POST submissions. |

Public deployment does not import local saved reviews automatically. The local development app keeps its existing data and settings workflow. Historical captures retain their original source URLs; new checks use the current demo client address.

For a temporary public rehearsal, `scripts/share_public_demo.py` starts a separate demo instance on port 8877 using `data/public-demo`. It copies the configured model key into the child process environment and keeps the existing local clients private. Use `--cloudflared /path/to/cloudflared`, or start a [localhost.run tunnel](https://localhost.run/docs/http-tunnels) with `ssh -R 80:127.0.0.1:8877 nokey@localhost.run` and pass its HTTPS address with `--public-url`. The helper checks the public health endpoint before saving the addresses to `data/public-demo/share.json`. Keep both processes running and the Mac awake. Temporary domains can change, so use the connected permanent provider for a presentation link that must remain available.

## Problem

A red flag review of a digital health company's website, marketing, contracts and entity documents takes attorneys
weeks. The goal: within two hours of receiving those documents, produce a severity-ranked list of issues (a dashboard
and a draft memo), each tied to the exact source language and the legal authority, that finds at least 90% of the
critical issues a specialist team would find. Attorneys then spend their time on judgment: severity, counseling,
remediation.

## Run

    python3 app.py

or double-click `start.command`. Opens http://127.0.0.1:8765 at the start screen; press Get started. Needs only the
Python 3 that ships with macOS; nothing to install. On first use, paste a Gemini API key in Settings (top right).
Light mode is the default; the switch is at the top right.

## Use

1. **Clients** (home): one box per client with its client-matter number and name. Search and sort by last check,
   name or number. **New client** asks for the name and the client-matter number only.
2. **Client page**: name, number and the date of the last flag check. The small **New check** tile in the
   dashboard opens a popup for a website address; press **Start check**. Clarity fetches the site, selects all captured pages and runs the Generalist agent. The address is kept for the next check. Test companies
   (uploaded documents) show a "Check them" button instead.
3. **Dashboard**: one box per flag, colored by severity (red critical, orange major, green minor), with category,
   the agent that found it (colored square), page, quoted language, comment and status (Open, Resolved, Dismissed).
   View all, by category or by severity; filter by severity, category, status and agent; sort.
   Each box has Show on page, Email, Resolve and Comment.
4. **Email** and **Download** act on the flags showing. Email opens a draft (flag, comment, checked-on date,
   status) to send from the mail app or copy. Download saves a short Word memo in bullets.
5. **Previous checks**: every check of the client, newest marked Current, with how many flags are new or gone since
   the one before. Click a date to see that check's dashboard.
6. **Ask about these checks** (right side): questions to Gemini about this client's checks, such as what changed
   between them. It answers from the stored check data only.
7. **Flag page**: the source paragraph with the quote highlighted, why it matters, suggested fix and authority.
   Set status and severity and write a comment.
8. **Pages**: the client's pages as they look, with each flag highlighted in place. **Score** (test companies only)
   compares the results with the answer key.

Agent knowledge and the checklist are fixed in the code for now (`redflag/agents.py`, `redflag/checklist.py`).

## Parts

| Part | What it is | File |
|---|---|---|
| Clients | Name, client-matter number and last website. Each check points at its client. Stored in `data/clients.json`. | `redflag/clients.py` |
| Chat | One Gemini request per question with every check of the client (flags, statuses, comments, what is new or gone). | `redflag/gemini.py` (`ask`), `app.py` |
| Preview | Shows the stored page with the site's scripts removed and blocked (content security policy, sandboxed frame); styles and images load from the live site. | `redflag/preview.py` |
| Agents | 9 specialists (Advertising, FDA, Privacy, Telehealth, Fraud and abuse, Corporate practice, AI, Contracts, Corporate and IP). Each is a prompt with written legal knowledge for its area plus the checklist items it owns. Attorneys pick which run. | `redflag/agents.py` |
| Website capture | Fetches the home page, the pages it links to and the sitemap (same site, robots.txt respected, 40 pages at most). | `redflag/capture.py` |
| Checklist | 35 issue types in 9 areas of law (federal; CA, NY, TX, WA, CO, IL; GDPR; EU AI Act). Each has severity, jurisdiction, authority, why it matters, suggested fix. | `redflag/checklist.py` |
| Reader | Splits each page and file into numbered paragraphs. | `redflag/reader.py` |
| Gemini calls | One request per document per chosen agent: the agent's knowledge, its checklist items for that document type, and the whole document. Website and marketing run first. Temperature 0, JSON output, low thinking. If a model is busy or out of quota the next one in the list is used. Answers are saved in `data/cache`, so a rerun gives the same result. | `redflag/gemini.py` |
| Quote check | Keeps an answer only if its checklist id is real and its quote appears word for word in the document. Removed answers are listed on the Log page. | `redflag/gemini.py` |
| Dashboard, email, memo | Severity, authority and suggested fix come from the checklist, never from the model. | `app.py`, `redflag/memo.py` |
| Test companies | Five fictional companies, each built from an issue-injection spec. | `testbed/` |
| Score | Recall on critical issues, recall overall, precision, issues on clean documents. | `redflag/score.py` |

What it is in plain terms: a fixed pipeline. Each "agent" is a specialist prompt (knowledge plus checklist items) that
reads whole documents and reports findings, which are then checked against the source. The chat panel is a single
question-and-answer call over the stored check data. The code decides every step;
agents do not plan, browse or call tools. There is no retrieval index, so this is not RAG.

## How it is validated

- **Answer keys.** Each test company is generated from specs in `testbed/specs/`. A planted issue is written
  `[[ITEM-ID|exact text]]`. `python3 testbed/build.py` writes the files and an `answer_key.json` with issue, domain,
  jurisdiction, severity, authority, pinpoint location, verbatim trigger and remediation. Files with nothing planted
  are listed as clean documents.
- **Matching.** A found issue counts as correct when the checklist id and document match the key and either the
  paragraph matches or the quote overlaps the trigger.
- **Held-out company.** Larkspur Wellness was written separately and is kept aside from prompt changes.
- **Hallucinated quotes and citations.** Quotes are checked word for word against the source; citations come only
  from the checklist.
- **Pipeline tests.** `python3 -m unittest discover tests` runs the whole app with a stand-in for Gemini.

Score every test company with the real model:

    python3 app.py eval

| Company | Business | Website pages | Other documents | Planted issues | Clean files |
|---|---|---|---|---|---|
| Lanternway Health | Online behavioral health, MSO and friendly PC, prescribing, AI companion | 9 | 18 | 25 | 9 |
| Petalcycle | Consumer women's health app, teen users, EU site | 9 | 18 | 20 | 11 |
| Corvane Clinical AI | AI decision support sold to health systems | 10 | 18 | 22 | 12 |
| Tidemark Remote Care | Remote monitoring marketed to Medicare patients | 9 | 18 | 18 | 12 |
| Larkspur Wellness (held out) | GLP-1 weight care telehealth with an AI coach | 9 | 18 | 21 | 11 |

## Limits

- Checklist citations have not been confirmed by an attorney. Check them before relying on the memo.
- The test documents are short and were written by the same team that wrote the checklist, so scores on them
  will be higher than on real company documents.
- Gemini reads text only. Images and PDFs are skipped; convert PDFs to .docx or text first. Pages built entirely by
  JavaScript may show little text when captured. Cookie and tracker behavior is out of scope.
- Documents go to Google's Gemini API. Confirm that is allowed before using real client documents.

## Files

    app.py               web app (Python standard library only)
    evaluate.py          python3 app.py eval
    redflag/             checklist, reader, Gemini check, review runs, memo, score
    static/style.css
    testbed/specs/       issue-injection specs, one per company
    testbed/companies/   generated files and answer keys
    tests/               end-to-end tests
    data/                reviews, settings and saved Gemini answers (created on first run, kept on this computer)
    clarity-prototype/   first version (Next.js + Python backend), kept for reference

## Website research coverage

`research/master-issue-inventory.txt` preserves the supplied inventory. `redflag/research_inventory.json` is its structured form, including the original IDs, questions, evidence labels, ownership and default ratings. Cookie checks TR-06, TR-07, TR-10 and TR-12 are explicitly excluded. Other tracking and interception research remains available.

The Review framework screen lists all questions. Every new website check saves its framework and page inventory. Text-review candidates use W/WC rules, with verbatim quote validation. Results distinguish a concrete website-supported potential red flag from an information request. Unresolved facts alone are information requests with Informational severity; the adverse-answer research rating remains visible in detail. Website text is reviewed in focused batches that preserve practice-area boundaries. C questions are client follow-ups; WT questions are Not assessed until authorized technical testing. Intake and coverage prompts stay in the framework, rather than appearing as adverse finding cards. Headings and cookie-only boilerplate cannot become findings. EU applicability and foreign referrals remain conditional. No result count or recall target is enforced. Automatic legal fixes are omitted from details, email and Word exports; only attorney-entered remediation is included.

## Email attachments

The Email dialog accepts multiple local documents and can attach the review memo for the selected findings. Add or remove files, edit the message and recipient, then choose Download email draft. The browser creates a multipart `.eml` file with the actual file bytes included; local documents are not uploaded to Clarity. The combined document limit is 20 MB.

Open the downloaded draft in a mail app to review and send. Apps that open `.eml` as a message may require Forward to compose with its attachments. Without attachments, Open in mail app continues to use the existing mail link. Copy message copies text only. Clarity does not send emails itself.
