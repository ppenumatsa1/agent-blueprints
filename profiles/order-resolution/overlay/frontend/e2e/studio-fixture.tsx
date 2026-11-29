import { createRoot } from "react-dom/client";
import type { WorkflowCase, WorkflowClient } from "../src/api";
import { orderResolutionProfile } from "../src/order-resolution";
import { WorkflowWorkspace } from "../src/workspace";
import indexHtml from "../index.html?raw";
import "../src/styles.css";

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

const root = document.getElementById("root");
if (!root) throw new Error("Missing fixture root.");
createRoot(root).render(
  <WorkflowWorkspace profile={orderResolutionProfile} signedIn client={client} signIn={async () => {}} signOut={async () => {}} />,
);
