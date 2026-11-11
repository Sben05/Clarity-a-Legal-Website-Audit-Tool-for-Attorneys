import { test, expect } from '@playwright/test';

test('findings initially include every severity and clearing filters restores them', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' });
  const findings = ['High', 'Moderate', 'Informational', 'Critical'].map((severity, i) => ({
    id: `f${i}`, title: `${severity} finding`, severity, category: 'Claims',
    quote: 'Example quote', source_url: 'https://bloom.example/', source_kind: 'html',
    explanation: 'Example explanation', questions: [], next_step: 'Review the source.',
  }));
  await page.route('**/api/reviews/defaults', r => r.fulfill({ json: {
    id: 'defaults', company_name: 'Bloom', url: 'https://bloom.example', created_at: '2026-11-10',
    status: 'completed', findings, sources: [], agents: [], warnings: [], duration: 1,
  } }));
  await page.goto('/?r=defaults');
  const list = page.locator('.selection-list');
  await expect(page.getByLabel('Severity')).toHaveValue('all');
  await expect(list.locator('.result-row')).toHaveCount(4);
  await expect(list.getByRole('button', { name: /Informational finding/ })).toBeVisible();
  await page.getByLabel('Severity').selectOption('important');
  await expect(list.locator('.result-row')).toHaveCount(3);
  await page.getByLabel('Search findings').fill('High');
  await expect(list.locator('.result-row')).toHaveCount(1);
  await page.getByRole('button', { name: 'Filters (on)', exact: true }).click();
  await page.getByRole('button', { name: 'Clear filters', exact: true }).click();
  await page.getByRole('dialog').getByRole('button', { name: 'Close', exact: true }).click();
  await expect(page.getByLabel('Severity')).toHaveValue('all');
  await expect(page.getByLabel('Search findings')).toHaveValue('');
  await expect(list.locator('.result-row')).toHaveCount(4);
  await page.reload();
  await expect(list.locator('.result-row')).toHaveCount(4);
  await expect(page.getByLabel('Severity')).toHaveValue('all');
});
