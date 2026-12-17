import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import {
  WorkflowClientError,
  type StudioSubmissionCapabilities,
  type WorkflowCase,
  type WorkflowClient,
} from "../../../../frontend/src/api";
import { orderResolutionProfile } from "../../../../frontend/src/order-resolution";
import { WorkflowWorkspace } from "../../../../frontend/src/workspace";

const reviewer = "40000000-0000-4000-8000-000000000004";
const record: WorkflowCase = {
  id: "80000000-0000-4000-8000-000000000008",
  correlation_id: "80000000-0000-4000-8000-000000000008",
  status: "created",
  decision: "pending",
  payload: {},
  execution_complete: false,
  failure_code: null,
};
const capability = (
  approval_mode: StudioSubmissionCapabilities["approval_mode"],
): StudioSubmissionCapabilities => ({
  schema_version: "workflow-studio-capabilities/1",
  approval_mode,
});
function client(overrides: Partial<WorkflowClient> = {}): WorkflowClient {
  return {
    submit: vi.fn().mockResolvedValue(record),
    read: vi.fn().mockResolvedValue(record),
    decide: vi.fn(),
    listHistory: vi
      .fn()
      .mockResolvedValue({ schema_version: "workflow-history/1", items: [], next_cursor: null }),
    activity: vi
      .fn()
      .mockResolvedValue({ schema_version: "workflow-activity/1", items: [], next_cursor: null }),
    ...overrides,
  };
}
function workspace(api: WorkflowClient) {
  return (
    <WorkflowWorkspace
      signedIn
      profile={orderResolutionProfile}
      client={api}
      signIn={vi.fn()}
      signOut={vi.fn()}
    />
  );
}

