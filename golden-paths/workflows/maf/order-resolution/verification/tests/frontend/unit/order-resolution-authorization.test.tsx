import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import {
  WorkflowClientError,
  type DecisionOutcome,
  type StudioView,
  type WorkflowCase,
  type WorkflowClient,
} from "../../../../frontend/src/api";
import { orderResolutionProfile } from "../../../../frontend/src/order-resolution";
import { WorkflowWorkspace } from "../../../../frontend/src/workspace";

const caseId = "80000000-0000-4000-8000-000000000008";
const record: WorkflowCase = {
  id: caseId,
  correlation_id: caseId,
  status: "pending",
  decision: "pending",
  payload: {
    proposal: {
      version: 3,
      action: "partial_refund_10",
      destination_id: "synthetic",
      approval_required: true,
    },
  },
  decision_handle: "synthetic-handle",
  decision_channel: "api",
  execution_complete: false,
  failure_code: null,
};
const timestamp = "2026-01-01T00:00:00Z";
function projection(
  allowedDecisions: DecisionOutcome[],
  reason: StudioView["decision_availability"]["reason"] = allowedDecisions.length
    ? "eligible"
    : "not_authorized",
): StudioView {
  return {
    schema_version: "workflow-studio/2",
    case_id: caseId,
    approval_required: true,
    latest_output: {
      state: "awaiting_review",
      proposal: { version: 3, action: "partial_refund_10", amount: "9.10", currency: "USD" },
      verified_actions: [],
      failure_code: null,
    },
    decision_availability: {
      allowed: allowedDecisions.length > 0,
      reason,
      allowed_decisions: allowedDecisions,
    },
  };
}
function clientWithView(studioView?: WorkflowClient["studioView"]): WorkflowClient {
  return {
    submit: vi.fn(),
    read: vi.fn().mockResolvedValue(record),
    studioSubmissionCapabilities: vi.fn().mockResolvedValue({
      schema_version: "workflow-studio-capabilities/1",
      approval_mode: "assigned_reviewer",
    }),
    decide: vi.fn().mockImplementation(async (_id: string, decision: DecisionOutcome) => ({
      ...record,
      status: decision,
      decision,
      execution_complete: true,
    })),
    listHistory: vi.fn().mockResolvedValue({
      schema_version: "workflow-history/1",
      items: [
        {
          id: caseId,
          status: "pending",
          decision: "pending",
          created_at: timestamp,
          updated_at: timestamp,
        },
      ],
      next_cursor: null,
    }),
    activity: vi
      .fn()
      .mockResolvedValue({ schema_version: "workflow-activity/1", items: [], next_cursor: null }),
    ...(studioView ? { studioView } : {}),
  };
}
async function selectCase(client: WorkflowClient) {
  render(
    <WorkflowWorkspace
      signedIn
      profile={orderResolutionProfile}
      client={client}
      signIn={vi.fn()}
      signOut={vi.fn()}
    />,
  );
  fireEvent.click(await screen.findByRole("button", { name: new RegExp(caseId) }));
}

