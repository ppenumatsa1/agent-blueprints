import { expect, test } from "@playwright/test";
import { createRequire } from "node:module";
import type { AxeResults } from "axe-core";

declare global {
  interface Window {
    axe: { run(): Promise<AxeResults> };
  }
}

const require = createRequire(import.meta.url);
const caseId = "80000000-0000-4000-8000-000000000008";
const created = {
  schema_version: "workflow-event/2",
  case_id: caseId,
  event_id: "10000000-0000-4000-8000-000000000001",
  cursor: "c1",
  type: "case.created",
  recorded_at: "2026-01-01T00:00:00Z",
  data: { status: "created", execution_complete: false },
};
const observed = {
  schema_version: "workflow-event/2",
  case_id: caseId,
  event_id: "20000000-0000-4000-8000-000000000002",
  cursor: "c2",
  type: "step.observed",
  recorded_at: "2026-01-01T00:00:01Z",
  data: {
    phase: "start",
    stage: "policy",
    state: "started",
    invocation_id: caseId,
    stage_instance_id: "90000000-0000-4000-8000-000000000009",
    observed_at: "2026-01-01T00:00:01Z",
  },
};
const executorEvents = (["triage", "policy", "resolution", "hitl"] as const).map(
  (executor, index) => ({
    schema_version: "workflow-event/2",
    case_id: caseId,
    event_id: `${index + 3}0000000-0000-4000-8000-00000000000${index + 3}`,
    cursor: `c${index + 3}`,
    type: "executor.observed",
    recorded_at: "2026-01-01T00:00:02Z",
    data: {
      phase: "start",
      executor_id: executor,
      state: "started",
      invocation_id: caseId,
      executor_instance_id: `${index + 3}0000000-0000-4000-8000-00000000000${index + 3}`,
      observed_at: "2026-01-01T00:00:02Z",
      provenance: "executor_callback",
    },
  }),
);
const denied = {
  schema_version: "workflow-event/2",
  case_id: caseId,
  event_id: "70000000-0000-4000-8000-000000000007",
  cursor: "c7",
  type: "decision.denied",
  recorded_at: "2026-01-01T00:00:03Z",
  data: { operation: "decision", reason: "authorization_denied" },
};
const toolDenied = {
  schema_version: "workflow-event/3",
  case_id: caseId,
  event_id: "80000000-0000-4000-8000-000000000008",
  cursor: "c8",
  type: "tool.observed",
  recorded_at: "2026-01-01T00:00:04Z",
  data: {
    tool: "get_payment_summary",
    state: "denied",
    correlation_id: caseId,
    reason: "not_authorized",
    policy_digest: null,
  },
};
const noCall = {
  schema_version: "workflow-event/3",
  case_id: caseId,
  event_id: "90000000-0000-4000-8000-000000000009",
  cursor: "c9",
  type: "tool.observed",
  recorded_at: "2026-01-01T00:00:05Z",
  data: { tool: null, state: "no-call", correlation_id: caseId, reason: null, policy_digest: null },
};

