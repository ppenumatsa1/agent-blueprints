import { expect, test } from "@playwright/test";
import { createRequire } from "node:module";
import type { AxeResults } from "axe-core";

declare global {
  interface Window {
    axe: { run(): Promise<AxeResults> };
  }
}

const require = createRequire(import.meta.url);

test("opens and reviews started demo cases while the next submission is pending", async ({
  page,
}) => {
  test.setTimeout(60_000);
  await page.goto("/verification/tests/frontend/e2e/studio-fixture.html?demo&holdThird", {
    waitUntil: "domcontentloaded",
  });
  await page.locator("#test-tools > summary").click();
  const startAll = page.getByRole("button", { name: "Start all demo cases" });
  await startAll.click();
  await expect(page.getByRole("button", { name: "Open demo ORS-002" })).toBeEnabled();
  await expect(page.getByRole("status").filter({ hasText: "Starting ORS-003" })).toBeVisible();
  await expect(startAll).toBeDisabled();
  await expect(page.getByRole("button", { name: "Start demo ORS-006" })).toBeDisabled();
  await expect(page.getByLabel("Search loaded history")).toBeEnabled();
  const approval = page.getByRole("region", { name: "Approval" });
  const output = page.getByRole("region", { name: "Latest Output" });
  await page.getByRole("button", { name: "Open demo ORS-002" }).click();
  await expect(page.getByRole("heading", { name: "Selected run" })).toBeFocused();
  await expect(output.getByRole("heading", { name: "Awaiting review" })).toBeVisible();
  await approval.getByRole("button", { name: "Approve", exact: true }).click();
  await expect(output.getByRole("heading", { name: "Applied", exact: true })).toBeVisible();
  await expect(page.getByRole("status", { name: "Case status: completed" })).toBeVisible({
    timeout: 10_000,
  });
  await expect(page.getByRole("status").filter({ hasText: "Starting ORS-003" })).toBeVisible();
  await page.evaluate(() => window.dispatchEvent(new Event("release-demo-submission")));
  await expect(page.getByRole("button", { name: /^Open demo/ })).toHaveCount(8);
  await expect(page.getByRole("button", { name: /demo ORS-00[459]/ })).toHaveCount(0);
  await page.getByRole("button", { name: "Open demo ORS-003" }).click();
  await expect(output.getByRole("heading", { name: "Awaiting review" })).toBeVisible();
  await approval.getByRole("button", { name: "Reject", exact: true }).click();
  await expect(output.getByRole("heading", { name: "Rejected", exact: true })).toBeVisible();
  await expect(page.getByRole("status", { name: "Case status: rejected" })).toBeVisible({
    timeout: 10_000,
  });
});

test("synthetic launcher is accessible and responsive without executing a case", async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/verification/tests/frontend/e2e/studio-fixture.html");
  await expect(page.getByText("Signed in as alice@example.test")).toBeVisible();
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
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(
    true,
  );
  await page.addScriptTag({ path: require.resolve("axe-core/axe.min.js") });
  expect(await page.evaluate(async () => (await window.axe.run()).violations)).toEqual([]);
});

test("history distinguishes automatic completion while unavailable decisions fail closed", async ({
  page,
}) => {
  await page.goto("/verification/tests/frontend/e2e/studio-fixture.html");
  const automaticId = "80000000-0000-4000-8000-000000000008";
  const automatic = page.getByRole("button", { name: new RegExp(automaticId) });
  const review = page.getByRole("button", { name: /90000000-0000-4000-8000-000000000009/ });
  const search = page.getByLabel("Search loaded history");
  const approval = page.getByRole("region", { name: "Approval" });

  await search.fill("not applicable");
  await expect(automatic).toContainText(/Decision: Not applicable/i);
  await expect(review).toHaveCount(0);
  await automatic.click();
  await expect(page.getByLabel("Case metadata")).toHaveCount(0);
  await expect(page.getByRole("heading", { name: "Evidence" })).toHaveCount(0);
  await expect(approval.getByText("Approval requirement is unavailable.")).toBeVisible();
  await expect(approval.getByRole("button")).toHaveCount(0);

  await search.fill("pending");
  await expect(automatic).toHaveCount(0);
  await expect(review).toContainText(/Decision: pending/i);
  await review.click();
  await expect(approval.getByText("Approval requirement is unavailable.")).toBeVisible();
  await expect(approval.getByRole("button")).toHaveCount(0);
});

