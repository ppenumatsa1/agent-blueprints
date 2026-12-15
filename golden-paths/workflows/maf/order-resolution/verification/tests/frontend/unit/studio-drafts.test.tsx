import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import {
  WorkflowClientError,
  type WorkflowCase,
  type WorkflowClient,
} from "../../../../frontend/src/api";
import { defaultWorkflowStudioProfile } from "../../../../frontend/src/default-profile";
import type { WorkflowStudioProfile } from "../../../../frontend/src/studio-profile";
import { WorkflowWorkspace } from "../../../../frontend/src/workspace";

const id = "80000000-0000-4000-8000-000000000008";
const reviewer = "40000000-0000-4000-8000-000000000004";
const record: WorkflowCase = {
  id,
  correlation_id: id,
  status: "pending",
  decision: "pending",
  payload: {},
  execution_complete: false,
  failure_code: null,
};
const profile: WorkflowStudioProfile = {
  ...defaultWorkflowStudioProfile,
  panels: { metadata: false, evidence: false, protocol: false, testTools: true },
  useCaseCatalog: {
    schema_version: "workflow-use-cases/1",
    status: "available",
    scenario_set: "fixture",
    cases: [
      {
        id: "INPUT-1",
        title: "Data-only input",
        fields: [],
        payload: { order: { amount: "12.00" } },
      },
    ],
  },
};
function setup(overrides: Partial<WorkflowClient> = {}, selectedProfile = profile) {
  const client: WorkflowClient = {
    submit: vi.fn().mockResolvedValue(record),
    read: vi.fn().mockResolvedValue(record),
    decide: vi.fn().mockResolvedValue(record),
    listHistory: vi.fn().mockResolvedValue({
      schema_version: "workflow-history/1",
      items: [
        {
          id,
          status: "pending",
          decision: "pending",
          created_at: "2026-01-01T00:00:00Z",
          updated_at: "2026-01-01T00:00:00Z",
        },
      ],
      next_cursor: null,
    }),
    activity: vi
      .fn()
      .mockResolvedValue({ schema_version: "workflow-activity/1", items: [], next_cursor: null }),
    ...overrides,
  };
  render(
    <WorkflowWorkspace
      signedIn
      client={client}
      profile={selectedProfile}
      signIn={vi.fn()}
      signOut={vi.fn()}
    />,
  );
  return client;
}
function editDraft() {
  fireEvent.change(screen.getByLabelText("Reviewer object ID"), { target: { value: reviewer } });
  fireEvent.change(screen.getByLabelText("Request data (JSON)"), {
    target: { value: '{"draft":true}' },
  });
}
function submit() {
  fireEvent.click(screen.getByRole("button", { name: "Submit request" }));
}
async function select() {
  fireEvent.click(await screen.findByRole("button", { name: new RegExp(id) }));
  await screen.findByRole("status", { name: "Case status: pending" });
}

