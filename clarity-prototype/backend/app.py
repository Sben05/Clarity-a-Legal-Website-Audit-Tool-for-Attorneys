import asyncio
import json
import logging
import re
import time
import uuid
from urllib.parse import urlsplit
from contextlib import asynccontextmanager, contextmanager
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

from fastapi import BackgroundTasks, FastAPI, File, HTTPException, UploadFile, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import ValidationError, BaseModel, Field
from pypdf import PdfReader
from docx import Document

from . import analysis, browser, cookies, live, memo, specialists, storage, usage, credentials
from .discover import discover as discover_pages, fetch_pages
from .crawler import CrawlError, crawl, extract_html, validate_url
from .schemas import CATEGORIES, AnalysisOutput, CompanyRequest, EvaluationRequest, ReviewRequest, Source
from .config import setting
from .preview import render_preview
from .site_identity import generic_title, website_name, page_key
from .statements import ranked_statements, annotations
from .diligence import diligence_items, VERSION as DILIGENCE_VERSION

STAGES = ["Connecting to website", "Retrieving HTML", "Discovering relevant pages", "Extracting marketing and product claims", "Running AI compliance analysis", "Validating findings against source material", "Preparing report"]
PROCESS_LOCK = asyncio.Lock()
AI_PROVIDERS = ('nvidia', 'gemini', 'groq', 'ollama')
PROVIDER_LABELS = {'nvidia': 'NVIDIA', 'gemini': 'Gemini', 'groq': 'Groq', 'ollama': 'Local AI'}


@asynccontextmanager
async def lifespan(app):
    storage.recover_interrupted()
    try:
        yield
    finally:
        await live.shutdown()
        await browser.shutdown()


app = FastAPI(title="Clarity", version="1.0.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"], allow_methods=["GET", "POST"], allow_headers=["Content-Type"])


def require_review(identifier):
    result = storage.get_review(identifier)
    if not result:
        raise HTTPException(404, "Review not found.")
    if not result.get('sample') and generic_title(result.get('company_name')):
        original_url = result.get('request', {}).get('url') or result.get('url', '')
        result['company_name'] = website_name(original_url, result.get('request', {}).get('site_title', ''), result.get('sources', []))
        result['url'] = original_url
        storage.save_review(result)
    if result.get('agent_mode'):
        return result
    if result.get('status') == 'completed' and 'statements' not in result:
        result['statements'] = ranked_statements(result.get('sources', []), result.get('findings', []), result.get('provider_used') in ('groq', 'ollama') or str(result.get('analysis_mode', '')).startswith(('Groq AI', 'Local AI')))
        result['statement_mode'] = True
        storage.save_review(result)
    if result.get('status') == 'completed' and result.get('diligence_version') != DILIGENCE_VERSION:
        result['diligence_items'] = diligence_items(result.get('sources', []), result.get('findings', []), result.get('statements', []))
        result['statements'] = ranked_statements(result.get('sources', []), result['diligence_items'])
        result['diligence_version'] = DILIGENCE_VERSION
        storage.save_review(result)
    return result


def sample_sources():
    sources = []
    for filename in ["index", "product", "clinical", "privacy", "terms"]:
        sources.append(extract_html((analysis.FIXTURES / f"{filename}.html").read_text(), f"https://aster-health.example/{'' if filename == 'index' else filename}", kind="sample"))
    return sources


def ai_label(provider, model):
    return f"{PROVIDER_LABELS[provider]}, {model}"


RUNNING = {}


async def run_review(identifier):
    RUNNING[identifier] = asyncio.current_task()
    hub = None
    try:
        async with PROCESS_LOCK:
            hub = live.open_hub(identifier)
            with credentials.selected(storage.get_review(identifier).get("request", {}).get("gemini_key_id", "default")):
                await review_job(identifier, hub)
    except asyncio.CancelledError:
        review = storage.get_review(identifier)
        if review and review.get('status') in ('queued', 'running'):
            review.update(status='failed', error='Stopped before it finished.')
            if hub:
                review['live'] = hub.saved()
            storage.save_review(review)
    finally:
        RUNNING.pop(identifier, None)
        if hub:
            live.close(identifier)