describe("server-selected submission policy", () => {
  it("allows a cold-start policy read without enabling submissions early or replaying writes", async () => {
    vi.useFakeTimers();
    try {
      const read = vi.fn().mockImplementation(
        () =>
          new Promise((resolve) => {
            setTimeout(() => resolve(capability("app_users")), 30_000);
          }),
      );
      const api = client({ studioSubmissionCapabilities: read });
      const { unmount } = render(workspace(api));
      await act(async () => {
        await vi.advanceTimersByTimeAsync(20_000);
      });
      expect(screen.getByRole("button", { name: "Submit issue" })).toBeDisabled();
      expect(
        screen.queryByText(/Submission policy is unavailable or invalid/),
      ).not.toBeInTheDocument();
      await act(async () => {
        await vi.advanceTimersByTimeAsync(10_000);
      });
      expect(screen.getByRole("button", { name: "Submit issue" })).toBeEnabled();
      expect(read).toHaveBeenCalledTimes(1);
      expect(read.mock.calls[0][0].signal.aborted).toBe(false);
      expect(api.submit).not.toHaveBeenCalled();
      expect(api.decide).not.toHaveBeenCalled();
      unmount();
    } finally {
      vi.useRealTimers();
    }
  });

  it("stops a demo batch on an unconfirmed start and does not resend that case", async () => {
    const submit = vi
      .fn()
      .mockResolvedValueOnce(record)
      .mockRejectedValueOnce(new WorkflowClientError("Hosted outcome unknown."));
    const api = client({
      studioSubmissionCapabilities: vi.fn().mockResolvedValue(capability("app_users")),
      submit,
    });
    render(workspace(api));
    fireEvent.click(screen.getByText("Test Tools", { selector: "summary" }));
    fireEvent.click(await screen.findByRole("button", { name: "Start all demo cases" }));
    await screen.findByText("Start not confirmed. Check Workflow history before retrying.");
    expect(screen.getByRole("alert")).toHaveTextContent("ORS-002: Hosted outcome unknown.");
    expect(screen.getByRole("button", { name: "Open demo ORS-001" })).toBeVisible();
    expect(screen.queryByRole("button", { name: "Start demo ORS-002" })).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Start demo ORS-003" })).toBeEnabled();
    expect(submit).toHaveBeenCalledTimes(2);
    expect(submit.mock.calls[0][2]).not.toBe(submit.mock.calls[1][2]);
    expect(api.decide).not.toHaveBeenCalled();
  });

  it("uses shared mode without a reviewer and reuses an ambiguous submission key", async () => {
    const submit = vi.fn().mockRejectedValue(new WorkflowClientError("Try again."));
    const api = client({
      studioSubmissionCapabilities: vi.fn().mockResolvedValue(capability("app_users")),
      submit,
    });
    render(workspace(api));
    await waitFor(() => expect(screen.getByRole("button", { name: "Submit issue" })).toBeEnabled());
    expect(screen.queryByLabelText("Reviewer object ID")).not.toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Order issue data (JSON)"), {
      target: { value: '{"order":"synthetic"}' },
    });
    fireEvent.click(screen.getByRole("button", { name: "Submit issue" }));
    await screen.findByText("Try again.");
    fireEvent.click(screen.getByRole("button", { name: "Submit issue" }));
    await waitFor(() => expect(submit).toHaveBeenCalledTimes(2));
    expect(submit.mock.calls[0]).toEqual([null, { order: "synthetic" }, expect.any(String)]);
    expect(submit.mock.calls[1][2]).toBe(submit.mock.calls[0][2]);
  });

  it("requires and sends the reviewer in strict mode", async () => {
    const api = client({
      studioSubmissionCapabilities: vi.fn().mockResolvedValue(capability("assigned_reviewer")),
    });
    render(workspace(api));
    const input = await screen.findByLabelText("Reviewer object ID");
    expect(screen.queryByText("Interactive demo workflows")).not.toBeInTheDocument();
    expect(input).toBeRequired();
    fireEvent.change(input, { target: { value: reviewer } });
    fireEvent.click(screen.getByRole("button", { name: "Submit issue" }));
    await waitFor(() => expect(api.submit).toHaveBeenCalledWith(reviewer, {}, expect.any(String)));
  });

  it.each(["missing", "failed", "invalid"] as const)(
    "fails closed and preserves drafts when capability is %s",
    async (failure) => {
      const read =
        failure === "failed"
          ? vi.fn().mockRejectedValue(new Error("network"))
          : failure === "invalid"
            ? vi.fn().mockResolvedValue({
                schema_version: "workflow-studio-capabilities/1",
                approval_mode: "unknown",
              })
            : undefined;
      const api = client({ studioSubmissionCapabilities: read });
      render(workspace(api));
      await screen.findByText(/Submission policy is unavailable or invalid/);
      fireEvent.change(screen.getByLabelText("Order issue data (JSON)"), {
        target: { value: '{"draft":true}' },
      });
      expect(screen.getByRole("button", { name: "Submit issue" })).toBeDisabled();
      expect(api.submit).not.toHaveBeenCalled();
      api.studioSubmissionCapabilities = vi.fn().mockResolvedValue(capability("app_users"));
      fireEvent.click(screen.getByRole("button", { name: "Retry submission policy" }));
      await waitFor(() =>
        expect(screen.getByRole("button", { name: "Submit issue" })).toBeEnabled(),
      );
      expect(screen.getByLabelText("Order issue data (JSON)")).toHaveValue('{"draft":true}');
    },
  );

  it("ignores an older client's late capability after a client switch", async () => {
    let resolve!: (value: StudioSubmissionCapabilities) => void;
    const old = client({
      studioSubmissionCapabilities: vi.fn().mockReturnValue(
        new Promise((done) => {
          resolve = done;
        }),
      ),
    });
    const next = client({
      studioSubmissionCapabilities: vi.fn().mockResolvedValue(capability("assigned_reviewer")),
    });
    const { rerender } = render(workspace(old));
    rerender(workspace(next));
    expect(await screen.findByLabelText("Reviewer object ID")).toBeRequired();
    await act(async () => {
      resolve(capability("app_users"));
    });
    expect(screen.getByLabelText("Reviewer object ID")).toBeRequired();
    expect(screen.getByRole("button", { name: "Submit issue" })).toBeEnabled();
  });

  it("reports a safe authentication reason while keeping submissions disabled", async () => {
    const api = client({
      studioSubmissionCapabilities: vi
        .fn()
        .mockRejectedValue(new WorkflowClientError("Your session is invalid or expired.", true)),
    });
    render(workspace(api));
    expect(await screen.findByText("Your session is invalid or expired.")).toBeVisible();
    expect(screen.getByRole("button", { name: "Submit issue" })).toBeDisabled();
    expect(api.submit).not.toHaveBeenCalled();
  });

  it("refreshes policy without changing the retry key for the same draft", async () => {
    const read = vi
      .fn()
      .mockResolvedValueOnce(capability("assigned_reviewer"))
      .mockResolvedValue(capability("app_users"));
    const submit = vi.fn().mockRejectedValue(new WorkflowClientError("Try again."));
    const api = client({ studioSubmissionCapabilities: read, submit });
    render(workspace(api));
    fireEvent.change(await screen.findByLabelText("Reviewer object ID"), {
      target: { value: reviewer },
    });
    fireEvent.click(screen.getByRole("button", { name: "Submit issue" }));
    await screen.findByText("Try again.");
    fireEvent.click(screen.getByRole("button", { name: "Refresh" }));
    await waitFor(() => expect(read).toHaveBeenCalledTimes(2));
    await waitFor(() =>
      expect(screen.queryByLabelText("Reviewer object ID")).not.toBeInTheDocument(),
    );
    fireEvent.click(screen.getByRole("button", { name: "Submit issue" }));
    await waitFor(() => expect(submit).toHaveBeenCalledTimes(2));
    expect(submit.mock.calls[0][0]).toBe(reviewer);
    expect(submit.mock.calls[1][0]).toBeNull();
    expect(submit.mock.calls[1][2]).toBe(submit.mock.calls[0][2]);
  });

  it("bounds an unresponsive policy read and recovers only on manual retry", async () => {
    vi.useFakeTimers();
    try {
      const read = vi
        .fn()
        .mockReturnValueOnce(new Promise(() => {}))
        .mockResolvedValueOnce(capability("app_users"));
      const api = client({
        studioSubmissionCapabilities: read,
      });
      const { unmount } = render(workspace(api));
      fireEvent.change(screen.getByLabelText("Order issue data (JSON)"), {
        target: { value: '{"draft":true}' },
      });
      expect(screen.getByRole("button", { name: "Submit issue" })).toBeDisabled();
      await act(async () => {
        await vi.advanceTimersByTimeAsync(59_999);
      });
      expect(
        screen.queryByText(/Submission policy is unavailable or invalid/),
      ).not.toBeInTheDocument();
      expect(read.mock.calls[0][0].signal.aborted).toBe(false);
      await act(async () => {
        await vi.advanceTimersByTimeAsync(1);
      });
      expect(screen.getByText(/Submission policy is unavailable or invalid/)).toBeVisible();
      expect(screen.getByText("Submission policy request timed out.")).toBeVisible();
      expect(read.mock.calls[0][0].signal.aborted).toBe(true);
      expect(screen.getByRole("button", { name: "Submit issue" })).toBeDisabled();
      await act(async () => {
        await vi.advanceTimersByTimeAsync(60_000);
      });
      expect(read).toHaveBeenCalledTimes(1);
      fireEvent.click(screen.getByRole("button", { name: "Retry submission policy" }));
      await act(async () => {
        await Promise.resolve();
      });
      expect(read).toHaveBeenCalledTimes(2);
      expect(screen.getByRole("button", { name: "Submit issue" })).toBeEnabled();
      expect(screen.getByLabelText("Order issue data (JSON)")).toHaveValue('{"draft":true}');
      expect(api.submit).not.toHaveBeenCalled();
      expect(api.decide).not.toHaveBeenCalled();
      unmount();
    } finally {
      vi.useRealTimers();
    }
  });
});