test("durable timeline coexists with profile output, structured input and isolated tests", async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/verification/tests/frontend/e2e/studio-fixture.html?rich&durable");
  await page.getByLabel("Synthetic use case").selectOption("ORS-001");
  await page.getByRole("button", { name: "Load use case" }).click();
  await page.getByRole("button", { name: /80000000-0000-4000-8000-000000000008/ }).click();
  const timeline = page.getByRole("list", { name: "Recorded workflow events" });
  await expect(timeline.getByText("Case created", { exact: true })).toBeVisible();
  await expect(timeline.getByText("Policy", { exact: true })).toBeVisible();
  for (const name of ["Triage", "Policy", "Resolution", "HITL"]) {
    await expect(timeline.getByRole("heading", { name: `${name} milestone` })).toBeVisible();
  }
  await expect(timeline.getByRole("heading", { name: "Approval", exact: true })).toHaveCount(0);
  await expect(page.getByText("Activity: AG-UI observer connected")).toBeVisible();
  await expect(
    page.getByText(
      /observer lifecycle describes this read-only subscription, not workflow execution/,
    ),
  ).toBeVisible();
  await expect(
    page
      .getByRole("region", { name: "Latest Output" })
      .getByRole("heading", { name: "Applied", exact: true }),
  ).toBeVisible();
  await expect(
    page.getByRole("region", { name: "Approval" }).getByText("Approval not required."),
  ).toBeVisible();
  await expect(page.getByRole("button", { name: "Approve", exact: true })).toHaveCount(0);
  await expect(page.getByLabel("order amount")).toBeVisible();
  await page.locator("#test-tools > summary").click();
  await expect(page.getByRole("button", { name: "Run all" })).toBeEnabled();
  expect(
    await page.evaluate(
      () =>
        (
          window as unknown as {
            studioFixtureCalls: { submit: number; decide: number; isolated: string[] };
          }
        ).studioFixtureCalls,
    ),
  ).toEqual({ submit: 0, decide: 0, isolated: [] });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(
    true,
  );
  await page.addScriptTag({ path: require.resolve("axe-core/axe.min.js") });
  expect(await page.evaluate(async () => (await window.axe.run()).violations)).toEqual([]);
});

for (const grant of ["approved", "rejected", "none"] as const) {
  test(`only the synthetic ${grant} grant enables its decision`, async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto(`/verification/tests/frontend/e2e/studio-fixture.html?rich&grant=${grant}`);
    await page.getByRole("button", { name: /90000000-0000-4000-8000-000000000009/ }).click();
    const approval = page.getByRole("region", { name: "Approval" });
    if (grant === "none") {
      await expect(page.getByText("Decision availability: not authorized.")).toBeVisible();
      await expect(approval.getByRole("button")).toHaveCount(0);
    } else {
      const allowed = grant === "approved" ? "Approve" : "Reject";
      const denied = grant === "approved" ? "Reject" : "Approve";
      await expect(approval.getByRole("button", { name: allowed })).toBeEnabled();
      await expect(approval.getByRole("button", { name: denied })).toBeDisabled();
      await expect(approval.getByText(/service checks it again/)).toBeVisible();
    }
    expect(
      await page.evaluate(
        () =>
          (
            window as unknown as {
              studioFixtureCalls: { submit: number; decide: number; isolated: string[] };
            }
          ).studioFixtureCalls,
      ),
    ).toEqual({ submit: 0, decide: 0, isolated: [] });
    await page.addScriptTag({ path: require.resolve("axe-core/axe.min.js") });
    expect(await page.evaluate(async () => (await window.axe.run()).violations)).toEqual([]);
  });
}