async def review_job(identifier, hub):
    review = require_review(identifier)
    request = ReviewRequest.model_validate(review["request"])
    started = time.monotonic()
    review.update(status="running", stage=STAGES[0], stage_index=0)
    storage.save_review(review)
    swarm, last_save = None, [0.0]

    async def progress(stage, message, pages=None, discovered=None, claims=None):
        index = STAGES.index(stage)
        review.update(stage=stage, operation=message, stage_index=max(review.get("stage_index", 0), index), duration=round(time.monotonic() - started, 2))
        if pages is not None:
            review["pages_processed"] = pages
        if discovered is not None:
            review["pages_discovered"] = discovered
        if claims is not None:
            review["claims_count"] = claims
        review["events"].append({"stage": stage, "message": message, "at": storage.now()})
        review["events"] = review["events"][-80:]
        hub.stage = stage
        hub.event(message)
        storage.save_review(review)

    async def notify(agents, records, chunk_records):
        review.update(agents=agents, claim_records=records, llm_calls=chunk_records, claims_count=len(records))
        if time.monotonic() - last_save[0] > 2:
            last_save[0] = time.monotonic()
            review["duration"] = round(time.monotonic() - started, 2)
            storage.save_review(review)

    def path_of(url):
        return re.sub(r'^https?://[^/]+', '', url) or '/'

    try:
        use_ai, model_state = False, {}
        if not request.force_rules and request.provider != "rules":
            model_state = await analysis.models(request.provider)
            use_ai = request.model in model_state['models']
        if use_ai:
            swarm = specialists.SpecialistReview(request.focus, request.model, request.provider, notify, hub=hub,
                                                 batch_size=request.batch_size, shared=request.shared_calls, parallel=request.parallel)
            review.update(agent_mode=True, analysis_mode=ai_label(request.provider, request.model), provider_used=request.provider, model_used=request.model)
            hub.agents = list(swarm.states.values())
        submit = swarm.submit if swarm else None
        browser_on = request.inspect_cookies and not request.sample and (swarm is None or 'TR' in swarm.states)
        hub.step_mode = request.step_by_step
        hub.plan = ['pages'] + (['agents'] if swarm else []) + (['browser'] if browser_on else []) + (['second'] if swarm else []) + ['done']
        if hub.step_mode:
            hub.event("Ready to read pages. Waiting for you to continue", 'done')
            await hub.gate('pages')
        else:
            hub.start('pages')
        if request.sample:
            await progress(STAGES[0], "Opening the fictional sample site")
            sources = sample_sources()
            warnings, discovered = [], len(sources)
            for source in sources:
                hub.add_source(source)
                hub.page(source.url, path=path_of(source.url), status='parsed', source_id=source.id, title=source.title, passages=len(source.blocks), ms=0)
                hub.event(f"Split {path_of(source.url)} into {len(source.blocks)} passages")
                if submit:
                    await submit(source)
            await progress(STAGES[2], "Loaded five fictional pages", len(sources), discovered)
        else:
            pages = request.pages
            if not pages:
                await progress(STAGES[0], "Finding pages on the site")
                found = await discover_pages(request.url)
                pages = found['suggested'] or [found['url']]
            for url in pages:
                hub.page(url, path=path_of(url), status='waiting')
            await progress(STAGES[1], f"Fetching {len(pages)} pages", 0, len(pages))
            done = [0]

            async def on_page(url, status, source=None, ms=None, note=''):
                changes = {'status': status, 'note': note}
                if ms is not None:
                    changes['ms'] = ms
                if source:
                    hub.add_source(source)
                    changes.update(source_id=source.id, title=source.title, passages=len(source.blocks))
                hub.page(url, **changes)
                if status == 'parsed':
                    done[0] += 1
                    review['pages_processed'] = done[0]
                    hub.event(f"Split {path_of(url)} into {len(source.blocks)} passages ({ms} ms)")
                elif status == 'failed':
                    hub.event(f"Skipped {path_of(url)}: {note}", 'warn')
            sources, warnings = await fetch_pages(pages, on_page, submit or (lambda s: asyncio.sleep(0)))
            discovered = len(pages)
            await progress(STAGES[2], f"Read {len(sources)} of {len(pages)} pages", len(sources), discovered)
        for doc_id in request.document_ids:
            with storage.db() as conn:
                row = conn.execute("SELECT sources FROM documents WHERE id=?", (doc_id,)).fetchone()
            if row:
                for s in json.loads(row[0]):
                    document = Source.model_validate(s)
                    sources.append(document)
                    if submit:
                        await submit(document)
        disclosure_ids = {hub.pages.get(url, {}).get('source_id') for url in request.disclosure_pages}
        captured_disclosures = [s.url for s in sources if s.id in disclosure_ids]
        if request.disclosure_pages and not captured_disclosures:
            warnings.append("The selected privacy or cookie policy could not be read, so browser contacts cannot be compared with its wording.")
        source_records = [s.model_dump() for s in sources]
        entry_source = next((s for s in sources if page_key(s.url) == page_key(request.url)), None)
        review.update(sources=source_records, warnings=warnings, pages_discovered=discovered,
                      company_name="Aster Health AI" if request.sample else website_name(request.url, request.site_title, source_records),
                      overview=(sources[0].description or sources[0].text[:700]) if request.sample else (entry_source.description if entry_source else ""),
                      url=sources[0].url if request.sample else request.url)
        profile = storage.company(review['company_name'], review['url'])
        review['company_id'] = profile['id']

        cookie_findings, rendered_sources = [], []
        if browser_on:
            async def on_rendered(rendered):
                # The rendered DOM exposes consent banners and script-injected text that static HTML lacks.
                if not any(rendered.text == s.text for s in sources):
                    rendered_sources.append(rendered)

            async def cookie_progress(message):
                hub.counts['browser'] = message
                hub.touch()

            async def tracking():
                hub.event("Browser check started: fresh browsers load pages before and after consent choices")
                try:
                    return await asyncio.wait_for(cookies.inspect(sources, cookie_progress, on_rendered, hub, captured_disclosures if request.disclosure_pages else None), 300)
                except asyncio.TimeoutError:
                    return {'status': 'not assessed', 'comparisons': [], 'warnings': ['The browser check timed out after 5 minutes and was not assessed.'], 'limitations': cookies.LIMITATIONS, 'pages_tested': 0, 'states_tested': 0, 'tracking': None}, [], []

        if swarm:
            if hub.step_mode:
                hub.event("Waiting for you to start the agents", 'done')
                await hub.gate('agents')
            else:
                hub.start('agents')
            await progress(STAGES[4], "Agents are reading the passages")
            await swarm.analyze()
        if browser_on:
            if hub.step_mode:
                hub.event("AI analysis is complete. Waiting for you to start tracking checks", 'done')
                await hub.gate('browser')
            else:
                hub.start('browser')
            await progress(STAGES[3], "Browser test running")
            report, technical, cookie_findings = await tracking()
            hub.event(f"Browser check done: {report.get('states_tested', 0)} page states observed", 'done')
            for r in rendered_sources:
                hub.add_source(r)
                hub.page(r.url + '#rendered', path=path_of(r.url) + ' (after scripts)', status='parsed', source_id=r.id, title=r.title, passages=len(r.blocks))
            sources.extend(rendered_sources + technical)
            review['cookie_report'] = {k: report.get(k) for k in ('status', 'warnings', 'limitations', 'pages_tested', 'states_tested')}
            review['tracking'] = report.get('tracking')
            review['warnings'].extend(report['warnings'][:10])
            review['sources'] = [s.model_dump() for s in sources]

        rejected = 0
        if swarm:
            if hub.step_mode:
                hub.event("Agents are done. Waiting for you to start the second look", 'done')
                await hub.gate('second')
            else:
                hub.start('second')
            if rendered_sources:
                hub.event("Checking privacy-related text captured during browser tests")
                try:
                    await swarm.analyze(rendered_sources, only={'TR', 'PR', 'SD', 'HP', 'CM'})
                except Exception:
                    logging.getLogger('uvicorn.error').exception('Rendered-text pass failed for %s', identifier)
                    review['warnings'].append('Text captured after scripts ran was not checked; that pass failed.')
            await progress(STAGES[5], "Second check on high findings")
            findings = await swarm.finish()
            selected_blocks = sum(a['blocks_selected'] for a in swarm.states.values())
            if selected_blocks and not any(a['blocks_assessed'] for a in swarm.states.values()):
                reason = next((e for a in swarm.states.values() for e in a['errors']), 'AI analysis failed or returned invalid structured output.')
                review['warnings'].append(reason + " Explicit rule-based analysis was used instead.")
                swarm = None
                review.update(agent_mode=False, agents=[], claim_records=[], chunk_records=[])
            else:
                rejected = swarm.rejected
                review['warnings'].extend(f"{a['name']}: {e}" for a in swarm.states.values() for e in a['errors'])
                findings = list(findings)
        if not swarm:
            findings, rejected = analysis.rules_analysis(sources, request.focus)
            review.update(analysis_mode="Rule-Based Demo Analysis" if request.sample else "Rule-Based Screening (limited coverage)", model_used="Explicit rules", provider_used="rules")
            if not use_ai:
                review['warnings'].append("Limited rule coverage: this is not an AI review or comprehensive compliance assessment. Configure Gemini, Groq or a local Ollama model to enable the specialist agents.")
                if model_state.get('error'):
                    review['warnings'].append(model_state['error'])
            review['claims_count'] = len(analysis.claims_from_rules(sources))
        findings = list(findings) + cookie_findings
        if hub.step_mode:
            hub.event("Waiting for you to see the results", 'done')
            await hub.gate('done')
        else:
            hub.start('done')
        if rejected:
            review['warnings'].append(f"Rejected {rejected} unsupported model quotations or claims.")
        await progress(STAGES[5], "Matching every kept quote to its exact source", claims=review.get('claims_count', 0))
        assessments = [f.model_dump(mode="json") for f in findings]
        if review.get('agent_mode'):
            order = {k: i for i, k in enumerate(analysis.PRIORITY)}
            review.update(findings=sorted(assessments, key=lambda f: (order.get(f['severity'], 9), f['agent_id'], f['title'])), statements=[], statement_mode=True, rejected_quotes=rejected)
            review['diligence_items'] = review['findings']
        else:
            review.update(findings=[f for f in assessments if f['issue_type'] != 'Context statement'],
                          statements=ranked_statements(review['sources'], assessments, review.get('provider_used') in AI_PROVIDERS),
                          statement_mode=True, rejected_quotes=rejected)
            review['diligence_items'] = diligence_items(review['sources'], review['findings'], review['statements'])
            review['statements'] = ranked_statements(review['sources'], review['diligence_items'], review.get('provider_used') in AI_PROVIDERS)
        review['diligence_version'] = DILIGENCE_VERSION
        await progress(STAGES[6], "Writing the memo")
        hub.counts['findings'] = len(review['findings'])
        review.update(status="completed", completed_at=storage.now(), duration=round(time.monotonic() - started, 2), operation="Review complete", live=hub.saved())
        hub.event(f"Done in {review['duration']:.0f}s with {len(review['findings'])} findings", 'done')
        storage.save_review(review)
        directory = storage.data_dir() / "reports"
        directory.mkdir(exist_ok=True)
        (directory / f"{identifier}.md").write_text(memo.markdown(review))
    except asyncio.CancelledError:
        if swarm:
            await swarm.cancel()
        hub.event("Stopped", 'warn')
        review.update(status="failed", error="Stopped before it finished.", duration=round(time.monotonic() - started, 2), live=hub.saved())
        storage.save_review(review)
        raise
    except Exception as exc:
        logging.getLogger('uvicorn.error').exception('Review %s failed', identifier)
        if swarm:
            await swarm.cancel()
        hub.event("Failed: " + (str(exc)[:200] if isinstance(exc, CrawlError) else "see the server log"), 'bad')
        review.update(status="failed", error=str(exc)[:350] if isinstance(exc, CrawlError) else "This review could not be completed. Retry or use the fictional sample review.", duration=round(time.monotonic() - started, 2), live=hub.saved())
        storage.save_review(review)


