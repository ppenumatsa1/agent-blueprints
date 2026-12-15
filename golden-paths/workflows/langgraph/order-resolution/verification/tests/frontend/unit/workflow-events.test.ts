import { afterEach, describe, expect, it, vi } from "vitest";

import {
  HttpWorkflowClient,
  WorkflowEventCursorError,
  WorkflowEventsNotFoundError,
} from "../../../../frontend/src/api";
import { isWorkflowEvent, isWorkflowEventsPage } from "../../../../frontend/src/workflow-events";
import { caseId, otherId } from "./studio-fixtures";

const event = {
  schema_version: "workflow-event/1" as const,
  case_id: caseId,
  event_id: otherId,
  cursor: "cursor-1",
  type: "step.observed" as const,
  recorded_at: "2026-01-01T00:00:01Z",
  data: {
    phase: "start" as const,
    stage: "policy" as const,
    state: "started" as const,
    invocation_id: caseId,
    stage_instance_id: otherId,
    observed_at: "2026-01-01T00:00:00Z",
  },
};
const page = {
  schema_version: "workflow-events/1" as const,
  case_id: caseId,
  items: [event],
  next_cursor: event.cursor,
  has_more: false,
  history_coverage: "since_enabled" as const,
  step_completeness: "incomplete" as const,
};

function versionedPage(id: string, version: 1 | 2 | 3, cursor: string) {
  const item = { ...event, case_id: id, cursor, schema_version: `workflow-event/${version}` };
  return {
    ...page,
    case_id: id,
    schema_version: `workflow-events/${version}`,
    items: [item],
    next_cursor: cursor,
  };
}

function emptyPage(id: string, version: 1 | 2 | 3, cursor: string | null) {
  return { ...versionedPage(id, version, cursor ?? "unused"), items: [], next_cursor: cursor };
}

function stream(...parts: string[]): Response {
  const encoder = new TextEncoder();
  return new Response(
    new ReadableStream<Uint8Array>({
      start(controller) {
        for (const part of parts) controller.enqueue(encoder.encode(part));
        controller.close();
      },
    }),
    { headers: { "Content-Type": "text/event-stream; charset=utf-8" } },
  );
}

afterEach(() => vi.unstubAllGlobals());

