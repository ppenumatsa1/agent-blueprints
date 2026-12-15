import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import {
  WorkflowClientError,
  WorkflowEventCursorError,
  WorkflowEventsNotFoundError,
} from "../../../../frontend/src/api";
// Keep cold module loading outside individual test timing while exercising the real observer.
import "../../../../frontend/src/ag-ui-observer";
import { ActivityTimeline } from "../../../../frontend/src/components/activity-timeline";
import type { WorkflowEvent, WorkflowEventsPage } from "../../../../frontend/src/workflow-events";
import { WorkflowWorkspace } from "../../../../frontend/src/workspace";
import {
  caseId,
  fixtureClient,
  fixtureProfile,
  fixtureRecord,
  fixtureView,
  otherId,
} from "./studio-fixtures";

const profile = { ...fixtureProfile, durableEvents: true };
const timestamp = "2026-01-01T00:00:00Z";
const created: WorkflowEvent = {
  schema_version: "workflow-event/1",
  case_id: caseId,
  event_id: "10000000-0000-4000-8000-000000000001",
  cursor: "c1",
  type: "case.created",
  recorded_at: timestamp,
  data: { status: "created", execution_complete: false },
};
const step: WorkflowEvent = {
  schema_version: "workflow-event/1",
  case_id: caseId,
  event_id: "20000000-0000-4000-8000-000000000002",
  cursor: "c2",
  type: "step.observed",
  recorded_at: timestamp,
  data: {
    phase: "start",
    stage: "policy",
    state: "started",
    invocation_id: caseId,
    stage_instance_id: otherId,
    observed_at: timestamp,
  },
};
const decision: WorkflowEvent = {
  schema_version: "workflow-event/1",
  case_id: caseId,
  event_id: "30000000-0000-4000-8000-000000000003",
  cursor: "c3",
  type: "decision.recorded",
  recorded_at: timestamp,
  data: { decision: "approved" },
};
const terminal: WorkflowEvent = {
  ...step,
  event_id: "40000000-0000-4000-8000-000000000004",
  cursor: "c4",
  data: { ...step.data, state: "succeeded" },
};
function page(
  items: WorkflowEvent[],
  next: string | null,
  hasMore = false,
  version: 1 | 2 | 3 = 1,
): WorkflowEventsPage {
  return {
    schema_version:
      version === 1
        ? "workflow-events/1"
        : version === 2
          ? "workflow-events/2"
          : "workflow-events/3",
    case_id: caseId,
    items,
    next_cursor: next,
    has_more: hasMore,
    history_coverage: "since_enabled",
    step_completeness: "complete",
  };
}
function pending(signal: AbortSignal): Promise<void> {
  return new Promise((resolve) => {
    if (signal.aborted) resolve();
    else signal.addEventListener("abort", () => resolve(), { once: true });
  });
}

