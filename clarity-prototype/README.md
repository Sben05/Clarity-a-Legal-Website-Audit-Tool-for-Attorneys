# Clarity

Reads a digital health website and lists questions for attorney review. Each finding is a lead for a lawyer, with the exact quote and its source. Anything not read is listed as not checked.

## Run

```
bash scripts/start.sh
```

Open http://127.0.0.1:3000. Needs Node 22+ and Python 3.12+. For the browser tracking check, install Chromium once with `.venv/bin/python -m playwright install chromium`.

Analysis settings go in `.env` (see `.env.example`): `GEMINI_API_KEY`, `GROQ_API_KEY`, or a local Ollama model. With none set, the app runs a small rules pass and the tracking check, which needs no key.

## How a review works

1. Find pages. The home page links and the sitemap are listed in a picker. The user selects a privacy or cookie policy before continuing, so browser observations have policy wording to compare with. If discovery missed that policy, its address can be entered manually. Robots.txt is respected and every request is DNS-pinned.
2. In the step-by-step UI, each stage waits for the user to press Start in the fixed action bar. This includes the first page-reading stage. There is no automatic advance after a timeout.
3. Fetch only the picked pages, four at a time, and split each into passages (heading, paragraph, list item, table row, button, banner, footer, image text). Every passage has an exact position in the page text.
4. The browser check then loads a few pages in fresh browsers: before any choice, after reject, after accept, with a Global Privacy Control signal, and while typing fictional text into a field. Requests to other companies are recorded. Posts, images, fonts, and media are blocked; some GET requests are allowed so the page can render. Only host names, parameter names and yes or no flags are kept. Hosts map to companies through `backend/trackers.py`, and each company is compared with the privacy notice text.
5. Sixteen agents, one per checklist group in `backend/inventory/master-v2.json`. Each agent picks passages for its own items:
   - pattern matches from `backend/lexicon.py`
   - BM25 ranking against the agent's checklist questions (`backend/retrieval.py`)
   - whole regions an agent must read, such as footers and consent banners
6. The model reads the picked passages in batches. With "Agents share calls" on (the default), one call carries a batch of passages for every agent, and each passage lists which agents must consider it. That cuts a 12-page review from about 100 calls to about 15. Passages per call and calls at once are set on the start page. A returned quote must appear word for word in its passage and ids must belong to that agent, or the result is dropped and the passage counts as not checked.
7. A second check rereads every High flag and lowers it when the wording alone does not show the problem.

The Run tab shows all of this while it happens, over a server-sent event stream (`/api/reviews/{id}/live`): a map with one square per passage, a reader for each page, every model call with its output as it streams in, each agent's progress, and the browser's screenshots and requests.

## Gemini free tier

The free tier allows about 500 calls a day per model. When a model's daily limit is used up, the run stops sending at once and says so; pick another Gemini model (each has its own limit). Gemini sometimes cuts a streamed reply off or goes quiet; those calls are sent again, up to twice.

## Evidence levels for tracking

1. Referenced in page code
2. Outside contact or cookie observed
3. Request details observed, such as parameter names or a request body
4. Data and recipient use established (needs client facts)
5. Legal analysis done (needs counsel)

The browser check can reach level 3 only.

## Limits

- No legal authority is verified. Every authority line says so.
- Pages that need login, forms that must be submitted, mobile and regional behavior, and server-side tracking are not assessed.
- The tracker list is small and curated. Unlisted hosts show as unclassified. A company's own CDN on another domain can appear as unclassified.
- Pattern lists and retrieval limits (14 ranked passages per agent, 30 picks per agent at most) can miss text. Coverage shows what each agent read.
- Only the picked pages are read.
- Static HTML only unless Playwright rendering captures the page.

## Development

```
.venv/bin/python -m pytest tests -q
npm run typecheck
npm run build
BASE_URL=http://127.0.0.1:3000 npx playwright test
```

Backend: `backend/` (FastAPI, SQLite in `data/`). Frontend: `app/`, `components/`, `lib/` (Next.js static export served by the backend). The interface uses a cream and gold app layout, with Apple-style grouped controls, sidebar navigation on wide screens, and tab navigation on compact screens. The user explicitly requested imagery and motion; those preferences override conflicting visual restrictions in `../anti-ai-design`. Its copy guidance still applies.