describe("independent studio shell and drafts", () => {
  it("preserves unsent input and advanced disclosure while inspecting history", async () => {
    const client = setup();
    editDraft();
    fireEvent.click(screen.getByText("Advanced: edit request JSON"));
    await select();
    expect(screen.getByLabelText("Reviewer object ID")).toHaveValue(reviewer);
    expect(screen.getByLabelText("Request data (JSON)")).toHaveValue('{"draft":true}');
    expect(screen.getByLabelText("Request data (JSON)")).toBeVisible();
    expect(client.submit).not.toHaveBeenCalled();
    expect(client.decide).not.toHaveBeenCalled();
  });

  it("New Run resets selection, draft, editor, example, errors and focuses the composer", async () => {
    setup();
    await select();
    fireEvent.change(screen.getByLabelText("Synthetic use case"), { target: { value: "INPUT-1" } });
    fireEvent.click(screen.getByRole("button", { name: "Load use case" }));
    fireEvent.change(screen.getByLabelText("Reviewer object ID"), { target: { value: "invalid" } });
    submit();
    await screen.findByRole("alert");
    fireEvent.click(screen.getByRole("button", { name: "New Run" }));
    expect(screen.queryByRole("status", { name: "Case status: pending" })).not.toBeInTheDocument();
    expect(screen.getByLabelText("Reviewer object ID")).toHaveValue("");
    expect(screen.getByLabelText("Request data (JSON)")).toHaveValue("{}");
    expect(screen.getByLabelText("Synthetic use case")).toHaveValue("");
    expect(screen.queryByLabelText("order amount")).not.toBeInTheDocument();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "New request" })).toHaveFocus();
    // New Run remains usable even before the first submission.
    expect(screen.getByRole("button", { name: "New Run" })).toBeEnabled();
  });

  it("Clear only resets the draft and preserves the selected case", async () => {
    setup();
    editDraft();
    await select();
    fireEvent.click(screen.getByRole("button", { name: "Clear" }));
    expect(screen.getByRole("status", { name: "Case status: pending" })).toBeVisible();
    expect(screen.getByLabelText("Reviewer object ID")).toHaveValue("");
    expect(screen.getByLabelText("Request data (JSON)")).toHaveValue("{}");
  });

  it("reuses a failed submission key, but Clear and edited drafts receive new keys", async () => {
    const submitMock = vi.fn().mockRejectedValue(new WorkflowClientError("Try again."));
    setup({ submit: submitMock });
    editDraft();
    submit();
    await screen.findByRole("alert");
    const key = submitMock.mock.calls[0][2];
    submit();
    await waitFor(() => expect(submitMock).toHaveBeenCalledTimes(2));
    await waitFor(() => expect(screen.getByRole("button", { name: "Clear" })).toBeEnabled());
    expect(submitMock.mock.calls[1][2]).toBe(key);
    fireEvent.click(screen.getByRole("button", { name: "Clear" }));
    editDraft();
    submit();
    await waitFor(() => expect(submitMock).toHaveBeenCalledTimes(3));
    await waitFor(() => expect(screen.getByRole("button", { name: "Clear" })).toBeEnabled());
    expect(submitMock.mock.calls[2][2]).not.toBe(key);
    fireEvent.change(screen.getByLabelText("Request data (JSON)"), {
      target: { value: '{"changed":true}' },
    });
    submit();
    await waitFor(() => expect(submitMock).toHaveBeenCalledTimes(4));
    expect(submitMock.mock.calls[3][2]).not.toBe(submitMock.mock.calls[2][2]);
  });

  it("loads Test Tools input without effects, keeps the runner honest and unmounts excluded panels", async () => {
    const client = setup();
    await select();
    fireEvent.click(screen.getByText("Test Tools", { selector: "summary" }));
    fireEvent.click(screen.getByRole("button", { name: "Load input INPUT-1" }));
    expect(screen.getByLabelText("order amount")).toHaveValue("12.00");
    expect(screen.getByRole("status", { name: "Case status: pending" })).toBeVisible();
    expect(screen.getByRole("button", { name: "Run all" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Run case INPUT-1" })).toBeDisabled();
    expect(screen.getByText(/No checks have run/)).toBeVisible();
    expect(screen.queryByLabelText("Case metadata")).not.toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "Evidence" })).not.toBeInTheDocument();
    expect(client.submit).not.toHaveBeenCalled();
    expect(client.decide).not.toHaveBeenCalled();
  });

  it("preserves the selected request intent when loading and submitting a Test Tools input", async () => {
    const client = setup(
      {},
      {
        ...profile,
        requestIntent: {
          field: "summary_intent",
          label: "Information to request",
          options: [{ label: "Payment summary", value: "payment_summary" }],
        },
      },
    );
    fireEvent.change(screen.getByLabelText("Information to request"), {
      target: { value: "payment_summary" },
    });
    fireEvent.click(screen.getByText("Test Tools", { selector: "summary" }));
    fireEvent.click(screen.getByRole("button", { name: "Load input INPUT-1" }));
    expect(screen.getByLabelText("Information to request")).toHaveValue("payment_summary");
    fireEvent.change(screen.getByLabelText("Reviewer object ID"), { target: { value: reviewer } });
    submit();
    await waitFor(() =>
      expect(client.submit).toHaveBeenCalledWith(
        reviewer,
        { order: { amount: "12.00" }, summary_intent: "payment_summary" },
        expect.any(String),
      ),
    );
  });

  it("preserves default profile metadata and evidence fallback", async () => {
    setup({}, defaultWorkflowStudioProfile);
    await select();
    expect(screen.getByLabelText("Case metadata")).toBeVisible();
    expect(screen.getByText("Evidence is not available for this workflow.")).toBeVisible();
    expect(screen.queryByText("Test Tools", { selector: "summary" })).not.toBeInTheDocument();
  });

  it("removes decision controls on authorization denial", async () => {
    const client = setup({
      decide: vi.fn().mockRejectedValue(new WorkflowClientError("Access denied.", true)),
    });
    await select();
    fireEvent.click(screen.getByRole("button", { name: "Approve" }));
    await screen.findByRole("alert");
    expect(screen.queryByRole("button", { name: "Approve" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Reject" })).not.toBeInTheDocument();
    expect(client.decide).toHaveBeenCalledOnce();
  });
});
