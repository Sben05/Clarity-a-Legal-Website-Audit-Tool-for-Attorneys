import { test, expect } from '@playwright/test';
import { readFileSync } from 'node:fs';

for (const size of [{ width: 1440, height: 900 }, { width: 1280, height: 720 }, { width: 1024, height: 600 }, { width: 390, height: 700 }, { width: 375, height: 600 }]) {
  test(`start screen fits ${size.width}x${size.height} with scrolling inside recent reviews`, async ({ page }) => {
    await page.setViewportSize(size);
    await page.route('**/api/providers', r => r.fulfill({ json: { default: 'rules', providers: { rules: { available: true, default: 'rules', models: [] } } } }));
    await page.route('**/api/reviews', r => r.fulfill({ json: Array.from({ length: 30 }, (_, i) => ({ id: String(i), company_name: `Test review ${i}`, created_at: '2026-11-10T10:00:00Z', status: 'completed' })) }));
    await page.goto('/');
    await expect(page.getByRole('heading', { name: 'Recent reviews' })).toBeVisible();
    await expect(page.getByLabel('Website address')).toBeInViewport();
    await expect(page.getByRole('button', { name: 'Find pages', exact: true })).toBeInViewport();
    await expect(page.getByRole('button', { name: 'Try a demo' })).toBeInViewport();
    const recent = page.locator('.landing-recent .scroll-area');
    expect((await recent.boundingBox())!.height).toBeGreaterThan(45);
    expect(await page.evaluate(() => document.documentElement.scrollHeight <= innerHeight + 1)).toBe(true);
    expect(await page.locator('.landing-copy').evaluate(e => e.scrollHeight <= e.clientHeight + 1)).toBe(true);
    await recent.hover();
    await page.mouse.wheel(0, 500);
    await expect.poll(() => recent.evaluate(e => e.scrollTop)).toBeGreaterThan(100);
    expect(await page.evaluate(() => scrollY)).toBe(0);
    if (size.width > 700) {
      const video = page.locator('.landing-art video');
      await expect.poll(() => video.evaluate((v: HTMLVideoElement) => v.readyState)).toBeGreaterThanOrEqual(2);
      await expect.poll(() => video.evaluate((v: HTMLVideoElement) => v.currentTime)).toBeGreaterThan(.1);
      await page.getByRole('button', { name: 'Pause', exact: true }).click();
      await expect.poll(() => video.evaluate((v: HTMLVideoElement) => v.paused)).toBe(true);
      await page.getByRole('button', { name: 'Play', exact: true }).click();
      await expect.poll(() => video.evaluate((v: HTMLVideoElement) => v.paused)).toBe(false);
    }
    await page.screenshot({ path: `test-results/landing-${size.width}x${size.height}.png` });
  });
}

test('reduced motion leaves stock video paused until explicitly played', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await page.goto('/');
  const video = page.locator('.landing-art video');
  await expect(video).toHaveAttribute('poster', '/media/healthcare-laptop.jpg');
  expect(await video.evaluate((v: HTMLVideoElement) => v.paused)).toBe(true);
  await page.getByRole('button', { name: 'Play', exact: true }).click();
  await expect.poll(() => video.evaluate((v: HTMLVideoElement) => v.paused)).toBe(false);
});

for (const size of [{ width: 1280, height: 720 }, { width: 390, height: 700 }]) {
  test(`all review tabs stay inside the viewport at ${size.width}x${size.height}`, async ({ page }) => {
    await page.setViewportSize(size);
    const blocks = Array.from({ length: 80 }, (_, i) => ({ id: `b${i}`, kind: 'paragraph', region: 'body', text: 'Saved passage for testing section scrolling. '.repeat(5) }));
    const sources = Array.from({ length: 30 }, (_, i) => ({ id: `s${i}`, url: `https://bloom.example/page-${i}`, title: `Saved page ${i}`, kind: 'html', extracted_at: '2026-11-10', blocks }));
    const findings = Array.from({ length: 30 }, (_, i) => ({ id: `f${i}`, title: `Finding ${i}`, severity: 'High', category: 'Claims', quote: 'Example claim', source_id: 's0', source_url: sources[0].url, source_kind: 'html', explanation: 'Review explanation. '.repeat(100), questions: ['What supports this?'], next_step: 'Check evidence.' }));
    const agents = Array.from({ length: 16 }, (_, i) => ({ id: `a${i}`, name: `Topic ${i}`, status: 'completed', blocks_selected: 80, blocks_assessed: 80, blocks_failed: 0, findings_count: 1, errors: [], inventory_coverage: blocks.map((b, n) => ({ id: String(n), question: b.text, explanation: b.text, outcome: 'Read' })) }));
    const recipients = Array.from({ length: 30 }, (_, i) => ({ company: `Company ${i}`, category: 'advertising', hosts: [], cookies: [], pages: sources.map(s => s.url), states: {}, parameter_names: [], disclosure: { status: 'not named' }, evidence_level: 2 }));
    const review = { id: 'fixture', company_name: 'Bloom demo', url: 'https://bloom.example', status: 'completed', stage: 'done', created_at: '2026-11-10', duration: 60, findings, sources, agents, warnings: [], tracking: { pages: [], recipients, promises: [], static_only: [], not_assessed: [] } };
    const errors: string[] = [];
    page.on('pageerror', e => errors.push(e.message));
    await page.route('**/api/reviews/fixture', r => r.fulfill({ json: review }));
    await page.route('**/api/reviews/fixture/memo?format=pdf', r => r.fulfill({ contentType: 'application/pdf', body: readFileSync('docs/summary-preview.pdf') }));
    for (const tab of ['run', 'findings', 'tracking', 'pages', 'coverage', 'memo']) {
      await page.goto(`/?r=fixture&tab=${tab}`);
      await expect(page.locator('.review .screen-head')).toBeInViewport();
      expect(await page.evaluate(() => document.documentElement.scrollHeight <= innerHeight + 1)).toBe(true);
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1)).toBe(true);
      const scrollers = page.locator('.review .scroll-area:visible');
      for (let i = 0; i < await scrollers.count(); i++) {
        const section = scrollers.nth(i);
        if (await section.evaluate(e => e.scrollHeight > e.clientHeight + 50)) {
          await section.hover();
          await page.mouse.wheel(0, 400);
          await expect.poll(() => section.evaluate(e => e.scrollTop)).toBeGreaterThan(0);
          expect(await page.evaluate(() => scrollY)).toBe(0);
          break;
        }
      }
    }
    expect(errors).toEqual([]);
  });
}
