import { CacheLookupPolicy, InteractionStatus } from "@azure/msal-browser";
import { act, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";

import { AuthenticatedApplication } from "../../../../frontend/src/authenticated-app";

const useMsal = vi.hoisted(() => vi.fn());
vi.mock("@azure/msal-react", () => ({ useMsal }));

afterEach(() => {
  vi.unstubAllGlobals();
  vi.clearAllMocks();
});

it("keeps an in-flight submission policy read across authentication status updates", async () => {
  const account = {
    homeAccountId: "home",
    tenantId: "tenant",
    localAccountId: "user",
    username: "synthetic@example.test",
  };
  const instance = {
    getActiveAccount: vi.fn().mockReturnValue(account),
    getAllAccounts: vi.fn().mockReturnValue([account]),
    acquireTokenSilent: vi.fn().mockResolvedValue({ accessToken: "synthetic-token" }),
  };
  const config = {
    tenantId: "10000000-0000-4000-8000-000000000001",
    clientId: "20000000-0000-4000-8000-000000000002",
    scopes: { read: "read", write: "write", approve: "approve" },
  };
  let finishPolicy!: (response: Response) => void;
  const policy = new Promise<Response>((resolve) => {
    finishPolicy = resolve;
  });
  const fetcher = vi.fn((path: string) => {
    if (path === "/api/studio/capabilities") return policy;
    if (path.startsWith("/api/studio/cases?"))
      return Promise.resolve(
        Response.json({
          schema_version: "workflow-history/2",
          items: [],
          next_cursor: null,
        }),
      );
    throw new Error("Unexpected synthetic endpoint.");
  });
  vi.stubGlobal("fetch", fetcher);
  useMsal.mockReturnValue({ instance, accounts: [account], inProgress: InteractionStatus.None });
  const { rerender } = render(<AuthenticatedApplication config={config} />);
  await waitFor(() =>
    expect(fetcher.mock.calls.filter(([path]) => path === "/api/studio/capabilities")).toHaveLength(
      1,
    ),
  );
  useMsal.mockReturnValue({
    instance,
    accounts: [{ ...account }],
    inProgress: InteractionStatus.AcquireToken,
  });
  rerender(<AuthenticatedApplication config={config} />);
  await act(async () => {
    await Promise.resolve();
  });
  expect(fetcher.mock.calls.filter(([path]) => path === "/api/studio/capabilities")).toHaveLength(
    1,
  );
  await act(async () => {
    finishPolicy(
      Response.json({
        schema_version: "workflow-studio-capabilities/1",
        approval_mode: "app_users",
      }),
    );
  });
  useMsal.mockReturnValue({ instance, accounts: [account], inProgress: InteractionStatus.None });
  rerender(<AuthenticatedApplication config={config} />);
  await waitFor(() => expect(screen.getByRole("button", { name: "Submit issue" })).toBeEnabled());
  expect(fetcher.mock.calls.filter(([path]) => path === "/api/studio/capabilities")).toHaveLength(
    1,
  );
});

it("runs a synthetic authenticated UI flow with server-gated decisions", async () => {
  const id = "80000000-0000-4000-8000-000000000008";
  const reviewer = "90000000-0000-4000-8000-000000000009";
  const account = {
    homeAccountId: "home",
    tenantId: "tenant",
    localAccountId: "user",
    username: "synthetic@example.test",
  };
  const instance = {
    getActiveAccount: vi.fn().mockReturnValue(account),
    getAllAccounts: vi.fn().mockReturnValue([account]),
    acquireTokenSilent: vi.fn().mockImplementation(async ({ scopes }: { scopes: string[] }) => ({
      accessToken: `token-${scopes[0]}`,
    })),
  };
  useMsal.mockReturnValue({ instance, accounts: [account], inProgress: InteractionStatus.None });
  const config = {
    tenantId: "10000000-0000-4000-8000-000000000001",
    clientId: "20000000-0000-4000-8000-000000000002",
    scopes: { read: "read", write: "write", approve: "approve" },
  };
  const proposal = {
    version: 3,
    action: "partial_refund_10",
    destination_id: "synthetic",
    approval_required: true,
  };
  const record = {
    id,
    correlation_id: id,
    status: "pending",
    decision: "pending",
    payload: { proposal },
    decision_handle: null,
    decision_channel: "api",
    execution_complete: false,
    failure_code: null,
  };
  const bound = { ...record, decision_handle: "synthetic-handle" };
  const decisionRequests: Array<Record<string, unknown>> = [];
  let submitted = false;
  const fetcher = vi.fn(async (path: string, options: RequestInit) => {
    const headers = options.headers as Record<string, string>;
    const method = options.method ?? "GET";
    if (path === "/api/studio/capabilities") {
      expect(headers.Authorization).toBe("Bearer token-read");
      return Response.json({
        schema_version: "workflow-studio-capabilities/1",
        approval_mode: "assigned_reviewer",
      });
    }
    if (path === "/api/cases" && method === "POST") {
      expect(headers.Authorization).toBe("Bearer token-write");
      expect(headers["Idempotency-Key"]).toBeTruthy();
      expect(JSON.parse(String(options.body))).toMatchObject({
        reviewer_id: reviewer,
        payload: { order: { id: "ORDER-LOW", amount: "91.00" } },
      });
      submitted = true;
      return Response.json(record);
    }
    if (path.startsWith("/api/studio/cases?")) {
      expect(headers.Authorization).toBe("Bearer token-read");
      return Response.json({
        schema_version: "workflow-history/2",
        items: submitted
          ? [
              {
                id,
                status: "pending",
                decision: null,
                input_summary: "Synthetic order issue",
                execution_complete: false,
                approval_required: true,
                created_at: "2026-01-01T00:00:00Z",
                updated_at: "2026-01-01T00:00:00Z",
              },
            ]
          : [],
        next_cursor: null,
      });
    }
    if (path === `/api/cases/${id}`) {
      expect(headers.Authorization).toBe("Bearer token-read");
      return Response.json(bound);
    }
    if (path === `/api/studio/cases/${id}?schema_version=2`) {
      expect(headers.Authorization).toBe("Bearer token-read");
      return Response.json({
        schema_version: "workflow-studio/1",
        case_id: id,
        approval_required: true,
        latest_output: {
          state: "awaiting_review",
          proposal: { version: 3, action: "partial_refund_10", amount: "9.10", currency: "USD" },
          verified_actions: [],
          failure_code: null,
        },
        decision_availability: { allowed: true, reason: "eligible" },
      });
    }
    if (path.startsWith(`/api/studio/cases/${id}/events?`)) {
      expect(headers.Authorization).toBe("Bearer token-read");
      return new Response(null, { status: 404 });
    }
    if (path.startsWith(`/api/studio/cases/${id}/steps?`)) {
      return Response.json({
        schema_version: "workflow-steps/1",
        items: [],
        next_cursor: null,
        completeness: "legacy_lifecycle_only",
      });
    }
    if (path.startsWith(`/api/cases/${id}/activity?`)) {
      expect(headers.Authorization).toBe("Bearer token-read");
      return Response.json({
        schema_version: "workflow-activity/1",
        items: [{ type: "review_requested", created_at: "2026-01-01T00:00:00Z" }],
        next_cursor: null,
      });
    }
    if (path.endsWith("/activity/stream")) {
      expect(headers.Authorization).toBe("Bearer token-read");
      return new Response(null, { status: 503 });
    }
    if (path === `/api/cases/${id}/decision` && method === "POST") {
      expect(headers.Authorization).toBe("Bearer token-approve");
      const body = JSON.parse(String(options.body)) as Record<string, unknown>;
      decisionRequests.push(body);
      if (body.decision === "approved") return new Response(null, { status: 403 });
      return Response.json({
        ...bound,
        status: "rejected",
        decision: "rejected",
        execution_complete: true,
      });
    }
    throw new Error(`Unexpected mocked endpoint: ${method} ${path}`);
  });
  vi.stubGlobal("fetch", fetcher);

  render(<AuthenticatedApplication config={config} />);
  expect(screen.getByText("Signed in as synthetic@example.test")).toBeVisible();
  await screen.findByText("No workflows found.");
  await userEvent.selectOptions(screen.getByLabelText("Synthetic use case"), "ORS-001");
  await userEvent.click(screen.getByRole("button", { name: "Load use case" }));
  await userEvent.clear(screen.getByLabelText("order amount"));
  await userEvent.type(screen.getByLabelText("order amount"), "91.00");
  expect(
    fetcher.mock.calls.filter(
      ([path, options]) => path === "/api/cases" && options.method === "POST",
    ),
  ).toHaveLength(0);
  expect(decisionRequests).toHaveLength(0);

  await userEvent.type(await screen.findByLabelText("Reviewer object ID"), reviewer);
  await userEvent.click(screen.getByRole("button", { name: "Submit issue" }));
  await screen.findByRole("status", { name: "Case status: pending" });
  expect(screen.queryByRole("button", { name: "Approve" })).not.toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Reject" })).not.toBeInTheDocument();
  await screen.findByText("Review requested");
  await userEvent.click(await screen.findByRole("button", { name: new RegExp(id) }));
  await userEvent.click(await screen.findByRole("button", { name: "Approve" }));
  expect(await screen.findByRole("alert")).toHaveTextContent(
    "You are not authorized for this record.",
  );
  expect(screen.queryByRole("button", { name: "Approve" })).not.toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Reject" })).not.toBeInTheDocument();
  await userEvent.click(await screen.findByRole("button", { name: new RegExp(id) }));
  await userEvent.click(await screen.findByRole("button", { name: "Reject" }));
  expect(await screen.findByRole("status", { name: "Case status: rejected" })).toBeVisible();
  expect(decisionRequests).toEqual(
    ["approved", "rejected"].map((decision) => ({
      decision,
      proposal_version: 3,
      action: "partial_refund_10",
      destination_id: "synthetic",
      handle: "synthetic-handle",
      channel: "api",
    })),
  );
  await waitFor(() =>
    expect(instance.acquireTokenSilent).toHaveBeenCalledWith({
      account,
      scopes: ["approve"],
      cacheLookupPolicy: CacheLookupPolicy.AccessTokenAndRefreshToken,
    }),
  );
});

it("requests v2 and submits only the outcome granted to the synthetic actor", async () => {
  const id = "80000000-0000-4000-8000-000000000008";
  const account = {
    homeAccountId: "home",
    tenantId: "tenant",
    localAccountId: "user",
    username: "synthetic@example.test",
  };
  const instance = {
    getActiveAccount: vi.fn().mockReturnValue(account),
    getAllAccounts: vi.fn().mockReturnValue([account]),
    acquireTokenSilent: vi.fn().mockImplementation(async ({ scopes }: { scopes: string[] }) => ({
      accessToken: `token-${scopes[0]}`,
    })),
  };
  useMsal.mockReturnValue({ instance, accounts: [account], inProgress: InteractionStatus.None });
  const config = {
    tenantId: "10000000-0000-4000-8000-000000000001",
    clientId: "20000000-0000-4000-8000-000000000002",
    scopes: { read: "read", write: "write", approve: "approve" },
  };
  const record = {
    id,
    correlation_id: id,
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
  const decisions: Array<Record<string, unknown>> = [];
  const fetcher = vi.fn(async (path: string, options: RequestInit) => {
    const headers = options.headers as Record<string, string>;
    if (path === "/api/studio/capabilities")
      return Response.json({
        schema_version: "workflow-studio-capabilities/1",
        approval_mode: "assigned_reviewer",
      });
    if (path.startsWith("/api/studio/cases?"))
      return Response.json({
        schema_version: "workflow-history/2",
        next_cursor: null,
        items: [
          {
            id,
            status: "pending",
            decision: null,
            input_summary: "Synthetic order issue",
            execution_complete: false,
            approval_required: true,
            created_at: "2026-01-01T00:00:00Z",
            updated_at: "2026-01-01T00:00:00Z",
          },
        ],
      });
    if (path === `/api/cases/${id}`) return Response.json(record);
    if (path === `/api/studio/cases/${id}?schema_version=2`) {
      expect(headers.Authorization).toBe("Bearer token-read");
      expect(options.cache).toBe("no-store");
      return Response.json({
        schema_version: "workflow-studio/2",
        case_id: id,
        approval_required: true,
        latest_output: {
          state: "awaiting_review",
          proposal: { version: 3, action: "partial_refund_10", amount: "9.10", currency: "USD" },
          verified_actions: [],
          failure_code: null,
        },
        decision_availability: {
          allowed: true,
          reason: "eligible",
          allowed_decisions: ["approved"],
        },
      });
    }
    if (path.startsWith(`/api/studio/cases/${id}/events?`))
      return new Response(null, { status: 404 });
    if (path.startsWith(`/api/studio/cases/${id}/steps?`))
      return Response.json({
        schema_version: "workflow-steps/1",
        items: [],
        next_cursor: null,
        completeness: "legacy_lifecycle_only",
      });
    if (path.startsWith(`/api/cases/${id}/activity?`))
      return Response.json({
        schema_version: "workflow-activity/1",
        items: [],
        next_cursor: null,
      });
    if (path.endsWith("/activity/stream")) return new Response(null, { status: 503 });
    if (path === `/api/cases/${id}/decision` && options.method === "POST") {
      expect(headers.Authorization).toBe("Bearer token-approve");
      decisions.push(JSON.parse(String(options.body)) as Record<string, unknown>);
      return Response.json({
        ...record,
        status: "completed",
        decision: "approved",
        execution_complete: true,
      });
    }
    throw new Error("Unexpected synthetic endpoint.");
  });
  vi.stubGlobal("fetch", fetcher);

  render(<AuthenticatedApplication config={config} />);
  await userEvent.click(await screen.findByRole("button", { name: new RegExp(id) }));
  const approve = await screen.findByRole("button", { name: "Approve" });
  const reject = screen.getByRole("button", { name: "Reject" });
  expect(approve).toBeEnabled();
  expect(reject).toBeDisabled();
  await userEvent.click(reject);
  expect(decisions).toEqual([]);
  await userEvent.click(approve);
  expect(await screen.findByRole("status", { name: "Case status: completed" })).toBeVisible();
  expect(decisions).toEqual([
    {
      decision: "approved",
      proposal_version: 3,
      action: "partial_refund_10",
      destination_id: "synthetic",
      handle: "synthetic-handle",
      channel: "api",
    },
  ]);
});