for (const version of [3, 2, 1] as const) {
  test(`authenticated v${version} replay and SSE resume use negotiated event versions`, async ({
    page,
  }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    const requests: Array<{
      path: string;
      method: string;
      token: string;
      cursor: string | null;
      version: string | null;
    }> = [];
    const project = <T extends { schema_version: string }>(event: T) => ({
      ...event,
      schema_version: `workflow-event/${version}`,
    });
    const projectedCreated = project(created);
    const liveEvents = [
      project(observed),
      ...(version >= 2 ? [...executorEvents, denied].map(project) : []),
      ...(version === 3 ? [toolDenied, noCall] : []),
    ];
    const lastCursor = liveEvents[liveEvents.length - 1].cursor;
    await page.route("**/api/studio/cases/*/events**", async (route) => {
      const request = route.request();
      const url = new URL(request.url());
      const live = url.pathname.endsWith("/stream");
      const cursor = live
        ? (request.headers()["last-event-id"] ?? null)
        : url.searchParams.get("after");
      requests.push({
        path: live ? "stream" : "replay",
        method: request.method(),
        token: request.headers().authorization ?? "",
        cursor,
        version: url.searchParams.get("schema_version"),
      });
      const requestedVersion = url.searchParams.get("schema_version");
      if (!live && cursor === null && requestedVersion === "2" && version === 3) {
        await route.fulfill({
          status: 200,
          contentType: "application/json",
          headers: { "X-Workflow-Event-Max-Version": "3" },
          body: JSON.stringify({
            schema_version: "workflow-events/2",
            case_id: caseId,
            items: [created],
            next_cursor: "c1",
            has_more: false,
            history_coverage: "since_enabled",
            step_completeness: "incomplete",
          }),
        });
        return;
      }
      if (requestedVersion !== String(version)) {
        if (!live && cursor === null && version === 1 && requestedVersion === "2") {
          await route.fulfill({ status: 422, json: { detail: "Invalid request." } });
        } else {
          await route.fulfill({ status: 400, json: { error: "unexpected version" } });
        }
        return;
      }
      if (live) {
        await route.fulfill({
          status: 200,
          contentType: "text/event-stream",
          body:
            cursor === "c1"
              ? liveEvents
                  .map(
                    (event) =>
                      `event: workflow.event\nid: ${event.cursor}\ndata: ${JSON.stringify(event)}\n\n`,
                  )
                  .join("")
              : ": heartbeat\n\n",
        });
      } else {
        await route.fulfill({
          status: 200,
          contentType: "application/json",
          body: JSON.stringify({
            schema_version: `workflow-events/${version}`,
            case_id: caseId,
            items: cursor ? [] : [projectedCreated],
            next_cursor: cursor ?? "c1",
            has_more: false,
            history_coverage: "since_enabled",
            step_completeness: "incomplete",
          }),
        });
      }
    });
    await page.goto("/verification/tests/frontend/e2e/durable-events.html");
    const timeline = page.getByRole("list", { name: "Recorded workflow events" });
    await expect(timeline.getByText("Case created", { exact: true })).toBeVisible();
    await expect(timeline.getByText("Policy", { exact: true })).toBeVisible();
    for (const executor of ["Triage", "Policy", "Resolution", "HITL"]) {
      const heading = timeline.getByRole("heading", { name: `${executor} milestone` });
      if (version >= 2) await expect(heading).toBeVisible();
      else await expect(heading).toHaveCount(0);
    }
    if (version >= 2) {
      await expect(
        timeline.getByRole("heading", { name: "Decision authorization denied" }),
      ).toBeVisible();
    } else {
      await expect(
        timeline.getByRole("heading", { name: "Decision authorization denied" }),
      ).toHaveCount(0);
    }
    if (version === 3) {
      await expect(
        timeline.getByRole("heading", { name: "Tool: get payment summary" }),
      ).toBeVisible();
      await expect(
        timeline.getByRole("heading", { name: "Model turn: no tool call" }),
      ).toBeVisible();
    } else {
      await expect(
        timeline.getByRole("heading", { name: "Tool: get payment summary" }),
      ).toHaveCount(0);
      await expect(timeline.getByRole("heading", { name: "Model turn: no tool call" })).toHaveCount(
        0,
      );
    }
    await expect(timeline.getByRole("heading", { name: "Approval", exact: true })).toHaveCount(0);
    await expect(timeline.getByRole("heading", { name: "Review decision recorded" })).toHaveCount(
      0,
    );
    await expect(timeline.getByRole("heading", { name: "Effect status recorded" })).toHaveCount(0);
    await expect
      .poll(() => requests.some((item) => item.path === "replay" && item.cursor === lastCursor))
      .toBe(true);
    await expect
      .poll(() => requests.some((item) => item.path === "stream" && item.cursor === lastCursor))
      .toBe(true);
    expect(requests.every((item) => item.token === "Bearer synthetic-token")).toBe(true);
    expect(requests.every((item) => item.method === "GET")).toBe(true);
    expect(requests[0]).toMatchObject({ path: "replay", cursor: null, version: "2" });
    expect(requests.slice(1).every((item) => item.version === String(version))).toBe(true);
    expect(requests.find((item) => item.path === "stream")?.cursor).toBe("c1");
    await expect(timeline.getByRole("listitem")).toHaveCount(1 + liveEvents.length);
    if (version >= 2) {
      await expect(
        page.getByText(
          /AG-UI observer lifecycle describes this read-only subscription, not workflow execution/,
        ),
      ).toBeVisible();
    } else {
      await expect(
        page.getByText(/AG-UI observer lifecycle describes this read-only subscription/),
      ).toHaveCount(0);
      await expect(
        page.getByText(/v1 projection does not include workflow milestones/),
      ).toBeVisible();
    }
    await expect(page.getByText(/Stage capture is incomplete/)).toBeVisible();
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth),
    ).toBe(true);
    if (version === 3) {
      await page.addScriptTag({ path: require.resolve("axe-core/axe.min.js") });
      expect(await page.evaluate(async () => (await window.axe.run()).violations)).toEqual([]);
    }
  });
}
