import { test, expect, type Page } from '@playwright/test';

async function setup(page: Page, count = 80) {
  const origin = 'https://bloom.example';
  const pages = Array.from({ length: count }, (_, i) => ({
    url: `${origin}/${i === 0 ? 'privacy' : `page-${i}`}`,
    path: i === 0 ? '/privacy' : `/page-${i}`,
    label: i === 0 ? 'Privacy' : `Test page ${i}`,
    tag: i === 0 ? 'Legal' : 'Care', where: 'link', linked: true, blocked: false,
  }));
  await page.route('**/api/providers', r => r.fulfill({ json: { default: 'rules', providers: { rules: { available: true, default: 'rules', models: [] } } } }));
  await page.route('**/api/reviews', r => r.fulfill({ json: [] }));
  await page.route('**/api/discover', r => r.fulfill({ json: { url: origin, title: 'Bloom', description: '', pages, suggested: pages.slice(0, 4).map(p => p.url), counts: { linked: count, sitemap: 0 }, seconds: 0 } }));
  await page.goto('/');
  await expect(page.locator('.app-frame')).not.toHaveAttribute('inert', '');
  await page.getByLabel('Website address').fill(origin);
  await page.getByRole('button', { name: 'Find pages', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Select pages' })).toBeVisible();
}

test('long page lists scroll internally while the page and actions stay fixed', async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 800 });
  await setup(page);
  const list = page.locator('.picker-available .picker-list');
  expect(await list.evaluate(e => e.scrollHeight > e.clientHeight + 1)).toBe(true);
  expect((await list.boundingBox())!.y).toBeLessThan(400);
  await list.hover({ position: { x: 100, y: 40 } });
  await page.mouse.wheel(0, 900);
  await expect.poll(() => list.evaluate(e => e.scrollTop)).toBeGreaterThan(500);
  expect(await page.evaluate(() => window.scrollY)).toBe(0);
  await expect(page.locator('.screen-head')).toBeInViewport();
  await expect(page.getByRole('button', { name: 'Next', exact: true })).toBeInViewport();
  await page.getByRole('button', { name: /Test page 79/ }).click();
  await expect(page.locator('.picker-selected')).toContainText('Test page 79');
  await page.getByRole('button', { name: 'Next', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Review settings' })).toBeInViewport();
  expect(await page.evaluate(() => window.scrollY)).toBe(0);
});

test('small desktop lists fit without trapping the rows', async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 800 });
  await setup(page, 4);
  await expect(page.getByRole('button', { name: /Test page 3 \/page-3/ })).toBeInViewport();
  await page.screenshot({ path: 'test-results/setup-desktop.png', fullPage: true });
});

test('mobile page picking, policy help, and subsequent steps remain usable', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 700 });
  await setup(page, 20);
  await page.getByRole('button', { name: /Test page 19/ }).click();
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.getByRole('button', { name: /^Selected/ }).click();
  await expect(page.getByRole('button', { name: 'Remove Test page 19' })).toBeVisible();
  await page.getByRole('button', { name: 'Remove Test page 19' }).click();
  await expect(page.getByRole('button', { name: 'Remove Privacy', exact: true })).toBeDisabled();
  await page.getByRole('button', { name: 'Add another' }).click();
  await expect(page.getByRole('dialog')).toBeVisible();
  await page.getByRole('dialog').getByRole('button', { name: /Close/ }).click();
  await page.screenshot({ path: 'test-results/setup-mobile.png', fullPage: true });
  await page.getByRole('button', { name: 'Next', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Review settings' })).toBeInViewport();
  await page.getByRole('button', { name: 'Speed', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Speed settings unavailable' })).toBeVisible();
  await page.getByRole('button', { name: 'Next', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Confirm review' })).toBeInViewport();
  await expect(page.getByRole('heading', { name: 'Review stages', exact: true })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  await expect(page.getByRole('button', { name: 'Start review', exact: true })).toBeEnabled();
});

for (const width of [1280, 390]) {
  test(`clear all pages resets the selection and requires a policy at width ${width}`, async ({ page }) => {
    await page.setViewportSize({ width, height: 800 });
    await setup(page, 4);
    if (width < 700) await page.getByRole('button', { name: /^Selected/ }).click();
    const clear = page.getByRole('button', { name: 'Clear all pages', exact: true });
    await expect(clear).toBeInViewport();
    await clear.click();
    await expect(page.locator('.picker-selected .count')).toHaveText('0 / 60');
    await expect(clear).toBeDisabled();
    await expect(page.getByRole('button', { name: 'Next', exact: true })).toBeDisabled();
    if (width < 700) await page.getByRole('button', { name: /^Found/ }).click();
    await expect(page.locator('.picker-available .page-choice')).toHaveCount(4);
    await expect(page.locator('.picker-available .page-choice.chosen')).toHaveCount(0);
    await page.getByRole('button', { name: /Test page 1 \/page-1/ }).click();
    await expect(page.getByRole('button', { name: 'Next', exact: true })).toBeDisabled();
    await page.getByRole('button', { name: /^Privacy/ }).click();
    await expect(page.getByRole('button', { name: 'Next', exact: true })).toBeEnabled();
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  });
}

test('review creation carries the searched website title even when the policy is selected first', async ({ page }) => {
  await setup(page, 4);
  let submitted: any;
  await page.route('**/api/reviews', async route => {
    if (route.request().method() !== 'POST') return route.fulfill({ json: [] });
    submitted = route.request().postDataJSON();
    await route.fulfill({ status: 202, json: { id: 'site-name' } });
  });
  await page.route('**/api/reviews/site-name', r => r.fulfill({ json: { id: 'site-name', company_name: 'Bloom', url: 'https://bloom.example', created_at: '2026-11-11', status: 'completed', sources: [], findings: [], warnings: [], duration: 0 } }));
  await page.getByRole('button', { name: 'Next', exact: true }).click();
  await page.getByRole('button', { name: 'Next', exact: true }).click();
  await page.getByRole('button', { name: 'Start review', exact: true }).click();
  await expect.poll(() => submitted?.site_title).toBe('Bloom');
  expect(submitted.url).toBe('https://bloom.example');
  expect(submitted.pages[0]).toBe('https://bloom.example/privacy');
});