@app.get("/api/health")
async def health():
    return {"status": "ok", "storage": "SQLite", "ollama": await analysis.models()}


@app.get("/api/models")
async def get_models(provider: str = "ollama", key_id: str = "default"):
    if provider not in ("nvidia", "gemini", "ollama", "groq", "rules"):
        raise HTTPException(422, "Choose nvidia, gemini, groq, ollama, or rules.")
    with credential_selection(key_id):
        return await analysis.models(provider)




@contextmanager
def credential_selection(identifier):
    try:
        credentials.resolve(identifier)
    except ValueError as error:
        raise HTTPException(422, str(error)) from None
    with credentials.selected(identifier):
        yield


class GeminiKeyInput(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    key: str = Field(min_length=20, max_length=512, pattern=r"^\S+$")


@app.get("/api/keys/gemini")
async def gemini_keys():
    return credentials.listing()


@app.post("/api/keys/gemini", status_code=201)
async def add_gemini_key(request: GeminiKeyInput):
    if not request.name.strip(): raise HTTPException(422, "Enter a key name.")
    identifier = credentials.add(request.name, request.key)
    return {**credentials.listing(), 'added': identifier}


@app.get("/api/providers")
async def providers():
    async def selected_gemini():
        with credentials.selected(credentials.listing()['default']):
            return await analysis.models("gemini")
    nvidia, gemini, groq, ollama = await asyncio.gather(analysis.models("nvidia"), selected_gemini(), analysis.models("groq"), analysis.models("ollama"))
    default = setting("AI_PROVIDER", "nvidia" if nvidia["available"] else "gemini" if gemini["available"] else "groq" if groq["available"] else "ollama")
    return {"default": default if default in ("nvidia", "gemini", "groq", "ollama", "rules") else "nvidia", "providers": {"nvidia": nvidia, "gemini": gemini, "groq": groq, "ollama": ollama, "rules": await analysis.models("rules")}}


class UsageLimit(BaseModel):
    model: str = Field(min_length=1, max_length=200)
    daily_limit: int | None = Field(default=None, ge=0, le=1000000000)
    key_id: str = Field("default", max_length=100)


@app.get("/api/usage")
async def model_usage(provider: str = Query(pattern="^(gemini|groq|nvidia|ollama|rules)$"), model: str = Query(default="", max_length=200), key_id: str = Query(default="default", max_length=100)):
    with credential_selection(key_id):
        return usage.snapshot(provider, [model] if model else [])


@app.post("/api/usage/gemini/limit")
async def usage_limit(request: UsageLimit):
    with credential_selection(request.key_id):
        usage.save_limit('gemini', request.model, request.daily_limit)
        return usage.snapshot('gemini', [request.model])


@app.post("/api/reviews", status_code=202)
async def create_review(request: ReviewRequest, background: BackgroundTasks):
    keys = {"nvidia": "NVIDIA_API_KEY", "gemini": "GEMINI_API_KEY", "groq": "GROQ_API_KEY"}
    if request.provider == "gemini" and not request.force_rules:
        with credential_selection(request.gemini_key_id):
            if not credentials.resolve():
                raise HTTPException(422, "Select a configured Gemini key.")
    if request.provider in keys and request.provider != "gemini" and not request.force_rules and not setting(keys[request.provider]):
        raise HTTPException(422, f"{PROVIDER_LABELS[request.provider]} is not configured. Add {keys[request.provider]} to the backend .env file or select rule-based screening.")
    if not request.sample and not request.url:
        raise HTTPException(422, "Enter a website URL or choose the fictional sample.")
    if not request.focus:
        raise HTTPException(422, "Select at least one regulatory focus.")
    if request.inspect_cookies and not request.sample and request.pages:
        policies = request.disclosure_pages or [page for page in request.pages if re.search(r'privacy|cookie|tracking', urlsplit(page).path, re.I)]
        if not policies or any(page not in request.pages for page in policies):
            raise HTTPException(422, "Choose a privacy or cookie policy from the selected pages for the browser comparison.")
    identifier = str(uuid.uuid4())
    result = dict(id=identifier, company_name="Aster Health AI" if request.sample else website_name(request.url, request.site_title), url=request.url, sample=request.sample,
                  created_at=storage.now(), status="queued", stage=STAGES[0], stage_index=0, operation="Waiting for the local review worker",
                  request=request.model_dump(), sources=[], findings=[], warnings=[], events=[], pages_processed=0, pages_discovered=0, claims_count=0, duration=0)
    storage.save_review(result)
    background.add_task(run_review, identifier)
    return result


@app.post("/api/discover")
async def discover_endpoint(body: dict):
    url = str(body.get("url", "")).strip()
    if not url:
        raise HTTPException(422, "Enter a website address.")
    if not re.match(r"^https?://", url, re.I):
        url = "https://" + url
    try:
        return await asyncio.wait_for(discover_pages(url), 40)
    except CrawlError as exc:
        raise HTTPException(422, str(exc)[:300])
    except asyncio.TimeoutError:
        raise HTTPException(504, "The site took too long to answer.")
    except Exception:
        logging.getLogger('uvicorn.error').exception('Discovery failed for %s', url)
        raise HTTPException(502, "Could not read that site. Check the address and try again.")


@app.get("/api/shot")
async def shot(url: str = Query(..., max_length=2000)):
    try:
        image = await asyncio.wait_for(browser.screenshot(url), 30)
    except CrawlError as exc:
        raise HTTPException(422, str(exc)[:300])
    except Exception:
        raise HTTPException(502, "No preview for this page.")
    return Response(image, media_type="image/jpeg", headers={"Cache-Control": "private, max-age=600"})


@app.get("/api/reviews/{identifier}/live")
async def live_stream(identifier: str, request: Request):
    require_review(identifier)

    async def events():
        version = -1
        while True:
            if await request.is_disconnected():
                break
            hub = live.get(identifier)
            if hub is None:
                yield "event: end\ndata: {}\n\n"
                break
            if hub.version != version:
                version = hub.version
                yield "data: " + json.dumps(hub.snapshot(), separators=(",", ":")) + "\n\n"
                if hub.done:
                    yield "event: end\ndata: {}\n\n"
                    break
            else:
                yield ": ping\n\n"
            await hub.wait(version, 10)
            await asyncio.sleep(0.2)
    return StreamingResponse(events(), media_type="text/event-stream", headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})


