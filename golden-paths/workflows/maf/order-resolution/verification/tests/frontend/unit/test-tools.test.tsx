import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { WorkflowClientError, type IsolatedResult } from "../../../../frontend/src/api";
import { TestTools } from "../../../../frontend/src/components/test-tools";
import { fixtureCase, fixtureCatalog, fixtureClient, fixtureResult } from "./studio-fixtures";

function openTools() {
  const details = document.querySelector<HTMLDetailsElement>("#test-tools")!;
  details.open = true;
  fireEvent(details, new Event("toggle"));
}
describe("isolated Test Tools", () => {
  it("stays collapsed and makes no producer request until opened", async () => {
    const isolatedCatalog = vi.fn().mockResolvedValue(fixtureCatalog);
    render(
      <TestTools client={fixtureClient({ isolatedCatalog })} disabled={false} onLoad={vi.fn()} />,
    );
    expect(document.querySelector("#test-tools")).not.toHaveAttribute("open");
    expect(isolatedCatalog).not.toHaveBeenCalled();
    openTools();
    await waitFor(() => expect(screen.getByRole("button", { name: "Run all" })).toBeEnabled());
    expect(isolatedCatalog).toHaveBeenCalledOnce();
  });
  it("Load input has no effects and only prepares the structured draft", async () => {
    const submit = vi.fn(),
      decide = vi.fn(),
      runIsolatedCase = vi.fn(),
      onLoad = vi.fn();
    render(
      <TestTools
        client={fixtureClient({ submit, decide, runIsolatedCase })}
        disabled={false}
        onLoad={onLoad}
      />,
    );
    openTools();
    fireEvent.click(await screen.findByRole("button", { name: "Load input ORS-001" }));
    expect(onLoad).toHaveBeenCalledWith(fixtureCase);
    expect(submit).not.toHaveBeenCalled();
    expect(decide).not.toHaveBeenCalled();
    expect(runIsolatedCase).not.toHaveBeenCalled();
  });
  it("runs sequentially, labels only Rules passed, and includes not-covered integration rows", async () => {
    let finish!: (value: IsolatedResult) => void;
    const runIsolatedCase = vi
      .fn()
      .mockReturnValueOnce(
        new Promise<IsolatedResult>((resolve) => {
          finish = resolve;
        }),
      )
      .mockResolvedValue({ ...fixtureResult, case_id: "ORS-002" });
    const submit = vi.fn(),
      decide = vi.fn(),
      listHistory = vi.fn();
    const isolatedCatalog = vi.fn().mockResolvedValue({
      ...fixtureCatalog,
      cases: [fixtureCase, { ...fixtureCase, id: "ORS-002" }, fixtureCatalog.cases[1]],
    });
    render(
      <TestTools
        client={fixtureClient({ isolatedCatalog, runIsolatedCase, submit, decide, listHistory })}
        disabled={false}
        onLoad={vi.fn()}
      />,
    );
    openTools();
    await waitFor(() => expect(screen.getByRole("button", { name: "Run all" })).toBeEnabled());
    fireEvent.click(screen.getByRole("button", { name: "Run all" }));
    expect(runIsolatedCase).toHaveBeenCalledTimes(1);
    expect(screen.getByRole("button", { name: "Run all" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Run case ORS-004" })).toBeDisabled();
    await act(async () => {
      finish(fixtureResult);
    });
    await waitFor(() => expect(screen.getByRole("button", { name: "Run all" })).toBeEnabled());
    expect(runIsolatedCase.mock.calls.map(([id]) => id)).toEqual(["ORS-001", "ORS-002"]);
    expect(screen.getAllByText("Rules passed")).toHaveLength(2);
    expect(screen.getByText("Not covered", { exact: true })).toBeVisible();
    fireEvent.click(screen.getByRole("button", { name: "View result ORS-001" }));
    expect(screen.getByText("Expected", { exact: true })).toBeVisible();
    expect(screen.getByText("Observed", { exact: true })).toBeVisible();
    expect(screen.getByText(/proposal rules only, not a full scenario pass/)).toBeVisible();
    expect(
      screen.getAllByText(/Foundry execution; External effects; Native HITL/).length,
    ).toBeGreaterThan(0);
    expect(submit).not.toHaveBeenCalled();
    expect(decide).not.toHaveBeenCalled();
    expect(listHistory).not.toHaveBeenCalled();
  });
  it("marks mismatches failed rather than silently passing", async () => {
    render(
      <TestTools
        client={fixtureClient({
          runIsolatedCase: async () => ({
            ...fixtureResult,
            status: "failed",
            checks: [{ ...fixtureResult.checks[0], observed: false, passed: false }],
          }),
        })}
        disabled={false}
        onLoad={vi.fn()}
      />,
    );
    openTools();
    await waitFor(() =>
      expect(screen.getByRole("button", { name: "Run case ORS-001" })).toBeEnabled(),
    );
    fireEvent.click(screen.getByRole("button", { name: "Run case ORS-001" }));
    await screen.findByText("Rules failed");
    fireEvent.click(screen.getByRole("button", { name: "View result ORS-001" }));
    expect(screen.getByText("proposal_authoritative: Mismatch")).toBeVisible();
    expect(screen.queryByText("Rules passed", { exact: true })).not.toBeInTheDocument();
  });
  it("clears results and disables execution after authorization denial", async () => {
    const runIsolatedCase = vi
      .fn()
      .mockResolvedValueOnce(fixtureResult)
      .mockRejectedValueOnce(new WorkflowClientError("Denied", true));
    render(
      <TestTools client={fixtureClient({ runIsolatedCase })} disabled={false} onLoad={vi.fn()} />,
    );
    openTools();
    await waitFor(() =>
      expect(screen.getByRole("button", { name: "Run case ORS-001" })).toBeEnabled(),
    );
    fireEvent.click(screen.getByRole("button", { name: "Run case ORS-001" }));
    await screen.findByText("Rules passed");
    fireEvent.click(screen.getByRole("button", { name: "Run case ORS-001" }));
    await screen.findByText("Isolated tests are no longer authorized.");
    expect(screen.queryByText("Rules passed")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Run all" })).toBeDisabled();
  });
  it("times out a non-settling adapter, stops Run all and never manufactures success", async () => {
    vi.useFakeTimers();
    try {
      const runIsolatedCase = vi.fn().mockReturnValue(new Promise(() => undefined));
      const { unmount } = render(
        <TestTools client={fixtureClient({ runIsolatedCase })} disabled={false} onLoad={vi.fn()} />,
      );
      await act(async () => {
        openTools();
        await vi.advanceTimersByTimeAsync(0);
      });
      await act(async () => {
        fireEvent.click(screen.getByRole("button", { name: "Run all" }));
      });
      await act(async () => {
        await vi.advanceTimersByTimeAsync(30_000);
      });
      expect(screen.getByText(/No passing result/)).toBeVisible();
      expect(screen.queryByText("Rules passed")).not.toBeInTheDocument();
      expect(runIsolatedCase).toHaveBeenCalledOnce();
      expect(runIsolatedCase.mock.calls[0][1].signal.aborted).toBe(true);
      unmount();
    } finally {
      vi.useRealTimers();
    }
  });
  it("preserves viewed results across collapse without adding them to workflow surfaces", async () => {
    render(<TestTools client={fixtureClient()} disabled={false} onLoad={vi.fn()} />);
    openTools();
    await waitFor(() =>
      expect(screen.getByRole("button", { name: "Run case ORS-001" })).toBeEnabled(),
    );
    fireEvent.click(screen.getByRole("button", { name: "Run case ORS-001" }));
    await screen.findByText("Rules passed");
    const details = document.querySelector<HTMLDetailsElement>("#test-tools")!;
    details.open = false;
    fireEvent(details, new Event("toggle"));
    openTools();
    await waitFor(() => expect(screen.getByText("Rules passed")).toBeVisible());
    expect(screen.queryByRole("heading", { name: "Latest Output" })).not.toBeInTheDocument();
  });
  it("reauthorizes catalog access on reopen and clears old results on catalog denial", async () => {
    const isolatedCatalog = vi
      .fn()
      .mockResolvedValueOnce(fixtureCatalog)
      .mockRejectedValue(new WorkflowClientError("Denied", true));
    render(
      <TestTools client={fixtureClient({ isolatedCatalog })} disabled={false} onLoad={vi.fn()} />,
    );
    openTools();
    await waitFor(() =>
      expect(screen.getByRole("button", { name: "Run case ORS-001" })).toBeEnabled(),
    );
    fireEvent.click(screen.getByRole("button", { name: "Run case ORS-001" }));
    await screen.findByText("Rules passed");
    const details = document.querySelector<HTMLDetailsElement>("#test-tools")!;
    await act(async () => {
      details.open = false;
      fireEvent(details, new Event("toggle"));
    });
    openTools();
    await screen.findByText("Isolated tests are no longer authorized.");
    expect(screen.queryByText("Rules passed")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Run all" })).toBeDisabled();
  });
});
