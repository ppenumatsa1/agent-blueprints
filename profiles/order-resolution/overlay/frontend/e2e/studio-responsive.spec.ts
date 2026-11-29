import { expect, test } from "@playwright/test";
import { createRequire } from "node:module";
import type { AxeResults } from "axe-core";

declare global {
  interface Window { axe: { run(): Promise<AxeResults> } }
}

const require = createRequire(import.meta.url);

test("synthetic launcher is accessible and responsive without executing a case", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/e2e/studio-fixture.html");
  await page.getByLabel("Synthetic use case").selectOption("ORS-001");
  await page.getByRole("button", { name: "Load use case" }).click();
  await expect(page.getByLabel("Order issue data (JSON)")).toHaveValue(/ORDER-LOW/);
  await page.getByLabel("order amount").fill("91.00");
  await expect(page.getByLabel("Order issue data (JSON)")).toHaveValue(/91\.00/);
  await expect(page.getByLabel("Search loaded history")).toBeVisible();
  await page.getByLabel("Search loaded history").focus();
  await page.keyboard.type("pending");
  await expect(page.getByLabel("Search loaded history")).toHaveValue("pending");
  await expect(page.getByText(/Loading only prepares input/)).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  await page.addScriptTag({ path: require.resolve("axe-core/axe.min.js") });
  expect(await page.evaluate(async () => (await window.axe.run()).violations)).toEqual([]);
});

test("history and details distinguish automatic completion from pending review", async ({ page }) => {
  await page.goto("/e2e/studio-fixture.html");
  const automaticId = "80000000-0000-4000-8000-000000000008";
  const automatic = page.getByRole("button", { name: new RegExp(automaticId) });
  const review = page.getByRole("button", { name: /90000000-0000-4000-8000-000000000009/ });
  const search = page.getByLabel("Search loaded history");
  const metadata = page.getByLabel("Case metadata");
  const approval = page.getByRole("region", { name: "Approval" });

  await search.fill("not applicable");
  await expect(automatic).toContainText(/Decision: Not applicable/i);
  await expect(review).toHaveCount(0);
  await automatic.click();
  await expect(metadata.getByText("Not applicable", { exact: true })).toBeVisible();
  await expect(metadata.getByText("Case ID", { exact: true })).toBeVisible();
  await expect(metadata.getByText(automaticId, { exact: true })).toHaveCount(1);
  await expect(metadata.getByText("Correlation ID", { exact: true })).toHaveCount(0);
  await expect(approval.getByText("Approval not required.")).toBeVisible();
  await expect(approval.getByRole("button")).toHaveCount(0);

  await search.fill("pending");
  await expect(automatic).toHaveCount(0);
  await expect(review).toContainText(/Decision: pending/i);
  await review.click();
  await expect(metadata.getByText("pending", { exact: true })).toHaveCount(2);
  await expect(approval.getByText("Decision: pending")).toBeVisible();
  await expect(approval.getByRole("button")).toHaveCount(0);
});

test("studio panels reflow and a keyboard-collapsed draft survives selecting a case", async ({ page }) => {
  await page.emulateMedia({ colorScheme: "dark" });
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/e2e/studio-fixture.html");
  await page.getByLabel("Synthetic use case").selectOption("ORS-001");
  await page.getByRole("button", { name: "Load use case" }).click();
  await page.getByLabel("order amount").fill("91.00");
  const toggle = page.getByRole("button", { name: /request composer/ });
  await toggle.focus();
  await page.keyboard.press("Enter");
  await expect(toggle).toHaveAttribute("aria-expanded", "false");
  await expect(page.getByLabel("order amount")).toBeHidden();

  await page.getByRole("button", { name: /80000000-0000-4000-8000-000000000008/ }).click();
  const outcome = page.getByRole("region", { name: "Deterministic outcome" });
  await expect(outcome).toContainText("The case record confirms workflow completion.");
  await expect(outcome).toContainText("not a response transcript or independent evidence");
  const events = page.getByRole("region", { name: "Event Timeline" });
  await expect(events.getByText("Activity: Polling")).toBeVisible();
  await expect(events.getByRole("listitem")).toHaveCount(2);
  await expect(events.getByText("Workflow finished")).toBeVisible();
  await expect(page.getByRole("region", { name: "Request summary" })).toContainText("not an execution receipt");

  const history = page.getByRole("complementary", { name: "Workflow history" });
  const workspace = page.getByRole("region", { name: "Request workspace" });
  const review = page.getByRole("complementary", { name: "Workflow review" });
  const desktop = await Promise.all([history.boundingBox(), workspace.boundingBox(), review.boundingBox()]);
  expect(desktop[0]!.x).toBeLessThan(desktop[1]!.x);
  expect(desktop[1]!.x).toBeLessThan(desktop[2]!.x);
  expect(desktop[0]!.y).toBe(desktop[2]!.y);

  await page.setViewportSize({ width: 960, height: 900 });
  const tablet = await Promise.all([workspace.boundingBox(), review.boundingBox()]);
  expect(tablet[0]!.x).toBe(tablet[1]!.x);
  expect(tablet[0]!.y).toBeLessThan(tablet[1]!.y);

  await page.setViewportSize({ width: 390, height: 844 });
  const phone = await Promise.all([history.boundingBox(), workspace.boundingBox(), review.boundingBox()]);
  expect(phone[0]!.x).toBe(phone[1]!.x);
  expect(phone[0]!.y).toBeLessThan(phone[1]!.y);
  expect(phone[1]!.y).toBeLessThan(phone[2]!.y);
  await page.getByRole("link", { name: "Review details" }).focus();
  await page.keyboard.press("Enter");
  await expect(review).toBeFocused();
  await expect(page.locator("html")).toHaveCSS("color-scheme", "dark");
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  await page.addScriptTag({ path: require.resolve("axe-core/axe.min.js") });
  expect(await page.evaluate(async () => (await window.axe.run()).violations)).toEqual([]);

  await toggle.focus();
  await page.keyboard.press("Enter");
  await expect(toggle).toHaveAttribute("aria-expanded", "true");
  await expect(page.getByLabel("order amount")).toHaveValue("91.00");
});