@app.get("/api/reviews/{identifier}/live/frame")
async def live_frame(identifier: str, key: str = Query(..., max_length=600)):
    hub = live.get(identifier)
    image = hub.frames.get(key) if hub else None
    if not image:
        raise HTTPException(404, "No frame.")
    return Response(image, media_type="image/jpeg", headers={"Cache-Control": "no-store"})


@app.get("/api/reviews/{identifier}/live/page/{source_id}")
async def live_page(identifier: str, source_id: str):
    hub = live.get(identifier)
    if hub and source_id in hub.blocks:
        return hub.blocks[source_id]
    review = require_review(identifier)
    source = next((s for s in review.get('sources', []) if s['id'] == source_id), None)
    if not source:
        raise HTTPException(404, "Page not found in this review.")
    return [{'id': b['id'], 'kind': b['kind'], 'region': b['region'], 'headings': b['headings'][-2:], 'text': b['text'][:1200]} for b in source.get('blocks', [])]


@app.get("/api/reviews/{identifier}/calls/{call_id}/http")
async def call_http_trace(identifier: str, call_id: int):
    review = require_review(identifier)
    if call_id < 1:
        raise HTTPException(404, "HTTP trace not found.")
    hub = live.get(identifier)
    trace = hub.http_traces.get(call_id) if hub else None
    if trace is None:
        # Use the stored review's identifier, never a caller-supplied filesystem path.
        stored_id = str(review['id'])
        saved = storage.data_dir() / 'http-traces' / stored_id / f'{call_id}.json'
        if saved.is_file():
            trace = json.loads(saved.read_text())
    if trace is None:
        raise HTTPException(404, "HTTP payloads were not recorded for this request.")
    return Response(json.dumps(trace), media_type='application/json', headers={"Cache-Control": "no-store"})


