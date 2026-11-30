import { expect, test } from "@playwright/test";
import { createRequire } from "node:module";
import type { AxeResults } from "axe-core";

declare global {
  interface Window { axe: { run(): Promise<AxeResults> } }
}

const require = createRequire(import.meta.url);
const caseId = "80000000-0000-4000-8000-000000000008";
const created = {
  schema_version: "workflow-event/2", case_id: caseId,
  event_id: "10000000-0000-4000-8000-000000000001", cursor: "c1",
  type: "case.created", recorded_at: "2026-01-01T00:00:00Z",
  data: { status: "created", execution_complete: false },
};
const observed = {
  schema_version: "workflow-event/2", case_id: caseId,
  event_id: "20000000-0000-4000-8000-000000000002", cursor: "c2",
  type: "step.observed", recorded_at: "2026-01-01T00:00:01Z",
  data: {
    phase: "start", stage: "policy", state: "started", invocation_id: caseId,
    stage_instance_id: "90000000-0000-4000-8000-000000000009", observed_at: "2026-01-01T00:00:01Z",
  },
};
const executorEvents = (["triage", "policy", "resolution", "hitl"] as const).map((executor, index) => ({
  schema_version: "workflow-event/2", case_id: caseId,
  event_id: `${index + 3}0000000-0000-4000-8000-00000000000${index + 3}`,
  cursor: `c${index + 3}`, type: "executor.observed", recorded_at: "2026-01-01T00:00:02Z",
  data: {
    phase: "start", executor_id: executor, state: "started", invocation_id: caseId,
    executor_instance_id: `${index + 3}0000000-0000-4000-8000-00000000000${index + 3}`,
    observed_at: "2026-01-01T00:00:02Z", provenance: "executor_callback",
  },
}));
const denied = {
  schema_version: "workflow-event/2", case_id: caseId,
  event_id: "70000000-0000-4000-8000-000000000007", cursor: "c7",
  type: "decision.denied", recorded_at: "2026-01-01T00:00:03Z",
  data: { operation: "decision", reason: "authorization_denied" },
};

test("authenticated replay and SSE resume show recorded events accessibly", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  const requests: Array<{ path: string; method: string; token: string; cursor: string | null; version: string | null }> = [];
  await page.route("**/api/studio/cases/*/events**", async (route) => {
    const request = route.request();
    const url = new URL(request.url());
    const live = url.pathname.endsWith("/stream");
    const cursor = live ? request.headers()["last-event-id"] ?? null : url.searchParams.get("after");
    requests.push({ path: live ? "stream" : "replay", method: request.method(), token: request.headers().authorization ?? "", cursor,
      version: url.searchParams.get("schema_version") });
    if (live) {
      await route.fulfill({
        status: 200, contentType: "text/event-stream",
        body: cursor === "c1"
          ? [observed, ...executorEvents, denied].map((event) =>
            `event: workflow.event\nid: ${event.cursor}\ndata: ${JSON.stringify(event)}\n\n`).join("")
          : ": heartbeat\n\n",
      });
    } else {
      await route.fulfill({
        status: 200, contentType: "application/json",
        body: JSON.stringify({
          schema_version: "workflow-events/2", case_id: caseId,
          items: cursor ? [] : [created], next_cursor: cursor ?? "c1", has_more: false,
          history_coverage: "since_enabled", step_completeness: "incomplete",
        }),
      });
    }
  });
  await page.goto("/e2e/durable-events.html");
  const timeline = page.getByRole("list", { name: "Recorded workflow events" });
  await expect(timeline.getByText("Case created", { exact: true })).toBeVisible();
  await expect(timeline.getByText("Policy", { exact: true })).toBeVisible();
  for (const executor of ["Triage", "Policy", "Resolution", "HITL"]) {
    await expect(timeline.getByRole("heading", { name: `${executor} executor` })).toBeVisible();
  }
  await expect(timeline.getByRole("heading", { name: "Decision authorization denied" })).toBeVisible();
  await expect(timeline.getByRole("heading", { name: "Approval", exact: true })).toHaveCount(0);
  await expect(timeline.getByRole("heading", { name: "Review decision recorded" })).toHaveCount(0);
  await expect(timeline.getByRole("heading", { name: "Effect status recorded" })).toHaveCount(0);
  await expect.poll(() => requests.some((item) => item.path === "replay" && item.cursor === "c7")).toBe(true);
  await expect.poll(() => requests.some((item) => item.path === "stream" && item.cursor === "c7")).toBe(true);
  expect(requests.every((item) => item.token === "Bearer synthetic-token")).toBe(true);
  expect(requests.every((item) => item.method === "GET")).toBe(true);
  expect(requests.every((item) => item.version === "2")).toBe(true);
  expect(requests.find((item) => item.path === "stream")?.cursor).toBe("c1");
  await expect(timeline.getByRole("listitem")).toHaveCount(7);
  await expect(page.getByText(/AG-UI observer lifecycle describes this read-only subscription, not workflow execution/)).toBeVisible();
  await expect(page.getByText(/Stage capture is incomplete/)).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  await page.addScriptTag({ path: require.resolve("axe-core/axe.min.js") });
  expect(await page.evaluate(async () => (await window.axe.run()).violations)).toEqual([]);
});
