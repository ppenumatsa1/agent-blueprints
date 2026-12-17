import { createRoot } from "react-dom/client";
import type { WorkflowCase, WorkflowClient } from "../../../../frontend/src/api";
import { orderResolutionProfile } from "../../../../frontend/src/order-resolution";
import { WorkflowWorkspace } from "../../../../frontend/src/workspace";
import "../../../../frontend/src/styles.css";
import { fixtureCatalog, fixtureResult, fixtureStep, fixtureView } from "../unit/studio-fixtures";
import type { WorkflowEvent } from "../../../../frontend/src/workflow-events";

const automaticId = "80000000-0000-4000-8000-000000000008";
const reviewId = "90000000-0000-4000-8000-000000000009";
const timestamp = "2026-01-01T00:00:00Z";
const grant = new URLSearchParams(location.search).get("grant");
const cases: WorkflowCase[] = [
  {
    id: automaticId,
    correlation_id: automaticId,
    status: "completed",
    decision: "pending",
    payload: {
      order: { id: "ORDER-LOW", issue: "damaged" },
      proposal: {
        approval_required: false,
        action: "partial_refund_10",
        amount: "9.10",
        currency: "USD",
      },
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
if (grant === "approved" || grant === "rejected" || grant === "none") {
  cases[1] = {
    ...cases[1],
    payload: {
      proposal: {
        version: 1,
        action: "partial_refund_10",
        destination_id: "synthetic",
        approval_required: true,
      },
    },
    decision_handle: "synthetic-handle",
    decision_channel: "api",
  };
}

const client: WorkflowClient = {
  submit: async () => {
    throw new Error("Not implemented.");
  },
  studioSubmissionCapabilities: async () => ({
    schema_version: "workflow-studio-capabilities/1",
    approval_mode: "assigned_reviewer",
  }),
  read: async (id) => {
    const record = cases.find((item) => item.id === id);
    if (!record) throw new Error("Unknown fixture case.");
    return record;
  },
  decide: async () => {
    throw new Error("Not implemented.");
  },
  listHistory: async ({ status } = {}) => ({
    schema_version: "workflow-history/1",
    items: cases
      .filter((record) => !status || record.status === status)
      .map(({ id, status: state, decision }) => ({
        id,
        status: state,
        decision,
        created_at: timestamp,
        updated_at: timestamp,
      })),
    next_cursor: null,
  }),
  activity: async (id) => ({
    schema_version: "workflow-activity/1",
    items:
      id === automaticId
        ? [
            { type: "created", created_at: timestamp },
            { type: "workflow_finished", created_at: "2026-01-01T00:00:01Z" },
          ]
        : [],
    next_cursor: null,
  }),
};

// Typed producer mocks are browser evidence only, never live workflow proof.
if (new URLSearchParams(location.search).has("rich")) {
  const calls = { submit: 0, decide: 0, isolated: [] as string[] };
  Object.assign(window, { studioFixtureCalls: calls });
  client.submit = async () => {
    calls.submit++;
    throw new Error("Normal submits are disabled in this fixture.");
  };
  client.decide = async () => {
    calls.decide++;
    throw new Error("Normal decisions are disabled in this fixture.");
  };
  client.studioHistory = async () => ({
    schema_version: "workflow-history/2",
    next_cursor: null,
    items: cases.map((item, index) => ({
      id: item.id,
      status: item.status,
      decision: null,
      created_at: timestamp,
      updated_at: timestamp,
      execution_complete: item.execution_complete,
      approval_required: index !== 0,
      input_summary: index === 0 ? "Damaged item" : "Late delivery · 7 days late",
    })),
  });
  client.studioView = async (id, options) => {
    if (id === reviewId && (grant === "approved" || grant === "rejected" || grant === "none")) {
      if (options?.schemaVersion !== 2) throw new Error("The fixture expected the v2 view.");
      const allowed: ("approved" | "rejected")[] = grant === "none" ? [] : [grant];
      return {
        ...fixtureView,
        schema_version: "workflow-studio/2",
        case_id: id,
        decision_availability: {
          allowed: allowed.length > 0,
          reason: allowed.length ? "eligible" : "not_authorized",
          allowed_decisions: allowed,
        },
      };
    }
    return {
      ...fixtureView,
      case_id: id,
      approval_required: id !== automaticId,
      latest_output: {
        ...fixtureView.latest_output,
        state: id === automaticId ? "applied" : "awaiting_review",
        verified_actions:
          id === automaticId
            ? [{ type: "partial_refund_10", amount: "9.10", currency: "USD", quantity: null }]
            : [],
      },
      decision_availability: {
        allowed: false,
        reason: id === automaticId ? "not_pending" : "not_authorized",
      },
    };
  };
  client.steps = async () => ({
    schema_version: "workflow-steps/1",
    next_cursor: null,
    completeness: "complete",
    items: (
      ["authorization", "policy", "proposal", "approval", "effect", "persistence"] as const
    ).flatMap((stage, index) => {
      const stageId = `${index + 1}0000000-0000-4000-8000-000000000001`;
      return [
        {
          ...fixtureStep,
          stage,
          stage_instance_id: stageId,
          event_id: `${index + 1}0000000-0000-4000-8000-000000000002`,
          created_at: `2026-01-01T00:00:${String(index * 2).padStart(2, "0")}Z`,
        },
        {
          ...fixtureStep,
          stage,
          stage_instance_id: stageId,
          event_id: `${index + 1}0000000-0000-4000-8000-000000000003`,
          state: "succeeded" as const,
          created_at: `2026-01-01T00:00:${String(index * 2 + 1).padStart(2, "0")}Z`,
        },
      ];
    }),
  });
  client.isolatedCatalog = async () => fixtureCatalog;
  client.runIsolatedCase = async (id) => {
    calls.isolated.push(id);
    return { ...fixtureResult, case_id: id };
  };
}

if (new URLSearchParams(location.search).has("durable")) {
  const created = (id: string): WorkflowEvent => ({
    schema_version: "workflow-event/2",
    case_id: id,
    event_id: "10000000-0000-4000-8000-000000000001",
    cursor: `we1.${id}.1`,
    type: "case.created",
    recorded_at: "2026-01-01T00:00:00.789125Z",
    data: { status: "created", execution_complete: false },
  });
  const observed = (id: string): WorkflowEvent => ({
    schema_version: "workflow-event/2",
    case_id: id,
    event_id: "20000000-0000-4000-8000-000000000002",
    cursor: `we1.${id}.2`,
    type: "step.observed",
    recorded_at: "2026-01-01T00:00:01.789125Z",
    data: {
      phase: "start",
      stage: "policy",
      state: "started",
      invocation_id: id,
      stage_instance_id: "30000000-0000-4000-8000-000000000003",
      observed_at: "2026-01-01T00:00:01Z",
    },
  });
  const executor = (
    id: string,
    name: "triage" | "policy" | "resolution" | "hitl",
    index: number,
  ): WorkflowEvent => ({
    schema_version: "workflow-event/2",
    case_id: id,
    event_id: `${index}0000000-0000-4000-8000-00000000000${index}`,
    cursor: `we1.${id}.${index}`,
    type: "executor.observed",
    recorded_at: "2026-01-01T00:00:02Z",
    data: {
      phase: "start",
      executor_id: name,
      state: "started",
      invocation_id: id,
      executor_instance_id: `${index}0000000-0000-4000-8000-00000000000${index}`,
      observed_at: "2026-01-01T00:00:02Z",
      provenance: "executor_callback",
    },
  });
  client.events = async (id, options = {}) => ({
    schema_version: "workflow-events/2",
    case_id: id,
    items: options.after ? [] : [created(id)],
    next_cursor: options.after ?? `we1.${id}.1`,
    has_more: false,
    history_coverage: "since_enabled",
    step_completeness: "incomplete",
  });
  client.eventStream = async (id, after, signal, receive, connected) => {
    connected?.();
    if (after === `we1.${id}.1`) {
      receive(observed(id));
      (["triage", "policy", "resolution", "hitl"] as const).forEach((name, index) =>
        receive(executor(id, name, index + 3)),
      );
    }
    await new Promise<void>((resolve) => {
      if (signal.aborted) resolve();
      else signal.addEventListener("abort", () => resolve(), { once: true });
    });
  };
}

const root = document.getElementById("root");
const demoQuery = new URLSearchParams(location.search);
if (demoQuery.has("demo")) {
  client.studioSubmissionCapabilities = async () => ({
    schema_version: "workflow-studio-capabilities/1",
    approval_mode: "app_users",
  });
  client.submit = async (reviewer, payload) => {
    if (reviewer !== null) throw new Error("Demo cases must not assign a reviewer.");
    if (demoQuery.has("holdThird") && cases.length === 4) {
      await new Promise<void>((resolve) => {
        window.addEventListener("release-demo-submission", () => resolve(), { once: true });
      });
    }
    const id = crypto.randomUUID();
    const record: WorkflowCase = {
      ...cases[1],
      id,
      correlation_id: id,
      payload: {
        ...payload,
        proposal: {
          version: 1,
          action: "partial_refund_10",
          destination_id: "synthetic",
          approval_required: true,
        },
      },
      decision_handle: "demo-handle",
      decision_channel: "api",
    };
    cases.push(record);
    return record;
  };
  client.decide = async (id, decision) => {
    const index = cases.findIndex((item) => item.id === id);
    if (index < 2) throw new Error("Expected a newly created demo case.");
    const before = cases[index];
    cases[index] = {
      ...before,
      decision,
      status: decision === "approved" ? "completed" : "rejected",
      execution_complete: true,
    };
    return before;
  };
  client.studioView = async (id) => {
    const record = await client.read(id);
    const pending = record.decision === "pending";
    return {
      ...fixtureView,
      schema_version: "workflow-studio/2",
      case_id: id,
      latest_output: {
        ...fixtureView.latest_output,
        state: pending
          ? "awaiting_review"
          : record.decision === "approved"
            ? "applied"
            : "rejected",
      },
      decision_availability: pending
        ? { allowed: true, reason: "eligible", allowed_decisions: ["approved", "rejected"] }
        : { allowed: false, reason: "not_pending", allowed_decisions: [] },
    };
  };
}
if (!root) throw new Error("Missing fixture root.");
createRoot(root).render(
  <WorkflowWorkspace
    profile={orderResolutionProfile}
    signedIn
    signedInUser="alice@example.test"
    client={client}
    signIn={async () => {}}
    signOut={async () => {}}
  />,
);
