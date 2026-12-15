import type { WorkflowStatus } from "./api";
import {
  isLegacyWorkflowStage,
  isWorkflowExecutor,
  type LegacyWorkflowStage,
  type WorkflowExecutor,
} from "./workflow-stages";

type SafeFailure =
  | "policy_evidence_missing"
  | "policy_evidence_invalid"
  | "policy_evidence_conflict"
  | "action_failed"
  | "workflow_failed";
type ResolutionAction = "partial_refund_10" | "replacement_shipment";

interface EventBase<Version extends "workflow-event/1" | "workflow-event/2" | "workflow-event/3"> {
  schema_version: Version;
  case_id: string;
  event_id: string;
  cursor: string;
  recorded_at: string;
}

type BusinessEventData =
  | { type: "case.created"; data: { status: "created"; execution_complete: false } }
  | {
      type: "case.status";
      data: {
        status: WorkflowStatus;
        execution_complete: boolean;
        failure_code: SafeFailure | null;
      };
    }
  | { type: "decision.recorded"; data: { decision: "approved" | "rejected" } }
  | {
      type: "effect.status";
      data: {
        status: "claimed" | "unknown" | "verified";
        action: ResolutionAction;
        proposal_version: number;
      };
    }
  | {
      type: "step.observed";
      data: {
        phase: "start" | "resume";
        stage: LegacyWorkflowStage;
        state: "started" | "succeeded" | "failed";
        invocation_id: string;
        stage_instance_id: string;
        observed_at: string;
      };
    };

type ExecutorEventData = {
  type: "executor.observed";
  data: {
    phase: "start" | "resume";
    executor_id: WorkflowExecutor;
    state: "started" | "succeeded" | "failed";
    invocation_id: string;
    executor_instance_id: string;
    observed_at: string;
    provenance: "executor_callback";
  };
};

type DecisionDeniedEventData = {
  type: "decision.denied";
  data: {
    operation: "decision";
    reason: "authorization_denied";
  };
};

type ToolEventData = {
  type: "tool.observed";
  data: {
    tool: "get_order_summary" | "get_payment_summary" | null;
    state: "requested" | "allowed" | "denied" | "started" | "succeeded" | "failed" | "no-call";
    correlation_id: string;
    reason:
      | "not_authorized"
      | "policy_unavailable"
      | "tool_unavailable"
      | "execution_error"
      | "timeout"
      | null;
    policy_digest: string | null;
  };
};

export type WorkflowEvent =
  | (EventBase<"workflow-event/1"> & BusinessEventData)
  | (EventBase<"workflow-event/2"> &
      (BusinessEventData | ExecutorEventData | DecisionDeniedEventData))
  | (EventBase<"workflow-event/3"> &
      (BusinessEventData | ExecutorEventData | DecisionDeniedEventData | ToolEventData));

export interface WorkflowEventsPage {
  schema_version: "workflow-events/1" | "workflow-events/2" | "workflow-events/3";
  case_id: string;
  items: WorkflowEvent[];
  next_cursor: string | null;
  has_more: boolean;
  history_coverage: "since_enabled" | "legacy";
  step_completeness: "complete" | "incomplete" | "legacy_lifecycle_only";
}

const uuid = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
const timestamp = /^\d{4}-\d{2}-\d{2}T.*(?:Z|[+-]\d{2}:\d{2})$/;
const statuses = ["created", "pending", "approved", "rejected", "completed", "failed"];
const failures = [
  "policy_evidence_missing",
  "policy_evidence_invalid",
  "policy_evidence_conflict",
  "action_failed",
  "workflow_failed",
];

function object(value: unknown): value is Record<string, unknown> {
  return value !== null && typeof value === "object" && !Array.isArray(value);
}

function keys(value: Record<string, unknown>, expected: string[]): boolean {
  return (
    Object.keys(value).length === expected.length &&
    expected.every((key) => Object.hasOwn(value, key))
  );
}

function isUuid(value: unknown): value is string {
  return typeof value === "string" && uuid.test(value);
}

function isTime(value: unknown): value is string {
  return (
    typeof value === "string" &&
    value.length <= 64 &&
    timestamp.test(value) &&
    Number.isFinite(Date.parse(value))
  );
}

export function isEventCursor(value: unknown): value is string {
  return (
    typeof value === "string" &&
    value.length > 0 &&
    value.length <= 512 &&
    !/[\u0000-\u001f\u007f]/.test(value)
  );
}