test("studio panels reflow and the always-visible draft survives selecting a case", async ({
  page,
}) => {
  await page.emulateMedia({ colorScheme: "dark" });
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/verification/tests/frontend/e2e/studio-fixture.html");
  await page.getByLabel("Synthetic use case").selectOption("ORS-001");
  await page.getByRole("button", { name: "Load use case" }).click();
  await page.getByLabel("order amount").fill("91.00");
  await page.getByRole("button", { name: /80000000-0000-4000-8000-000000000008/ }).click();
  await expect(page.getByRole("heading", { name: "Start Workflow" })).toBeVisible();
  await expect(page.getByLabel("order amount")).toHaveValue("91.00");
  const outcome = page.getByRole("region", { name: "Latest Output" });
  await expect(outcome).toContainText("The case record confirms workflow completion.");
  await expect(outcome).toContainText("not a response transcript or independent evidence");
  const events = page.getByRole("region", { name: "Event Timeline" });
  await expect(events.getByText("Activity: Polling")).toBeVisible();
  await expect(events.getByRole("listitem")).toHaveCount(2);
  await expect(events.getByText("Workflow finished")).toBeVisible();
  await expect(page.getByRole("region", { name: "Request summary" })).toContainText(
    "not an execution receipt",
  );

  const history = page.getByRole("complementary", { name: "Workflow history" });
  const workspace = page.getByRole("region", { name: "Request workspace" });
  const review = page.getByRole("complementary", { name: "Workflow review" });
  const desktop = await Promise.all([
    history.boundingBox(),
    workspace.boundingBox(),
    review.boundingBox(),
  ]);
  expect(desktop[0]!.x).toBeLessThan(desktop[1]!.x);
  expect(desktop[1]!.x).toBeLessThan(desktop[2]!.x);
  expect(desktop[0]!.y).toBe(desktop[2]!.y);

  await page.setViewportSize({ width: 960, height: 900 });
  const tablet = await Promise.all([workspace.boundingBox(), review.boundingBox()]);
  expect(tablet[0]!.x).toBe(tablet[1]!.x);
  expect(tablet[0]!.y).toBeLessThan(tablet[1]!.y);

  await page.setViewportSize({ width: 390, height: 844 });
  const phone = await Promise.all([
    history.boundingBox(),
    workspace.boundingBox(),
    review.boundingBox(),
  ]);
  expect(phone[0]!.x).toBe(phone[1]!.x);
  expect(phone[0]!.y).toBeLessThan(phone[1]!.y);
  expect(phone[1]!.y).toBeLessThan(phone[2]!.y);
  await page.getByRole("link", { name: "Review details" }).focus();
  await page.keyboard.press("Enter");
  await expect(review).toBeFocused();
  await expect(page.locator("html")).toHaveCSS("color-scheme", "light");
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(
    true,
  );
  await page.addScriptTag({ path: require.resolve("axe-core/axe.min.js") });
  expect(await page.evaluate(async () => (await window.axe.run()).violations)).toEqual([]);

  await page.getByRole("button", { name: "New Run" }).focus();
  await page.keyboard.press("Enter");
  await expect(page.getByRole("heading", { name: "Start Workflow" })).toBeFocused();
  await expect(page.getByLabel("Synthetic use case")).toHaveValue("");
  await expect(page.getByLabel("order amount")).toHaveCount(0);
  await expect(page.getByRole("status", { name: "Case status: completed" })).toHaveCount(0);
});