describe("durable event timeline", () => {
  it("replays actual v3 tool denials, failures and no-call observations without inferring success", async () => {
    const tools: WorkflowEvent[] = [
      {
        schema_version: "workflow-event/3",
        case_id: caseId,
        event_id: "10000000-0000-4000-8000-000000000001",
        cursor: "c1",
        type: "tool.observed",
        recorded_at: timestamp,
        data: {
          tool: "get_payment_summary",
          state: "denied",
          correlation_id: caseId,
          reason: "not_authorized",
          policy_digest: null,
        },
      },
      {
        schema_version: "workflow-event/3",
        case_id: caseId,
        event_id: "20000000-0000-4000-8000-000000000002",
        cursor: "c2",
        type: "tool.observed",
        recorded_at: timestamp,
        data: {
          tool: "get_order_summary",
          state: "failed",
          correlation_id: otherId,
          reason: "execution_error",
          policy_digest: null,
        },
      },
      {
        schema_version: "workflow-event/3",
        case_id: caseId,
        event_id: "30000000-0000-4000-8000-000000000003",
        cursor: "c3",
        type: "tool.observed",
        recorded_at: timestamp,
        data: {
          tool: null,
          state: "no-call",
          correlation_id: caseId,
          reason: null,
          policy_digest: null,
        },
      },
      {
        schema_version: "workflow-event/3",
        case_id: caseId,
        event_id: "40000000-0000-4000-8000-000000000004",
        cursor: "c4",
        type: "tool.observed",
        recorded_at: timestamp,
        data: {
          tool: null,
          state: "failed",
          correlation_id: caseId,
          reason: "timeout",
          policy_digest: null,
        },
      },
      {
        schema_version: "workflow-event/3",
        case_id: caseId,
        event_id: "50000000-0000-4000-8000-000000000005",
        cursor: "c5",
        type: "tool.observed",
        recorded_at: timestamp,
        data: {
          tool: null,
          state: "denied",
          correlation_id: caseId,
          reason: "not_authorized",
          policy_digest: null,
        },
      },
    ];
    let receive!: (event: WorkflowEvent) => void;
    const eventStream = vi.fn((_id, _after, signal, onEvent, connected, _version) => {
      receive = onEvent;
      connected?.();
      return pending(signal);
    });
    const events = vi
      .fn()
      .mockResolvedValueOnce(page(tools.slice(0, 2), "c2", true, 3))
      .mockResolvedValueOnce(page(tools.slice(2), "c5", false, 3));
    render(
      <ActivityTimeline
        caseId={caseId}
        profile={profile}
        client={fixtureClient({
          events,
          eventStream,
        })}
      />,
    );
    const list = await screen.findByRole("list", { name: "Recorded workflow events" });
    expect(within(list).getAllByText("denied")).toHaveLength(2);
    expect(within(list).getAllByText("failed")).toHaveLength(2);
    expect(within(list).getByText("no-call")).toBeVisible();
    expect(within(list).getByRole("heading", { name: "Model turn: failed" })).toBeVisible();
    expect(
      within(list).getByRole("heading", { name: "Model turn: authorization denied" }),
    ).toBeVisible();
    expect(within(list).queryByText("succeeded")).not.toBeInTheDocument();
    await waitFor(() => expect(eventStream).toHaveBeenCalled());
    expect(events.mock.calls[1][1]).toMatchObject({ after: "c2", schemaVersion: 3 });
    expect(eventStream.mock.calls[0][1]).toBe("c5");
    expect(eventStream.mock.calls[0][5]).toBe(3);
    const succeeded: WorkflowEvent = {
      schema_version: "workflow-event/3",
      case_id: caseId,
      event_id: "60000000-0000-4000-8000-000000000006",
      cursor: "c6",
      type: "tool.observed",
      recorded_at: timestamp,
      data: {
        tool: "get_order_summary",
        state: "succeeded",
        correlation_id: otherId,
        reason: null,
        policy_digest: null,
      },
    };
    await act(async () => {
      receive(tools[4]);
      receive(succeeded);
    });
    await within(list).findByText("succeeded");
    expect(within(list).getAllByText("denied")).toHaveLength(2);
  });

  it("replays every page in commit order, then displays only actual live events", async () => {
    const events = vi
      .fn()
      .mockResolvedValueOnce(page([created, step], "c2", true))
      .mockResolvedValueOnce(page([decision], "c3"));
    let receive!: (event: WorkflowEvent) => void;
    const eventStream = vi.fn((_id, _after, signal, onEvent, connected) => {
      receive = onEvent;
      connected?.();
      return pending(signal);
    });
    const activityStream = vi.fn();
    const change = vi.fn();
    render(
      <ActivityTimeline
        caseId={caseId}
        profile={profile}
        client={fixtureClient({ events, eventStream, activityStream })}
        onWorkflowChange={change}
      />,
    );
    await screen.findByText("Review decision recorded");
    const list = screen.getByRole("list", { name: "Recorded workflow events" });
    expect(
      within(list)
        .getAllByRole("heading", { level: 4 })
        .map((node) => node.textContent),
    ).toEqual(["Case created", "Policy", "Review decision recorded"]);
    expect(events.mock.calls[0][1].after).toBeUndefined();
    expect(events.mock.calls[1][1].after).toBe("c2");
    expect(eventStream.mock.calls[0][1]).toBe("c3");
    expect(screen.getByText("Activity: Live workflow events")).toBeVisible();
    expect(screen.getByText(/Producer reported stage capture complete/)).toBeVisible();
    expect(
      screen.getByText(/stage completeness does not establish executor coverage/),
    ).toBeVisible();
    expect(change).toHaveBeenCalledTimes(2);
    act(() => receive(terminal));
    expect(
      within(list)
        .getAllByRole("heading", { level: 4 })
        .map((node) => node.textContent),
    ).toEqual(["Case created", "Policy", "Review decision recorded", "Policy"]);
    expect(change).toHaveBeenCalledTimes(2);
    fireEvent.click(screen.getByText("Earlier and lifecycle snapshots"));
    await screen.findByRole("region", { name: "Stage snapshots" });
    expect(activityStream).not.toHaveBeenCalled();
  });

  it("discloses that a legacy v1 projection omits later event types", async () => {
    render(
      <ActivityTimeline
        caseId={caseId}
        profile={profile}
        client={fixtureClient({
          events: async () => page([created], "c1"),
          eventStream: async (_id, _after, signal) => pending(signal),
        })}
      />,
    );
    expect(
      await screen.findByText(/v1 projection does not include executor callbacks/i),
    ).toBeVisible();
    expect(screen.getByText(/decision denials or tool observations/i)).toBeVisible();
  });

  it("renders recorded native executor names alongside legacy stages without inferring others", async () => {
    const executor = (
      id: "triage" | "policy" | "resolution" | "hitl",
      index: number,
    ): WorkflowEvent => ({
      schema_version: "workflow-event/2",
      case_id: caseId,
      event_id: `${index}0000000-0000-4000-8000-00000000000${index}`,
      cursor: `c${index}`,
      type: "executor.observed",
      recorded_at: timestamp,
      data: {
        phase: "start",
        executor_id: id,
        state: "started",
        invocation_id: caseId,
        executor_instance_id: otherId,
        observed_at: timestamp,
        provenance: "executor_callback",
      },
    });
    const observations: WorkflowEvent[] = [
      {
        ...step,
        schema_version: "workflow-event/2",
        event_id: "10000000-0000-4000-8000-000000000001",
        cursor: "c1",
        data: { ...step.data, stage: "approval" },
      },
      {
        ...step,
        schema_version: "workflow-event/2",
        event_id: "20000000-0000-4000-8000-000000000002",
        cursor: "c2",
        data: { ...step.data, stage: "policy" },
      },
      executor("triage", 3),
      executor("policy", 4),
      executor("resolution", 5),
      executor("hitl", 6),
    ];
    render(
      <ActivityTimeline
        caseId={caseId}
        profile={profile}
        client={fixtureClient({
          events: async () => page(observations, "c6", false, 2),
          eventStream: async (_id, _after, signal) => pending(signal),
        })}
      />,
    );
    const list = await screen.findByRole("list", { name: "Recorded workflow events" });
    expect(
      within(list)
        .getAllByRole("heading", { level: 4 })
        .map((node) => node.textContent),
    ).toEqual([
      "Approval",
      "Policy",
      "Triage executor",
      "Policy executor",
      "Resolution executor",
      "HITL executor",
    ]);
    expect(within(list).queryByRole("heading", { name: "Proposal" })).not.toBeInTheDocument();
    expect(within(list).getAllByText(/Application-observed executor/)).toHaveLength(4);
  });

  it("shows a decision authorization denial without presenting it as a decision or effect", async () => {
    const denied: WorkflowEvent = {
      schema_version: "workflow-event/2",
      case_id: caseId,
      event_id: "50000000-0000-4000-8000-000000000005",
      cursor: "c1",
      type: "decision.denied",
      recorded_at: timestamp,
      data: { operation: "decision", reason: "authorization_denied" },
    };
    render(
      <ActivityTimeline
        caseId={caseId}
        profile={profile}
        client={fixtureClient({
          events: async () => page([denied], "c1", false, 2),
          eventStream: async (_id, _after, signal) => pending(signal),
        })}
      />,
    );
    const list = await screen.findByRole("list", { name: "Recorded workflow events" });
    expect(
      within(list).getByRole("heading", { name: "Decision authorization denied" }),
    ).toBeVisible();
    expect(within(list).getByText(/not a recorded decision/)).toBeVisible();
    expect(within(list).queryByText("Review decision recorded")).not.toBeInTheDocument();
    expect(within(list).queryByText("Effect status recorded")).not.toBeInTheDocument();
  });

  it("resynchronizes an invalid cursor from the start without duplicating recorded events", async () => {
    const events = vi
      .fn()
      .mockResolvedValueOnce(page([created], "c1"))
      .mockResolvedValueOnce(page([created, step], "c2"));
    const eventStream = vi
      .fn()
      .mockRejectedValueOnce(new WorkflowEventCursorError())
      .mockImplementation((_id, _after, signal) => pending(signal));
    render(
      <ActivityTimeline
        caseId={caseId}
        profile={profile}
        client={fixtureClient({ events, eventStream })}
      />,
    );
    await waitFor(() => expect(eventStream).toHaveBeenCalledTimes(2));
    expect(events.mock.calls[1][1].after).toBeUndefined();
    expect(screen.getAllByText("Case created")).toHaveLength(1);
    expect(screen.getByRole("list", { name: "Recorded workflow events" })).toHaveTextContent(
      "Policy",
    );
    expect(eventStream.mock.calls[1][1]).toBe("c2");
  });

  it("replays from the start when a v1 server upgrades during reconnect", async () => {
    vi.useFakeTimers();
    try {
      const v2Created: WorkflowEvent = { ...created, schema_version: "workflow-event/2" };
      const v2Executor: WorkflowEvent = {
        ...v2Created,
        event_id: "50000000-0000-4000-8000-000000000005",
        cursor: "c2",
        type: "executor.observed",
        data: {
          phase: "start",
          executor_id: "triage",
          state: "started",
          invocation_id: caseId,
          executor_instance_id: otherId,
          observed_at: timestamp,
          provenance: "executor_callback",
        },
      };
      const events = vi
        .fn()
        .mockResolvedValueOnce(page([created], "c1"))
        .mockResolvedValueOnce(page([], "c1", false, 2))
        .mockResolvedValueOnce(page([v2Created, v2Executor], "c2", false, 2));
      const eventStream = vi
        .fn()
        .mockResolvedValueOnce(undefined)
        .mockImplementation((_id, _after, signal) => pending(signal));
      const { unmount } = render(
        <ActivityTimeline
          caseId={caseId}
          profile={profile}
          client={fixtureClient({ events, eventStream })}
        />,
      );
      await act(async () => {
        await vi.advanceTimersByTimeAsync(1_000);
      });
      expect(events.mock.calls.map(([, options]) => options.after)).toEqual([
        undefined,
        "c1",
        undefined,
      ]);
      expect(eventStream.mock.calls[1][1]).toBe("c2");
      expect(screen.getAllByText("Case created")).toHaveLength(1);
      expect(screen.getByText("Triage executor")).toBeVisible();
      unmount();
    } finally {
      vi.useRealTimers();
    }
  });

  it("clears v2-only executor data when reconnecting to a legacy v1 server", async () => {
    vi.useFakeTimers();
    try {
      const v2Created: WorkflowEvent = { ...created, schema_version: "workflow-event/2" };
      const v2Executor: WorkflowEvent = {
        ...v2Created,
        event_id: "50000000-0000-4000-8000-000000000005",
        cursor: "c2",
        type: "executor.observed",
        data: {
          phase: "start",
          executor_id: "triage",
          state: "started",
          invocation_id: caseId,
          executor_instance_id: otherId,
          observed_at: timestamp,
          provenance: "executor_callback",
        },
      };
      const events = vi
        .fn()
        .mockResolvedValueOnce(page([v2Created, v2Executor], "c2", false, 2))
        .mockResolvedValueOnce(page([], "c2"))
        .mockResolvedValueOnce({ ...page([created], "c1"), step_completeness: "incomplete" });
      const eventStream = vi
        .fn()
        .mockResolvedValueOnce(undefined)
        .mockImplementation((_id, _after, signal) => pending(signal));
      const { unmount } = render(
        <ActivityTimeline
          caseId={caseId}
          profile={profile}
          client={fixtureClient({ events, eventStream })}
        />,
      );
      await act(async () => {
        await vi.advanceTimersByTimeAsync(0);
      });
      expect(screen.getByText("Triage executor")).toBeVisible();
      await act(async () => {
        await vi.advanceTimersByTimeAsync(1_000);
      });
      expect(events.mock.calls.map(([, options]) => options.after)).toEqual([
        undefined,
        "c2",
        undefined,
      ]);
      expect(screen.queryByText("Triage executor")).not.toBeInTheDocument();
      expect(screen.getByText("Case created")).toBeVisible();
      expect(screen.getByText(/Stage capture is incomplete/)).toBeVisible();
      unmount();
    } finally {
      vi.useRealTimers();
    }
  });

  it("resynchronizes rather than mixing a v2 stream with a v1 replay", async () => {
    const v2Created: WorkflowEvent = { ...created, schema_version: "workflow-event/2" };
    const v2Executor: WorkflowEvent = {
      ...v2Created,
      event_id: "50000000-0000-4000-8000-000000000005",
      cursor: "c2",
      type: "executor.observed",
      data: {
        phase: "start",
        executor_id: "resolution",
        state: "started",
        invocation_id: caseId,
        executor_instance_id: otherId,
        observed_at: timestamp,
        provenance: "executor_callback",
      },
    };
    const events = vi
      .fn()
      .mockResolvedValueOnce(page([created], "c1"))
      .mockResolvedValueOnce(page([v2Created, v2Executor], "c2", false, 2));
    const eventStream = vi
      .fn()
      .mockImplementationOnce((_id, _after, _signal, receive) => receive(v2Executor))
      .mockImplementation((_id, _after, signal) => pending(signal));
    render(
      <ActivityTimeline
        caseId={caseId}
        profile={profile}
        client={fixtureClient({ events, eventStream })}
      />,
    );
    await waitFor(() => expect(eventStream).toHaveBeenCalledTimes(2));
    expect(events.mock.calls.map(([, options]) => options.after)).toEqual([undefined, undefined]);
    expect(screen.getAllByText("Case created")).toHaveLength(1);
    expect(screen.getByText("Resolution executor")).toBeVisible();
  });

  it("resynchronizes rather than accepting a different event at an existing cursor", async () => {
    const events = vi
      .fn()
      .mockResolvedValueOnce(page([created], "c1"))
      .mockResolvedValueOnce(page([created, step], "c2"));
    const eventStream = vi
      .fn()
      .mockImplementationOnce((_id, _after, _signal, receive) => {
        receive(created);
        receive({ ...step, cursor: "c1" });
      })
      .mockImplementation((_id, _after, signal) => pending(signal));
    render(
      <ActivityTimeline
        caseId={caseId}
        profile={profile}
        client={fixtureClient({ events, eventStream })}
      />,
    );
    await waitFor(() => expect(eventStream).toHaveBeenCalledTimes(2));
    expect(events.mock.calls[1][1].after).toBeUndefined();
    expect(screen.getAllByText("Case created")).toHaveLength(1);
    expect(screen.getByRole("list", { name: "Recorded workflow events" })).toHaveTextContent(
      "Policy",
    );
  });

  it("fails closed after repeated inconsistent cursors instead of skipping them", async () => {
    const invalid = page([created, { ...step, cursor: "c1" }], "c1");
    const events = vi.fn().mockResolvedValue(invalid);
    const eventStream = vi.fn();
    const read = vi.fn().mockResolvedValue(fixtureRecord);
    render(
      <ActivityTimeline
        caseId={caseId}
        profile={profile}
        client={fixtureClient({ events, eventStream, read })}
      />,
    );
    await screen.findByText(/Recorded workflow events could not be verified/);
    expect(events).toHaveBeenCalledTimes(3);
    expect(events.mock.calls.every(([, options]) => options.after === undefined)).toBe(true);
    expect(read).toHaveBeenCalledOnce();
    expect(eventStream).not.toHaveBeenCalled();
    expect(
      screen.queryByRole("list", { name: "Recorded workflow events" }),
    ).not.toBeInTheDocument();
  });

  it("aborts stalled replay pages and verifies access before snapshot fallback", async () => {
    vi.useFakeTimers();
    try {
      const events = vi.fn(
        (_id: string, _options?: { signal?: AbortSignal }) =>
          new Promise<WorkflowEventsPage>(() => {}),
      );
      const read = vi.fn().mockResolvedValue(fixtureRecord);
      const { unmount } = render(
        <ActivityTimeline
          caseId={caseId}
          profile={profile}
          client={fixtureClient({ events, read, eventStream: async () => {} })}
        />,
      );
      await act(async () => {
        await vi.advanceTimersByTimeAsync(48_001);
      });
      expect(events).toHaveBeenCalledTimes(3);
      for (const [, options] of events.mock.calls) expect(options?.signal?.aborted).toBe(true);
      expect(read).toHaveBeenCalledOnce();
      expect(screen.getByText(/Showing authorized snapshots/)).toBeVisible();
      unmount();
    } finally {
      vi.useRealTimers();
    }
  });

  it("removes old-case events immediately and ignores its callbacks after switching cases", async () => {
    let receiveOld!: (event: WorkflowEvent) => void;
    let oldSignal!: AbortSignal;
    let resolveOther!: (value: WorkflowEventsPage) => void;
    const events = vi.fn((id: string) =>
      id === caseId
        ? Promise.resolve(page([created], "c1"))
        : new Promise<WorkflowEventsPage>((resolve) => {
            resolveOther = resolve;
          }),
    );
    const eventStream = vi.fn((_id, _after, signal, receive) => {
      oldSignal = signal;
      receiveOld = receive;
      return pending(signal);
    });
    const client = fixtureClient({ events, eventStream });
    const { rerender } = render(
      <ActivityTimeline caseId={caseId} profile={profile} client={client} />,
    );
    await screen.findByText("Case created");
    await waitFor(() => expect(receiveOld).toBeDefined());
    rerender(<ActivityTimeline caseId={otherId} profile={profile} client={client} />);
    expect(oldSignal.aborted).toBe(true);
    expect(screen.queryByText("Case created")).not.toBeInTheDocument();
    act(() => receiveOld(step));
    expect(screen.queryByText("Policy")).not.toBeInTheDocument();
    const otherEvent = { ...created, case_id: otherId, event_id: otherId, cursor: "other-c1" };
    await act(async () => resolveOther({ ...page([otherEvent], "other-c1"), case_id: otherId }));
    expect(screen.getByText("Case created")).toBeVisible();
    expect(screen.queryByText("Policy")).not.toBeInTheDocument();
  });

  it("reconnects after an early EOF from the last successfully processed cursor", async () => {
    vi.useFakeTimers();
    try {
      const events = vi
        .fn()
        .mockResolvedValueOnce(page([created], "c1"))
        .mockResolvedValueOnce(page([], "c1"));
      const eventStream = vi
        .fn()
        .mockResolvedValueOnce(undefined)
        .mockImplementation((_id, _after, signal) => pending(signal));
      const { unmount } = render(
        <ActivityTimeline
          caseId={caseId}
          profile={profile}
          client={fixtureClient({ events, eventStream })}
        />,
      );
      await act(async () => {
        await vi.advanceTimersByTimeAsync(0);
      });
      expect(screen.getByText("Activity: Reconnecting to workflow events")).toBeVisible();
      await act(async () => {
        await vi.advanceTimersByTimeAsync(1_000);
      });
      expect(events.mock.calls[1][1].after).toBe("c1");
      expect(eventStream.mock.calls[1][1]).toBe("c1");
      expect(screen.getAllByText("Case created")).toHaveLength(1);
      unmount();
    } finally {
      vi.useRealTimers();
    }
  });

  it("reconnects a v2 observer from the last delivered event rather than treating EOF as workflow completion", async () => {
    vi.useFakeTimers();
    try {
      const v2Created: WorkflowEvent = { ...created, schema_version: "workflow-event/2" };
      const v2Step: WorkflowEvent = { ...step, schema_version: "workflow-event/2" };
      const events = vi
        .fn()
        .mockResolvedValueOnce(page([v2Created], "c1", false, 2))
        .mockResolvedValueOnce(page([], "c2", false, 2));
      const eventStream = vi
        .fn()
        .mockImplementationOnce(async (_id, _after, _signal, receive, connected) => {
          connected();
          receive(v2Step);
        })
        .mockImplementation((_id, _after, signal, _receive, connected) => {
          connected();
          return pending(signal);
        });
      const { unmount } = render(
        <ActivityTimeline
          caseId={caseId}
          profile={profile}
          client={fixtureClient({ events, eventStream })}
        />,
      );
      await act(async () => {
        await vi.advanceTimersByTimeAsync(1_000);
      });
      expect(events.mock.calls.map(([, options]) => options.after)).toEqual([undefined, "c2"]);
      expect(eventStream.mock.calls.map(([, after]) => after)).toEqual(["c1", "c2"]);
      expect(screen.getByText("Activity: AG-UI observer connected")).toBeVisible();
      expect(
        screen.getByText(
          /observer lifecycle describes this read-only subscription, not workflow execution/,
        ),
      ).toBeVisible();
      expect(screen.getAllByText("Policy")).toHaveLength(1);
      unmount();
    } finally {
      vi.useRealTimers();
    }
  });

  it("resynchronizes when a v2 observer consumer rejects a conflicting cursor", async () => {
    const v2Created: WorkflowEvent = { ...created, schema_version: "workflow-event/2" };
    const v2Step: WorkflowEvent = { ...step, schema_version: "workflow-event/2" };
    const events = vi
      .fn()
      .mockResolvedValueOnce(page([v2Created], "c1", false, 2))
      .mockResolvedValueOnce(page([v2Created, v2Step], "c2", false, 2));
    const eventStream = vi
      .fn()
      .mockImplementationOnce(async (_id, _after, signal, receive, connected) => {
        connected();
        receive({ ...v2Step, cursor: "c1" });
        await pending(signal);
      })
      .mockImplementation((_id, _after, signal) => pending(signal));
    render(
      <ActivityTimeline
        caseId={caseId}
        profile={profile}
        client={fixtureClient({ events, eventStream })}
      />,
    );

    await waitFor(() => expect(eventStream).toHaveBeenCalledTimes(2));
    expect(events.mock.calls.map(([, options]) => options.after)).toEqual([undefined, undefined]);
    expect(eventStream.mock.calls[1][1]).toBe("c2");
    expect(screen.getAllByText("Case created")).toHaveLength(1);
    expect(screen.getAllByText("Policy")).toHaveLength(1);
  });

  it("checks current access before falling back to the authorized snapshots on an absent route", async () => {
    const read = vi.fn().mockResolvedValue(fixtureRecord);
    render(
      <ActivityTimeline
        caseId={caseId}
        profile={profile}
        client={fixtureClient({
          read,
          events: async () => {
            throw new WorkflowEventsNotFoundError();
          },
          eventStream: async () => {},
          activityStream: undefined,
        })}
      />,
    );
    await screen.findByText(/Showing authorized snapshots/);
    expect(read).toHaveBeenCalledWith(
      caseId,
      expect.objectContaining({ signal: expect.any(AbortSignal) }),
    );
    expect(await screen.findByText("Policy")).toBeVisible();
    expect(screen.queryByText("Activity: Live workflow events")).not.toBeInTheDocument();
  });

  it("does not fall back or retain events when case access is revoked", async () => {
    const denied = vi.fn();
    const steps = vi.fn();
    render(
      <ActivityTimeline
        caseId={caseId}
        profile={profile}
        onAuthorizationDenied={denied}
        client={fixtureClient({
          steps,
          events: async () => {
            throw new WorkflowEventsNotFoundError();
          },
          eventStream: async () => {},
          read: async () => {
            throw new WorkflowClientError("Denied", true);
          },
        })}
      />,
    );
    await waitFor(() => expect(denied).toHaveBeenCalledOnce());
    expect(screen.getByRole("alert")).toHaveTextContent("case access could not be verified");
    expect(steps).not.toHaveBeenCalled();
    expect(
      screen.queryByRole("list", { name: "Recorded workflow events" }),
    ).not.toBeInTheDocument();
  });

  it.each([1, 2] as const)(
    "clears v%i replay on an in-stream authorization denial and stops reconnecting",
    async (version) => {
      const denied = vi.fn();
      const eventStream = vi.fn().mockRejectedValue(new WorkflowClientError("Revoked", true));
      const recorded: WorkflowEvent = {
        ...created,
        schema_version: version === 1 ? "workflow-event/1" : "workflow-event/2",
      };
      render(
        <ActivityTimeline
          caseId={caseId}
          profile={profile}
          onAuthorizationDenied={denied}
          client={fixtureClient({
            events: async () => page([recorded], "c1", false, version),
            eventStream,
          })}
        />,
      );
      await waitFor(() => expect(denied).toHaveBeenCalledOnce());
      expect(screen.queryByText("Case created")).not.toBeInTheDocument();
      expect(eventStream).toHaveBeenCalledOnce();
    },
  );

  it.each([1, 2] as const)(
    "invalidates approval and refreshes authoritative output after a real v%i decision event",
    async (version) => {
      let receive!: (event: WorkflowEvent) => void;
      const studioView = vi
        .fn()
        .mockResolvedValueOnce(fixtureView)
        .mockResolvedValue({
          ...fixtureView,
          decision_availability: { allowed: false, reason: "not_pending" },
        });
      const client = fixtureClient({
        studioView,
        events: async () => page([], null, false, version),
        eventStream: async (_id, _after, signal, onEvent, connected) => {
          receive = onEvent;
          connected?.();
          return pending(signal);
        },
      });
      render(
        <WorkflowWorkspace
          signedIn
          profile={profile}
          client={client}
          signIn={vi.fn()}
          signOut={vi.fn()}
        />,
      );
      fireEvent.click(await screen.findByRole("button", { name: new RegExp(caseId) }));
      expect(await screen.findByRole("button", { name: "Approve" })).toBeEnabled();
      await waitFor(() => expect(receive).toBeDefined());
      const recorded: WorkflowEvent = {
        ...decision,
        schema_version: version === 1 ? "workflow-event/1" : "workflow-event/2",
      };
      await act(async () => receive(recorded));
      expect(screen.queryByRole("button", { name: "Approve" })).not.toBeInTheDocument();
      await screen.findByText(/Decision availability: not pending/);
      expect(studioView).toHaveBeenCalledTimes(2);
    },
  );
});