@app.post("/api/reviews/{identifier}/continue")
async def continue_review(identifier: str, body: dict):
    require_review(identifier)
    hub = live.get(identifier)
    step = str(body.get("step", ""))
    if not hub or not hub.step_mode or hub.waiting != step:
        raise HTTPException(409, "This review is not waiting for that step.")
    hub.release(step)
    return {"continuing": step}


@app.post("/api/reviews/{identifier}/stop")
async def stop(identifier: str):
    require_review(identifier)
    task = RUNNING.get(identifier)
    if not task:
        raise HTTPException(409, "This review is not running.")
    task.cancel()
    return {"stopping": True}


@app.get("/api/reviews")
async def reviews():
    return [{**require_review(r['id']), "sources": [], "events": []} for r in storage.list_reviews()]


@app.get("/api/reviews/{identifier}")
async def review(identifier: str):
    return require_review(identifier)


@app.get("/api/reviews/{identifier}/status")
async def status(identifier: str):
    r = require_review(identifier)
    return {k: r.get(k) for k in ("id", "status", "stage", "stage_index", "operation", "duration", "pages_processed", "pages_discovered", "claims_count", "model_used", "analysis_mode", "error", "events", "agents", "llm_calls", "created_at")}


@app.get("/api/reviews/{identifier}/findings")
async def findings(identifier: str):
    return require_review(identifier)['findings']