describe("authenticated durable workflow events", () => {
  it.each([
    ["legacy", undefined, 2],
    ["explicit v3", 3, 3],
  ] as const)(
    "reads a %s case-scoped page using an opaque cursor and the read token",
    async (_label, explicit, version) => {
      const projected = versionedPage(caseId, version, event.cursor);
      const fetcher = vi.fn().mockResolvedValue(
        new Response(JSON.stringify(projected), {
          headers: { "Content-Type": "application/json" },
        }),
      );
      const tokenFor = vi.fn().mockResolvedValue("synthetic-token");
      vi.stubGlobal("fetch", fetcher);
      const result = await new HttpWorkflowClient(tokenFor).events(caseId, {
        after: "cursor+/=",
        limit: 100,
        ...(explicit === undefined ? {} : { schemaVersion: explicit }),
      });
      expect(result).toEqual(projected);
      expect(tokenFor).toHaveBeenCalledWith("read");
      expect(fetcher.mock.calls[0][0]).toBe(
        `/api/studio/cases/${caseId}/events?schema_version=${version}&after=cursor%2B%2F%3D&limit=100`,
      );
      expect(fetcher.mock.calls[0][1]).toMatchObject({
        headers: { Authorization: "Bearer synthetic-token" },
        credentials: "omit",
        redirect: "error",
        cache: "no-store",
      });
    },
  );

  it("accepts a synthetic backend-shaped page and its matching SSE frame", async () => {
    const producedCase = "70000000-0000-4000-8000-000000000007";
    const producedEvent = {
      schema_version: "workflow-event/1",
      case_id: producedCase,
      event_id: "10000000-0000-4000-8000-000000000001",
      cursor: `we1.${producedCase}.1`,
      type: "case.created",
      recorded_at: "2026-01-01T00:00:00.123456Z",
      data: { status: "created", execution_complete: false },
    };
    const producedPage = {
      schema_version: "workflow-events/1",
      case_id: producedCase,
      items: [producedEvent],
      next_cursor: producedEvent.cursor,
      has_more: true,
      history_coverage: "since_enabled",
      step_completeness: "incomplete",
    };
    const fetcher = vi
      .fn()
      .mockResolvedValueOnce(Response.json(producedPage))
      .mockResolvedValueOnce(
        stream(
          `event: workflow.event\nid: ${producedEvent.cursor}\ndata: ${JSON.stringify(producedEvent)}\n\n`,
        ),
      );
    vi.stubGlobal("fetch", fetcher);
    const client = new HttpWorkflowClient(async () => "synthetic-token");
    expect(await client.events(producedCase, { limit: 1 })).toEqual(producedPage);
    const receive = vi.fn();
    await client.eventStream(producedCase, null, new AbortController().signal, receive);
    expect(receive).toHaveBeenCalledWith(producedEvent);
  });

  it("accepts a synthetic backend-shaped v2 executor page and SSE frame", async () => {
    const producedCase = "80000000-0000-4000-8000-000000000008";
    const producedEvent = {
      schema_version: "workflow-event/2",
      case_id: producedCase,
      event_id: "10000000-0000-4000-8000-000000000001",
      cursor: `we1.${producedCase}.2`,
      type: "executor.observed",
      recorded_at: "2026-01-01T00:00:01.123456Z",
      data: {
        executor_id: "triage",
        phase: "start",
        state: "started",
        invocation_id: "20000000-0000-4000-8000-000000000002",
        executor_instance_id: "30000000-0000-4000-8000-000000000003",
        observed_at: "2026-01-01T00:00:00Z",
        provenance: "executor_callback",
      },
    };
    const producedPage = {
      schema_version: "workflow-events/2",
      case_id: producedCase,
      items: [producedEvent],
      next_cursor: producedEvent.cursor,
      has_more: false,
      history_coverage: "since_enabled",
      step_completeness: "incomplete",
    };
    vi.stubGlobal(
      "fetch",
      vi
        .fn()
        .mockResolvedValueOnce(Response.json(producedPage))
        .mockResolvedValueOnce(
          stream(
            `event: workflow.event\nid: ${producedEvent.cursor}\ndata: ${JSON.stringify(producedEvent)}\n\n`,
          ),
        ),
    );
    const client = new HttpWorkflowClient(async () => "synthetic-token");
    expect(await client.events(producedCase)).toEqual(producedPage);
    const receive = vi.fn();
    await client.eventStream(producedCase, null, new AbortController().signal, receive);
    expect(receive).toHaveBeenCalledWith(producedEvent);
  });

  it("distinguishes v2 executor observations from legacy business stages", () => {
    const executor = {
      ...event,
      schema_version: "workflow-event/2",
      type: "executor.observed",
      data: {
        phase: "start",
        executor_id: "policy",
        state: "started",
        invocation_id: caseId,
        executor_instance_id: otherId,
        observed_at: "2026-01-01T00:00:00Z",
        provenance: "executor_callback",
      },
    };
    const v2 = { ...page, schema_version: "workflow-events/2", items: [executor] };
    expect(isWorkflowEvent(executor)).toBe(true);
    expect(isWorkflowEventsPage(v2)).toBe(true);
    expect(isWorkflowEvent({ ...executor, schema_version: "workflow-event/1" })).toBe(false);
    expect(
      isWorkflowEvent({ ...executor, data: { ...executor.data, executor_id: "invented" } }),
    ).toBe(false);
    expect(
      isWorkflowEvent({ ...executor, data: { ...executor.data, provenance: "native_sdk_event" } }),
    ).toBe(false);
    expect(
      isWorkflowEvent({
        ...event,
        schema_version: "workflow-event/2",
        data: { ...event.data, stage: "triage" },
      }),
    ).toBe(false);
    expect(isWorkflowEventsPage({ ...v2, schema_version: "workflow-events/1" })).toBe(false);
    expect(isWorkflowEventsPage({ ...v2, items: [event] })).toBe(false);
  });

  it("accepts only the privacy-safe v2 decision authorization denial", () => {
    const denied = {
      ...event,
      schema_version: "workflow-event/2",
      type: "decision.denied",
      data: { operation: "decision", reason: "authorization_denied" },
    };
    expect(isWorkflowEvent(denied)).toBe(true);
    expect(
      isWorkflowEventsPage({ ...page, schema_version: "workflow-events/2", items: [denied] }),
    ).toBe(true);
    expect(isWorkflowEvent({ ...denied, schema_version: "workflow-event/1" })).toBe(false);
    expect(isWorkflowEvent({ ...denied, data: { ...denied.data, reason: "rejected" } })).toBe(
      false,
    );
    expect(isWorkflowEvent({ ...denied, data: { ...denied.data, actor: "private" } })).toBe(false);
  });

  it("accepts only privacy-safe v3 tool observations and mixed legacy event projections", () => {
    const tool = {
      ...event,
      schema_version: "workflow-event/3",
      type: "tool.observed",
      data: {
        tool: "get_payment_summary",
        state: "denied",
        correlation_id: caseId,
        reason: "not_authorized",
        policy_digest: "a".repeat(64),
      },
    };
    const legacy = { ...event, schema_version: "workflow-event/3", cursor: "cursor-0" };
    expect(
      isWorkflowEventsPage({ ...page, schema_version: "workflow-events/3", items: [legacy, tool] }),
    ).toBe(true);
    for (const version of ["workflow-event/1", "workflow-event/2"]) {
      expect(isWorkflowEvent({ ...tool, schema_version: version })).toBe(false);
    }
    expect(isWorkflowEvent({ ...tool, data: { ...tool.data, role: "private" } })).toBe(false);
    expect(isWorkflowEvent({ ...tool, data: { ...tool.data, tool: "unknown" } })).toBe(false);
    expect(
      isWorkflowEvent({
        ...tool,
        data: { ...tool.data, correlation_id: "00000000-0000-0000-0000-000000000000" },
      }),
    ).toBe(false);
    expect(
      isWorkflowEvent({ ...tool, data: { ...tool.data, state: "succeeded", reason: "timeout" } }),
    ).toBe(false);
    expect(
      isWorkflowEvent({
        ...tool,
        data: { ...tool.data, state: "no-call", tool: null, reason: null, policy_digest: null },
      }),
    ).toBe(true);
    expect(isWorkflowEvent({ ...tool, data: { ...tool.data, state: "no-call" } })).toBe(false);
    expect(
      isWorkflowEvent({
        ...tool,
        data: { ...tool.data, state: "failed", tool: null, reason: "timeout", policy_digest: null },
      }),
    ).toBe(true);
    expect(
      isWorkflowEvent({
        ...tool,
        data: { ...tool.data, state: "denied", tool: null, policy_digest: null },
      }),
    ).toBe(true);
    expect(
      isWorkflowEvent({
        ...tool,
        data: { ...tool.data, state: "failed", tool: null, reason: null, policy_digest: null },
      }),
    ).toBe(false);
    expect(
      isWorkflowEvent({
        ...tool,
        data: {
          ...tool.data,
          state: "no-call",
          tool: null,
          reason: "timeout",
          policy_digest: null,
        },
      }),
    ).toBe(false);
    expect(isWorkflowEvent({ ...tool, data: { ...tool.data, state: "denied", tool: null } })).toBe(
      false,
    );
  });

  it("accepts a synthetic backend-shaped denial page and SSE frame", async () => {
    const producedCase = "90000000-0000-4000-8000-000000000009";
    const producedEvent = {
      schema_version: "workflow-event/2",
      case_id: producedCase,
      event_id: "10000000-0000-4000-8000-000000000001",
      cursor: `we1.${producedCase}.3`,
      type: "decision.denied",
      recorded_at: "2026-01-01T00:00:02.123456Z",
      data: { operation: "decision", reason: "authorization_denied" },
    };
    const producedPage = {
      schema_version: "workflow-events/2",
      case_id: producedCase,
      items: [producedEvent],
      next_cursor: producedEvent.cursor,
      has_more: false,
      history_coverage: "since_enabled",
      step_completeness: "incomplete",
    };
    vi.stubGlobal(
      "fetch",
      vi
        .fn()
        .mockResolvedValueOnce(Response.json(producedPage))
        .mockResolvedValueOnce(
          stream(
            `event: workflow.event\nid: ${producedEvent.cursor}\ndata: ${JSON.stringify(producedEvent)}\n\n`,
          ),
        ),
    );
    const client = new HttpWorkflowClient(async () => "synthetic-token");
    expect(await client.events(producedCase)).toEqual(producedPage);
    const receive = vi.fn();
    await client.eventStream(producedCase, null, new AbortController().signal, receive);
    expect(receive).toHaveBeenCalledWith(producedEvent);
  });

  it("rejects cross-case, unallowlisted, malformed and non-advancing replay data", async () => {
    expect(isWorkflowEvent({ ...event, case_id: "not-a-uuid" })).toBe(false);
    expect(isWorkflowEvent({ ...event, data: { ...event.data, actor: "private-canary" } })).toBe(
      false,
    );
    expect(isWorkflowEvent({ ...event, data: { ...event.data, stage: ["policy"] } })).toBe(false);
    expect(isWorkflowEvent({ ...event, cursor: "cursor\ninjected" })).toBe(false);
    expect(isWorkflowEventsPage({ ...page, next_cursor: "another" })).toBe(false);
    expect(isWorkflowEventsPage({ ...page, has_more: true, items: [] })).toBe(false);
    const fetcher = vi
      .fn()
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ ...page, case_id: otherId, items: [] }), {
          headers: { "Content-Type": "application/json" },
        }),
      )
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ ...page, items: [], next_cursor: "other" }), {
          headers: { "Content-Type": "application/json" },
        }),
      );
    vi.stubGlobal("fetch", fetcher);
    const client = new HttpWorkflowClient(async () => "synthetic-token");
    await expect(client.events(caseId)).rejects.toBeInstanceOf(WorkflowEventCursorError);
    await expect(client.events(caseId, { after: "cursor-1" })).rejects.toBeInstanceOf(
      WorkflowEventCursorError,
    );
  });

  it("distinguishes an ambiguous absent route and a cursor requiring resynchronization", async () => {
    const fetcher = vi
      .fn()
      .mockResolvedValueOnce(new Response("", { status: 404 }))
      .mockResolvedValueOnce(new Response("", { status: 422 }));
    vi.stubGlobal("fetch", fetcher);
    const client = new HttpWorkflowClient(async () => "synthetic-token");
    await expect(client.events(caseId)).rejects.toBeInstanceOf(WorkflowEventsNotFoundError);
    await expect(client.events(caseId, { after: "stale" })).rejects.toBeInstanceOf(
      WorkflowEventCursorError,
    );
  });

  it("keeps a negotiated v2 history and stream on a legacy server", async () => {
    const firstEvent = { ...event, schema_version: "workflow-event/2", cursor: "cursor-1" };
    const secondEvent = {
      ...firstEvent,
      event_id: "10000000-0000-4000-8000-000000000001",
      cursor: "cursor-2",
    };
    const liveEvent = {
      ...firstEvent,
      event_id: "20000000-0000-4000-8000-000000000002",
      cursor: "cursor-3",
    };
    const firstPage = {
      ...page,
      schema_version: "workflow-events/2",
      items: [firstEvent],
      has_more: true,
    };
    const secondPage = {
      ...page,
      schema_version: "workflow-events/2",
      items: [secondEvent],
      next_cursor: secondEvent.cursor,
    };
    const fetcher = vi.fn(async (url: string, _options: RequestInit) => {
      const request = new URL(url, "https://example.test");
      if (request.searchParams.get("schema_version") !== "2") {
        return Response.json({ detail: "Invalid request." }, { status: 422 });
      }
      if (request.pathname.endsWith("/stream")) {
        return stream(
          `event: workflow.event\nid: ${liveEvent.cursor}\ndata: ${JSON.stringify(liveEvent)}\n\n`,
        );
      }
      if (request.searchParams.get("after") === liveEvent.cursor) {
        return Response.json(emptyPage(caseId, 2, liveEvent.cursor));
      }
      return Response.json(request.searchParams.has("after") ? secondPage : firstPage);
    });
    vi.stubGlobal("fetch", fetcher);
    const tokenFor = vi.fn().mockResolvedValue("synthetic-token");
    const client = new HttpWorkflowClient(tokenFor);
    expect(await client.events(caseId)).toEqual(firstPage);
    expect(await client.events(caseId, { after: firstEvent.cursor })).toEqual(secondPage);
    const receive = vi.fn();
    await client.eventStream(caseId, secondEvent.cursor, new AbortController().signal, receive);
    expect(receive).toHaveBeenCalledWith(liveEvent);
    expect(await client.events(caseId, { after: liveEvent.cursor })).toEqual(
      emptyPage(caseId, 2, liveEvent.cursor),
    );
    expect(fetcher.mock.calls.map(([url]) => url)).toEqual([
      `/api/studio/cases/${caseId}/events?schema_version=2`,
      `/api/studio/cases/${caseId}/events?schema_version=2&after=cursor-1`,
      `/api/studio/cases/${caseId}/events/stream?schema_version=2`,
      `/api/studio/cases/${caseId}/events?schema_version=2&after=cursor-3`,
    ]);
    expect(tokenFor).toHaveBeenCalledTimes(4);
    expect(
      fetcher.mock.calls.every(
        ([, options]) =>
          new Headers(options.headers).get("Authorization") === "Bearer synthetic-token",
      ),
    ).toBe(true);
  });

  it("upgrades the initial replay only when a successful response advertises v3", async () => {
    const v2 = {
      ...page,
      schema_version: "workflow-events/2",
      items: [{ ...event, schema_version: "workflow-event/2" }],
    };
    const v3 = {
      ...page,
      schema_version: "workflow-events/3",
      items: [{ ...event, schema_version: "workflow-event/3" }],
    };
    const live = { ...event, schema_version: "workflow-event/3", cursor: "cursor-2" };
    const fetcher = vi
      .fn()
      .mockResolvedValueOnce(
        Response.json(v2, { headers: { "X-Workflow-Event-Max-Version": "3" } }),
      )
      .mockResolvedValueOnce(Response.json(v3))
      .mockResolvedValueOnce(Response.json(emptyPage(caseId, 3, event.cursor)))
      .mockResolvedValueOnce(
        stream(`event: workflow.event\nid: ${live.cursor}\ndata: ${JSON.stringify(live)}\n\n`),
      );
    vi.stubGlobal("fetch", fetcher);
    const client = new HttpWorkflowClient(async () => "synthetic-token");
    expect(await client.events(caseId, { limit: 10 })).toEqual(v3);
    expect(await client.events(caseId, { after: event.cursor })).toEqual(
      emptyPage(caseId, 3, event.cursor),
    );
    const receive = vi.fn();
    await client.eventStream(caseId, event.cursor, new AbortController().signal, receive);
    expect(receive).toHaveBeenCalledWith(live);
    expect(fetcher.mock.calls.map(([url]) => url)).toEqual([
      `/api/studio/cases/${caseId}/events?schema_version=2&limit=10`,
      `/api/studio/cases/${caseId}/events?schema_version=3&limit=10`,
      `/api/studio/cases/${caseId}/events?schema_version=3&after=cursor-1`,
      `/api/studio/cases/${caseId}/events/stream?schema_version=3`,
    ]);
  });

  it("rejects a server that advertises v3 but returns a lower version on upgrade", async () => {
    const v2 = {
      ...page,
      schema_version: "workflow-events/2",
      items: [{ ...event, schema_version: "workflow-event/2" }],
    };
    const fetcher = vi
      .fn()
      .mockResolvedValueOnce(
        Response.json(v2, { headers: { "X-Workflow-Event-Max-Version": "3" } }),
      )
      .mockResolvedValueOnce(Response.json(v2));
    vi.stubGlobal("fetch", fetcher);
    await expect(
      new HttpWorkflowClient(async () => "synthetic-token").events(caseId),
    ).rejects.toBeInstanceOf(WorkflowEventCursorError);
    expect(fetcher).toHaveBeenCalledTimes(2);
  });

  it("does not negotiate from an unrelated 422", async () => {
    for (const body of [
      { detail: [{ type: "less_than_equal", loc: ["query", "limit"], ctx: { le: 1 } }] },
      { detail: [{ type: "less_than_equal", loc: ["query", "schema_version"], ctx: { le: 2 } }] },
      {
        detail: [
          { type: "less_than_equal", loc: ["query", "schema_version"], ctx: { le: 1 } },
          { type: "missing", loc: ["query", "other"] },
        ],
      },
    ]) {
      const fetcher = vi.fn().mockResolvedValue(Response.json(body, { status: 422 }));
      vi.stubGlobal("fetch", fetcher);
      await expect(
        new HttpWorkflowClient(async () => "synthetic-token").events(caseId),
      ).rejects.toBeInstanceOf(WorkflowEventCursorError);
      expect(fetcher).toHaveBeenCalledOnce();
    }

    const v2 = {
      ...page,
      schema_version: "workflow-events/2",
      items: [{ ...event, schema_version: "workflow-event/2" }],
    };
    const fetcher = vi
      .fn()
      .mockResolvedValueOnce(
        Response.json(v2, { headers: { "X-Workflow-Event-Max-Version": "3" } }),
      )
      .mockResolvedValueOnce(Response.json({ detail: "Invalid request." }, { status: 422 }));
    vi.stubGlobal("fetch", fetcher);
    await expect(
      new HttpWorkflowClient(async () => "synthetic-token").events(caseId),
    ).rejects.toBeInstanceOf(WorkflowEventCursorError);
    expect(fetcher).toHaveBeenCalledTimes(2);
  });

  it("continues on v1 when a sanitized v2 rejection is followed by a valid legacy baseline", async () => {
    const live = { ...event, cursor: "cursor-2" };
    const fetcher = vi
      .fn()
      .mockResolvedValueOnce(Response.json({ detail: "Invalid request." }, { status: 422 }))
      .mockResolvedValueOnce(Response.json(page))
      .mockResolvedValueOnce(Response.json(emptyPage(caseId, 1, event.cursor)))
      .mockResolvedValueOnce(
        stream(`event: workflow.event\nid: ${live.cursor}\ndata: ${JSON.stringify(live)}\n\n`),
      );
    vi.stubGlobal("fetch", fetcher);
    const client = new HttpWorkflowClient(async () => "synthetic-token");
    expect(await client.events(caseId)).toEqual(page);
    expect(await client.events(caseId, { after: event.cursor })).toEqual(
      emptyPage(caseId, 1, event.cursor),
    );
    const receive = vi.fn();
    await client.eventStream(caseId, event.cursor, new AbortController().signal, receive);
    expect(receive).toHaveBeenCalledWith(live);
    expect(fetcher.mock.calls.map(([url]) => url)).toEqual([
      `/api/studio/cases/${caseId}/events?schema_version=2`,
      `/api/studio/cases/${caseId}/events?schema_version=1`,
      `/api/studio/cases/${caseId}/events?schema_version=1&after=cursor-1`,
      `/api/studio/cases/${caseId}/events/stream?schema_version=1`,
    ]);
  });

  it("does not accept an invalid or contradictory v1 baseline after a sanitized probe rejection", async () => {
    for (const fallback of [
      Response.json({ detail: "Invalid request." }, { status: 422 }),
      Response.json(page, { headers: { "X-Workflow-Event-Max-Version": "2" } }),
    ]) {
      const fetcher = vi
        .fn()
        .mockResolvedValueOnce(Response.json({ detail: "Invalid request." }, { status: 422 }))
        .mockResolvedValueOnce(fallback);
      vi.stubGlobal("fetch", fetcher);
      await expect(
        new HttpWorkflowClient(async () => "synthetic-token").events(caseId),
      ).rejects.toBeInstanceOf(WorkflowEventCursorError);
      expect(fetcher).toHaveBeenCalledTimes(2);
    }

    const fetcher = vi
      .fn()
      .mockResolvedValue(Response.json({ detail: "Invalid request." }, { status: 422 }));
    vi.stubGlobal("fetch", fetcher);
    const client = new HttpWorkflowClient(async () => "synthetic-token");
    await expect(client.events(caseId, { after: "external-cursor" })).rejects.toBeInstanceOf(
      WorkflowEventCursorError,
    );
    await expect(client.events(caseId, { schemaVersion: 2 })).rejects.toBeInstanceOf(
      WorkflowEventCursorError,
    );
    expect(fetcher).toHaveBeenCalledTimes(2);
  });

  it("negotiates v1 only when the server explicitly reports v1 as its maximum", async () => {
    const live = { ...event, cursor: "cursor-2" };
    const fetcher = vi
      .fn()
      .mockResolvedValueOnce(
        Response.json(
          {
            detail: [{ type: "less_than_equal", loc: ["query", "schema_version"], ctx: { le: 1 } }],
          },
          { status: 422 },
        ),
      )
      .mockResolvedValueOnce(Response.json(page))
      .mockResolvedValueOnce(Response.json(emptyPage(caseId, 1, event.cursor)))
      .mockResolvedValueOnce(
        stream(`event: workflow.event\nid: ${live.cursor}\ndata: ${JSON.stringify(live)}\n\n`),
      );
    vi.stubGlobal("fetch", fetcher);
    const client = new HttpWorkflowClient(async () => "synthetic-token");
    expect(await client.events(caseId)).toEqual(page);
    expect(await client.events(caseId, { after: event.cursor })).toEqual(
      emptyPage(caseId, 1, event.cursor),
    );
    const receive = vi.fn();
    await client.eventStream(caseId, event.cursor, new AbortController().signal, receive);
    expect(receive).toHaveBeenCalledWith(live);
    expect(fetcher.mock.calls.map(([url]) => url)).toEqual([
      `/api/studio/cases/${caseId}/events?schema_version=2`,
      `/api/studio/cases/${caseId}/events?schema_version=1`,
      `/api/studio/cases/${caseId}/events?schema_version=1&after=cursor-1`,
      `/api/studio/cases/${caseId}/events/stream?schema_version=1`,
    ]);
  });

  it.each([1, 2, 3] as const)(
    "uses negotiated v%s for a stream after an empty history",
    async (maximum) => {
      const fetcher = vi.fn(async (url: string) => {
        const request = new URL(url, "https://example.test");
        const version = Number(request.searchParams.get("schema_version")) as 1 | 2 | 3;
        if (request.pathname.endsWith("/stream")) return stream(": heartbeat\n\n");
        if (version > maximum) {
          return Response.json(
            {
              detail: [
                { type: "less_than_equal", loc: ["query", "schema_version"], ctx: { le: maximum } },
              ],
            },
            { status: 422 },
          );
        }
        return Response.json(emptyPage(caseId, version, null), {
          headers: maximum === 3 && version === 2 ? { "X-Workflow-Event-Max-Version": "3" } : {},
        });
      });
      vi.stubGlobal("fetch", fetcher);
      const client = new HttpWorkflowClient(async () => "synthetic-token");
      expect(await client.events(caseId)).toEqual(emptyPage(caseId, maximum, null));
      await client.eventStream(caseId, null, new AbortController().signal, vi.fn());
      expect(fetcher.mock.calls.at(-1)?.[0]).toBe(
        `/api/studio/cases/${caseId}/events/stream?schema_version=${maximum}`,
      );
    },
  );

  it("isolates concurrent cases and clients even when opaque cursor strings collide", async () => {
    const fetcher = vi.fn(async (url: string, options: RequestInit) => {
      const request = new URL(url, "https://example.test");
      const id = request.pathname.split("/")[4];
      const token = new Headers(options.headers).get("Authorization");
      const maximum = token === "Bearer client-b" ? 1 : id === caseId ? 2 : 3;
      const version = Number(request.searchParams.get("schema_version")) as 1 | 2 | 3;
      if (version > maximum) {
        return Response.json(
          {
            detail: [
              { type: "less_than_equal", loc: ["query", "schema_version"], ctx: { le: maximum } },
            ],
          },
          { status: 422 },
        );
      }
      if (request.pathname.endsWith("/stream")) return stream(": heartbeat\n\n");
      const after = request.searchParams.get("after");
      if (after !== null) return Response.json(emptyPage(id, version, after));
      return Response.json(versionedPage(id, version, "shared-cursor"), {
        headers: maximum === 3 ? { "X-Workflow-Event-Max-Version": "3" } : {},
      });
    });
    vi.stubGlobal("fetch", fetcher);
    const first = new HttpWorkflowClient(async () => "client-a");
    const second = new HttpWorkflowClient(async () => "client-b");
    const pages = await Promise.all([
      first.events(caseId),
      first.events(otherId),
      second.events(caseId),
    ]);
    expect(pages.map((value) => value.schema_version)).toEqual([
      "workflow-events/2",
      "workflow-events/3",
      "workflow-events/1",
    ]);
    await Promise.all([
      first.events(caseId, { after: "shared-cursor" }),
      first.events(otherId, { after: "shared-cursor" }),
      second.events(caseId, { after: "shared-cursor" }),
      first.eventStream(caseId, "shared-cursor", new AbortController().signal, vi.fn()),
      first.eventStream(otherId, "shared-cursor", new AbortController().signal, vi.fn()),
      second.eventStream(caseId, "shared-cursor", new AbortController().signal, vi.fn()),
    ]);
    const continuations = fetcher.mock.calls.filter(
      ([url]) => url.includes("after=") || url.includes("/stream"),
    );
    expect(continuations).toHaveLength(6);
    for (const [url, options] of continuations) {
      const request = new URL(url, "https://example.test");
      const token = new Headers(options.headers).get("Authorization");
      const expected =
        token === "Bearer client-b" ? "1" : request.pathname.includes(caseId) ? "2" : "3";
      expect(request.searchParams.get("schema_version")).toBe(expected);
    }
  });

  it("rejects known incompatible and ambiguous cursors without mixing concurrent projections", async () => {
    let v2Requests = 0;
    let finishOlder!: (response: Response) => void;
    let notifyStarted!: () => void;
    const olderStarted = new Promise<void>((resolve) => {
      notifyStarted = resolve;
    });
    const fetcher = vi.fn(async (url: string) => {
      const request = new URL(url, "https://example.test");
      const version = Number(request.searchParams.get("schema_version")) as 1 | 2 | 3;
      if (request.pathname.endsWith("/stream")) return stream(": heartbeat\n\n");
      const after = request.searchParams.get("after");
      if (after === null && version === 2 && ++v2Requests === 2) {
        notifyStarted();
        return new Promise<Response>((resolve) => {
          finishOlder = resolve;
        });
      }
      return Response.json(
        after === null
          ? versionedPage(caseId, version, "shared-cursor")
          : emptyPage(caseId, version, after),
      );
    });
    vi.stubGlobal("fetch", fetcher);
    const client = new HttpWorkflowClient(async () => "synthetic-token");
    await client.events(caseId, { schemaVersion: 2 });
    await expect(
      client.events(caseId, { after: "shared-cursor", schemaVersion: 3 }),
    ).rejects.toBeInstanceOf(WorkflowEventCursorError);
    await expect(
      client.eventStream(
        caseId,
        "shared-cursor",
        new AbortController().signal,
        vi.fn(),
        undefined,
        3,
      ),
    ).rejects.toBeInstanceOf(WorkflowEventCursorError);
    expect(fetcher).toHaveBeenCalledOnce();

    const older = client.events(caseId, { schemaVersion: 2 });
    await olderStarted;
    await client.events(caseId, { schemaVersion: 3 });
    finishOlder(Response.json(versionedPage(caseId, 2, "shared-cursor")));
    await older;
    await expect(client.events(caseId, { after: "shared-cursor" })).rejects.toBeInstanceOf(
      WorkflowEventCursorError,
    );
    await expect(
      client.eventStream(caseId, "shared-cursor", new AbortController().signal, vi.fn()),
    ).rejects.toBeInstanceOf(WorkflowEventCursorError);
    await expect(
      client.eventStream(caseId, null, new AbortController().signal, vi.fn()),
    ).rejects.toBeInstanceOf(WorkflowEventCursorError);
    expect(fetcher).toHaveBeenCalledTimes(3);
    await Promise.all([
      client.events(caseId, { after: "shared-cursor", schemaVersion: 2 }),
      client.events(caseId, { after: "shared-cursor", schemaVersion: 3 }),
      client.eventStream(
        caseId,
        "shared-cursor",
        new AbortController().signal,
        vi.fn(),
        undefined,
        2,
      ),
      client.eventStream(
        caseId,
        "shared-cursor",
        new AbortController().signal,
        vi.fn(),
        undefined,
        3,
      ),
    ]);
    expect(
      fetcher.mock.calls
        .slice(3)
        .map(([url]) => new URL(url, "https://example.test").searchParams.get("schema_version")),
    ).toEqual(["2", "3", "2", "3"]);
  });

  it.each(["page", "stream"] as const)(
    "does not relabel an unknown cursor when a concurrent %s request discovers another version",
    async (kind) => {
      let finish!: (response: Response) => void;
      let notifyStarted!: () => void;
      const started = new Promise<void>((resolve) => {
        notifyStarted = resolve;
      });
      const fetcher = vi.fn(async (url: string) => {
        const request = new URL(url, "https://example.test");
        const version = Number(request.searchParams.get("schema_version")) as 2 | 3;
        const after = request.searchParams.get("after");
        if (
          version === 2 &&
          (kind === "page" ? after !== null : request.pathname.endsWith("/stream"))
        ) {
          notifyStarted();
          return new Promise<Response>((resolve) => {
            finish = resolve;
          });
        }
        return Response.json(
          after === null
            ? versionedPage(caseId, version, "shared-cursor")
            : emptyPage(caseId, version, after),
        );
      });
      vi.stubGlobal("fetch", fetcher);
      const client = new HttpWorkflowClient(async () => "synthetic-token");
      const connected = vi.fn();
      const operation =
        kind === "page"
          ? client.events(caseId, { after: "shared-cursor" })
          : client.eventStream(
              caseId,
              "shared-cursor",
              new AbortController().signal,
              vi.fn(),
              connected,
            );
      const rejected = expect(operation).rejects.toBeInstanceOf(WorkflowEventCursorError);
      await started;
      await client.events(caseId, { schemaVersion: 3 });
      finish(
        kind === "page"
          ? Response.json(emptyPage(caseId, 2, "shared-cursor"))
          : stream(": heartbeat\n\n"),
      );
      await rejected;
      expect(connected).not.toHaveBeenCalled();
      expect(await client.events(caseId, { after: "shared-cursor" })).toEqual(
        emptyPage(caseId, 3, "shared-cursor"),
      );
    },
  );

  it("does not guess a cursor version after older bindings have been evicted", async () => {
    let offset = 0;
    const fetcher = vi.fn(async (url: string) => {
      const request = new URL(url, "https://example.test");
      const version = Number(request.searchParams.get("schema_version")) as 2 | 3;
      const after = request.searchParams.get("after");
      if (version === 3) {
        return Response.json(
          after === null ? versionedPage(caseId, 3, "cursor-0") : emptyPage(caseId, 3, after),
        );
      }
      const items = Array.from({ length: 100 }, (_, index) => {
        const position = offset + index;
        return {
          ...event,
          schema_version: "workflow-event/2",
          cursor: `cursor-${position}`,
          event_id: `10000000-0000-4000-8000-${(position + 1).toString(16).padStart(12, "0")}`,
        };
      });
      offset += items.length;
      return Response.json({
        ...page,
        schema_version: "workflow-events/2",
        items,
        next_cursor: items.at(-1)!.cursor,
        has_more: true,
      });
    });
    vi.stubGlobal("fetch", fetcher);
    const client = new HttpWorkflowClient(async () => "synthetic-token");
    let after: string | undefined;
    for (let index = 0; index < 51; index++) {
      const result = await client.events(caseId, { after, schemaVersion: 2 });
      after = result.next_cursor ?? undefined;
    }
    await client.events(caseId, { schemaVersion: 3 });
    await expect(client.events(caseId, { after: "cursor-0" })).rejects.toBeInstanceOf(
      WorkflowEventCursorError,
    );
    await expect(
      client.eventStream(caseId, "cursor-0", new AbortController().signal, vi.fn()),
    ).rejects.toBeInstanceOf(WorkflowEventCursorError);
    expect(await client.events(caseId, { after: "cursor-0", schemaVersion: 3 })).toEqual(
      emptyPage(caseId, 3, "cursor-0"),
    );
  });

  it.each([1, 3] as const)(
    "retains explicit v%s for an external cursor echoed by an empty page",
    async (version) => {
      const fetcher = vi
        .fn()
        .mockResolvedValueOnce(Response.json(emptyPage(caseId, version, "external-cursor")))
        .mockResolvedValueOnce(stream(": heartbeat\n\n"));
      vi.stubGlobal("fetch", fetcher);
      const client = new HttpWorkflowClient(async () => "synthetic-token");
      await client.events(caseId, { after: "external-cursor", schemaVersion: version });
      await client.eventStream(caseId, "external-cursor", new AbortController().signal, vi.fn());
      expect(fetcher.mock.calls.at(-1)?.[0]).toBe(
        `/api/studio/cases/${caseId}/events/stream?schema_version=${version}`,
      );
    },
  );

  it("retains a confirmed heartbeat-only stream's external cursor version", async () => {
    const fetcher = vi
      .fn()
      .mockResolvedValueOnce(stream(": heartbeat\n\n"))
      .mockResolvedValueOnce(Response.json(emptyPage(caseId, 3, "external-cursor")))
      .mockResolvedValueOnce(stream(": heartbeat\n\n"));
    vi.stubGlobal("fetch", fetcher);
    const client = new HttpWorkflowClient(async () => "synthetic-token");
    await client.eventStream(
      caseId,
      "external-cursor",
      new AbortController().signal,
      vi.fn(),
      undefined,
      3,
    );
    expect(await client.events(caseId, { after: "external-cursor" })).toEqual(
      emptyPage(caseId, 3, "external-cursor"),
    );
    await client.eventStream(caseId, "external-cursor", new AbortController().signal, vi.fn());
    await expect(
      client.eventStream(
        caseId,
        "external-cursor",
        new AbortController().signal,
        vi.fn(),
        undefined,
        2,
      ),
    ).rejects.toBeInstanceOf(WorkflowEventCursorError);
    expect(fetcher.mock.calls.map(([url]) => url)).toEqual([
      `/api/studio/cases/${caseId}/events/stream?schema_version=3`,
      `/api/studio/cases/${caseId}/events?schema_version=3&after=external-cursor`,
      `/api/studio/cases/${caseId}/events/stream?schema_version=3`,
    ]);
  });

  it("does not retain an external cursor when its heartbeat confirmation is aborted", async () => {
    const fetcher = vi
      .fn()
      .mockResolvedValueOnce(stream(": heartbeat\n\n"))
      .mockResolvedValueOnce(Response.json(emptyPage(caseId, 2, "external-cursor")));
    vi.stubGlobal("fetch", fetcher);
    const client = new HttpWorkflowClient(async () => "synthetic-token");
    const controller = new AbortController();
    await client.eventStream(
      caseId,
      "external-cursor",
      controller.signal,
      vi.fn(),
      () => controller.abort(),
      3,
    );
    expect(await client.events(caseId, { after: "external-cursor" })).toEqual(
      emptyPage(caseId, 2, "external-cursor"),
    );
  });

  it("rejects pages and stream events that change the cursor's projection version", async () => {
    const wrongEvent = versionedPage(caseId, 3, "next-cursor").items[0];
    const fetcher = vi
      .fn()
      .mockResolvedValueOnce(Response.json(versionedPage(caseId, 2, "shared-cursor")))
      .mockResolvedValueOnce(Response.json(emptyPage(caseId, 3, "shared-cursor")))
      .mockResolvedValueOnce(
        stream(
          `event: workflow.event\nid: ${wrongEvent.cursor}\ndata: ${JSON.stringify(wrongEvent)}\n\n`,
        ),
      );
    vi.stubGlobal("fetch", fetcher);
    const client = new HttpWorkflowClient(async () => "synthetic-token");
    await client.events(caseId);
    await expect(client.events(caseId, { after: "shared-cursor" })).rejects.toBeInstanceOf(
      WorkflowEventCursorError,
    );
    const receive = vi.fn();
    const connected = vi.fn();
    await expect(
      client.eventStream(caseId, "shared-cursor", new AbortController().signal, receive, connected),
    ).rejects.toBeInstanceOf(WorkflowEventCursorError);
    expect(receive).not.toHaveBeenCalled();
    expect(connected).not.toHaveBeenCalled();

    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(Response.json(versionedPage(caseId, 3, "shared-cursor"))),
    );
    await expect(
      new HttpWorkflowClient(async () => "synthetic-token").events(caseId, { schemaVersion: 2 }),
    ).rejects.toBeInstanceOf(WorkflowEventCursorError);
  });

  it("does not cache an aborted late probe or start its advertised upgrade", async () => {
    let finish!: (response: Response) => void;
    let notifyStarted!: () => void;
    const started = new Promise<void>((resolve) => {
      notifyStarted = resolve;
    });
    const fetcher = vi.fn(async (url: string) => {
      const request = new URL(url, "https://example.test");
      const version = Number(request.searchParams.get("schema_version")) as 1 | 2 | 3;
      const after = request.searchParams.get("after");
      if (version === 2 && after === null) {
        notifyStarted();
        return new Promise<Response>((resolve) => {
          finish = resolve;
        });
      }
      return Response.json(
        after === null
          ? versionedPage(caseId, version, "shared-cursor")
          : emptyPage(caseId, version, after),
      );
    });
    vi.stubGlobal("fetch", fetcher);
    const client = new HttpWorkflowClient(async () => "synthetic-token");
    const controller = new AbortController();
    const stale = client.events(caseId, { signal: controller.signal });
    const cancelled = expect(stale).rejects.toThrow("cancelled");
    await started;
    controller.abort();
    await client.events(caseId, { schemaVersion: 3 });
    finish(
      Response.json(versionedPage(caseId, 2, "shared-cursor"), {
        headers: { "X-Workflow-Event-Max-Version": "3" },
      }),
    );
    await cancelled;
    expect(fetcher).toHaveBeenCalledTimes(2);
    expect(await client.events(caseId, { after: "shared-cursor" })).toEqual(
      emptyPage(caseId, 3, "shared-cursor"),
    );
  });

  it("does not retain a provisional version from a failed upgrade", async () => {
    const fetcher = vi
      .fn()
      .mockResolvedValueOnce(Response.json(versionedPage(caseId, 1, "shared-cursor")))
      .mockResolvedValueOnce(
        Response.json(versionedPage(caseId, 2, "shared-cursor"), {
          headers: { "X-Workflow-Event-Max-Version": "3" },
        }),
      )
      .mockResolvedValueOnce(Response.json(versionedPage(caseId, 2, "shared-cursor")))
      .mockResolvedValueOnce(stream(": heartbeat\n\n"));
    vi.stubGlobal("fetch", fetcher);
    const client = new HttpWorkflowClient(async () => "synthetic-token");
    await client.events(caseId, { schemaVersion: 1 });
    await expect(client.events(caseId)).rejects.toBeInstanceOf(WorkflowEventCursorError);
    await client.eventStream(caseId, null, new AbortController().signal, vi.fn());
    expect(fetcher.mock.calls.at(-1)?.[0]).toBe(
      `/api/studio/cases/${caseId}/events/stream?schema_version=1`,
    );
  });

  it("still obtains read tokens and propagates authorization failures on continuation", async () => {
    const fetcher = vi
      .fn()
      .mockResolvedValueOnce(Response.json(versionedPage(caseId, 2, "shared-cursor")))
      .mockResolvedValueOnce(new Response("", { status: 403 }))
      .mockResolvedValueOnce(new Response("", { status: 401 }));
    vi.stubGlobal("fetch", fetcher);
    const tokenFor = vi.fn().mockResolvedValue("synthetic-token");
    const client = new HttpWorkflowClient(tokenFor);
    await client.events(caseId);
    await expect(client.events(caseId, { after: "shared-cursor" })).rejects.toMatchObject({
      authorizationFailure: true,
    });
    await expect(
      client.eventStream(caseId, "shared-cursor", new AbortController().signal, vi.fn()),
    ).rejects.toMatchObject({ authorizationFailure: true });
    expect(tokenFor.mock.calls).toEqual([["read"], ["read"], ["read"]]);
    expect(fetcher.mock.calls.map(([url]) => url)).toEqual([
      `/api/studio/cases/${caseId}/events?schema_version=2`,
      `/api/studio/cases/${caseId}/events?schema_version=2&after=shared-cursor`,
      `/api/studio/cases/${caseId}/events/stream?schema_version=2`,
    ]);
  });

  it.each([
    ["legacy", undefined, 2],
    ["explicit v3", 3, 3],
  ] as const)(
    "consumes fragmented %s SSE events with bearer authentication and the last processed cursor",
    async (_label, explicit, version) => {
      const projected = { ...event, schema_version: `workflow-event/${version}` };
      const serialized = JSON.stringify(projected);
      const fetcher = vi
        .fn()
        .mockResolvedValue(
          stream(
            ": heartbeat\r\n\r\nevent: workflow.ev",
            `ent\r\nid: ${event.cursor}\r\ndata: ${serialized.slice(0, 40)}`,
            `${serialized.slice(40)}\r\n\r\n`,
          ),
        );
      vi.stubGlobal("fetch", fetcher);
      const receive = vi.fn();
      const connected = vi.fn();
      await new HttpWorkflowClient(async () => "synthetic-token").eventStream(
        caseId,
        "previous-cursor",
        new AbortController().signal,
        receive,
        connected,
        explicit,
      );
      expect(receive).toHaveBeenCalledOnce();
      expect(receive).toHaveBeenCalledWith(projected);
      expect(connected).toHaveBeenCalledOnce();
      expect(fetcher.mock.calls[0][0]).toBe(
        `/api/studio/cases/${caseId}/events/stream?schema_version=${version}`,
      );
      expect(fetcher.mock.calls[0][1]).toMatchObject({
        headers: {
          Authorization: "Bearer synthetic-token",
          Accept: "text/event-stream",
          "Last-Event-ID": "previous-cursor",
        },
        credentials: "omit",
        redirect: "error",
        cache: "no-store",
      });
    },
  );

  it("confirms an authenticated event-only SSE connection before delivering its first event", async () => {
    vi.stubGlobal(
      "fetch",
      vi
        .fn()
        .mockResolvedValue(
          stream(`event: workflow.event\nid: ${event.cursor}\ndata: ${JSON.stringify(event)}\n\n`),
        ),
    );
    const calls: string[] = [];
    await new HttpWorkflowClient(async () => "synthetic-token").eventStream(
      caseId,
      null,
      new AbortController().signal,
      () => {
        calls.push("event");
      },
      () => {
        calls.push("connected");
      },
      1,
    );
    expect(calls).toEqual(["connected", "event"]);
  });

  it("stops processing a buffered SSE frame when connection confirmation aborts", async () => {
    const frame = `event: workflow.event\nid: ${event.cursor}\ndata: ${JSON.stringify(event)}\n\n`;
    const fetcher = vi
      .fn()
      .mockResolvedValueOnce(stream(frame, frame))
      .mockResolvedValueOnce(stream(": heartbeat\n\n"));
    vi.stubGlobal("fetch", fetcher);
    const controller = new AbortController();
    const receive = vi.fn();
    const client = new HttpWorkflowClient(async () => "synthetic-token");
    await client.eventStream(caseId, null, controller.signal, receive, () => controller.abort(), 1);
    expect(receive).not.toHaveBeenCalled();
    await client.eventStream(caseId, null, new AbortController().signal, vi.fn());
    expect(fetcher.mock.calls[1][0]).toBe(
      `/api/studio/cases/${caseId}/events/stream?schema_version=2`,
    );
  });

  it("stops processing buffered SSE frames when an event consumer aborts", async () => {
    const frame = `event: workflow.event\nid: ${event.cursor}\ndata: ${JSON.stringify(event)}\n\n`;
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(stream(frame + frame + "x".repeat(65_537))));
    const controller = new AbortController();
    const receive = vi.fn(() => controller.abort());
    await new HttpWorkflowClient(async () => "synthetic-token").eventStream(
      caseId,
      null,
      controller.signal,
      receive,
      undefined,
      1,
    );
    expect(receive).toHaveBeenCalledOnce();
  });

  it.each([
    ["different cursor", `event: workflow.event\nid: other\ndata: ${JSON.stringify(event)}\n\n`],
    [
      "different case",
      `event: workflow.event\nid: ${event.cursor}\ndata: ${JSON.stringify({ ...event, case_id: otherId })}\n\n`,
    ],
    [
      "private data",
      `event: workflow.event\nid: ${event.cursor}\ndata: ${JSON.stringify({ ...event, data: { ...event.data, payload: "private" } })}\n\n`,
    ],
  ])("resynchronizes instead of processing %s", async (_label, body) => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(stream(body)));
    const receive = vi.fn();
    const connected = vi.fn();
    await expect(
      new HttpWorkflowClient(async () => "synthetic-token").eventStream(
        caseId,
        null,
        new AbortController().signal,
        receive,
        connected,
        1,
      ),
    ).rejects.toBeInstanceOf(WorkflowEventCursorError);
    expect(receive).not.toHaveBeenCalled();
    expect(connected).not.toHaveBeenCalled();
  });

  it("treats unavailable as revoked access and retry as transient", async () => {
    const fetcher = vi
      .fn()
      .mockResolvedValueOnce(stream("event: unavailable\ndata: {}\n\n"))
      .mockResolvedValueOnce(stream("event: retry\ndata: {}\n\n"));
    vi.stubGlobal("fetch", fetcher);
    const client = new HttpWorkflowClient(async () => "synthetic-token");
    await expect(
      client.eventStream(caseId, null, new AbortController().signal, vi.fn()),
    ).rejects.toMatchObject({ authorizationFailure: true });
    await expect(
      client.eventStream(caseId, null, new AbortController().signal, vi.fn()),
    ).rejects.toMatchObject({ authorizationFailure: false });
  });
});
