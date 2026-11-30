import { createRoot } from "react-dom/client";
import type { WorkflowCase, WorkflowClient } from "../src/api";
import { orderResolutionProfile } from "../src/order-resolution";
import { WorkflowWorkspace } from "../src/workspace";
import indexHtml from "../index.html?raw";
import "../src/styles.css";
import { fixtureCatalog, fixtureResult, fixtureStep, fixtureView } from "../src/test/studio-fixtures";

const theme = new DOMParser().parseFromString(indexHtml, "text/html").querySelector("style");
if (!theme) throw new Error("Missing theme.");
document.head.appendChild(theme);
document.documentElement.dataset.theme = window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";

const automaticId = "80000000-0000-4000-8000-000000000008";
const reviewId = "90000000-0000-4000-8000-000000000009";
const timestamp = "2026-01-01T00:00:00Z";
const cases: WorkflowCase[] = [
  {
    id: automaticId,
    correlation_id: automaticId,
    status: "completed",
    decision: "pending",
    payload: {
      order: { id: "ORDER-LOW", issue: "damaged" },
      proposal: { approval_required: false, action: "partial_refund_10", amount: "9.10", currency: "USD" },
    },
    execution_complete: true,
    failure_code: null,
  },
  {
    id: reviewId,
    correlation_id: reviewId,
    status: "pending",
    decision: "pending",
    payload: { proposal: { approval_required: true } },
    execution_complete: false,
    failure_code: null,
  },
];

const client: WorkflowClient = {
  submit: async () => { throw new Error("Not implemented."); },
  read: async (id) => {
    const record = cases.find((item) => item.id === id);
    if (!record) throw new Error("Unknown fixture case.");
    return record;
  },
  decide: async () => { throw new Error("Not implemented."); },
  listHistory: async ({ status } = {}) => ({
    schema_version: "workflow-history/1",
    items: cases
      .filter((record) => !status || record.status === status)
      .map(({ id, status: state, decision }) => ({
        id, status: state, decision, created_at: timestamp, updated_at: timestamp,
      })),
    next_cursor: null,
  }),
  activity: async (id) => ({
    schema_version: "workflow-activity/1",
    items: id === automaticId ? [
      { type: "created", created_at: timestamp },
      { type: "workflow_finished", created_at: "2026-01-01T00:00:01Z" },
    ] : [],
    next_cursor: null,
  }),
};

// Typed producer mocks are browser evidence only, never live workflow proof.
if (new URLSearchParams(location.search).has("rich")) {
  const calls = { submit: 0, decide: 0, isolated: [] as string[] };
  Object.assign(window, { studioFixtureCalls: calls });
  client.submit = async () => { calls.submit++; throw new Error("Normal submits are disabled in this fixture."); };
  client.decide = async () => { calls.decide++; throw new Error("Normal decisions are disabled in this fixture."); };
  client.studioHistory = async () => ({
    schema_version: "workflow-history/2", next_cursor: null,
    items: cases.map((item, index) => ({
      id: item.id, status: item.status, decision: null, created_at: timestamp, updated_at: timestamp,
      execution_complete: item.execution_complete, approval_required: index !== 0,
      input_summary: index === 0 ? "Damaged item" : "Late delivery · 7 days late",
    })),
  });
  client.studioView = async (id) => ({
    ...fixtureView, case_id: id, approval_required: id !== automaticId,
    latest_output: {
      ...fixtureView.latest_output,
      state: id === automaticId ? "applied" : "awaiting_review",
      verified_actions: id === automaticId ? [{ type: "partial_refund_10", amount: "9.10", currency: "USD", quantity: null }] : [],
    },
    decision_availability: { allowed: false, reason: id === automaticId ? "not_pending" : "not_authorized" },
  });
  client.steps = async () => ({
    schema_version: "workflow-steps/1", next_cursor: null, completeness: "complete",
    items: (["authorization", "policy", "proposal", "approval", "effect", "persistence"] as const).flatMap((stage, index) => {
      const stageId = `${index + 1}0000000-0000-4000-8000-000000000001`;
      return [
        { ...fixtureStep, stage, stage_instance_id: stageId, event_id: `${index + 1}0000000-0000-4000-8000-000000000002`,
          created_at: `2026-01-01T00:00:${String(index * 2).padStart(2, "0")}Z` },
        { ...fixtureStep, stage, stage_instance_id: stageId, event_id: `${index + 1}0000000-0000-4000-8000-000000000003`,
          state: "succeeded" as const, created_at: `2026-01-01T00:00:${String(index * 2 + 1).padStart(2, "0")}Z` },
      ];
    }),
  });
  client.isolatedCatalog = async () => fixtureCatalog;
  client.runIsolatedCase = async (id) => {
    calls.isolated.push(id);
    return { ...fixtureResult, case_id: id };
  };
}

const root = document.getElementById("root");
if (!root) throw new Error("Missing fixture root.");
createRoot(root).render(
  <WorkflowWorkspace profile={orderResolutionProfile} signedIn client={client} signIn={async () => {}} signOut={async () => {}} />,
);