@app.get("/api/reviews/{identifier}/diligence")
async def diligence(identifier: str):
    return require_review(identifier).get('diligence_items', [])


@app.get("/api/reviews/{identifier}/sources")
async def sources(identifier: str):
    return require_review(identifier)['sources']


@app.get("/api/reviews/{identifier}/sources/{source_id}/preview")
async def source_preview(identifier: str, source_id: str, token: str = Query(..., min_length=16, max_length=128)):
    if not re.fullmatch(r"[a-zA-Z0-9_-]+", token):
        raise HTTPException(422, "Invalid preview session.")
    review = require_review(identifier)
    source = next((s for s in review['sources'] if s['id'] == source_id), None)
    if not source:
        raise HTTPException(404, "Source page not found in this review.")
    return Response(render_preview(source, review['sources'], annotations(review), token), media_type="text/html",
                    headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"})


@app.get("/api/reviews/{identifier}/memo")
async def get_memo(identifier: str, format: str = "markdown", download: bool = False):
    r = require_review(identifier)
    if r['status'] != 'completed':
        raise HTTPException(409, "Complete the review before exporting a memorandum.")
    if format == 'pdf':
        return Response(memo.pdf(r), media_type='application/pdf', headers={"Content-Disposition": f'{"attachment" if download else "inline"}; filename="clarity-{identifier}.pdf"', "Cache-Control": "no-store"})
    if format != 'markdown':
        raise HTTPException(422, "Choose markdown or pdf.")
    return Response(memo.markdown(r), media_type='text/markdown', headers={"Content-Disposition": f'attachment; filename="clarity-{identifier}.md"'})


@app.get("/api/companies")
async def get_companies():
    return storage.companies()


@app.post("/api/companies", status_code=201)
async def create_company(request: CompanyRequest):
    # Profiles may be saved offline; scan validation happens at review time.
    ReviewRequest(url=request.website)
    return storage.company(request.name, request.website)


@app.post("/api/companies/{company_id}/documents", status_code=201)
async def upload_document(company_id: str, file: UploadFile = File(...)):
    if not any(c['id'] == company_id for c in storage.companies()):
        raise HTTPException(404, "Company not found.")
    content = await file.read(10_000_001)
    if len(content) > 10_000_000:
        raise HTTPException(413, "Documents must be smaller than 10 MB.")
    filename = Path(file.filename or "document").name[:150]
    doc_id = str(uuid.uuid4())
    texts = []
    try:
        if filename.lower().endswith('.pdf'):
            reader = PdfReader(BytesIO(content))
            if reader.is_encrypted or len(reader.pages) > 100:
                raise ValueError()
            for index, page in enumerate(reader.pages):
                texts.append((index + 1, (page.extract_text() or '')[:30000]))
        elif filename.lower().endswith('.docx'):
            with ZipFile(BytesIO(content)) as archive:
                if sum(i.file_size for i in archive.infolist()) > 50_000_000:
                    raise ValueError()
            document = Document(BytesIO(content))
            text = '\n'.join([p.text for p in document.paragraphs] + [' | '.join(c.text for c in row.cells) for table in document.tables for row in table.rows])
            texts = [(None, text[:150000])]
        else:
            raise HTTPException(415, "Upload a PDF or DOCX document.")
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(422, "Could not extract this document. Use an unencrypted PDF or valid DOCX; scanned images require OCR, which is not included.")
    sources = [Source(id=str(uuid.uuid4()), url=f"document://{doc_id}/{filename}" + (f"#page={p}" if p else ''), title=filename, text=t, extracted_at=storage.now(), method='pypdf' if p else 'python-docx', content_length=len(t), kind='document', filename=filename, page_number=p).model_dump() for p, t in texts if t.strip()]
    if not sources:
        raise HTTPException(422, "No readable document text was found. Scanned PDFs require OCR.")
    with storage.db() as conn:
        conn.execute("INSERT INTO documents VALUES (?,?,?,?)", (doc_id, company_id, filename, json.dumps(sources)))
    return {"id": doc_id, "filename": filename, "pages": len(sources), "characters": sum(s['content_length'] for s in sources)}


async def run_evaluation(identifier, names):
    async with PROCESS_LOCK:
        dataset = sample_sources()
        claims = analysis.claims_from_rules(dataset)
        expected, _ = analysis.rules_analysis(dataset, CATEGORIES)
        labels = {(f.category, f.quote) for f in expected}
        result = {"id": identifier, "status": "running", "results": [], "benchmark": "Manually labeled fictional Aster claims; seven issue labels", "agreement": None}
        predictions = []
        def save():
            with storage.db() as conn:
                conn.execute("INSERT OR REPLACE INTO evaluations VALUES (?,?)", (identifier, json.dumps(result)))
        save()
        for name in names:
            started = time.monotonic()
            try:
                output = await analysis.structured_call(name, AnalysisOutput, "Evaluate the same fixed claims for potential diligence issues. Categories: " + json.dumps(CATEGORIES) + ". Claims: " + json.dumps([c.model_dump() for c in claims]))
                retained, rejected = analysis.validate_findings(output, dataset, CATEGORIES)
                predicted = {(f.category, f.quote) for f in retained}
                tp = len(predicted & labels)
                predictions.append(predicted)
                result['results'].append({"model": name, "runtime": round(time.monotonic() - started, 2), "findings": len(retained), "output_valid": True, "quote_accuracy": len(retained) / len(output.findings) if output.findings else None, "precision": tp / len(predicted) if predicted else 0, "recall": tp / len(labels), "rejected": rejected})
            except Exception:
                result['results'].append({"model": name, "runtime": round(time.monotonic() - started, 2), "output_valid": False, "error": "Model failed, timed out, or returned invalid structured output."})
            save()
        if len(predictions) >= 2:
            union = set.union(*predictions)
            result['agreement'] = len(set.intersection(*predictions)) / len(union) if union else None
        result['status'] = 'completed'
        save()


@app.post("/api/evaluations", status_code=202)
async def evaluate(request: EvaluationRequest, background: BackgroundTasks):
    installed = await analysis.models()
    if any(n not in installed['models'] for n in request.models):
        raise HTTPException(422, "Select installed local Ollama models.")
    identifier = str(uuid.uuid4())
    with storage.db() as conn:
        conn.execute("INSERT INTO evaluations VALUES (?,?)", (identifier, json.dumps({"id": identifier, "status": "queued", "results": []})))
    background.add_task(run_evaluation, identifier, request.models)
    return {"id": identifier, "status": "queued"}


@app.get("/api/evaluations/{identifier}")
async def evaluation(identifier: str):
    with storage.db() as conn:
        row = conn.execute("SELECT payload FROM evaluations WHERE id=?", (identifier,)).fetchone()
    if not row:
        raise HTTPException(404, "Evaluation not found.")
    return json.loads(row[0])


# One application serves both the compiled interface and the analysis API.
# Browser requests use /api on the same origin; no second browser connection.
FRONTEND = Path(__file__).resolve().parent.parent / "out"
if FRONTEND.is_dir():
    app.mount("/", StaticFiles(directory=FRONTEND, html=True), name="clarity")