export function isWorkflowEvent(value: unknown): value is WorkflowEvent {
  if (
    !object(value) ||
    !keys(value, [
      "schema_version",
      "case_id",
      "event_id",
      "cursor",
      "type",
      "recorded_at",
      "data",
    ]) ||
    !["workflow-event/1", "workflow-event/2", "workflow-event/3"].includes(
      String(value.schema_version),
    ) ||
    !isUuid(value.case_id) ||
    !isUuid(value.event_id) ||
    !isEventCursor(value.cursor) ||
    !isTime(value.recorded_at) ||
    !object(value.data)
  )
    return false;
  const data = value.data;
  switch (value.type) {
    case "case.created":
      return (
        keys(data, ["status", "execution_complete"]) &&
        data.status === "created" &&
        data.execution_complete === false
      );
    case "case.status":
      return (
        keys(data, ["status", "execution_complete", "failure_code"]) &&
        typeof data.status === "string" &&
        statuses.includes(data.status) &&
        typeof data.execution_complete === "boolean" &&
        (data.failure_code === null ||
          (typeof data.failure_code === "string" && failures.includes(data.failure_code)))
      );
    case "decision.recorded":
      return (
        keys(data, ["decision"]) && (data.decision === "approved" || data.decision === "rejected")
      );
    case "decision.denied":
      return (
        value.schema_version !== "workflow-event/1" &&
        keys(data, ["operation", "reason"]) &&
        data.operation === "decision" &&
        data.reason === "authorization_denied"
      );
    case "effect.status":
      return (
        keys(data, ["status", "action", "proposal_version"]) &&
        typeof data.status === "string" &&
        ["claimed", "unknown", "verified"].includes(data.status) &&
        (data.action === "partial_refund_10" || data.action === "replacement_shipment") &&
        Number.isSafeInteger(data.proposal_version) &&
        Number(data.proposal_version) >= 1
      );
    case "step.observed":
      return (
        keys(data, [
          "phase",
          "stage",
          "state",
          "invocation_id",
          "stage_instance_id",
          "observed_at",
        ]) &&
        (data.phase === "start" || data.phase === "resume") &&
        isLegacyWorkflowStage(data.stage) &&
        typeof data.state === "string" &&
        ["started", "succeeded", "failed"].includes(data.state) &&
        isUuid(data.invocation_id) &&
        isUuid(data.stage_instance_id) &&
        isTime(data.observed_at)
      );
    case "executor.observed":
      return (
        value.schema_version !== "workflow-event/1" &&
        keys(data, [
          "phase",
          "executor_id",
          "state",
          "invocation_id",
          "executor_instance_id",
          "observed_at",
          "provenance",
        ]) &&
        (data.phase === "start" || data.phase === "resume") &&
        isWorkflowExecutor(data.executor_id) &&
        typeof data.state === "string" &&
        ["started", "succeeded", "failed"].includes(data.state) &&
        isUuid(data.invocation_id) &&
        isUuid(data.executor_instance_id) &&
        isTime(data.observed_at) &&
        data.provenance === "executor_callback"
      );
    case "tool.observed":
      return (
        value.schema_version === "workflow-event/3" &&
        keys(data, ["tool", "state", "correlation_id", "reason", "policy_digest"]) &&
        typeof data.state === "string" &&
        ["requested", "allowed", "denied", "started", "succeeded", "failed", "no-call"].includes(
          data.state,
        ) &&
        (data.tool === null
          ? ["no-call", "denied", "failed"].includes(data.state)
          : data.state !== "no-call" &&
            ["get_order_summary", "get_payment_summary"].includes(String(data.tool))) &&
        typeof data.correlation_id === "string" &&
        /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i.test(
          data.correlation_id,
        ) &&
        ((data.reason === null &&
          !(data.tool === null && ["denied", "failed"].includes(data.state))) ||
          (typeof data.reason === "string" &&
            ((data.state === "denied" &&
              ["not_authorized", "policy_unavailable"].includes(data.reason)) ||
              (data.state === "failed" &&
                ["tool_unavailable", "execution_error", "timeout"].includes(data.reason))))) &&
        (data.policy_digest === null ||
          (data.tool !== null &&
            ["allowed", "denied"].includes(data.state) &&
            typeof data.policy_digest === "string" &&
            /^[0-9a-f]{64}$/.test(data.policy_digest)))
      );
    default:
      return false;
  }
}

export function isWorkflowEventsPage(value: unknown): value is WorkflowEventsPage {
  if (
    !object(value) ||
    !keys(value, [
      "schema_version",
      "case_id",
      "items",
      "next_cursor",
      "has_more",
      "history_coverage",
      "step_completeness",
    ]) ||
    !["workflow-events/1", "workflow-events/2", "workflow-events/3"].includes(
      String(value.schema_version),
    ) ||
    !isUuid(value.case_id) ||
    !Array.isArray(value.items) ||
    value.items.length > 100 ||
    !value.items.every(isWorkflowEvent) ||
    !(value.next_cursor === null || isEventCursor(value.next_cursor)) ||
    typeof value.has_more !== "boolean" ||
    typeof value.history_coverage !== "string" ||
    !["since_enabled", "legacy"].includes(value.history_coverage) ||
    typeof value.step_completeness !== "string" ||
    !["complete", "incomplete", "legacy_lifecycle_only"].includes(value.step_completeness) ||
    (value.has_more && value.items.length === 0)
  )
    return false;
  const eventVersion = String(value.schema_version).replace("workflow-events/", "workflow-event/");
  return (
    value.items.every(
      (item) => item.case_id === value.case_id && item.schema_version === eventVersion,
    ) &&
    (!value.items.length || value.next_cursor === value.items[value.items.length - 1].cursor)
  );
}
