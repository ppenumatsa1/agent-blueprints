import { expect, test } from "@playwright/test";

test("bearer stream triggers snapshot reconciliation of older activity", async ({ page }) => {
  let updated = false;
  let releaseRefresh: () => void = () => {};
  const snapshotRendered = new Promise<void>((resolve) => {
    releaseRefresh = resolve;
  });
  const authorizations: string[] = [];
  let streamRequests = 0;
  await page.route(/\/api\/cases\/[^/]+\/activity(?:\/stream|\?.*)?$/, async (route) => {
    const request = route.request();
    authorizations.push(request.headers().authorization ?? "");
    if (new URL(request.url()).pathname.endsWith("/stream")) {
      streamRequests += 1;
      await snapshotRendered;
      await route.fulfill({
        status: 200,
        contentType: "text/event-stream",
        body: "event: activity.refresh\ndata: {}\n\n",
      });
      return;
    }
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        schema_version: "workflow-activity/1",
        items: [
          { type: "created", created_at: "2026-01-02T03:04:05+00:00" },
          ...(updated ? [{ type: "action_failed", created_at: "2026-01-01T03:04:05+00:00" }] : []),
        ],
        next_cursor: null,
      }),
    });
  });
  await page.goto("/verification/tests/frontend/e2e/activity-live.html");
  await expect(page.getByText("Workflow created")).toBeVisible();
  updated = true;
  releaseRefresh();
  await expect(page.getByText("Action failed", { exact: true })).toBeVisible({ timeout: 25_000 });
  expect(streamRequests).toBeGreaterThan(0);
  expect(authorizations.every((value) => value === "Bearer synthetic-token")).toBe(true);
  await expect(page.getByText("Workflow created")).toHaveCount(1);
});