## Interface layout

The app fits the viewport on setup and review screens. Setup has four steps: Website, Pages, Settings, and Ready. Compact headings and toolbars leave room for the content. Lists, evidence readers, model output, and the memo scroll inside their own sections; navigation and actions stay visible. On compact screens, paired panels switch with a segmented control or a list/detail Back button. The landing page keeps its form visible and scrolls only the recent-reviews list. Its video has three rotating messages with manual selection and pause controls; rotation stops on hover or keyboard focus. A skippable 3.7-second launch sequence plays on every full page load, including same-tab reloads and review links, and is omitted for reduced motion. The intro shows only animated graphics, the Clarity wordmark, and one tagline, with an icon-only skip control. It does not wait for API calls or simulate review progress. Longer explanations open in a dismissible sheet.

`components/ui.tsx` provides shared icons, sheets, and video playback that respects reduced motion. `app/globals.css` defines the app shell and grouped controls; `app/theme.css` contains the live review workspace. The app fits the viewport. Keep document scrolling locked; lists, readers, and other content sections scroll internally.

## Interface copy

Use short, literal wording. State the audience, action, evidence, and limits directly. Distinguish statement checks, browser observations, and reviewer decisions. Use consistent labels for pages, passages, findings, severity, and coverage. Avoid marketing claims, metaphors, and claims that Clarity establishes compliance or eliminates liability.

## Review navigation and report

Live status updates leave the selected stage in place. Next and the stage buttons control navigation. Starting each gated stage requires an explicit user action. New reviews run page collection, AI statement checks, browser tracking, verification, and results in that order. Each ready stage has a prominent Start button. The AI HTTP pane shows actual provider request headers and JSON bodies, HTTP response status/headers, and response JSON or SSE bytes as received. Credentials are redacted. Retry attempts and prior calls remain selectable. Trace bodies are capped at 128 KiB each, with explicit truncation notices; captures are stored separately from the main live snapshots.

Results provide text findings, tracking observations, and “View full PDF summary.” The summary is a typeset Website Review Report shown in an embedded PDF viewer, with inline/open and download endpoints. It contains an executive summary, scope, statement findings, tracking observations, follow-up, limitations, and source appendices. It uses pleading-paper typography, 28 numbered margin lines per page, vertical rules, Roman section headings, and numbered paragraphs. It contains review-report content without sworn language, party allegations, or an automatic privilege designation. Source dash punctuation is explicitly represented as [dash] in quotations; original snapshots retain their punctuation.

Website names use entry-page metadata or the discovery title, with the domain as fallback. Fetch order does not determine review identity or replace the reviewed URL with a policy URL. Existing generic review names are corrected when read. Pending activity may show an explicitly labeled processing visualization. This animation adds no entries to captured HTTP logs and stops when real response content is available.

### Model usage

Review settings includes **Usage by model**. Clarity records outgoing generation attempts, including retries, in SQLite. Counts persist across restarts and are separated by provider, API key fingerprint, and model. Tracking begins when this feature is installed; earlier reviews and other applications are excluded. Raw keys are never stored in usage records.

Groq remaining requests and tokens come from generation response headers. They are labeled as the last reported snapshot and become unknown after the reported reset. See [Groq rate limits](https://console.groq.com/docs/rate-limits).

For Gemini, enter each model's daily request limit from Google AI Studio. The estimate subtracts local attempts during the Pacific calendar day, with a midnight Pacific reset. Google applies quotas across the project; usage under other keys is excluded locally. See [Gemini rate limits](https://ai.google.dev/gemini-api/docs/rate-limits). These are request estimates, not billing balances or guarantees of available capacity. NVIDIA shows local counts with unknown remaining quota. Local Ollama and rules processing have no hosted API quota.

### Named Gemini keys

In Review settings, select a **Gemini API key** or choose **Add API key** to save another named key. Reviews store the selected key ID and keep using that key through all stages. Usage estimates and daily limits are separated by key. Google still shares quota across keys belonging to the same project.

Additional keys are stored only in `data/gemini-keys.json` with owner-only file permissions. Key-list responses contain names and IDs, never credential values. This local file is ignored by Git. Teammates configure their own local keys; saved credentials do not travel with the repository.
