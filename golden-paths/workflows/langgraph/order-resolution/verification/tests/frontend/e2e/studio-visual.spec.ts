import { createRequire } from "node:module";
import { expect, test } from "@playwright/test";

const require = createRequire(import.meta.url);
const axePath = require.resolve("axe-core/axe.min.js");

for (const viewport of [
  { width: 320, height: 800, name: "small phone" },
  { width: 390, height: 844, name: "phone" },
  { width: 768, height: 1024, name: "tablet" },
  { width: 1024, height: 768, name: "small desktop" },
  { width: 1440, height: 900, name: "desktop" },
]) {
  test(`${viewport.name} reflows the structured workspace without horizontal overflow`, async ({
    page,
  }) => {
    await page.setViewportSize(viewport);
    await page.goto("/verification/tests/frontend/e2e/studio-visual.html");
    const tools = page.locator("details.test-tools");
    await expect(tools).not.toHaveAttribute("open", "");
    await expect(page.getByRole("button", { name: "Run all", includeHidden: true })).toBeHidden();
    await page.getByLabel("Synthetic use case").selectOption("ORS-001");
    await page.getByRole("button", { name: "Load use case" }).click();
    await expect(page.getByLabel("order amount", { exact: false })).toBeVisible();
    const history = page.locator(".history-item");
    await history.click();
    await expect(history).toHaveAttribute("aria-pressed", "true");
    await expect(page.getByRole("heading", { name: "Latest Output" })).toBeVisible();
    const approvalTop = await page
      .getByRole("heading", { name: "Approval", exact: true })
      .evaluate((node) => node.getBoundingClientRect().top);
    const outputTop = await page
      .getByRole("heading", { name: "Latest Output" })
      .evaluate((node) => node.getBoundingClientRect().top);
    expect(approvalTop).toBeLessThan(outputTop);
    await expect(page.getByText("Decision actions are unavailable for this case.")).toBeVisible();
    await expect(page.getByRole("button", { name: "Approve" })).toHaveCount(0);
    await expect(
      page.getByRole("heading", { name: /Evidence|Run Metadata|Selected Thread/i }),
    ).toHaveCount(0);

    expect(
      await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth),
    ).toBe(true);
    const boxes = await page
      .locator(".header, .history-sidebar, .workflow-main, .review-rail")
      .evaluateAll((nodes) =>
        nodes.map((node) => {
          const box = node.getBoundingClientRect();
          return { left: box.left, right: box.right, top: box.top, width: box.width };
        }),
      );
    for (const box of boxes) {
      expect(box.left).toBeGreaterThanOrEqual(-1);
      expect(box.right).toBeLessThanOrEqual(viewport.width + 1);
    }
    expect(boxes[0].left).toBe(0);
    expect(boxes[0].right).toBe(viewport.width);
    if (viewport.width === 1440) {
      expect(boxes[1].width).toBe(320);
      expect(boxes[3].width).toBe(360);
      expect(boxes[1].top).toBe(boxes[2].top);
      expect(boxes[2].top).toBe(boxes[3].top);
    }

    await page.addScriptTag({ path: axePath });
    const violations = await page.evaluate(async () => {
      const axe = (
        window as unknown as {
          axe: { run(): Promise<{ violations: { id: string; description: string }[] }> };
        }
      ).axe;
      return (await axe.run()).violations.map(({ id, description }) => ({ id, description }));
    });
    expect(violations).toEqual([]);
  });
}

for (const colorScheme of ["light", "dark"] as const) {
  test(`light blue theme is consistent with ${colorScheme} system preference`, async ({ page }) => {
    await page.emulateMedia({ colorScheme });
    await page.goto("/");
    await expect(page.getByRole("heading", { name: "Sign in to continue" })).toBeVisible();
    const colors = await page.evaluate(() => {
      const style = getComputedStyle(document.documentElement);
      return {
        background: style.getPropertyValue("--cp-bg").trim(),
        accent: style.getPropertyValue("--cp-accent").trim(),
        colorScheme: style.colorScheme,
      };
    });
    expect(colors).toEqual({ background: "#f3f6fa", accent: "#075eae", colorScheme: "light" });
  });
}

test("skip links appear on keyboard focus and move focus to their targets", async ({ page }) => {
  await page.goto("/verification/tests/frontend/e2e/studio-visual.html");
  const historyLink = page.getByRole("link", { name: "History" });
  await expect(historyLink).toHaveCSS("clip-path", "inset(50%)");
  for (
    let i = 0;
    i < 10 && !(await historyLink.evaluate((node) => node === document.activeElement));
    i++
  ) {
    await page.keyboard.press("Tab");
  }
  await expect(historyLink).toBeFocused();
  await expect(historyLink).toBeInViewport();
  await page.keyboard.press("Enter");
  await expect(page.locator("#history-heading")).toBeFocused();
});
