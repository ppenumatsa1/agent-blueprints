import { afterEach, describe, expect, it, vi } from "vitest";
import {
  HttpWorkflowClient,
  isIsolatedCatalog,
  isIsolatedResult,
  isStepsPage,
  isStudioHistoryPage,
  isStudioView,
} from "../../../../frontend/src/api";
import {
  caseId,
  fixtureCatalog,
  fixtureHistory,
  fixtureResult,
  fixtureStep,
  fixtureView,
  otherId,
} from "./studio-fixtures";
afterEach(() => vi.unstubAllGlobals());
describe("separately versioned Studio contracts", () => {
  const steps = {
    schema_version: "workflow-steps/1",
    items: [fixtureStep],
    next_cursor: null,
    completeness: "complete",
  };
  it.each([
    [isStudioHistoryPage, fixtureHistory],
    [isStudioView, fixtureView],
    [isStepsPage, steps],
    [isIsolatedCatalog, fixtureCatalog],
    [isIsolatedResult, fixtureResult],
  ])("accepts producer shape and rejects unknown top-level fields/version", (validate, value) => {
    expect(validate(value)).toBe(true);
    expect(validate({ ...value, arbitrary: "data" })).toBe(false);
    expect(validate({ ...value, schema_version: "future/99" })).toBe(false);
  });
  it("rejects malformed or oversized history and uses null decision accurately", () => {
    expect(
      isStudioHistoryPage({
        ...fixtureHistory,
        items: [{ ...fixtureHistory.items[0], input_summary: "x".repeat(161) }],
      }),
    ).toBe(false);
    expect(
      isStudioHistoryPage({
        ...fixtureHistory,
        items: [{ ...fixtureHistory.items[0], decision: "pending" }],
      }),
    ).toBe(false);
    expect(
      isStudioHistoryPage({
        ...fixtureHistory,
        items: [{ ...fixtureHistory.items[0], customer_id: "private" }],
      }),
    ).toBe(false);
    expect(
      isStudioHistoryPage({
        ...fixtureHistory,
        items: [{ ...fixtureHistory.items[0], approval_required: "true" }],
      }),
    ).toBe(false);
  });
  it("rejects nested output additions, unsupported actions and contradictory actor permissions", () => {
    expect(
      isStudioView({
        ...fixtureView,
        latest_output: { ...fixtureView.latest_output, execution_receipt: {} },
      }),
    ).toBe(false);
    expect(
      isStudioView({
        ...fixtureView,
        latest_output: {
          ...fixtureView.latest_output,
          proposal: { ...fixtureView.latest_output.proposal, action: "invented_tool" },
        },
      }),
    ).toBe(false);
    expect(
      isStudioView({
        ...fixtureView,
        decision_availability: { allowed: true, reason: "not_authorized" },
      }),
    ).toBe(false);
  });
  it("validates v2 decision-specific permissions without weakening v1", () => {
    const v2 = {
      ...fixtureView,
      schema_version: "workflow-studio/2",
      decision_availability: { allowed: true, reason: "eligible", allowed_decisions: ["approved"] },
    };
    expect(isStudioView(v2)).toBe(true);
    expect(
      isStudioView({
        ...v2,
        decision_availability: { ...v2.decision_availability, allowed_decisions: ["rejected"] },
      }),
    ).toBe(true);
    expect(
      isStudioView({
        ...v2,
        decision_availability: {
          ...v2.decision_availability,
          allowed_decisions: ["approved", "rejected"],
        },
      }),
    ).toBe(true);
    expect(
      isStudioView({
        ...v2,
        decision_availability: {
          ...v2.decision_availability,
          allowed_decisions: ["rejected", "approved"],
        },
      }),
    ).toBe(true);
    expect(
      isStudioView({
        ...v2,
        decision_availability: { allowed: false, reason: "not_authorized", allowed_decisions: [] },
      }),
    ).toBe(true);
    for (const decision_availability of [
      { allowed: true, reason: "eligible", allowed_decisions: [] },
      { allowed: false, reason: "not_authorized", allowed_decisions: ["approved"] },
      { allowed: true, reason: "eligible", allowed_decisions: ["approved", "approved"] },
      { allowed: true, reason: "eligible", allowed_decisions: ["other"] },
      { allowed: true, reason: "eligible" },
    ])
      expect(isStudioView({ ...v2, decision_availability })).toBe(false);
    expect(isStudioView({ ...fixtureView, decision_availability: v2.decision_availability })).toBe(
      false,
    );
  });
  it("requests v2 only when opted in and accepts a valid legacy v1 response", async () => {
    const v2 = {
      ...fixtureView,
      schema_version: "workflow-studio/2",
      decision_availability: { allowed: true, reason: "eligible", allowed_decisions: ["approved"] },
    };
    const fetcher = vi
      .fn()
      .mockResolvedValueOnce(Response.json(v2))
      .mockResolvedValueOnce(Response.json(fixtureView))
      .mockResolvedValueOnce(Response.json(fixtureView));
    vi.stubGlobal("fetch", fetcher);
    const client = new HttpWorkflowClient(async () => "synthetic-token");
    expect(await client.studioView(caseId, { schemaVersion: 2 })).toEqual(v2);
    expect(await client.studioView(caseId, { schemaVersion: 2 })).toEqual(fixtureView);
    expect(await client.studioView(caseId)).toEqual(fixtureView);
    expect(fetcher.mock.calls.map(([path]) => path)).toEqual([
      `/api/studio/cases/${caseId}?schema_version=2`,
      `/api/studio/cases/${caseId}?schema_version=2`,
      `/api/studio/cases/${caseId}`,
    ]);
    expect(fetcher.mock.calls[0][1]).toMatchObject({
      headers: { Authorization: "Bearer synthetic-token" },
      cache: "no-store",
      credentials: "omit",
      redirect: "error",
    });
  });
  it.each([401, 403, 422, 503])("does not downgrade a v2 request after HTTP %i", async (status) => {
    const fetcher = vi.fn().mockResolvedValue(new Response(null, { status }));
    vi.stubGlobal("fetch", fetcher);
    await expect(
      new HttpWorkflowClient(async () => "synthetic-token").studioView(caseId, {
        schemaVersion: 2,
      }),
    ).rejects.toMatchObject({ authorizationFailure: status === 401 || status === 403 });
    expect(fetcher).toHaveBeenCalledOnce();
  });
  it("does not downgrade a malformed v2 response or accept v2 without opt-in", async () => {
    const v2 = {
      ...fixtureView,
      schema_version: "workflow-studio/2",
      decision_availability: { allowed: true, reason: "eligible", allowed_decisions: ["approved"] },
    };
    const fetcher = vi
      .fn()
      .mockResolvedValueOnce(Response.json({ ...v2, private_data: "not permitted" }))
      .mockResolvedValueOnce(Response.json(v2));
    vi.stubGlobal("fetch", fetcher);
    const client = new HttpWorkflowClient(async () => "synthetic-token");
    await expect(client.studioView(caseId, { schemaVersion: 2 })).rejects.toThrow(
      "invalid response",
    );
    await expect(client.studioView(caseId)).rejects.toThrow("unsupported Studio version");
    expect(fetcher).toHaveBeenCalledTimes(2);
  });
  it.each([
    { stage: "RAG" },
    { state: "completed" },
    { trace_id: "0".repeat(32) },
    { span_id: null },
    { error_type: "RuntimeError" },
    { event_id: "unstable" },
    { created_at: "2026-01-01T00:00:00" },
    { extensions: { tool: "fake" } },
  ])("rejects invalid event semantics %j", (change) => {
    expect(isStepsPage({ ...steps, items: [{ ...fixtureStep, ...change }] })).toBe(false);
  });
  it.each(["triage", "resolution", "hitl"])(
    "keeps the v1 step snapshot strict for native stage %s",
    (stage) => {
      expect(isStepsPage({ ...steps, items: [{ ...fixtureStep, stage }] })).toBe(false);
    },
  );
  it("rejects duplicate catalog IDs, wrong fixture scope and invalid JSON", () => {
    expect(
      isIsolatedCatalog({
        ...fixtureCatalog,
        cases: [fixtureCatalog.cases[0], fixtureCatalog.cases[0]],
      }),
    ).toBe(false);
    expect(isIsolatedCatalog({ ...fixtureCatalog, scope: "live_workflow" })).toBe(false);
    expect(
      isIsolatedCatalog({
        ...fixtureCatalog,
        cases: [{ ...fixtureCatalog.cases[0], payload: { bad: Infinity } }],
      }),
    ).toBe(false);
  });
  it("does not accept empty/mismatched checks as a passing result", () => {
    expect(isIsolatedResult({ ...fixtureResult, checks: [] })).toBe(false);
    expect(
      isIsolatedResult({
        ...fixtureResult,
        checks: [{ ...fixtureResult.checks[0], passed: false }],
      }),
    ).toBe(false);
    expect(isIsolatedResult({ ...fixtureResult, mode: "normal" })).toBe(false);
    expect(isIsolatedResult({ ...fixtureResult, error_type: "InvalidInput" })).toBe(false);
  });
  it("calls the isolated runner with read bearer, POST and no body, never normal submit/decide", async () => {
    const fetcher = vi.fn().mockResolvedValue(Response.json(fixtureResult));
    vi.stubGlobal("fetch", fetcher);
    const token = vi.fn().mockResolvedValue("synthetic-read-token");
    const client = new HttpWorkflowClient(token);
    await client.runIsolatedCase("ORS-001");
    expect(token).toHaveBeenCalledWith("read");
    expect(fetcher).toHaveBeenCalledOnce();
    expect(fetcher).toHaveBeenCalledWith(
      "/api/studio/tests/ORS-001/run",
      expect.objectContaining({
        method: "POST",
        body: undefined,
        credentials: "omit",
        redirect: "error",
        headers: expect.objectContaining({ Authorization: "Bearer synthetic-read-token" }),
      }),
    );
  });
  it("rejects unrelated case projections/results and does not fall back after denial", async () => {
    const fetcher = vi
      .fn()
      .mockResolvedValueOnce(Response.json({ ...fixtureView, case_id: otherId }))
      .mockResolvedValueOnce(Response.json({ ...fixtureResult, case_id: "ORS-002" }))
      .mockResolvedValueOnce(new Response(null, { status: 403 }));
    vi.stubGlobal("fetch", fetcher);
    const client = new HttpWorkflowClient(async () => "token");
    await expect(client.studioView(caseId)).rejects.toThrow("mismatched case");
    await expect(client.runIsolatedCase("ORS-001")).rejects.toThrow("mismatched test");
    await expect(client.studioHistory()).rejects.toMatchObject({ authorizationFailure: true });
    expect(fetcher).toHaveBeenCalledTimes(3);
  });
});