describe("Order Resolution decision-specific availability", () => {
  it.each(["assigned_reviewer", "app_users"] as const)(
    "uses case eligibility rather than the %s submission default",
    async (approval_mode) => {
      const client = clientWithView(async () => projection(["approved"]));
      client.studioSubmissionCapabilities = vi.fn().mockResolvedValue({
        schema_version: "workflow-studio-capabilities/1",
        approval_mode,
      });
      await selectCase(client);
      expect(await screen.findByRole("button", { name: "Approve" })).toBeEnabled();
      expect(screen.getByRole("button", { name: "Reject" })).toBeDisabled();
    },
  );

  it("allows an eligible existing case to be decided even when the new-submission capability is unavailable", async () => {
    const client = clientWithView(async () => projection(["approved"]));
    client.studioSubmissionCapabilities = vi.fn().mockRejectedValue(new Error("Unavailable"));
    await selectCase(client);
    expect(await screen.findByRole("button", { name: "Approve" })).toBeEnabled();
    expect(screen.getByRole("button", { name: "Submit issue" })).toBeDisabled();
  });

  it("requests v2 and hides both decisions when no grant is available", async () => {
    const studioView = vi.fn(
      async (_id: string, _options?: { signal?: AbortSignal; schemaVersion?: 2 }) => projection([]),
    );
    const client = clientWithView(studioView);
    await selectCase(client);
    await screen.findByText("Decision availability: not authorized.");
    expect(studioView).toHaveBeenCalledWith(caseId, {
      schemaVersion: 2,
      signal: expect.any(AbortSignal),
    });
    expect(screen.queryByRole("button", { name: "Approve" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Reject" })).not.toBeInTheDocument();
    expect(client.decide).not.toHaveBeenCalled();
  });

  it.each([
    ["approved", "Approve", "Reject"],
    ["rejected", "Reject", "Approve"],
  ] as const)(
    "enables only the granted %s outcome and submits its exact binding",
    async (decision, allowed, denied) => {
      const client = clientWithView(async () => projection([decision]));
      await selectCase(client);
      const allowedButton = await screen.findByRole("button", { name: allowed });
      const deniedButton = screen.getByRole("button", { name: denied });
      expect(allowedButton).toBeEnabled();
      expect(deniedButton).toBeDisabled();
      fireEvent.click(deniedButton);
      expect(client.decide).not.toHaveBeenCalled();
      fireEvent.click(allowedButton);
      await waitFor(() => expect(client.decide).toHaveBeenCalledOnce());
      expect(client.decide).toHaveBeenCalledWith(caseId, decision, {
        proposal_version: 3,
        action: "partial_refund_10",
        destination_id: "synthetic",
        handle: "synthetic-handle",
        channel: "api",
      });
    },
  );

  it.each(["expired", "unavailable"] as const)(
    "removes granted controls after %s availability",
    async (state) => {
      const studioView = vi.fn().mockResolvedValueOnce(projection(["approved"]));
      if (state === "expired") studioView.mockResolvedValue(projection([]));
      else
        studioView.mockRejectedValue(
          new WorkflowClientError("Decision availability is unavailable."),
        );
      const client = clientWithView(studioView);
      await selectCase(client);
      expect(await screen.findByRole("button", { name: "Approve" })).toBeEnabled();
      await act(async () => {
        fireEvent.click(screen.getByRole("button", { name: "Refresh" }));
      });
      if (state === "expired") await screen.findByText("Decision availability: not authorized.");
      else await screen.findByText("Decision availability is unavailable.");
      expect(screen.queryByRole("button", { name: "Approve" })).not.toBeInTheDocument();
      expect(screen.queryByRole("button", { name: "Reject" })).not.toBeInTheDocument();
      expect(client.decide).not.toHaveBeenCalled();
    },
  );

  it("removes a previously granted outcome on the next expiry refresh", async () => {
    vi.useFakeTimers();
    try {
      const studioView = vi
        .fn()
        .mockResolvedValueOnce(projection(["approved"]))
        .mockResolvedValue(projection([]));
      const client = clientWithView(studioView);
      const { unmount } = render(
        <WorkflowWorkspace
          signedIn
          profile={orderResolutionProfile}
          client={client}
          signIn={vi.fn()}
          signOut={vi.fn()}
        />,
      );
      await act(async () => {
        await vi.advanceTimersByTimeAsync(0);
      });
      await act(async () => {
        fireEvent.click(screen.getByRole("button", { name: new RegExp(caseId) }));
        await vi.advanceTimersByTimeAsync(0);
      });
      expect(screen.getByRole("button", { name: "Approve" })).toBeEnabled();
      await act(async () => {
        await vi.advanceTimersByTimeAsync(5_000);
      });
      expect(screen.getByText("Decision availability: not authorized.")).toBeVisible();
      expect(screen.queryByRole("button", { name: "Approve" })).not.toBeInTheDocument();
      expect(client.decide).not.toHaveBeenCalled();
      unmount();
    } finally {
      vi.useRealTimers();
    }
  });

  it("fails closed if the opted-in client cannot read authoritative availability", async () => {
    const client = clientWithView();
    await selectCase(client);
    await screen.findByText("Authoritative decision availability is unavailable.");
    expect(screen.queryByRole("button", { name: "Approve" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Reject" })).not.toBeInTheDocument();
    expect(client.decide).not.toHaveBeenCalled();
  });

  it("preserves v1 eligibility when an older service returns its valid v1 view", async () => {
    const v1: StudioView = {
      ...projection(["approved"]),
      schema_version: "workflow-studio/1",
      decision_availability: { allowed: true, reason: "eligible" },
    };
    const client = clientWithView(async () => v1);
    await selectCase(client);
    expect(await screen.findByRole("button", { name: "Approve" })).toBeEnabled();
    expect(screen.getByRole("button", { name: "Reject" })).toBeEnabled();
  });
});
