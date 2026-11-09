import { test, expect } from "@playwright/test";

test("sample review shows the run, findings, coverage and memo", async ({ page }) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await page.goto("/");
  await page.getByLabel("Model provider").selectOption("rules");
  await page.getByRole("button", { name: "run the fictional sample" }).click();
  await expect(page.getByRole("heading", { name: "Aster Health AI" })).toBeVisible();
  await expect(page.locator(".rail")).toBeVisible();
  // Other tabs unlock when the run ends.
  await expect(page.getByRole("link", { name: /^Findings/ })).toBeVisible({ timeout: 30000 });
  await expect(page.locator(".map-row").first()).toBeVisible();
  await page.locator(".map-row").nth(1).click();
  await expect(page.locator(".psg").first()).toBeVisible();
  await page.getByRole("link", { name: /^Findings/ }).click();
  await expect(page.locator("details.row").first()).toBeVisible({ timeout: 30000 });
  await page.locator("details.row summary").first().click();
  await expect(page.locator("blockquote").first()).toBeVisible();
  await page.getByRole("link", { name: "Coverage" }).click();
  await expect(page.getByText("Coverage lists what each agent read")).toBeVisible();
  await page.getByRole("link", { name: "Tracking" }).click();
  await page.getByRole("link", { name: "Memo" }).click();
  await expect(page.locator("pre.memo")).toContainText("Draft for attorney review", { timeout: 15000 });
  expect(errors).toEqual([]);
});
