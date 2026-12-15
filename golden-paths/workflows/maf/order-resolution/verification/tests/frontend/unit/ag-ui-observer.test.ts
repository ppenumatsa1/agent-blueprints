import { EventType, type BaseEvent } from "@ag-ui/client";
import { afterEach, describe, expect, it, vi } from "vitest";

import {
  observeWorkflowEvents,
  WorkflowEventObserver,
  WorkflowObserverValidationError,
} from "../../../../frontend/src/ag-ui-observer";
import { HttpWorkflowClient, WorkflowClientError } from "../../../../frontend/src/api";
import type { WorkflowEvent } from "../../../../frontend/src/workflow-events";
import { caseId, otherId } from "./studio-fixtures";

const created: WorkflowEvent = {
  schema_version: "workflow-event/2",
  case_id: caseId,
  event_id: "10000000-0000-4000-8000-000000000001",
  cursor: "c1",
  type: "case.created",
  recorded_at: "2026-01-01T00:00:00Z",
  data: { status: "created", execution_complete: false },
};
const observed: WorkflowEvent = {
  schema_version: "workflow-event/2",
  case_id: caseId,
  event_id: "20000000-0000-4000-8000-000000000002",
  cursor: "c2",
  type: "executor.observed",
  recorded_at: "2026-01-01T00:00:01Z",
  data: {
    phase: "start",
    executor_id: "policy",
    state: "started",
    invocation_id: caseId,
    executor_instance_id: otherId,
    observed_at: "2026-01-01T00:00:01Z",
    provenance: "executor_callback",
  },
};

function untilAborted(signal: AbortSignal): Promise<void> {
  return new Promise((resolve) => {
    if (signal.aborted) resolve();
    else signal.addEventListener("abort", () => resolve(), { once: true });
  });
}

afterEach(() => vi.unstubAllGlobals());

