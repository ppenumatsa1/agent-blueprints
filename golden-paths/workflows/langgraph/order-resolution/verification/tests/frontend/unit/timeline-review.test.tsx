import { act, render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { StepEvent, StepsPage } from "../../../../frontend/src/api";
import { ActivityTimeline } from "../../../../frontend/src/components/activity-timeline";
import {
  compareObservationTime,
  compareStepEvents,
} from "../../../../frontend/src/observation-time";
import { caseId, fixtureClient, fixtureProfile, fixtureStep, otherId } from "./studio-fixtures";

describe("timeline precision and single live owner", () => {
  it("preserves different microseconds inside one millisecond across fast stage cards and pairs", async () => {
    // Deliberately reversed UUID order: the old Date.parse/UUID comparator puts
    // Policy first and Authorization's terminal event before its started event.
    const start: StepEvent = {
      ...fixtureStep,
      stage: "authorization",
      event_id: otherId,
      created_at: "2026-01-01T00:00:00.000100Z",
    };
    const end: StepEvent = {
      ...start,
      event_id: "70000000-0000-4000-8000-000000000007",
      state: "succeeded",
      created_at: "2026-01-01T00:00:00.000200Z",
    };
    const policy: StepEvent = {
      ...fixtureStep,
      event_id: "10000000-0000-4000-8000-000000000001",
      stage_instance_id: otherId,
      created_at: "2026-01-01T00:00:00.000300Z",
    };
    const client = fixtureClient({
      steps: async () => ({
        schema_version: "workflow-steps/1",
        items: [policy, end, start],
        next_cursor: null,
        completeness: "complete",
      }),
    });
    render(<ActivityTimeline caseId={caseId} client={client} profile={fixtureProfile} />);
    await screen.findByText(/Observed duration: 0.1 ms/);
    const stages = screen.getByRole("list", { name: "Actual workflow stages" });
    const cards = within(stages).getAllByRole("heading", { level: 4 });
    expect(cards.map((card) => card.textContent)).toEqual([
      "Authorization succeeded",
      "Policy started",
    ]);
    const authorization = cards[0].closest("li")!;
    expect(
      within(authorization)
        .getAllByRole("time")
        .map((event) => event.getAttribute("datetime")),
    ).toEqual([start.created_at, end.created_at]);
    expect(within(authorization).getByText(/Observed duration: 0.1 ms/)).toBeVisible();
  });

  it("displays a paired started event before terminal at an exactly equal instant, regardless of UUID", async () => {
    const start = { ...fixtureStep, event_id: otherId, created_at: "2026-01-01T00:00:00.000123Z" };
    const terminal = { ...start, event_id: caseId, state: "succeeded" as const };
    render(
      <ActivityTimeline
        caseId={caseId}
        profile={fixtureProfile}
        client={fixtureClient({
          steps: async () => ({
            schema_version: "workflow-steps/1",
            items: [terminal, start],
            next_cursor: null,
            completeness: "complete",
          }),
        })}
      />,
    );
    await screen.findByText(/Observed duration: 0 ms/);
    const stages = screen.getByRole("list", { name: "Actual workflow stages" });
    const states = [...stages.querySelectorAll(".stage-card > ul > li > strong")].map(
      (item) => item.textContent,
    );
    expect(states).toEqual(["started", "succeeded"]);
  });

  it.each([
    ["2026-01-01T00:00:00.000100Z", "2026-01-01T00:00:00.000101Z", -1],
    ["2026-01-01T01:00:00.000100+01:00", "2026-01-01T00:00:00.0001Z", 0],
    ["2025-12-31T19:00:00.999999-05:00", "2026-01-01T00:00:01Z", -1],
    ["2026-01-01T00:00:00.000000000000001Z", "2026-01-01T00:00:00.000000000000002Z", -1],
  ])("orders full RFC3339 precision and normalizes offsets: %s", (left, right, expected) => {
    expect(Math.sign(compareObservationTime(left, right))).toBe(expected);
    expect(Math.sign(compareObservationTime(right, left))).toBe(expected === 0 ? 0 : -expected);
  });

  it("equal-instant event comparison remains a total order across unrelated stage instances", () => {
    const events: StepEvent[] = [
      { ...fixtureStep, event_id: otherId },
      { ...fixtureStep, event_id: caseId, state: "succeeded" },
      {
        ...fixtureStep,
        event_id: "70000000-0000-4000-8000-000000000007",
        stage_instance_id: otherId,
      },
    ];
    const expected = [...events].sort(compareStepEvents).map((event) => event.event_id);
    for (const permutation of [events, [...events].reverse(), [events[1], events[2], events[0]]]) {
      expect([...permutation].sort(compareStepEvents).map((event) => event.event_id)).toEqual(
        expected,
      );
    }
  });

  it("legacy fallback opens only one stream and refreshes audit once per owner reconciliation", async () => {
    vi.useFakeTimers();
    try {
      const page: StepsPage = {
        schema_version: "workflow-steps/1",
        items: [],
        next_cursor: null,
        completeness: "legacy_lifecycle_only",
      };
      const steps = vi.fn().mockResolvedValue(page);
      const activity = vi.fn().mockResolvedValue({
        schema_version: "workflow-activity/1",
        items: [{ type: "created", created_at: fixtureStep.created_at }],
        next_cursor: null,
      });
      const activityStream = vi.fn(
        (_id: string, signal: AbortSignal, _refresh: () => void, connected?: () => void) => {
          connected?.();
          return new Promise<void>((resolve) =>
            signal.addEventListener("abort", () => resolve(), { once: true }),
          );
        },
      );
      const { unmount } = render(
        <ActivityTimeline
          caseId={caseId}
          profile={fixtureProfile}
          client={fixtureClient({ steps, activity, activityStream })}
        />,
      );
      await act(async () => {
        await vi.advanceTimersByTimeAsync(0);
      });
      expect(screen.getByText(/Legacy lifecycle only/)).toBeVisible();
      expect(screen.getByText("Activity: Live stream (refresh signals)")).toBeVisible();
      expect(activityStream).toHaveBeenCalledTimes(1);
      expect(steps).toHaveBeenCalledTimes(1);
      expect(activity).toHaveBeenCalledTimes(1);
      await act(async () => {
        await vi.advanceTimersByTimeAsync(15_000);
      });
      expect(activityStream).toHaveBeenCalledTimes(1);
      expect(steps).toHaveBeenCalledTimes(2);
      expect(activity).toHaveBeenCalledTimes(2);
      const signal = activityStream.mock.calls[0][1];
      unmount();
      expect(signal.aborted).toBe(true);
    } finally {
      vi.useRealTimers();
    }
  });
});
