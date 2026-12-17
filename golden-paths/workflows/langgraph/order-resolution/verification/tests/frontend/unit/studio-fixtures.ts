import type {
  IsolatedCase,
  IsolatedCatalog,
  IsolatedResult,
  StepEvent,
  StudioHistoryPage,
  StudioView,
  WorkflowCase,
  WorkflowClient,
} from "../../../../frontend/src/api";
import { defaultWorkflowStudioProfile } from "../../../../frontend/src/default-profile";
import type { WorkflowStudioProfile } from "../../../../frontend/src/studio-profile";
export const caseId = "80000000-0000-4000-8000-000000000008";
export const otherId = "90000000-0000-4000-8000-000000000009";
export const fixtureRecord: WorkflowCase = {
  id: caseId,
  correlation_id: caseId,
  status: "pending",
  decision: "pending",
  payload: {},
  execution_complete: false,
  failure_code: null,
};
export const fixtureView: Extract<StudioView, { schema_version: "workflow-studio/1" }> = {
  schema_version: "workflow-studio/1",
  case_id: caseId,
  approval_required: true,
  latest_output: {
    state: "awaiting_review",
    proposal: { version: 1, action: "partial_refund_10", amount: "9.10", currency: "USD" },
    verified_actions: [],
    failure_code: null,
  },
  decision_availability: { allowed: true, reason: "eligible" },
};
export const fixtureHistory: StudioHistoryPage = {
  schema_version: "workflow-history/2",
  items: [
    {
      id: caseId,
      status: "pending",
      decision: null,
      execution_complete: false,
      approval_required: true,
      input_summary: "Late delivery · USD 91.00",
      created_at: "2026-01-01T00:00:00Z",
      updated_at: "2026-01-01T00:00:00Z",
    },
  ],
  next_cursor: null,
};
export const fixtureStep: StepEvent = {
  event_id: caseId,
  stage_instance_id: caseId,
  invocation_id: caseId,
  phase: "start",
  stage: "policy",
  state: "started",
  created_at: "2026-01-01T00:00:00Z",
  trace_id: "1".repeat(32),
  span_id: "2".repeat(16),
  error_type: null,
};
export const fixtureCase: IsolatedCase = {
  id: "ORS-001",
  title: "Synthetic proposal fixture",
  payload: { order: { amount: "91.00" } },
  fields: [],
  expected: {
    proposal_authoritative: true,
    proposed_action: { type: "partial_refund_10", amount: "9.10", currency: "USD" },
    approval_required: false,
    failure_code: null,
  },
  runnable: true,
  not_covered: ["Foundry execution", "External effects", "Native HITL"],
};
export const fixtureCatalog: IsolatedCatalog = {
  schema_version: "workflow-isolated-tests/1",
  status: "available",
  scope: "proposal_rules",
  scenario_set: "order-resolution-spec/0.1.0",
  cases: [
    fixtureCase,
    { ...fixtureCase, id: "ORS-004", title: "Replay integration", runnable: false },
  ],
};
export const fixtureResult: IsolatedResult = {
  schema_version: "workflow-isolated-test-result/1",
  case_id: "ORS-001",
  mode: "isolated",
  scope: "proposal_rules",
  status: "passed",
  checks: [{ name: "proposal_authoritative", expected: true, observed: true, passed: true }],
  not_covered: fixtureCase.not_covered,
  error_type: null,
};
export const fixtureProfile: WorkflowStudioProfile = {
  ...defaultWorkflowStudioProfile,
  studio: true,
  panels: { metadata: false, evidence: false, protocol: false, testTools: true },
};
export function fixtureClient(overrides: Partial<WorkflowClient> = {}): WorkflowClient {
  return {
    submit: async () => fixtureRecord,
    read: async () => fixtureRecord,
    decide: async () => fixtureRecord,
    listHistory: async () => ({
      schema_version: "workflow-history/1",
      items: [],
      next_cursor: null,
    }),
    activity: async () => ({ schema_version: "workflow-activity/1", items: [], next_cursor: null }),
    studioHistory: async () => fixtureHistory,
    studioView: async () => fixtureView,
    steps: async () => ({
      schema_version: "workflow-steps/1",
      items: [fixtureStep],
      next_cursor: null,
      completeness: "complete",
    }),
    isolatedCatalog: async () => fixtureCatalog,
    runIsolatedCase: async () => fixtureResult,
    ...overrides,
  };
}