describe("read-only AG-UI workflow observer", () => {
  it("publishes only committed v2 events between observer-scoped lifecycle boundaries", async () => {
    const delivered: WorkflowEvent[] = [];
    const connected = vi.fn();
    const events: BaseEvent[] = [];
    const observer = new WorkflowEventObserver(
      caseId,
      async (_signal, receive, confirm) => {
        confirm();
        receive(created);
        confirm();
        receive(observed);
      },
      new AbortController().signal,
      (event) => delivered.push(event),
      connected,
    );
    observer.subscribe({
      onEvent: ({ event }) => {
        events.push(event);
      },
    });

    await observer.runAgent();
    observer.throwIfFailed();

    expect(connected).toHaveBeenCalledOnce();
    expect(events.map((event) => event.type)).toEqual([
      EventType.RUN_STARTED,
      EventType.CUSTOM,
      EventType.CUSTOM,
      EventType.RUN_FINISHED,
    ]);
    expect(events[0].metadata).toEqual({
      "agent-blueprints": { kind: "read-only-observer-subscription" },
    });
    expect(events[3].metadata).toEqual(events[0].metadata);
    if (events[0].type !== EventType.RUN_STARTED || events[3].type !== EventType.RUN_FINISHED) {
      throw new Error("Missing observer boundaries.");
    }
    expect(events[3]).toMatchObject({ threadId: events[0].threadId, runId: events[0].runId });
    expect(
      events.filter((event) => event.type === EventType.CUSTOM).map((event) => event.value),
    ).toEqual([created, observed]);
    expect(delivered).toEqual([created, observed]);
    expect(observer.messages).toEqual([]);
  });

  it("fails closed if a source emits an event before confirming the authenticated connection", async () => {
    const received = vi.fn();
    const connected = vi.fn();
    const events: BaseEvent[] = [];
    let sourceSignal!: AbortSignal;
    const observer = new WorkflowEventObserver(
      caseId,
      async (signal, receive, confirm) => {
        sourceSignal = signal;
        try {
          receive(created);
        } catch {
          /* The source must not be able to recover from this violation. */
        }
        confirm();
        receive(observed);
      },
      new AbortController().signal,
      received,
      connected,
    );
    observer.subscribe({
      onEvent: ({ event }) => {
        events.push(event);
      },
    });

    await observer.runAgent();
    expect(() => observer.throwIfFailed()).toThrow(WorkflowObserverValidationError);
    expect(sourceSignal.aborted).toBe(true);
    expect(connected).not.toHaveBeenCalled();
    expect(received).not.toHaveBeenCalled();
    expect(
      events.some((event) =>
        [EventType.RUN_STARTED, EventType.CUSTOM, EventType.RUN_FINISHED].includes(event.type),
      ),
    ).toBe(false);
  });

  it.each([
    ["legacy event", { ...created, schema_version: "workflow-event/1" }],
    ["another case", { ...created, case_id: otherId }],
    ["unexpected private data", { ...created, data: { ...created.data, payload: "private" } }],
  ])("rejects a %s without emitting it or a normal finish", async (_label, invalid) => {
    const received = vi.fn();
    const events: BaseEvent[] = [];
    const observer = new WorkflowEventObserver(
      caseId,
      async (_signal, receive, connected) => {
        connected();
        receive(invalid as WorkflowEvent);
      },
      new AbortController().signal,
      received,
      () => {},
    );
    observer.subscribe({
      onEvent: ({ event }) => {
        events.push(event);
      },
    });

    await observer.runAgent();
    expect(() => observer.throwIfFailed()).toThrow(WorkflowObserverValidationError);
    expect(received).not.toHaveBeenCalled();
    expect(events.map((event) => event.type)).toEqual([EventType.RUN_STARTED, EventType.RUN_ERROR]);
  });

  it("propagates authorization failure and never reports a normal observer finish", async () => {
    const denied = new WorkflowClientError("Not authorized.", true);
    const received = vi.fn();
    const events: BaseEvent[] = [];
    const observer = new WorkflowEventObserver(
      caseId,
      async (_signal, _receive, connected) => {
        connected();
        throw denied;
      },
      new AbortController().signal,
      received,
      () => {},
    );
    observer.subscribe({
      onEvent: ({ event }) => {
        events.push(event);
      },
    });

    await observer.runAgent();
    expect(() => observer.throwIfFailed()).toThrow(denied);
    expect(received).not.toHaveBeenCalled();
    expect(events.map((event) => event.type)).toEqual([EventType.RUN_STARTED, EventType.RUN_ERROR]);
    expect(JSON.stringify(events)).not.toContain("Not authorized.");
  });

  it("propagates a consumer failure, aborts the source, and does not deliver later events", async () => {
    const rejected = new Error("Cursor conflict");
    const received = vi.fn(() => {
      throw rejected;
    });
    const events: BaseEvent[] = [];
    let sourceSignal!: AbortSignal;
    const observer = new WorkflowEventObserver(
      caseId,
      async (signal, receive, connected) => {
        sourceSignal = signal;
        connected();
        receive(created);
        receive(observed);
        await untilAborted(signal);
      },
      new AbortController().signal,
      received,
      () => {},
    );
    observer.subscribe({
      onEvent: ({ event }) => {
        events.push(event);
      },
    });

    await observer.runAgent();
    expect(() => observer.throwIfFailed()).toThrow(rejected);
    expect(received).toHaveBeenCalledOnce();
    expect(sourceSignal.aborted).toBe(true);
    expect(events.map((event) => event.type)).toEqual([
      EventType.RUN_STARTED,
      EventType.CUSTOM,
      EventType.RUN_ERROR,
    ]);
  });

  it("propagates a connection callback failure even if the source has already closed", async () => {
    const rejected = new Error("Connection callback failed");
    const events: BaseEvent[] = [];
    const observer = new WorkflowEventObserver(
      caseId,
      async (_signal, _receive, connected) => {
        connected();
      },
      new AbortController().signal,
      () => {},
      () => {
        throw rejected;
      },
    );
    observer.subscribe({
      onEvent: ({ event }) => {
        events.push(event);
      },
    });

    await observer.runAgent();
    expect(() => observer.throwIfFailed()).toThrow(rejected);
    expect(events.map((event) => event.type)).toEqual([EventType.RUN_STARTED, EventType.RUN_ERROR]);
  });

  it("drains the maximum server batch in order before closing the observer", async () => {
    const batch = Array.from(
      { length: 100 },
      (_, index): WorkflowEvent => ({
        ...created,
        event_id: `10000000-0000-4000-8000-${String(index).padStart(12, "0")}`,
        cursor: `c${index}`,
      }),
    );
    const delivered: WorkflowEvent[] = [];
    const events: BaseEvent[] = [];
    const observer = new WorkflowEventObserver(
      caseId,
      async (_signal, receive, connected) => {
        connected();
        batch.forEach(receive);
      },
      new AbortController().signal,
      (event) => delivered.push(event),
      () => {},
    );
    observer.subscribe({
      onEvent: ({ event }) => {
        events.push(event);
      },
    });

    await observer.runAgent();
    observer.throwIfFailed();
    expect(delivered).toEqual(batch);
    expect(events).toHaveLength(102);
    expect(events[101].type).toBe(EventType.RUN_FINISHED);
  });

  it("fails closed if a source exceeds the bounded event buffer", async () => {
    const events: BaseEvent[] = [];
    let sourceSignal!: AbortSignal;
    const observer = new WorkflowEventObserver(
      caseId,
      async (signal, receive, connected) => {
        sourceSignal = signal;
        connected();
        for (let index = 0; index < 101; index++) receive({ ...created, cursor: `c${index}` });
      },
      new AbortController().signal,
      () => {},
      () => {},
    );
    observer.subscribe({
      onEvent: ({ event }) => {
        events.push(event);
      },
    });

    await observer.runAgent();
    expect(() => observer.throwIfFailed()).toThrow(
      "Observer subscription exceeded its event buffer.",
    );
    expect(sourceSignal.aborted).toBe(true);
    expect(events.some((event) => event.type === EventType.RUN_FINISHED)).toBe(false);
  });

  it("aborts an active observer without reporting a normal finish", async () => {
    const controller = new AbortController();
    const events: BaseEvent[] = [];
    let sourceSignal!: AbortSignal;
    let ready!: () => void;
    const started = new Promise<void>((resolve) => {
      ready = resolve;
    });
    const observer = new WorkflowEventObserver(
      caseId,
      async (signal, _receive, connected) => {
        sourceSignal = signal;
        connected();
        ready();
        await untilAborted(signal);
      },
      controller.signal,
      () => {},
      () => {},
    );
    observer.subscribe({
      onEvent: ({ event }) => {
        events.push(event);
      },
    });

    const running = observer.runAgent();
    await started;
    controller.abort();
    await running;
    observer.throwIfFailed();
    expect(sourceSignal.aborted).toBe(true);
    expect(events.some((event) => event.type === EventType.RUN_FINISHED)).toBe(false);
  });

  it("does not start a source for an already-cancelled selection", async () => {
    const controller = new AbortController();
    controller.abort();
    const source = vi.fn(async () => {});

    await observeWorkflowEvents(
      caseId,
      source,
      controller.signal,
      () => {},
      () => {},
    );
    expect(source).not.toHaveBeenCalled();
  });

  it("uses the existing authenticated GET transport and propagates an HTTP denial", async () => {
    const fetcher = vi.fn().mockResolvedValue(new Response("", { status: 403 }));
    const tokenFor = vi.fn().mockResolvedValue("synthetic-token");
    vi.stubGlobal("fetch", fetcher);
    const client = new HttpWorkflowClient(tokenFor);
    const received = vi.fn();
    const connected = vi.fn();

    await expect(
      observeWorkflowEvents(
        caseId,
        (signal, receive, confirm) => client.eventStream(caseId, "c1", signal, receive, confirm, 3),
        new AbortController().signal,
        received,
        connected,
      ),
    ).rejects.toMatchObject({ authorizationFailure: true });
    expect(fetcher).toHaveBeenCalledOnce();
    expect(fetcher.mock.calls[0][0]).toBe(
      `/api/studio/cases/${caseId}/events/stream?schema_version=3`,
    );
    expect(fetcher.mock.calls[0][1]).toMatchObject({
      headers: {
        Authorization: "Bearer synthetic-token",
        "Last-Event-ID": "c1",
        Accept: "text/event-stream",
      },
      credentials: "omit",
      redirect: "error",
      cache: "no-store",
    });
    expect(fetcher.mock.calls[0][1].method).toBeUndefined();
    expect(tokenFor).toHaveBeenCalledWith("read");
    expect(received).not.toHaveBeenCalled();
    expect(connected).not.toHaveBeenCalled();
  });

  it("projects a synthetic backend-shaped v2 executor frame without changing its invocation ID", async () => {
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
    const encoder = new TextEncoder();
    const response = new Response(
      new ReadableStream<Uint8Array>({
        start(controller) {
          controller.enqueue(
            encoder.encode(
              `event: workflow.event\nid: ${producedEvent.cursor}\ndata: ${JSON.stringify(producedEvent)}\n\n`,
            ),
          );
          controller.close();
        },
      }),
      { headers: { "Content-Type": "text/event-stream" } },
    );
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(response));
    const client = new HttpWorkflowClient(async () => "synthetic-token");
    const delivered: WorkflowEvent[] = [];
    const events: BaseEvent[] = [];
    const observer = new WorkflowEventObserver(
      producedCase,
      (signal, receive, confirm) =>
        client.eventStream(producedCase, null, signal, receive, confirm),
      new AbortController().signal,
      (event) => delivered.push(event),
      () => {},
    );
    observer.subscribe({
      onEvent: ({ event }) => {
        events.push(event);
      },
    });

    await observer.runAgent();
    observer.throwIfFailed();
    expect(events.map((event) => event.type)).toEqual([
      EventType.RUN_STARTED,
      EventType.CUSTOM,
      EventType.RUN_FINISHED,
    ]);
    expect(events[1]).toMatchObject({ value: producedEvent });
    expect(delivered).toEqual([producedEvent]);
  });

  it("does not finish normally when an authenticated stream ends with a partial frame", async () => {
    const encoder = new TextEncoder();
    const response = new Response(
      new ReadableStream<Uint8Array>({
        start(controller) {
          controller.enqueue(
            encoder.encode(": heartbeat\n\nevent: workflow.event\nid: c1\ndata: {"),
          );
          controller.close();
        },
      }),
      { headers: { "Content-Type": "text/event-stream" } },
    );
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(response));
    const client = new HttpWorkflowClient(async () => "synthetic-token");
    const received = vi.fn();
    const events: BaseEvent[] = [];
    const observer = new WorkflowEventObserver(
      caseId,
      (signal, receive, confirm) => client.eventStream(caseId, null, signal, receive, confirm),
      new AbortController().signal,
      received,
      () => {},
    );
    observer.subscribe({
      onEvent: ({ event }) => {
        events.push(event);
      },
    });

    await observer.runAgent();
    expect(() => observer.throwIfFailed()).toThrow(WorkflowClientError);
    expect(received).not.toHaveBeenCalled();
    expect(events.map((event) => event.type)).toEqual([EventType.RUN_STARTED, EventType.RUN_ERROR]);
  });

  it.each([
    ["unavailable", true],
    ["retry", false],
  ] as const)(
    "propagates %s stream control without a normal finish",
    async (control, authorizationFailure) => {
      const encoder = new TextEncoder();
      const response = new Response(
        new ReadableStream<Uint8Array>({
          start(controller) {
            controller.enqueue(encoder.encode(`: heartbeat\n\nevent: ${control}\ndata: {}\n\n`));
            controller.close();
          },
        }),
        { headers: { "Content-Type": "text/event-stream" } },
      );
      vi.stubGlobal("fetch", vi.fn().mockResolvedValue(response));
      const client = new HttpWorkflowClient(async () => "synthetic-token");
      const events: BaseEvent[] = [];
      const observer = new WorkflowEventObserver(
        caseId,
        (signal, receive, confirm) => client.eventStream(caseId, null, signal, receive, confirm),
        new AbortController().signal,
        () => {},
        () => {},
      );
      observer.subscribe({
        onEvent: ({ event }) => {
          events.push(event);
        },
      });

      await observer.runAgent();
      try {
        observer.throwIfFailed();
        throw new Error("Expected an observer failure.");
      } catch (reason) {
        expect(reason).toBeInstanceOf(WorkflowClientError);
        expect(reason).toMatchObject({ authorizationFailure });
      }
      expect(events.map((event) => event.type)).toEqual([
        EventType.RUN_STARTED,
        EventType.RUN_ERROR,
      ]);
    },
  );
});
