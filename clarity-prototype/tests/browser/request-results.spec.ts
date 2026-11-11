import { test, expect } from '@playwright/test';
import { readFileSync } from 'node:fs';

const agent = { id: 'MA', name: 'Marketing claims', status: 'running', blocks_selected: 2, blocks_assessed: 0, blocks_failed: 0, findings_count: 0, errors: [] };
const block = { id: 'b1', kind: 'paragraph', region: 'body', text: 'Our program cures anxiety in fourteen days.' };
const source = { id: 's1', url: 'https://bloom.example/services', title: 'Services', kind: 'html', extracted_at: '2026-11-10', blocks: [block] };
const call = { id: 2, agent_id: 'MA', agents: ['MA'], kind: 'read', blocks: 1, passages: ['b1'], pages: ['/services'], model: 'test-model', prompt_chars: 1234, queued_at: '2026-11-10T12:00:00Z', started_at: '2026-11-10T12:00:01Z', ended_at: null, seconds: null, status: 'running', note: '', partial: '', results: [] };
const live = { version: 1, done: false, elapsed: 4, stage: 'Reading text', plan: ['pages', 'agents', 'second', 'done'], phase: 'agents', waiting: null, step_mode: true, counts: {}, pages: [{ url: source.url, path: '/services', title: 'Services', source_id: 's1', status: 'parsed', passages: 1 }], passages: { b1: ['s1', 'reading', ['MA'], 2] }, agents: [agent], calls: [{ ...call, id: 1, status: 'done' }, call], browser: [], network: [], events: [] };
const review = { id: 'requests', company_name: 'Bloom demo', url: 'https://bloom.example', created_at: '2026-11-10', status: 'running', stage: 'Reading text', duration: 0, sources: [source], findings: [], warnings: [], agents: [agent], request: { step_by_step: true }, live };

test.beforeEach(async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' });
});

const exchange = (body: string, complete = false) => ({ version: complete ? 2 : 1, attempts: [{
  id: 1, started_at: '2026-11-11T12:00:00Z',
  request: { method: 'POST', url: 'https://provider.example/chat/completions', headers: { 'content-type': 'application/json', authorization: '[REDACTED]' }, body: JSON.stringify({ model: 'test-model', messages: [{ role: 'user', content: block.text }] }, null, 2), body_truncated: false },
  response: { status_code: 200, reason: 'OK', http_version: 'HTTP/2', headers: { 'content-type': 'application/json' }, body, bytes_received: body.length, complete, body_truncated: false },
}] });

test('raw HTTP request and response update in place and remain available between calls', async ({ page }) => {
  await page.addInitScript(() => {
    class TestStream extends EventTarget {
      onmessage: ((event: MessageEvent) => void) | null = null;
      constructor(_url: string) { super(); (window as any).reviewStream = this; }
      close() {}
    }
    (window as any).EventSource = TestStream;
  });
  let responseBody = '{"assessments":[';
  await page.route('**/api/reviews/requests', r => r.fulfill({ json: review }));
  await page.route('**/api/reviews/requests/status', r => r.fulfill({ json: { status: 'running' } }));
  await page.route('**/api/reviews/requests/calls/2/http', r => r.fulfill({ json: exchange(responseBody) }));
  await page.route('**/api/reviews/requests/calls/1/http', r => r.fulfill({ json: exchange('{"previous":true}', true) }));
  await page.goto('/?r=requests&tab=run');
  const panel = page.getByRole('region', { name: 'AI request details' });
  await expect(panel).toContainText('POST https://provider.example/chat/completions');
  await expect(panel).toContainText('authorization: [REDACTED]');
  await expect(panel).toContainText(block.text);
  await expect(panel).toContainText('HTTP/2 200 OK');
  await expect(panel).toContainText(responseBody);
  responseBody = '{"assessments":[{"title":"Treatment claim"}]}';
  await expect(panel).toContainText('Treatment claim');
  await expect.poll(() => page.evaluate(() => !!(window as any).reviewStream)).toBe(true);
  await page.evaluate(snapshot => (window as any).reviewStream.onmessage({ data: JSON.stringify(snapshot) }), {
    ...live, version: 2, waiting: 'second', calls: [{ ...call, id: 1, status: 'done' }, { ...call, status: 'done' }],
  });
  await expect(panel).toContainText('Treatment claim');
  await expect(page.locator('.stage-top h2')).toHaveText('Check statements');
  await page.getByLabel('Request history').selectOption('1');
  await expect(panel).toContainText('"previous":true');
  await page.screenshot({ path: 'test-results/ai-http-console.png' });
});

