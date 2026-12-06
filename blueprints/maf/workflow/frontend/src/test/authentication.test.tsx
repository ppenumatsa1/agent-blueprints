import { InteractionStatus } from "@azure/msal-browser";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";

import { AuthenticatedApplication } from "../authenticated-app";

const useMsal = vi.hoisted(() => vi.fn());
vi.mock("@azure/msal-react", () => ({ useMsal }));

afterEach(() => {
  vi.unstubAllGlobals();
  vi.clearAllMocks();
});

function revealCaseLookup() {
  const disclosure = document.querySelector<HTMLDetailsElement>(".case-lookup");
  if (disclosure && !disclosure.open) {
    const summary = disclosure.querySelector("summary");
    if (summary) fireEvent.click(summary);
  }
}

it("shows the account name when its username is unavailable", () => {
  const account = { homeAccountId: "home", tenantId: "tenant", localAccountId: "user", username: "", name: "Synthetic Alice" };
  const instance = {
    getActiveAccount: vi.fn().mockReturnValue(account),
    acquireTokenSilent: vi.fn().mockResolvedValue({ accessToken: "synthetic-token" }),
  };
  useMsal.mockReturnValue({ instance, accounts: [account], inProgress: InteractionStatus.None });
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(Response.json({
    schema_version: "workflow-history/1", items: [], next_cursor: null,
  })));
  render(<AuthenticatedApplication config={{
    tenantId: "10000000-0000-4000-8000-000000000001",
    clientId: "20000000-0000-4000-8000-000000000002",
    scopes: { read: "read", write: "write", approve: "approve" },
  }} />);
  expect(screen.getByText("Signed in as Synthetic Alice")).toBeVisible();
});

it("clears record data and ignores stale active accounts when the signed-in user changes", async () => {
  const first = {
    homeAccountId: "same-home", tenantId: "first", localAccountId: "first", username: "first@example.test",
  };
  const second = {
    homeAccountId: "same-home", tenantId: "second", localAccountId: "second", username: "second@example.test",
  };
  const instance = {
    getActiveAccount: vi.fn().mockReturnValue(first),
    acquireTokenSilent: vi.fn().mockResolvedValue({ accessToken: "synthetic-token" }),
  };
  const id = "80000000-0000-4000-8000-000000000008";
  let streamSignal: AbortSignal | undefined;
  vi.stubGlobal("fetch", vi.fn((path: string, options: RequestInit) => {
    if (path.includes("/events?")) return Promise.resolve(new Response(null, { status: 404 }));
    if (path.endsWith("/activity/stream")) {
      streamSignal = options.signal ?? undefined;
      return new Promise<Response>((_resolve, reject) => {
        options.signal?.addEventListener("abort", () => reject(new DOMException("Aborted", "AbortError")));
      });
    }
    const body = path.includes("/activity")
      ? { schema_version: "workflow-activity/1", items: [], next_cursor: null }
      : path === "/api/cases"
        ? { schema_version: "workflow-history/1", items: [], next_cursor: null }
        : {
          id, correlation_id: id, status: "pending", decision: "pending",
          payload: { summary: "Private synthetic record" }, execution_complete: false, failure_code: null,
        };
    return Promise.resolve({ ok: true, json: async () => body });
  }));
  const config = {
    tenantId: "10000000-0000-4000-8000-000000000001",
    clientId: "20000000-0000-4000-8000-000000000002",
    scopes: { read: "read", write: "write", approve: "approve" },
  };
  useMsal.mockReturnValue({ instance, accounts: [first], inProgress: InteractionStatus.None });
  const { rerender } = render(<AuthenticatedApplication config={config} />);
  expect(screen.getByText("Signed in as first@example.test")).toBeVisible();
  revealCaseLookup();
  await userEvent.type(screen.getByLabelText("Case ID"), id);
  await userEvent.click(screen.getByRole("button", { name: "Open" }));
  expect(await screen.findByRole("status", { name: "Case status: pending" })).toBeVisible();
  await waitFor(() => expect(streamSignal).toBeDefined());

  useMsal.mockReturnValue({ instance, accounts: [second], inProgress: InteractionStatus.None });
  rerender(<AuthenticatedApplication config={config} />);
  expect(screen.getByText("Signed in as second@example.test")).toBeVisible();
  expect(screen.queryByText("Signed in as first@example.test")).not.toBeInTheDocument();
  expect(streamSignal?.aborted).toBe(true);
  expect(screen.queryByRole("status", { name: "Case status: pending" })).not.toBeInTheDocument();
  expect(screen.getByLabelText("Case ID")).toHaveValue("");
  revealCaseLookup();
  await userEvent.type(screen.getByLabelText("Case ID"), id);
  await userEvent.click(screen.getByRole("button", { name: "Open" }));
  expect(instance.acquireTokenSilent).toHaveBeenLastCalledWith({ account: second, scopes: ["read"] });
  expect(await screen.findByRole("status", { name: "Case status: pending" })).toBeVisible();

  useMsal.mockReturnValue({ instance, accounts: [], inProgress: InteractionStatus.None });
  rerender(<AuthenticatedApplication config={config} />);
  expect(screen.getByRole("heading", { name: "Sign in to continue" })).toBeVisible();
  expect(screen.queryByText(/Signed in as/)).not.toBeInTheDocument();
  useMsal.mockReturnValue({ instance, accounts: [second], inProgress: InteractionStatus.None });
  rerender(<AuthenticatedApplication config={config} />);
  expect(screen.queryByRole("status", { name: "Case status: pending" })).not.toBeInTheDocument();
  expect(screen.getByLabelText("Case ID")).toHaveValue("");
});
