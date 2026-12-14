import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { WorkflowClientError, type StepEvent, type StudioView } from "../../../../frontend/src/api";
import { ActivityTimeline } from "../../../../frontend/src/components/activity-timeline";
import { HistorySidebar } from "../../../../frontend/src/components/history-sidebar";
import { LatestOutput } from "../../../../frontend/src/components/latest-output";
import { WorkflowWorkspace } from "../../../../frontend/src/workspace";
import {
  caseId,
  fixtureClient,
  fixtureHistory,
  fixtureProfile,
  fixtureRecord,
  fixtureStep,
  fixtureView,
  otherId,
} from "./studio-fixtures";

describe("authorized rich Studio projections", () => {
  it("does not infer approval applicability from completed status when v2 says unknown", async () => {
    const client = fixtureClient({
      studioHistory: async () => ({
        ...fixtureHistory,
        items: [
          {
            ...fixtureHistory.items[0],
            status: "completed",
            approval_required: null,
            execution_complete: false,
          },
        ],
      }),
    });
    render(
      <HistorySidebar
        client={client}
        profile={fixtureProfile}
        selectedId={null}
        onSelect={vi.fn()}
      />,
    );
    await screen.findByText("Decision: Unavailable");
    expect(screen.getByText("recovering")).toBeVisible();
    expect(screen.queryByText("Decision: Not applicable")).not.toBeInTheDocument();
  });
  it("renders v2 input summaries and searches only loaded items with accurate approval state", async () => {
    const client = fixtureClient({
      studioHistory: vi.fn().mockResolvedValue({
        ...fixtureHistory,
        items: [
          {
            ...fixtureHistory.items[0],
            status: "completed",
            approval_required: false,
            execution_complete: true,
          },
        ],
      }),
      listHistory: vi.fn(),
    });
    render(
      <HistorySidebar
        client={client}
        profile={fixtureProfile}
        selectedId={null}
        onSelect={vi.fn()}
      />,
    );
    await screen.findByText("Late delivery · USD 91.00");
    expect(screen.getByText("Decision: Not applicable")).toBeVisible();
    fireEvent.change(screen.getByLabelText("Search loaded history"), {
      target: { value: "91.00" },
    });
    expect(screen.getByRole("button", { name: new RegExp(caseId) })).toBeVisible();
    expect(screen.getByText(/Search covers loaded items only/)).toBeVisible();
    expect(client.listHistory).not.toHaveBeenCalled();
  });
  it("deduplicates history pagination while retaining the newest authorized projection", async () => {
    const studioHistory = vi
      .fn()
      .mockResolvedValueOnce({ ...fixtureHistory, next_cursor: "cursor-1" })
      .mockResolvedValueOnce({
        ...fixtureHistory,
        items: [{ ...fixtureHistory.items[0], input_summary: "Updated safe summary" }],
      });
    render(
      <HistorySidebar
        client={fixtureClient({ studioHistory })}
        profile={fixtureProfile}
        selectedId={null}
        onSelect={vi.fn()}
      />,
    );
    fireEvent.click(await screen.findByRole("button", { name: "Load more history" }));
    await screen.findByText("Updated safe summary");
    expect(screen.getAllByRole("button", { name: new RegExp(caseId) })).toHaveLength(1);
  });
  it("never presents a proposal as a verified action receipt", () => {
    render(<LatestOutput view={fixtureView} loading={false} legacySummary="unused" />);
    expect(screen.getByText("Proposal — not an execution receipt")).toBeVisible();
    expect(screen.getByText("No verified execution receipt is available.")).toBeVisible();
    expect(
      screen.queryByRole("region", { name: "Verified applied actions" }),
    ).not.toBeInTheDocument();
  });
  it.each(["applied", "rejected", "failed", "unavailable"] as const)(
    "renders authoritative state %s without inferring effects",
    (state) => {
      const view: StudioView = {
        ...fixtureView,
        latest_output: {
          ...fixtureView.latest_output,
          state,
          verified_actions:
            state === "applied"
              ? [{ type: "partial_refund_10", amount: "9.10", currency: "USD", quantity: null }]
              : [],
        },
      };
      render(<LatestOutput view={view} loading={false} legacySummary="unused" />);
      expect(
        screen.getByRole("heading", { name: state[0].toUpperCase() + state.slice(1) }),
      ).toBeVisible();
      expect(screen.queryByText("Verified applied actions") !== null).toBe(state === "applied");
    },
  );
  it("requires workflow eligibility AND current actor permission", async () => {
    const decide = vi.fn();
    const client = fixtureClient({
      decide,
      studioView: async () => ({
        ...fixtureView,
        decision_availability: { allowed: false, reason: "not_authorized" },
      }),
    });
    render(
      <WorkflowWorkspace
        signedIn
        profile={fixtureProfile}
        client={client}
        signIn={vi.fn()}
        signOut={vi.fn()}
      />,
    );
    fireEvent.click(await screen.findByRole("button", { name: new RegExp(caseId) }));
    await screen.findByText(/Decision availability: not authorized/);
    expect(screen.queryByRole("button", { name: "Approve" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Reject" })).not.toBeInTheDocument();
    expect(decide).not.toHaveBeenCalled();
  });
  it("clears rich output and eligible controls on projection revocation", async () => {
    vi.useFakeTimers();
    try {
      const studioView = vi
        .fn()
        .mockResolvedValueOnce(fixtureView)
        .mockRejectedValue(new WorkflowClientError("Access denied.", true));
      const { unmount } = render(
        <WorkflowWorkspace
          signedIn
          profile={fixtureProfile}
          client={fixtureClient({ studioView })}
          signIn={vi.fn()}
          signOut={vi.fn()}
        />,
      );
      await act(async () => {
        await vi.advanceTimersByTimeAsync(0);
      });
      await act(async () => {
        fireEvent.click(screen.getByRole("button", { name: new RegExp(caseId) }));
      });
      expect(screen.getByRole("button", { name: "Approve" })).toBeEnabled();
      await act(async () => {
        await vi.advanceTimersByTimeAsync(5_000);
      });
      expect(screen.queryByRole("button", { name: "Approve" })).not.toBeInTheDocument();
      expect(screen.queryByRole("region", { name: "Proposed action" })).not.toBeInTheDocument();
      unmount();
    } finally {
      vi.useRealTimers();
    }
  });
  it("pairs actual stage events, keeps repeated instances and deduplicates only event IDs", async () => {
    const terminal: StepEvent = {
      ...fixtureStep,
      event_id: otherId,
      state: "succeeded",
      created_at: "2026-01-01T00:00:01Z",
    };
    const repeated = {
      ...fixtureStep,
      event_id: "70000000-0000-4000-8000-000000000007",
      stage_instance_id: otherId,
    };
    const steps = vi.fn().mockResolvedValue({
      schema_version: "workflow-steps/1",
      items: [terminal, fixtureStep, fixtureStep, repeated],
      next_cursor: null,
      completeness: "complete",
    });
    render(
      <ActivityTimeline
        profile={fixtureProfile}
        client={fixtureClient({ steps })}
        caseId={caseId}
      />,
    );
    await screen.findByText(/Observed duration: 1000 ms/);
    const stages = screen.getByRole("list", { name: "Actual workflow stages" });
    expect(within(stages).getAllByRole("heading", { level: 4 })).toHaveLength(2);
    expect(screen.queryByText(/RAG|PolicyAgent|ResolutionAgent/)).not.toBeInTheDocument();
  });
  it("rescans from null cursor to capture older late commits and clears events on denial", async () => {
    vi.useFakeTimers();
    try {
      const steps = vi
        .fn()
        .mockResolvedValueOnce({
          schema_version: "workflow-steps/1",
          items: [fixtureStep],
          next_cursor: null,
          completeness: "complete",
        })
        .mockResolvedValueOnce({
          schema_version: "workflow-steps/1",
          items: [
            {
              ...fixtureStep,
              stage: "authorization",
              event_id: otherId,
              stage_instance_id: otherId,
              created_at: "2025-12-31T23:59:59Z",
            },
          ],
          next_cursor: null,
          completeness: "incomplete",
        })
        .mockRejectedValue(new WorkflowClientError("Denied", true));
      const denied = vi.fn();
      const { unmount } = render(
        <ActivityTimeline
          profile={fixtureProfile}
          client={fixtureClient({ steps })}
          caseId={caseId}
          onAuthorizationDenied={denied}
        />,
      );
      await act(async () => {
        await vi.advanceTimersByTimeAsync(0);
      });
      await act(async () => {
        await vi.advanceTimersByTimeAsync(15_000);
      });
      expect(screen.getByText("Authorization")).toBeVisible();
      expect(screen.getByText("Policy")).toBeVisible();
      expect(steps.mock.calls.every(([, options]) => !options.cursor)).toBe(true);
      expect(screen.getByText(/Timeline incomplete/)).toBeVisible();
      await act(async () => {
        await vi.advanceTimersByTimeAsync(15_000);
      });
      expect(screen.queryByText("Policy")).not.toBeInTheDocument();
      expect(denied).toHaveBeenCalledOnce();
      unmount();
    } finally {
      vi.useRealTimers();
    }
  });
  it("retains explicitly labeled legacy lifecycle activity without fabricated stage cards", async () => {
    const client = fixtureClient({
      steps: async () => ({
        schema_version: "workflow-steps/1",
        items: [],
        next_cursor: null,
        completeness: "legacy_lifecycle_only",
      }),
      activity: async () => ({
        schema_version: "workflow-activity/1",
        items: [{ type: "created", created_at: fixtureStep.created_at }],
        next_cursor: null,
      }),
    });
    render(<ActivityTimeline profile={fixtureProfile} client={client} caseId={caseId} />);
    await screen.findByText(/Legacy lifecycle only/);
    await screen.findByText("Workflow created");
    expect(screen.queryByRole("list", { name: "Actual workflow stages" })).not.toBeInTheDocument();
  });
  it("renders real lifecycle audit alongside captured stages, without converting audit labels into steps", async () => {
    const client = fixtureClient({
      activity: async () => ({
        schema_version: "workflow-activity/1",
        items: [{ type: "action_applied", created_at: fixtureStep.created_at }],
        next_cursor: null,
      }),
    });
    render(<ActivityTimeline profile={fixtureProfile} client={client} caseId={caseId} />);
    const lifecycle = await screen.findByRole("region", { name: "Lifecycle audit" });
    await waitFor(() => expect(within(lifecycle).getByText("Action applied")).toBeVisible());
    const stages = screen.getByRole("list", { name: "Actual workflow stages" });
    expect(within(stages).getAllByRole("heading", { level: 4 })).toHaveLength(1);
    expect(within(stages).queryByText("Effect")).not.toBeInTheDocument();
  });
  it("does not leak a late projection after switching selection", async () => {
    let finish!: (value: StudioView) => void;
    const studioView = vi
      .fn()
      .mockReturnValueOnce(
        new Promise<StudioView>((resolve) => {
          finish = resolve;
        }),
      )
      .mockResolvedValue({
        ...fixtureView,
        case_id: otherId,
        decision_availability: { allowed: false, reason: "not_pending" },
      });
    const client = fixtureClient({
      studioView,
      read: async (id) => ({ ...fixtureRecord, id }),
      studioHistory: async () => ({
        ...fixtureHistory,
        items: [fixtureHistory.items[0], { ...fixtureHistory.items[0], id: otherId }],
      }),
    });
    render(
      <WorkflowWorkspace
        signedIn
        profile={fixtureProfile}
        client={client}
        signIn={vi.fn()}
        signOut={vi.fn()}
      />,
    );
    fireEvent.click(await screen.findByRole("button", { name: new RegExp(caseId) }));
    await waitFor(() => expect(studioView).toHaveBeenCalledOnce());
    await waitFor(() =>
      expect(screen.getByRole("button", { name: new RegExp(otherId) })).toBeEnabled(),
    );
    fireEvent.click(screen.getByRole("button", { name: new RegExp(otherId) }));
    await screen.findByText(/Decision availability: not pending/);
    await act(async () => {
      finish(fixtureView);
    });
    expect(screen.queryByRole("button", { name: "Approve" })).not.toBeInTheDocument();
  });
});
