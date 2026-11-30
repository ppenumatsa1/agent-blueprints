import { afterEach, describe, expect, it, vi } from "vitest";

import { HttpWorkflowClient, WorkflowEventCursorError, WorkflowEventsNotFoundError } from "../api";
import { isWorkflowEvent, isWorkflowEventsPage } from "../workflow-events";
import { caseId, otherId } from "./studio-fixtures";

const event = {
  schema_version: "workflow-event/1" as const,
  case_id: caseId,
  event_id: otherId,
  cursor: "cursor-1",
  type: "step.observed" as const,
  recorded_at: "2026-01-01T00:00:01Z",
  data: {
    phase: "start" as const, stage: "policy" as const, state: "started" as const,
    invocation_id: caseId, stage_instance_id: otherId, observed_at: "2026-01-01T00:00:00Z",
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

function stream(...parts: string[]): Response {
  const encoder = new TextEncoder();
  return new Response(new ReadableStream<Uint8Array>({
    start(controller) {
      for (const part of parts) controller.enqueue(encoder.encode(part));
      controller.close();
    },
  }), { headers: { "Content-Type": "text/event-stream; charset=utf-8" } });
}

afterEach(() => vi.unstubAllGlobals());

describe("authenticated durable workflow events", () => {
  it("reads a versioned case-scoped page using an opaque cursor and the read token", async () => {
    const fetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify(page), {
      headers: { "Content-Type": "application/json" },
    }));
    const tokenFor = vi.fn().mockResolvedValue("synthetic-token");
    vi.stubGlobal("fetch", fetcher);
    const result = await new HttpWorkflowClient(tokenFor).events(caseId, { after: "cursor+/=", limit: 100 });
    expect(result).toEqual(page);
    expect(tokenFor).toHaveBeenCalledWith("read");
    expect(fetcher.mock.calls[0][0]).toBe(`/api/studio/cases/${caseId}/events?schema_version=2&after=cursor%2B%2F%3D&limit=100`);
    expect(fetcher.mock.calls[0][1]).toMatchObject({
      headers: { Authorization: "Bearer synthetic-token" }, credentials: "omit", redirect: "error", cache: "no-store",
    });
  });

  it("accepts a synthetic backend-shaped page and its matching SSE frame", async () => {
    const producedCase = "70000000-0000-4000-8000-000000000007";
    const producedEvent = {
      schema_version: "workflow-event/1", case_id: producedCase, event_id: "10000000-0000-4000-8000-000000000001",
      cursor: `we1.${producedCase}.1`, type: "case.created", recorded_at: "2026-01-01T00:00:00.123456Z",
      data: { status: "created", execution_complete: false },
    };
    const producedPage = {
      schema_version: "workflow-events/1", case_id: producedCase, items: [producedEvent],
      next_cursor: producedEvent.cursor, has_more: true, history_coverage: "since_enabled", step_completeness: "incomplete",
    };
    const fetcher = vi.fn().mockResolvedValueOnce(Response.json(producedPage)).mockResolvedValueOnce(stream(
      `event: workflow.event\nid: ${producedEvent.cursor}\ndata: ${JSON.stringify(producedEvent)}\n\n`,
    ));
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
      schema_version: "workflow-event/2", case_id: producedCase, event_id: "10000000-0000-4000-8000-000000000001",
      cursor: `we1.${producedCase}.2`, type: "executor.observed", recorded_at: "2026-01-01T00:00:01.123456Z",
      data: {
        executor_id: "triage", phase: "start", state: "started", invocation_id: "20000000-0000-4000-8000-000000000002",
        executor_instance_id: "30000000-0000-4000-8000-000000000003",
        observed_at: "2026-01-01T00:00:00Z", provenance: "executor_callback",
      },
    };
    const producedPage = {
      schema_version: "workflow-events/2", case_id: producedCase, items: [producedEvent],
      next_cursor: producedEvent.cursor, has_more: false, history_coverage: "since_enabled", step_completeness: "incomplete",
    };
    vi.stubGlobal("fetch", vi.fn().mockResolvedValueOnce(Response.json(producedPage)).mockResolvedValueOnce(stream(
      `event: workflow.event\nid: ${producedEvent.cursor}\ndata: ${JSON.stringify(producedEvent)}\n\n`,
    )));
    const client = new HttpWorkflowClient(async () => "synthetic-token");
    expect(await client.events(producedCase)).toEqual(producedPage);
    const receive = vi.fn();
    await client.eventStream(producedCase, null, new AbortController().signal, receive);
    expect(receive).toHaveBeenCalledWith(producedEvent);
  });

  it("distinguishes v2 executor observations from legacy business stages", () => {
    const executor = {
      ...event, schema_version: "workflow-event/2", type: "executor.observed",
      data: {
        phase: "start", executor_id: "policy", state: "started",
        invocation_id: caseId, executor_instance_id: otherId, observed_at: "2026-01-01T00:00:00Z", provenance: "executor_callback",
      },
    };
    const v2 = { ...page, schema_version: "workflow-events/2", items: [executor] };
    expect(isWorkflowEvent(executor)).toBe(true);
    expect(isWorkflowEventsPage(v2)).toBe(true);
    expect(isWorkflowEvent({ ...executor, schema_version: "workflow-event/1" })).toBe(false);
    expect(isWorkflowEvent({ ...executor, data: { ...executor.data, executor_id: "invented" } })).toBe(false);
    expect(isWorkflowEvent({ ...executor, data: { ...executor.data, provenance: "native_sdk_event" } })).toBe(false);
    expect(isWorkflowEvent({ ...event, schema_version: "workflow-event/2", data: { ...event.data, stage: "triage" } })).toBe(false);
    expect(isWorkflowEventsPage({ ...v2, schema_version: "workflow-events/1" })).toBe(false);
    expect(isWorkflowEventsPage({ ...v2, items: [event] })).toBe(false);
  });

  it("accepts only the privacy-safe v2 decision authorization denial", () => {
    const denied = {
      ...event, schema_version: "workflow-event/2", type: "decision.denied",
      data: { operation: "decision", reason: "authorization_denied" },
    };
    expect(isWorkflowEvent(denied)).toBe(true);
    expect(isWorkflowEventsPage({ ...page, schema_version: "workflow-events/2", items: [denied] })).toBe(true);
    expect(isWorkflowEvent({ ...denied, schema_version: "workflow-event/1" })).toBe(false);
    expect(isWorkflowEvent({ ...denied, data: { ...denied.data, reason: "rejected" } })).toBe(false);
    expect(isWorkflowEvent({ ...denied, data: { ...denied.data, actor: "private" } })).toBe(false);
  });

  it("accepts a synthetic backend-shaped denial page and SSE frame", async () => {
    const producedCase = "90000000-0000-4000-8000-000000000009";
    const producedEvent = {
      schema_version: "workflow-event/2", case_id: producedCase, event_id: "10000000-0000-4000-8000-000000000001",
      cursor: `we1.${producedCase}.3`, type: "decision.denied", recorded_at: "2026-01-01T00:00:02.123456Z",
      data: { operation: "decision", reason: "authorization_denied" },
    };
    const producedPage = {
      schema_version: "workflow-events/2", case_id: producedCase, items: [producedEvent],
      next_cursor: producedEvent.cursor, has_more: false, history_coverage: "since_enabled", step_completeness: "incomplete",
    };
    vi.stubGlobal("fetch", vi.fn().mockResolvedValueOnce(Response.json(producedPage)).mockResolvedValueOnce(stream(
      `event: workflow.event\nid: ${producedEvent.cursor}\ndata: ${JSON.stringify(producedEvent)}\n\n`,
    )));
    const client = new HttpWorkflowClient(async () => "synthetic-token");
    expect(await client.events(producedCase)).toEqual(producedPage);
    const receive = vi.fn();
    await client.eventStream(producedCase, null, new AbortController().signal, receive);
    expect(receive).toHaveBeenCalledWith(producedEvent);
  });

  it("rejects cross-case, unallowlisted, malformed and non-advancing replay data", async () => {
    expect(isWorkflowEvent({ ...event, case_id: "not-a-uuid" })).toBe(false);
    expect(isWorkflowEvent({ ...event, data: { ...event.data, actor: "private-canary" } })).toBe(false);
    expect(isWorkflowEvent({ ...event, data: { ...event.data, stage: ["policy"] } })).toBe(false);
    expect(isWorkflowEvent({ ...event, cursor: "cursor\ninjected" })).toBe(false);
    expect(isWorkflowEventsPage({ ...page, next_cursor: "another" })).toBe(false);
    expect(isWorkflowEventsPage({ ...page, has_more: true, items: [] })).toBe(false);
    const fetcher = vi.fn().mockResolvedValueOnce(new Response(JSON.stringify({ ...page, case_id: otherId, items: [] }), {
      headers: { "Content-Type": "application/json" },
    })).mockResolvedValueOnce(new Response(JSON.stringify({ ...page, items: [], next_cursor: "other" }), {
      headers: { "Content-Type": "application/json" },
    }));
    vi.stubGlobal("fetch", fetcher);
    const client = new HttpWorkflowClient(async () => "synthetic-token");
    await expect(client.events(caseId)).rejects.toBeInstanceOf(WorkflowEventCursorError);
    await expect(client.events(caseId, { after: "cursor-1" })).rejects.toBeInstanceOf(WorkflowEventCursorError);
  });

  it("distinguishes an ambiguous absent route and a cursor requiring resynchronization", async () => {
    const fetcher = vi.fn().mockResolvedValueOnce(new Response("", { status: 404 }))
      .mockResolvedValueOnce(new Response("", { status: 422 }));
    vi.stubGlobal("fetch", fetcher);
    const client = new HttpWorkflowClient(async () => "synthetic-token");
    await expect(client.events(caseId)).rejects.toBeInstanceOf(WorkflowEventsNotFoundError);
    await expect(client.events(caseId, { after: "stale" })).rejects.toBeInstanceOf(WorkflowEventCursorError);
  });

  it("consumes fragmented SSE events with bearer authentication and the last processed cursor", async () => {
    const serialized = JSON.stringify(event);
    const fetcher = vi.fn().mockResolvedValue(stream(
      ": heartbeat\r\n\r\nevent: workflow.ev",
      `ent\r\nid: ${event.cursor}\r\ndata: ${serialized.slice(0, 40)}`,
      `${serialized.slice(40)}\r\n\r\n`,
    ));
    vi.stubGlobal("fetch", fetcher);
    const receive = vi.fn();
    const connected = vi.fn();
    await new HttpWorkflowClient(async () => "synthetic-token").eventStream(
      caseId, "previous-cursor", new AbortController().signal, receive, connected,
    );
    expect(receive).toHaveBeenCalledOnce();
    expect(receive).toHaveBeenCalledWith(event);
    expect(connected).toHaveBeenCalledOnce();
    expect(fetcher.mock.calls[0][0]).toBe(`/api/studio/cases/${caseId}/events/stream?schema_version=2`);
    expect(fetcher.mock.calls[0][1]).toMatchObject({
      headers: { Authorization: "Bearer synthetic-token", Accept: "text/event-stream", "Last-Event-ID": "previous-cursor" },
      credentials: "omit", redirect: "error", cache: "no-store",
    });
  });

  it("confirms an authenticated event-only SSE connection before delivering its first event", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(stream(
      `event: workflow.event\nid: ${event.cursor}\ndata: ${JSON.stringify(event)}\n\n`,
    )));
    const calls: string[] = [];
    await new HttpWorkflowClient(async () => "synthetic-token").eventStream(
      caseId, null, new AbortController().signal, () => { calls.push("event"); }, () => { calls.push("connected"); },
    );
    expect(calls).toEqual(["connected", "event"]);
  });

  it("stops processing a buffered SSE frame when connection confirmation aborts", async () => {
    const frame = `event: workflow.event\nid: ${event.cursor}\ndata: ${JSON.stringify(event)}\n\n`;
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(stream(frame, frame)));
    const controller = new AbortController();
    const receive = vi.fn();
    await new HttpWorkflowClient(async () => "synthetic-token").eventStream(
      caseId, null, controller.signal, receive, () => controller.abort(),
    );
    expect(receive).not.toHaveBeenCalled();
  });

  it("stops processing buffered SSE frames when an event consumer aborts", async () => {
    const frame = `event: workflow.event\nid: ${event.cursor}\ndata: ${JSON.stringify(event)}\n\n`;
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(stream(frame + frame + "x".repeat(65_537))));
    const controller = new AbortController();
    const receive = vi.fn(() => controller.abort());
    await new HttpWorkflowClient(async () => "synthetic-token").eventStream(
      caseId, null, controller.signal, receive,
    );
    expect(receive).toHaveBeenCalledOnce();
  });

  it.each([
    ["different cursor", `event: workflow.event\nid: other\ndata: ${JSON.stringify(event)}\n\n`],
    ["different case", `event: workflow.event\nid: ${event.cursor}\ndata: ${JSON.stringify({ ...event, case_id: otherId })}\n\n`],
    ["private data", `event: workflow.event\nid: ${event.cursor}\ndata: ${JSON.stringify({ ...event, data: { ...event.data, payload: "private" } })}\n\n`],
  ])("resynchronizes instead of processing %s", async (_label, body) => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(stream(body)));
    const receive = vi.fn();
    const connected = vi.fn();
    await expect(new HttpWorkflowClient(async () => "synthetic-token").eventStream(
      caseId, null, new AbortController().signal, receive, connected,
    )).rejects.toBeInstanceOf(WorkflowEventCursorError);
    expect(receive).not.toHaveBeenCalled();
    expect(connected).not.toHaveBeenCalled();
  });

  it("treats unavailable as revoked access and retry as transient", async () => {
    const fetcher = vi.fn().mockResolvedValueOnce(stream("event: unavailable\ndata: {}\n\n"))
      .mockResolvedValueOnce(stream("event: retry\ndata: {}\n\n"));
    vi.stubGlobal("fetch", fetcher);
    const client = new HttpWorkflowClient(async () => "synthetic-token");
    await expect(client.eventStream(caseId, null, new AbortController().signal, vi.fn()))
      .rejects.toMatchObject({ authorizationFailure: true });
    await expect(client.eventStream(caseId, null, new AbortController().signal, vi.fn()))
      .rejects.toMatchObject({ authorizationFailure: false });
  });
});