test('legacy calls explicitly identify missing HTTP capture', async ({ page }) => {
  await page.route('**/api/reviews/requests', r => r.fulfill({ json: { ...review, status: 'completed', live: { ...live, done: true } } }));
  await page.route('**/api/reviews/requests/calls/*/http', r => r.fulfill({ status: 404, json: { detail: 'HTTP payloads were not recorded for this request.' } }));
  await page.goto('/?r=requests&tab=run');
  await page.getByRole('navigation', { name: 'Review stages' }).getByRole('button', { name: /Check statements/ }).click();
  const panel = page.getByRole('region', { name: 'AI request details' });
  await expect(panel).toContainText('HTTP payloads were not recorded');
  await expect(panel).toContainText('Saved call record (HTTP capture unavailable)');
  await expect(panel).not.toContainText('POST https://');
});

for (const width of [1280, 390]) {
  test(`three results options open their detailed views at width ${width}`, async ({ page }) => {
    await page.setViewportSize({ width, height: 800 });
    await page.route('**/api/reviews/requests', r => r.fulfill({ json: { ...review, status: 'completed', live: { ...live, done: true } } }));
    await page.route('**/api/reviews/requests/memo?format=pdf', r => r.fulfill({ contentType: 'application/pdf', body: readFileSync('docs/summary-preview.pdf') }));
    await page.goto('/?r=requests&tab=run');
    const actions = page.locator('.completion-links button');
    await expect(actions).toHaveText(['View detailed text liability findings', 'View detailed tracking observations', 'View full PDF summary']);
    await actions.nth(0).click();
    await expect(page.locator('.review .screen-head h1')).toHaveText('Findings');
    await page.getByRole('navigation', { name: 'Sections' }).getByRole('button', { name: 'Progress', exact: true }).click();
    await page.locator('.completion-links button').nth(1).click();
    await expect(page).toHaveURL(/tab=tracking/);
    await page.getByRole('navigation', { name: 'Sections' }).getByRole('button', { name: 'Progress', exact: true }).click();
    await page.locator('.completion-links button').nth(2).click();
    await expect(page).toHaveURL(/tab=memo/);
    await expect(page.getByTitle('Website review report PDF')).toBeVisible();
    await expect(page.locator('.pdf-viewer')).toHaveAttribute('aria-busy', 'false');
    await expect(page.getByTitle('Website review report PDF')).toHaveAttribute('src', /^blob:/);
    await expect(page.getByRole('link', { name: 'Download PDF', exact: true })).toHaveAttribute('href', /download=true/);
    expect(await page.evaluate(() => document.documentElement.scrollHeight <= innerHeight + 1)).toBe(true);
    await page.screenshot({ path: `test-results/summary-pdf-${width}.png` });
  });
}

test('pending calls show a labeled visualization without adding invented HTTP log entries', async ({ page }) => {
  let body = '';
  await page.addInitScript(() => {
    class TestStream extends EventTarget {
      onmessage = null;
      close() {}
    }
    (window as any).EventSource = TestStream;
  });
  await page.route('**/api/reviews/requests', r => r.fulfill({ json: review }));
  await page.route('**/api/reviews/requests/status', r => r.fulfill({ json: { status: 'running' } }));
  await page.route('**/api/reviews/requests/calls/2/http', r => r.fulfill({ json: { ...exchange(body), attempts: exchange(body).attempts.map(a => ({ ...a, response: body ? a.response : null })) } }));
  await page.goto('/?r=requests&tab=run');
  await expect(page.getByRole('img', { name: /Processing visualization.*Animation only/ })).toBeVisible();
  await expect(page.locator('.http-console')).toContainText('POST https://provider.example/chat/completions');
  await expect(page.locator('.http-console')).not.toContainText('Processing visualization');
  body = '{"actual_response":true}';
  await expect(page.locator('.http-console')).toContainText('actual_response');
  await expect(page.getByRole('img', { name: /Processing visualization.*Animation only/ })).toHaveCount(0);
});
