import { test, expect } from '@playwright/test';

test.beforeEach(async ({ page }) => {
  await page.route('**/api/providers', r => r.fulfill({ json: { default: 'rules', providers: { rules: { available: true, default: 'rules', models: [] } } } }));
  await page.route('**/api/reviews', r => r.fulfill({ json: [] }));
});

test('intro animates on every reload, then reveals an interactive, fitted start screen', async ({ page }) => {
  const errors: string[] = [];
  page.on('pageerror', e => errors.push(e.message));
  await page.goto('/');
  const intro = page.getByRole('dialog', { name: 'Welcome to Clarity' });
  await expect(intro).toBeVisible();
  await expect(page.locator('.app-frame')).toHaveAttribute('inert', '');
  await page.waitForTimeout(850);
  await page.screenshot({ path: 'test-results/launch-intro.png' });
  await expect(intro).toHaveCount(0, { timeout: 4000 });
  await expect(page.locator('.app-frame')).not.toHaveAttribute('inert', '');
  await page.getByLabel('Website address').fill('bloom.example');
  await expect(page.getByRole('button', { name: 'Find pages', exact: true })).toBeEnabled();
  await page.reload();
  await expect(intro).toBeVisible();
  await expect(page.locator('.app-frame')).toHaveAttribute('inert', '');
  await page.getByRole('button', { name: 'Skip intro' }).click();
  await expect(intro).toHaveCount(0);
  await page.reload();
  await expect(intro).toBeVisible();
  await page.getByRole('button', { name: 'Skip intro' }).click();
  await expect(page.getByLabel('Website address')).toBeVisible();
  expect(errors).toEqual([]);
});

test('intro can be skipped by keyboard immediately', async ({ page }) => {
  await page.goto('/');
  const skip = page.getByRole('button', { name: 'Skip intro' });
  await expect(skip).toBeFocused();
  await page.keyboard.press('Escape');
  await expect(page.getByRole('dialog', { name: 'Welcome to Clarity' })).toHaveCount(0);
  await page.getByLabel('Website address').fill('bloom.example');
});

test('video messages loop, support manual choice, and can be paused', async ({ page }) => {
  await page.clock.install();
  await page.goto('/');
  await page.getByRole('button', { name: 'Skip intro' }).click();
  const active = page.locator('.hero-story.active');
  await expect(active).toContainText('Check claims');
  await page.clock.fastForward(5600);
  await expect(active).toContainText('Compare tracking');
  await page.clock.fastForward(5600);
  await expect(active).toContainText('Review findings');
  await page.clock.fastForward(5600);
  await expect(active).toContainText('Check claims');
  await page.getByRole('button', { name: 'Show message 3: Review evidence' }).click();
  await expect(active).toContainText('Review findings');
  await page.getByRole('button', { name: 'Pause messages', exact: true }).click();
  await page.getByLabel('Website address').focus();
  await page.locator('.app-brand').hover();
  await page.clock.fastForward(12000);
  await expect(active).toContainText('Review findings');
  await page.getByRole('button', { name: 'Resume messages', exact: true }).click();
  await page.getByLabel('Website address').focus();
  await page.locator('.app-brand').hover();
  await page.clock.fastForward(5600);
  await expect(active).toContainText('Check claims');
});

test('reduced motion skips the intro and keeps messages still with manual controls', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await page.clock.install();
  await page.goto('/');
  await expect(page.getByLabel('Website address')).toBeVisible();
  await expect(page.getByRole('dialog', { name: 'Welcome to Clarity' })).toHaveCount(0);
  await page.clock.fastForward(20000);
  await expect(page.locator('.hero-story.active')).toContainText('Check claims');
  await page.getByRole('button', { name: 'Show message 2: Browser tracking' }).click();
  await expect(page.locator('.hero-story.active')).toContainText('Compare tracking');
  expect(await page.locator('.landing-art video').evaluate((v: HTMLVideoElement) => v.paused)).toBe(true);
});

test('mobile launch fits the screen and still replays after a skipped reload', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 700 });
  await page.goto('/');
  await expect(page.getByRole('dialog', { name: 'Welcome to Clarity' })).toBeVisible();
  await page.waitForTimeout(700);
  await page.screenshot({ path: 'test-results/launch-mobile.png' });
  expect(await page.evaluate(() => document.documentElement.scrollHeight <= innerHeight + 1)).toBe(true);
  await page.getByRole('button', { name: 'Skip intro' }).click();
  await page.reload();
  await expect(page.getByRole('dialog', { name: 'Welcome to Clarity' })).toBeVisible();
  await page.getByRole('button', { name: 'Skip intro' }).click();
  await expect(page.getByRole('button', { name: 'Find pages', exact: true })).toBeInViewport();
});