for (const colorScheme of ["light", "dark"] as const) {
  for (const width of [390, 960, 1440]) {
    test(`six surfaces, keyboard and axe: ${colorScheme} at ${width}px`, async ({ page }) => {
      await page.emulateMedia({ colorScheme });
      await page.setViewportSize({ width, height: 900 });
      await page.goto("/verification/tests/frontend/e2e/studio-fixture.html");
      await page.getByRole("button", { name: /80000000-0000-4000-8000-000000000008/ }).click();
      await expect(page.getByRole("heading", { name: "Start Workflow" })).toBeVisible();
      await expect(page.getByRole("heading", { name: "Workflow history" })).toBeVisible();
      await expect(page.getByRole("heading", { name: "Latest Output" })).toBeVisible();
      await expect(page.getByRole("region", { name: "Approval" })).toBeVisible();
      await expect(page.getByRole("region", { name: "Event Timeline" })).toBeVisible();
      const summary = page.locator("#test-tools > summary");
      await summary.focus();
      await page.keyboard.press("Enter");
      await expect(page.getByText(/Runner unavailable/)).toBeVisible();
      await expect(page.getByRole("button", { name: "Run all" })).toBeDisabled();
      await page.getByRole("button", { name: "Load input ORS-001", exact: true }).click();
      await expect(page.getByLabel("order amount")).toBeVisible();
      await expect(page.getByRole("heading", { name: "Start Workflow" })).toBeFocused();
      await page.getByRole("button", { name: "Clear", exact: true }).click();
      await expect(page.getByLabel("Synthetic use case")).toHaveValue("");
      await expect(page.getByRole("status", { name: "Case status: completed" })).toBeVisible();
      await expect(page.getByLabel("Case metadata")).toHaveCount(0);
      await expect(page.locator(".evidence-unavailable")).toHaveCount(0);
      expect(
        await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth),
      ).toBe(true);
      await page.addScriptTag({ path: require.resolve("axe-core/axe.min.js") });
      expect(await page.evaluate(async () => (await window.axe.run()).violations)).toEqual([]);
    });
  }
}

for (const colorScheme of ["light", "dark"] as const) {
  for (const width of [390, 1440]) {
    test(`rich producer mocks, isolation and axe: ${colorScheme} at ${width}px`, async ({
      page,
    }) => {
      await page.emulateMedia({ colorScheme });
      await page.setViewportSize({ width, height: 900 });
      await page.goto("/verification/tests/frontend/e2e/studio-fixture.html?rich");
      const run = page.getByRole("button", { name: /80000000-0000-4000-8000-000000000008/ });
      await expect(run).toContainText("Damaged item");
      await expect(run).toContainText("Not applicable");
      await run.click();
      await expect(
        page
          .getByRole("region", { name: "Latest Output" })
          .getByRole("heading", { name: "Applied", exact: true }),
      ).toBeVisible();
      await expect(page.getByRole("region", { name: "Verified applied actions" })).toBeVisible();
      const stages = page.getByRole("list", { name: "Actual workflow stages" });
      await expect(stages.getByRole("heading", { level: 4 })).toHaveCount(6);
      await expect(
        page.getByRole("region", { name: "Lifecycle audit" }).getByText("Workflow finished"),
      ).toBeVisible();
      await expect(page.getByRole("button", { name: "Approve", exact: true })).toHaveCount(0);
      await page.locator("#test-tools > summary").focus();
      await page.keyboard.press("Enter");
      await expect(page.getByRole("button", { name: "Run all" })).toBeEnabled();
      await expect(page.getByRole("button", { name: "Run case ORS-004" })).toBeDisabled();
      await page.getByRole("button", { name: "Run all" }).click();
      await expect(page.getByText("Rules passed", { exact: true })).toBeVisible();
      await expect(page.getByText("Not covered", { exact: true })).toBeVisible();
      await page.getByRole("button", { name: "View result ORS-001" }).click();
      await expect(page.getByText("Expected", { exact: true })).toBeVisible();
      await expect(page.getByText("Observed", { exact: true })).toBeVisible();
      await expect(page.getByText(/not a full scenario pass/)).toBeVisible();
      expect(
        await page.evaluate(
          () =>
            (
              window as unknown as {
                studioFixtureCalls: { submit: number; decide: number; isolated: string[] };
              }
            ).studioFixtureCalls,
        ),
      ).toEqual({ submit: 0, decide: 0, isolated: ["ORS-001"] });
      await expect(page.getByRole("region", { name: "Verified applied actions" })).toBeVisible();
      await expect(page.getByLabel("Case metadata")).toHaveCount(0);
      await expect(page.locator(".evidence-unavailable")).toHaveCount(0);
      expect(
        await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth),
      ).toBe(true);
      await page.addScriptTag({ path: require.resolve("axe-core/axe.min.js") });
      expect(await page.evaluate(async () => (await window.axe.run()).violations)).toEqual([]);
    });
  }
}
