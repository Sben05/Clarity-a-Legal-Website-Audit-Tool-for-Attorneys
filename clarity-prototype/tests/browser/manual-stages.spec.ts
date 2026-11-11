import { test, expect } from '@playwright/test';

for (const stepMode of [true, false]) {
  test(`stage completion keeps the selected stage until Next (step mode ${stepMode})`, async ({ page }) => {
    await page.emulateMedia({ reducedMotion: 'reduce' });
    const live = {
      version: 1, done: false, elapsed: 1, stage: 'Saving pages',
      plan: ['pages', 'browser', 'done'], phase: 'pages', waiting: null, step_mode: stepMode,
      counts: {}, pages: [], passages: {}, agents: [], calls: [], browser: [], network: [], events: [],
    };
    const review = {
      id: 'stages', company_name: 'Bloom', url: 'https://bloom.example', created_at: '2026-11-10',
      status: 'running', stage: 'Saving pages', findings: [], sources: [], agents: [], warnings: [],
      duration: 0, request: { step_by_step: stepMode }, live,
    };
    await page.route('**/api/reviews/stages', r => r.fulfill({ json: review }));
    await page.route('**/api/reviews/stages/status', r => r.fulfill({ json: { status: 'running', stage: 'Waiting' } }));
    // Control live snapshots without running an actual browser check or AI request.
    await page.addInitScript(() => {
      class TestStream extends EventTarget {
        onmessage: ((event: MessageEvent) => void) | null = null;
        constructor(_url: string) { super(); (window as any).reviewStream = this; }
        close() {}
      }
      (window as any).EventSource = TestStream;
    });
    await page.goto('/?r=stages&tab=run');
    const stages = page.getByRole('navigation', { name: 'Review stages' });
    await expect(stages.getByRole('button', { name: /Save pages/ })).toHaveAttribute('aria-current', 'step');
    await expect.poll(() => page.evaluate(() => !!(window as any).reviewStream)).toBe(true);
    await page.evaluate(snapshot => {
      (window as any).reviewStream.onmessage({ data: JSON.stringify(snapshot) });
    }, { ...live, version: 2, stage: 'Waiting for tracking', phase: stepMode ? 'pages' : 'browser', waiting: stepMode ? 'browser' : null });
    const next = page.getByRole('button', { name: 'Next', exact: true });
    await expect(next).toBeEnabled();
    await expect(stages.getByRole('button', { name: /Save pages/ })).toHaveAttribute('aria-current', 'step');
    await expect(page.locator('.stage-top h2')).toHaveText('Save pages');
    await next.click();
    await expect(stages.getByRole('button', { name: /Test tracking/ })).toHaveAttribute('aria-current', 'step');
    await expect(page.locator('.stage-top h2')).toHaveText('Test tracking');
    if (stepMode) await expect(page.getByRole('button', { name: 'Start', exact: true })).toBeEnabled();
    // Further live snapshots must not pull the user away from an earlier stage they selected.
    await stages.getByRole('button', { name: /Save pages/ }).click();
    await page.evaluate(snapshot => {
      (window as any).reviewStream.onmessage({ data: JSON.stringify(snapshot) });
    }, { ...live, version: 3, stage: 'Tracking complete', phase: 'browser', waiting: 'done' });
    await expect(page.locator('.stage-top h2')).toHaveText('Save pages');
    await expect(stages.getByRole('button', { name: /Save pages/ })).toHaveAttribute('aria-current', 'step');
  });
}

for (const readyAtMount of [true, false]) {
  test(`first Start begins page collection when readiness ${readyAtMount ? 'is immediate' : 'arrives later'}`, async ({ page }) => {
    await page.emulateMedia({ reducedMotion: 'reduce' });
    await page.addInitScript(() => {
      class TestStream extends EventTarget {
        onmessage: ((event: MessageEvent) => void) | null = null;
        constructor(_url: string) { super(); (window as any).reviewStream = this; }
        close() {}
      }
      (window as any).EventSource = TestStream;
    });
    const live = {
      version: 0, done: false, elapsed: 0, stage: 'Preparing', plan: ['pages', 'browser', 'done'],
      phase: '', waiting: readyAtMount ? 'pages' : null, step_mode: true,
      counts: {}, pages: [], passages: {}, agents: [], calls: [], browser: [], network: [], events: [],
    };
    await page.route('**/api/reviews/first-start', r => r.fulfill({ json: {
      id: 'first-start', company_name: 'Bloom', url: 'https://bloom.example', created_at: '2026-11-10',
      status: 'running', stage: 'Preparing', findings: [], sources: [], warnings: [], duration: 0,
      request: { step_by_step: true }, live,
    } }));
    await page.route('**/api/reviews/first-start/status', r => r.fulfill({ json: { status: 'running' } }));
    let starts = 0;
    await page.route('**/api/reviews/first-start/continue', async r => {
      expect(r.request().postDataJSON()).toEqual({ step: 'pages' });
      starts++;
      await page.evaluate(snapshot => (window as any).reviewStream.onmessage({ data: JSON.stringify(snapshot) }), {
        ...live, version: 2, phase: 'pages', waiting: null, stage: 'Saving pages',
      });
      await r.fulfill({ json: { continued: true } });
    });
    await page.goto('/?r=first-start&tab=run');
    await expect(page.locator('.stage-top h2')).toHaveText('Save pages');
    await expect.poll(() => page.evaluate(() => !!(window as any).reviewStream)).toBe(true);
    if (!readyAtMount) {
      await page.evaluate(snapshot => (window as any).reviewStream.onmessage({ data: JSON.stringify(snapshot) }), {
        ...live, version: 1, waiting: 'pages', stage: 'Ready to save pages',
      });
    }
    const start = page.getByRole('button', { name: 'Start', exact: true });
    await expect(start).toBeEnabled();
    const sectionStart = page.getByRole('button', { name: 'Start page collection', exact: true });
    await expect(sectionStart).toBeInViewport();
    expect((await sectionStart.boundingBox())!.height).toBeGreaterThanOrEqual(44);
    await (readyAtMount ? sectionStart : start).click();
    await expect.poll(() => starts).toBe(1);
    await expect(page.locator('.stage-top .status-label')).toHaveText('running');
    await expect(page.getByRole('button', { name: 'Working…', exact: true })).toBeDisabled();
    await page.evaluate(snapshot => (window as any).reviewStream.onmessage({ data: JSON.stringify(snapshot) }), {
      ...live, version: 3, phase: 'pages', waiting: 'browser', stage: 'Page collection complete',
    });
    await expect(page.locator('.stage-top h2')).toHaveText('Save pages');
    await expect(page.getByRole('button', { name: 'Next', exact: true })).toBeEnabled();
    expect(starts).toBe(1);
  });
}
