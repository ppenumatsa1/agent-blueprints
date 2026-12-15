import { isEventCursor, isWorkflowEvent, isWorkflowEventsPage } from "./workflow-events";
import type { WorkflowEvent, WorkflowEventsPage } from "./workflow-events";
import { isLegacyWorkflowStage, type LegacyWorkflowStage } from "./workflow-stages";

export type Decision = "pending" | "approved" | "rejected";
export type DecisionOutcome = Exclude<Decision, "pending">;
export type Scope = "read" | "write" | "approve";
export type ApprovalMode = "assigned_reviewer" | "app_users";
export interface StudioSubmissionCapabilities {
  schema_version: "workflow-studio-capabilities/1";
  approval_mode: ApprovalMode;
}
export type WorkflowStatus =
  | "created"
  | "pending"
  | "approved"
  | "rejected"
  | "completed"
  | "failed";
export type ActivityType =
  | "created"
  | "review_requested"
  | "request_recorded"
  | "decision_recorded"
  | "action_applied"
  | "action_failed"
  | "workflow_finished"
  | "recovery_failed"
  | "workflow_failed";

export interface WorkflowCase {
  id: string;
  correlation_id: string;
  status: "created" | "pending" | "approved" | "rejected" | "completed" | "failed";
  decision: Decision;
  payload: Record<string, unknown>;
  decision_handle?: string | null;
  decision_channel?: "api" | "foundry-responses" | null;
  execution_complete: boolean;
  failure_code: string | null;
}

export interface WorkflowHistoryItem {
  id: string;
  status: WorkflowStatus;
  decision: Decision;
  created_at: string;
  updated_at: string;
}

export interface WorkflowHistoryPage {
  schema_version: "workflow-history/1";
  items: WorkflowHistoryItem[];
  next_cursor: string | null;
}

export interface WorkflowActivityItem {
  type: ActivityType;
  created_at: string;
}

export interface WorkflowActivityPage {
  schema_version: "workflow-activity/1";
  items: WorkflowActivityItem[];
  next_cursor: string | null;
}

export interface StudioHistoryItem extends Omit<WorkflowHistoryItem, "decision"> {
  decision: "approved" | "rejected" | null;
  execution_complete: boolean;
  approval_required: boolean | null;
  input_summary: string;
}
export interface StudioHistoryPage {
  schema_version: "workflow-history/2";
  items: StudioHistoryItem[];
  next_cursor: string | null;
}
type ResolutionAction = "partial_refund_10" | "replacement_shipment";
export interface SafeProposal {
  version: number;
  action: ResolutionAction;
  amount: string | null;
  currency: "USD" | null;
}
export interface VerifiedAction {
  type: ResolutionAction;
  amount: string | null;
  currency: "USD" | null;
  quantity: 1 | null;
}
interface StudioViewBase {
  case_id: string;
  approval_required: boolean | null;
  latest_output: {
    state: "proposed" | "awaiting_review" | "applied" | "rejected" | "failed" | "unavailable";
    proposal: SafeProposal | null;
    verified_actions: VerifiedAction[];
    failure_code:
      | "policy_evidence_missing"
      | "policy_evidence_invalid"
      | "policy_evidence_conflict"
      | "action_failed"
      | "workflow_failed"
      | null;
  };
}
interface DecisionAvailability {
  allowed: boolean;
  reason:
    | "eligible"
    | "not_pending"
    | "approval_not_required"
    | "not_authorized"
    | "proposal_unavailable"
    | "proposal_binding_invalid"
    | "proposal_expired"
    | "binding_unavailable";
}
export type StudioView = StudioViewBase &
  (
    | { schema_version: "workflow-studio/1"; decision_availability: DecisionAvailability }
    | {
        schema_version: "workflow-studio/2";
        decision_availability: DecisionAvailability & { allowed_decisions: DecisionOutcome[] };
      }
  );
export interface StepEvent {
  event_id: string;
  stage_instance_id: string;
  invocation_id: string;
  phase: "start" | "resume";
  stage: LegacyWorkflowStage;
  state: "started" | "succeeded" | "failed";
  created_at: string;
  trace_id: string | null;
  span_id: string | null;
  error_type: string | null;
}
export interface StepsPage {
  schema_version: "workflow-steps/1";
  items: StepEvent[];
  next_cursor: string | null;
  completeness: "complete" | "incomplete" | "legacy_lifecycle_only";
}
export type JsonValue =
  | null
  | boolean
  | number
  | string
  | JsonValue[]
  | { [key: string]: JsonValue };
export interface IsolatedCase {
  id: string;
  title: string;
  payload: Record<string, JsonValue>;
  fields: Array<{ label: string; value: string }>;
  expected: {
    proposal_authoritative: boolean;
    proposed_action: Record<string, JsonValue> | null;
    approval_required: boolean | null;
    failure_code:
      | "policy_evidence_missing"
      | "policy_evidence_conflict"
      | "policy_evidence_invalid"
      | null;
  };
  runnable: boolean;
  not_covered: string[];
}
export interface IsolatedCatalog {
  schema_version: "workflow-isolated-tests/1";
  status: "available" | "unavailable";
  scope: "proposal_rules";
  scenario_set: "order-resolution-spec/0.1.0";
  cases: IsolatedCase[];
}
export interface IsolatedResult {
  schema_version: "workflow-isolated-test-result/1";
  case_id: string;
  mode: "isolated";
  scope: "proposal_rules";
  status: "passed" | "failed" | "not_covered";
  checks: Array<{ name: string; expected: JsonValue; observed: JsonValue; passed: boolean }>;
  not_covered: string[];
  error_type: "InvalidInput" | null;
}

export interface DecisionBinding {
  proposal_version: number;
  action: string;
  destination_id: string;
  handle: string;
  channel: string;
}

export interface WorkflowClient {
  submit(
    reviewer: string | null,
    payload: Record<string, unknown>,
    idempotencyKey: string,
    options?: { signal?: AbortSignal },
  ): Promise<WorkflowCase>;
  read(id: string, options?: { signal?: AbortSignal }): Promise<WorkflowCase>;
  listHistory(options?: {
    status?: WorkflowStatus;
    limit?: number;
    cursor?: string;
    signal?: AbortSignal;
  }): Promise<WorkflowHistoryPage>;
  activity(
    id: string,
    options?: { limit?: number; cursor?: string; signal?: AbortSignal },
  ): Promise<WorkflowActivityPage>;
  activityStream?(
    id: string,
    signal: AbortSignal,
    refresh: () => void,
    connected?: () => void,
  ): Promise<void>;
  // Persist versions with external cursors; unbound cursors may default to v2 or require resynchronization.
  events?(
    id: string,
    options?: { after?: string; limit?: number; signal?: AbortSignal; schemaVersion?: 1 | 2 | 3 },
  ): Promise<WorkflowEventsPage>;
  eventStream?(
    id: string,
    after: string | null,
    signal: AbortSignal,
    receive: (event: WorkflowEvent) => void,
    connected?: () => void,
    schemaVersion?: 1 | 2 | 3,
  ): Promise<void>;
  studioHistory?(options?: {
    status?: WorkflowStatus;
    limit?: number;
    cursor?: string;
    signal?: AbortSignal;
  }): Promise<StudioHistoryPage>;
  studioView?(
    id: string,
    options?: { signal?: AbortSignal; schemaVersion?: 2 },
  ): Promise<StudioView>;
  studioSubmissionCapabilities?(options?: {
    signal?: AbortSignal;
  }): Promise<StudioSubmissionCapabilities>;
  steps?(
    id: string,
    options?: { limit?: number; cursor?: string; signal?: AbortSignal },
  ): Promise<StepsPage>;
  isolatedCatalog?(options?: { signal?: AbortSignal }): Promise<IsolatedCatalog>;
  runIsolatedCase?(id: string, options?: { signal?: AbortSignal }): Promise<IsolatedResult>;
  decide(
    id: string,
    decision: "approved" | "rejected",
    binding?: DecisionBinding,
  ): Promise<WorkflowCase>;
}

export class WorkflowClientError extends Error {
  constructor(
    message: string,
    readonly accessUnverified = false,
  ) {
    super(message);
  }

  // Existing stream and timeline consumers use this alias to fail closed, not to infer denial.
  get authorizationFailure(): boolean {
    return this.accessUnverified;
  }
}

export class WorkflowEventsNotFoundError extends WorkflowClientError {
  constructor() {
    super("Durable workflow events are unavailable.");
  }
}

export class WorkflowEventCursorError extends WorkflowClientError {
  constructor() {
    super("The workflow event cursor must be resynchronized.");
  }
}

class WorkflowEventVersionUnsupportedError extends WorkflowEventCursorError {
  constructor(readonly maxVersion: 1 | 2) {
    super();
  }
}

class WorkflowEventVersionProbeRejectedError extends WorkflowEventCursorError {}

type WorkflowEventVersion = 1 | 2 | 3;
interface EventVersionState {
  versions: Set<WorkflowEventVersion>;
  cursors: Map<string, Set<WorkflowEventVersion>>;
  hasEvictedCursors: boolean;
}

class TokenWaitError extends Error {}

function waitForToken(token: Promise<string>, signal: AbortSignal): Promise<string> {
  return new Promise((resolve, reject) => {
    const cleanup = () => {
      clearTimeout(timer);
      signal.removeEventListener("abort", aborted);
    };
    const aborted = () => {
      cleanup();
      reject(new TokenWaitError("Token acquisition was cancelled."));
    };
    const timer = setTimeout(() => {
      cleanup();
      reject(new TokenWaitError("Token acquisition timed out."));
    }, 15_000);
    token.then(
      (value) => {
        cleanup();
        resolve(value);
      },
      (error: unknown) => {
        cleanup();
        reject(error);
      },
    );
    if (signal.aborted) {
      aborted();
      return;
    }
    signal.addEventListener("abort", aborted, { once: true });
  });
}

function isWorkflowCase(value: unknown): value is WorkflowCase {
  if (!value || typeof value !== "object") return false;
  const record = value as Record<string, unknown>;
  return (
    typeof record.id === "string" &&
    typeof record.correlation_id === "string" &&
    ["created", "pending", "approved", "rejected", "completed", "failed"].includes(
      String(record.status),
    ) &&
    ["pending", "approved", "rejected"].includes(String(record.decision)) &&
    typeof record.payload === "object" &&
    record.payload !== null &&
    !Array.isArray(record.payload) &&
    (record.decision_handle === undefined ||
      record.decision_handle === null ||
      typeof record.decision_handle === "string") &&
    (record.decision_channel === undefined ||
      record.decision_channel === null ||
      record.decision_channel === "api" ||
      record.decision_channel === "foundry-responses") &&
    typeof record.execution_complete === "boolean" &&
    (record.failure_code === null || typeof record.failure_code === "string")
  );
}

const workflowStatuses: WorkflowStatus[] = [
  "created",
  "pending",
  "approved",
  "rejected",
  "completed",
  "failed",
];
const activityTypes: ActivityType[] = [
  "created",
  "review_requested",
  "request_recorded",
  "decision_recorded",
  "action_applied",
  "action_failed",
  "workflow_finished",
  "recovery_failed",
  "workflow_failed",
];
const uuidPattern = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
const timestampPattern = /^\d{4}-\d{2}-\d{2}T.*(?:Z|[+-]\d{2}:\d{2})$/;

function isRecord(value: unknown): value is Record<string, unknown> {
  return value !== null && typeof value === "object" && !Array.isArray(value);
}

function hasExactKeys(value: Record<string, unknown>, expected: string[]): boolean {
  return Object.keys(value).length === expected.length && expected.every((key) => key in value);
}

export function isStudioSubmissionCapabilities(
  value: unknown,
): value is StudioSubmissionCapabilities {
  return (
    isRecord(value) &&
    hasExactKeys(value, ["schema_version", "approval_mode"]) &&
    value.schema_version === "workflow-studio-capabilities/1" &&
    (value.approval_mode === "assigned_reviewer" || value.approval_mode === "app_users")
  );
}

function isTimestamp(value: unknown): value is string {
  return (
    typeof value === "string" && timestampPattern.test(value) && Number.isFinite(Date.parse(value))
  );
}

function isCursor(value: unknown): value is string | null {
  return value === null || (typeof value === "string" && value.length > 0 && value.length <= 512);
}

function isHistoryPage(value: unknown): value is WorkflowHistoryPage {
  if (!isRecord(value) || !hasExactKeys(value, ["schema_version", "items", "next_cursor"]))
    return false;
  return (
    value.schema_version === "workflow-history/1" &&
    isCursor(value.next_cursor) &&
    Array.isArray(value.items) &&
    value.items.every(
      (item) =>
        isRecord(item) &&
        hasExactKeys(item, ["id", "status", "decision", "created_at", "updated_at"]) &&
        typeof item.id === "string" &&
        uuidPattern.test(item.id) &&
        workflowStatuses.includes(item.status as WorkflowStatus) &&
        ["pending", "approved", "rejected"].includes(String(item.decision)) &&
        isTimestamp(item.created_at) &&
        isTimestamp(item.updated_at),
    )
  );
}

function isActivityPage(value: unknown): value is WorkflowActivityPage {
  if (!isRecord(value) || !hasExactKeys(value, ["schema_version", "items", "next_cursor"]))
    return false;
  return (
    value.schema_version === "workflow-activity/1" &&
    isCursor(value.next_cursor) &&
    Array.isArray(value.items) &&
    value.items.every(
      (item) =>
        isRecord(item) &&
        hasExactKeys(item, ["type", "created_at"]) &&
        activityTypes.includes(item.type as ActivityType) &&
        isTimestamp(item.created_at),
    )
  );
}

const isUuid = (value: unknown): value is string =>
  typeof value === "string" && uuidPattern.test(value);
const nullableBool = (value: unknown): boolean => value === null || typeof value === "boolean";
const boundedText = (value: unknown, max: number): value is string =>
  typeof value === "string" && value.length <= max;
const action = (value: unknown): boolean =>
  value === "partial_refund_10" || value === "replacement_shipment";
const amount = (value: unknown): boolean =>
  value === null || (typeof value === "string" && /^\d{1,18}\.\d{2}$/.test(value));
const policyFailure = (value: unknown): boolean =>
  value === null ||
  ["policy_evidence_missing", "policy_evidence_conflict", "policy_evidence_invalid"].includes(
    String(value),
  );
const testId = (value: unknown): value is string =>
  typeof value === "string" &&
  /^ORS-[0-9]{3}(?:-(?:digest-invalid|expired|non-applicable))?$/.test(value);
function isJson(value: unknown, depth = 0): value is JsonValue {
  if (depth > 20) return false;
  if (value === null || typeof value === "boolean" || typeof value === "string") return true;
  if (typeof value === "number") return Number.isFinite(value);
  if (Array.isArray(value))
    return value.length <= 1000 && value.every((item) => isJson(item, depth + 1));
  return (
    isRecord(value) &&
    Object.keys(value).length <= 1000 &&
    Object.values(value).every((item) => isJson(item, depth + 1))
  );
}
function stringList(value: unknown, max = 64): value is string[] {
  return (
    Array.isArray(value) && value.length <= max && value.every((item) => boundedText(item, 512))
  );
}
export function isStudioHistoryPage(value: unknown): value is StudioHistoryPage {
  return (
    isRecord(value) &&
    hasExactKeys(value, ["schema_version", "items", "next_cursor"]) &&
    value.schema_version === "workflow-history/2" &&
    isCursor(value.next_cursor) &&
    Array.isArray(value.items) &&
    value.items.length <= 100 &&
    value.items.every(
      (item) =>
        isRecord(item) &&
        hasExactKeys(item, [
          "id",
          "status",
          "decision",
          "created_at",
          "updated_at",
          "execution_complete",
          "approval_required",
          "input_summary",
        ]) &&
        isUuid(item.id) &&
        workflowStatuses.includes(item.status as WorkflowStatus) &&
        (item.decision === null || item.decision === "approved" || item.decision === "rejected") &&
        isTimestamp(item.created_at) &&
        isTimestamp(item.updated_at) &&
        typeof item.execution_complete === "boolean" &&
        nullableBool(item.approval_required) &&
        boundedText(item.input_summary, 160),
    )
  );
}
export function isStudioView(value: unknown): value is StudioView {
  if (
    !isRecord(value) ||
    !hasExactKeys(value, [
      "schema_version",
      "case_id",
      "approval_required",
      "latest_output",
      "decision_availability",
    ]) ||
    !["workflow-studio/1", "workflow-studio/2"].includes(String(value.schema_version)) ||
    !isUuid(value.case_id) ||
    !nullableBool(value.approval_required)
  )
    return false;
  const output = value.latest_output;
  const availability = value.decision_availability;
  if (
    !isRecord(output) ||
    !hasExactKeys(output, ["state", "proposal", "verified_actions", "failure_code"]) ||
    !["proposed", "awaiting_review", "applied", "rejected", "failed", "unavailable"].includes(
      String(output.state),
    ) ||
    !(
      policyFailure(output.failure_code) ||
      output.failure_code === "action_failed" ||
      output.failure_code === "workflow_failed"
    ) ||
    !Array.isArray(output.verified_actions) ||
    output.verified_actions.length > 64 ||
    !output.verified_actions.every(
      (item) =>
        isRecord(item) &&
        hasExactKeys(item, ["type", "amount", "currency", "quantity"]) &&
        action(item.type) &&
        amount(item.amount) &&
        (item.currency === null || item.currency === "USD") &&
        (item.quantity === null || item.quantity === 1),
    )
  )
    return false;
  const proposal = output.proposal;
  if (
    proposal !== null &&
    !(
      isRecord(proposal) &&
      hasExactKeys(proposal, ["version", "action", "amount", "currency"]) &&
      Number.isSafeInteger(proposal.version) &&
      Number(proposal.version) >= 1 &&
      action(proposal.action) &&
      amount(proposal.amount) &&
      (proposal.currency === null || proposal.currency === "USD")
    )
  )
    return false;
  if (
    !isRecord(availability) ||
    !hasExactKeys(
      availability,
      value.schema_version === "workflow-studio/2"
        ? ["allowed", "reason", "allowed_decisions"]
        : ["allowed", "reason"],
    ) ||
    typeof availability.allowed !== "boolean" ||
    ![
      "eligible",
      "not_pending",
      "approval_not_required",
      "not_authorized",
      "proposal_unavailable",
      "proposal_binding_invalid",
      "proposal_expired",
      "binding_unavailable",
    ].includes(String(availability.reason)) ||
    availability.allowed !== (availability.reason === "eligible")
  )
    return false;
  if (value.schema_version === "workflow-studio/1") return true;
  const decisions = availability.allowed_decisions;
  return (
    Array.isArray(decisions) &&
    decisions.length <= 2 &&
    decisions.every((decision) => decision === "approved" || decision === "rejected") &&
    new Set(decisions).size === decisions.length &&
    availability.allowed === decisions.length > 0
  );
}
export function isStepsPage(value: unknown): value is StepsPage {
  return (
    isRecord(value) &&
    hasExactKeys(value, ["schema_version", "items", "next_cursor", "completeness"]) &&
    value.schema_version === "workflow-steps/1" &&
    isCursor(value.next_cursor) &&
    ["complete", "incomplete", "legacy_lifecycle_only"].includes(String(value.completeness)) &&
    Array.isArray(value.items) &&
    value.items.length <= 100 &&
    value.items.every(
      (item) =>
        isRecord(item) &&
        hasExactKeys(item, [
          "event_id",
          "stage_instance_id",
          "invocation_id",
          "phase",
          "stage",
          "state",
          "created_at",
          "trace_id",
          "span_id",
          "error_type",
        ]) &&
        isUuid(item.event_id) &&
        isUuid(item.stage_instance_id) &&
        isUuid(item.invocation_id) &&
        (item.phase === "start" || item.phase === "resume") &&
        isLegacyWorkflowStage(item.stage) &&
        ["started", "succeeded", "failed"].includes(String(item.state)) &&
        isTimestamp(item.created_at) &&
        ((item.trace_id === null && item.span_id === null) ||
          (typeof item.trace_id === "string" &&
            /^[0-9a-f]{32}$/.test(item.trace_id) &&
            item.trace_id !== "0".repeat(32) &&
            typeof item.span_id === "string" &&
            /^[0-9a-f]{16}$/.test(item.span_id) &&
            item.span_id !== "0".repeat(16))) &&
        (item.error_type === null ||
          (item.state === "failed" &&
            typeof item.error_type === "string" &&
            /^[A-Za-z_][A-Za-z0-9_.]{0,127}$/.test(item.error_type))),
    )
  );
}
export function isIsolatedCatalog(value: unknown): value is IsolatedCatalog {
  if (
    !isRecord(value) ||
    !hasExactKeys(value, ["schema_version", "status", "scope", "scenario_set", "cases"]) ||
    value.schema_version !== "workflow-isolated-tests/1" ||
    !["available", "unavailable"].includes(String(value.status)) ||
    value.scope !== "proposal_rules" ||
    value.scenario_set !== "order-resolution-spec/0.1.0" ||
    !Array.isArray(value.cases) ||
    value.cases.length > 64 ||
    (value.status === "unavailable" && value.cases.length > 0)
  )
    return false;
  return (
    new Set(value.cases.map((item) => (isRecord(item) ? item.id : null))).size ===
      value.cases.length &&
    value.cases.every((item) => {
      if (
        !isRecord(item) ||
        !hasExactKeys(item, [
          "id",
          "title",
          "payload",
          "fields",
          "expected",
          "runnable",
          "not_covered",
        ]) ||
        !testId(item.id) ||
        !boundedText(item.title, 160) ||
        !item.title.length ||
        !isRecord(item.payload) ||
        !isJson(item.payload) ||
        typeof item.runnable !== "boolean" ||
        !stringList(item.not_covered, 8) ||
        !item.not_covered.length ||
        !Array.isArray(item.fields) ||
        item.fields.length > 8 ||
        !item.fields.every(
          (field) =>
            isRecord(field) &&
            hasExactKeys(field, ["label", "value"]) &&
            boundedText(field.label, 120) &&
            !!field.label.length &&
            boundedText(field.value, 256),
        )
      )
        return false;
      const expected = item.expected;
      return (
        isRecord(expected) &&
        hasExactKeys(expected, [
          "proposal_authoritative",
          "proposed_action",
          "approval_required",
          "failure_code",
        ]) &&
        typeof expected.proposal_authoritative === "boolean" &&
        nullableBool(expected.approval_required) &&
        policyFailure(expected.failure_code) &&
        (expected.proposed_action === null ||
          (isRecord(expected.proposed_action) && isJson(expected.proposed_action)))
      );
    })
  );
}
export function isIsolatedResult(value: unknown): value is IsolatedResult {
  return (
    isRecord(value) &&
    hasExactKeys(value, [
      "schema_version",
      "case_id",
      "mode",
      "scope",
      "status",
      "checks",
      "not_covered",
      "error_type",
    ]) &&
    value.schema_version === "workflow-isolated-test-result/1" &&
    testId(value.case_id) &&
    value.mode === "isolated" &&
    value.scope === "proposal_rules" &&
    ["passed", "failed", "not_covered"].includes(String(value.status)) &&
    stringList(value.not_covered, 8) &&
    (value.error_type === null || value.error_type === "InvalidInput") &&
    Array.isArray(value.checks) &&
    value.checks.length <= 64 &&
    value.checks.every(
      (item) =>
        isRecord(item) &&
        hasExactKeys(item, ["name", "expected", "observed", "passed"]) &&
        boundedText(item.name, 128) &&
        isJson(item.expected) &&
        isJson(item.observed) &&
        typeof item.passed === "boolean",
    ) &&
    (value.status !== "passed" ||
      (value.checks.length > 0 &&
        value.checks.every((item) => item.passed === true) &&
        value.error_type === null)) &&
    (value.status !== "not_covered" || (value.checks.length === 0 && value.not_covered.length > 0))
  );
}

export class HttpWorkflowClient implements WorkflowClient {
  constructor(
    private readonly tokenFor: (scope: Scope) => Promise<string>,
    private readonly traceparentFor?: () => string | undefined,
  ) {}

  private traceHeaders(): Record<string, string> {
    // The browser telemetry owner supplies a real active span, never a fabricated parent.
    let value: unknown;
    try {
      value = this.traceparentFor?.();
    } catch {
      return {};
    }
    if (
      typeof value !== "string" ||
      !/^00-[0-9a-f]{32}-[0-9a-f]{16}-[0-9a-f]{2}$/.test(value) ||
      value.slice(3, 35) === "0".repeat(32) ||
      value.slice(36, 52) === "0".repeat(16)
    )
      return {};
    return { traceparent: value };
  }

  private readonly eventVersionStates = new Map<string, EventVersionState>();

  private eventVersion(
    id: string,
    cursor: string | null,
    explicit?: WorkflowEventVersion,
  ): WorkflowEventVersion {
    const state = this.eventVersionStates.get(id);
    const versions = cursor === null ? state?.versions : state?.cursors.get(cursor);
    if (explicit !== undefined) {
      if (cursor !== null && versions && !versions.has(explicit))
        throw new WorkflowEventCursorError();
      return explicit;
    }
    // A retained cursor may also have an evicted binding from a different projection.
    if (cursor !== null && state?.hasEvictedCursors && state.versions.size > 1)
      throw new WorkflowEventCursorError();
    if (versions?.size === 1) return versions.values().next().value!;
    if (
      versions?.size ||
      (cursor !== null && state && [...state.versions].some((version) => version !== 2))
    ) {
      throw new WorkflowEventCursorError();
    }
    // Unknown cursors retain the pre-negotiation v2 default; other versions require an explicit version.
    return 2;
  }

  private rememberEventVersion(id: string, version: WorkflowEventVersion, cursors: string[]): void {
    let state = this.eventVersionStates.get(id);
    if (!state) {
      state = { versions: new Set(), cursors: new Map(), hasEvictedCursors: false };
      this.eventVersionStates.set(id, state);
    }
    state.versions.add(version);
    for (const cursor of cursors) {
      let versions = state.cursors.get(cursor);
      if (!versions) {
        if (state.cursors.size >= 5_000) {
          state.cursors.delete(state.cursors.keys().next().value!);
          state.hasEvictedCursors = true;
        }
        versions = new Set();
        state.cursors.set(cursor, versions);
      }
      versions.add(version);
    }
  }

  private async token(scope: Scope, signal?: AbortSignal): Promise<string> {
    try {
      const token = this.tokenFor(scope);
      return await (signal ? waitForToken(token, signal) : token);
    } catch (reason) {
      if (reason instanceof TokenWaitError) throw new WorkflowClientError(reason.message);
      throw new WorkflowClientError(
        "Unable to obtain a session token. Check your sign-in and try again.",
        true,
      );
    }
  }

  private async request<T>(
    scope: Scope,
    path: string,
    validate: (value: unknown) => value is T,
    options: {
      body?: unknown;
      method?: "POST";
      idempotencyKey?: string;
      signal?: AbortSignal;
      eventRoute?: boolean;
      noStore?: boolean;
      eventVersionProbe?: boolean;
      onValidResponse?: (response: Response) => void;
      measurePreparation?: boolean;
    } = {},
  ): Promise<T> {
    const started = options.measurePreparation ? performance.now() : undefined;
    const token = await this.token(scope, options.signal);
    let response: Response;
    try {
      const body = options.body === undefined ? undefined : JSON.stringify(options.body);
      const preparation =
        started === undefined ? undefined : Math.round(performance.now() - started);
      response = await fetch(path, {
        method: options.method ?? (options.body === undefined ? "GET" : "POST"),
        headers: {
          Authorization: `Bearer ${token}`,
          ...this.traceHeaders(),
          ...(preparation !== undefined && preparation >= 0 && preparation <= 30_000
            ? { "X-Workflow-Browser-Prepare-Ms": String(preparation) }
            : {}),
          ...(options.body === undefined ? {} : { "Content-Type": "application/json" }),
          ...(options.idempotencyKey ? { "Idempotency-Key": options.idempotencyKey } : {}),
        },
        body,
        credentials: "omit",
        redirect: "error",
        ...(options.eventRoute || options.noStore ? { cache: "no-store" } : {}),
        signal: options.signal,
      });
    } catch {
      throw new WorkflowClientError(
        options.body === undefined
          ? "The service could not be reached."
          : "The request outcome is unknown. Check the case before taking further action; do not resubmit blindly.",
      );
    }
    if (!response.ok) {
      if (response.status === 401)
        throw new WorkflowClientError("Your session is invalid or expired.", true);
      if (response.status === 403)
        throw new WorkflowClientError("You are not authorized for this record.", true);
      if (response.status === 404 && options.eventRoute) throw new WorkflowEventsNotFoundError();
      if (response.status === 404) throw new WorkflowClientError("The record was not found.", true);
      if (response.status === 422 && options.eventRoute) {
        if (options.eventVersionProbe) {
          let body: unknown;
          try {
            body = await response.json();
          } catch {
            /* Invalid responses remain cursor errors. */
          }
          if (isRecord(body) && Array.isArray(body.detail) && body.detail.length === 1) {
            const detail: unknown = body.detail[0];
            if (
              isRecord(detail) &&
              detail.type === "less_than_equal" &&
              Array.isArray(detail.loc) &&
              detail.loc.length === 2 &&
              detail.loc[0] === "query" &&
              detail.loc[1] === "schema_version" &&
              isRecord(detail.ctx) &&
              (detail.ctx.le === 1 || detail.ctx.le === 2)
            ) {
              throw new WorkflowEventVersionUnsupportedError(detail.ctx.le);
            }
          }
          if (
            isRecord(body) &&
            hasExactKeys(body, ["detail"]) &&
            body.detail === "Invalid request."
          ) {
            throw new WorkflowEventVersionProbeRejectedError();
          }
        }
        throw new WorkflowEventCursorError();
      }
      if (response.status === 409)
        throw new WorkflowClientError("The request conflicts with the current record.");
      if ((response.status === 422 || response.status === 503) && options.body !== undefined) {
        let body: unknown;
        try {
          body = await response.json();
        } catch {
          /* Unrecognized errors remain generic. */
        }
        if (
          response.status === 422 &&
          isRecord(body) &&
          hasExactKeys(body, ["detail"]) &&
          body.detail === "Invalid request."
        ) {
          throw new WorkflowClientError("The request was rejected as invalid. Review the input.");
        }
        if (response.status === 503 && isRecord(body) && hasExactKeys(body, ["code", "detail"])) {
          const messages: Record<string, string> = {
            hosted_authentication_failed:
              "The hosted service could not authenticate. Contact your administrator.",
            hosted_access_denied:
              "The hosted service denied the request. Contact your administrator to check service access.",
            hosted_execution_failed:
              "The hosted workflow reported a failure. Review the case before taking further action.",
            hosted_outcome_unknown:
              "The hosted workflow outcome is unknown. Check the case before taking further action; do not resubmit blindly.",
            hosted_previously_rejected:
              "The hosted request was previously rejected and was not re-sent. Review the case before taking further action.",
          };
          if (typeof body.code === "string" && Object.hasOwn(messages, body.code)) {
            throw new WorkflowClientError(messages[body.code]);
          }
        }
        if (
          response.status === 503 &&
          path === "/api/cases" &&
          isRecord(body) &&
          hasExactKeys(body, ["detail"]) &&
          body.detail === "Requested summary is unavailable."
        ) {
          throw new WorkflowClientError("Requested summary is unavailable.");
        }
      }
      throw new WorkflowClientError(
        options.body === undefined
          ? "The request failed."
          : "The request outcome is unknown. Check the case before taking further action; do not resubmit blindly.",
      );
    }
    let data: unknown;
    try {
      data = await response.json();
    } catch {
      if (options.eventRoute) throw new WorkflowEventCursorError();
      throw new WorkflowClientError(
        options.body === undefined
          ? "The service returned an invalid response."
          : "The request outcome is unknown. Check the case before taking further action; do not resubmit blindly.",
      );
    }
    if (!validate(data)) {
      if (options.eventRoute) throw new WorkflowEventCursorError();
      throw new WorkflowClientError(
        options.body === undefined
          ? "The service returned an invalid response."
          : "The request outcome is unknown. Check the case before taking further action; do not resubmit blindly.",
      );
    }
    options.onValidResponse?.(response);
    return data;
  }

  submit(
    reviewer: string | null,
    payload: Record<string, unknown>,
    idempotencyKey: string,
    options: { signal?: AbortSignal } = {},
  ): Promise<WorkflowCase> {
    return this.request("write", "/api/cases", isWorkflowCase, {
      body: { reviewer_id: reviewer, payload },
      idempotencyKey,
      measurePreparation: true,
      signal: options.signal,
    });
  }

  read(id: string, options: { signal?: AbortSignal } = {}): Promise<WorkflowCase> {
    return this.request("read", `/api/cases/${encodeURIComponent(id)}`, isWorkflowCase, options);
  }

  studioSubmissionCapabilities(
    options: { signal?: AbortSignal } = {},
  ): Promise<StudioSubmissionCapabilities> {
    return this.request("read", "/api/studio/capabilities", isStudioSubmissionCapabilities, {
      ...options,
      noStore: true,
    });
  }

  studioHistory(
    options: {
      status?: WorkflowStatus;
      limit?: number;
      cursor?: string;
      signal?: AbortSignal;
    } = {},
  ): Promise<StudioHistoryPage> {
    const query = new URLSearchParams();
    if (options.status) query.set("status", options.status);
    if (options.limit !== undefined) query.set("limit", String(options.limit));
    if (options.cursor) query.set("cursor", options.cursor);
    return this.request(
      "read",
      `/api/studio/cases${query.size ? `?${query}` : ""}`,
      isStudioHistoryPage,
      options,
    );
  }

  async studioView(
    id: string,
    options: { signal?: AbortSignal; schemaVersion?: 2 } = {},
  ): Promise<StudioView> {
    const suffix = options.schemaVersion === 2 ? "?schema_version=2" : "";
    const view = await this.request(
      "read",
      `/api/studio/cases/${encodeURIComponent(id)}${suffix}`,
      isStudioView,
      {
        signal: options.signal,
        noStore: options.schemaVersion === 2,
      },
    );
    if (view.case_id !== id)
      throw new WorkflowClientError("The service returned a mismatched case.");
    if (options.schemaVersion !== 2 && view.schema_version !== "workflow-studio/1") {
      throw new WorkflowClientError("The service returned an unsupported Studio version.");
    }
    return view;
  }

  steps(
    id: string,
    options: { limit?: number; cursor?: string; signal?: AbortSignal } = {},
  ): Promise<StepsPage> {
    const query = new URLSearchParams();
    if (options.limit !== undefined) query.set("limit", String(options.limit));
    if (options.cursor) query.set("cursor", options.cursor);
    return this.request(
      "read",
      `/api/studio/cases/${encodeURIComponent(id)}/steps${query.size ? `?${query}` : ""}`,
      isStepsPage,
      options,
    );
  }

  async events(
    id: string,
    options: {
      after?: string;
      limit?: number;
      signal?: AbortSignal;
      schemaVersion?: 1 | 2 | 3;
    } = {},
  ): Promise<WorkflowEventsPage> {
    if (options.after !== undefined && !isEventCursor(options.after))
      throw new WorkflowEventCursorError();
    const negotiate = options.schemaVersion === undefined && options.after === undefined;
    let version = negotiate
      ? 2
      : this.eventVersion(id, options.after ?? null, options.schemaVersion);
    const ensureActive = () => {
      if (options.signal?.aborted)
        throw new WorkflowClientError("The workflow event request was cancelled.");
    };
    const requestVersion = async (requested: WorkflowEventVersion, probe: boolean) => {
      ensureActive();
      const query = new URLSearchParams();
      query.set("schema_version", String(requested));
      if (options.after) query.set("after", options.after);
      if (options.limit !== undefined) query.set("limit", String(options.limit));
      let advertisedMax: string | null = null;
      const page = await this.request(
        "read",
        `/api/studio/cases/${encodeURIComponent(id)}/events?${query}`,
        isWorkflowEventsPage,
        {
          signal: options.signal,
          eventRoute: true,
          eventVersionProbe: probe,
          onValidResponse: (response) => {
            advertisedMax = response.headers?.get("X-Workflow-Event-Max-Version") ?? null;
          },
        },
      );
      ensureActive();
      if (
        page.case_id !== id ||
        (!page.items.length && page.next_cursor !== (options.after ?? null)) ||
        (!probe && page.schema_version !== `workflow-events/${requested}`)
      ) {
        throw new WorkflowEventCursorError();
      }
      return { page, advertisedMax };
    };
    let result: { page: WorkflowEventsPage; advertisedMax: string | null };
    try {
      result = await requestVersion(version, negotiate);
    } catch (reason) {
      ensureActive();
      if (reason instanceof WorkflowEventVersionUnsupportedError && reason.maxVersion < version) {
        version = reason.maxVersion;
      } else if (reason instanceof WorkflowEventVersionProbeRejectedError && version === 2) {
        version = 1;
      } else {
        throw reason;
      }
      result = await requestVersion(version, false);
      if (result.advertisedMax !== null && result.advertisedMax !== String(version)) {
        throw new WorkflowEventCursorError();
      }
    }
    ensureActive();
    if (negotiate && result.advertisedMax !== null) {
      if (
        !["1", "2", "3"].includes(result.advertisedMax) ||
        Number(result.page.schema_version.slice(-1)) > Number(result.advertisedMax)
      ) {
        throw new WorkflowEventCursorError();
      }
      if (result.advertisedMax === "3" && result.page.schema_version !== "workflow-events/3") {
        result = await requestVersion(3, false);
        ensureActive();
      }
    }
    if (options.after !== undefined) this.eventVersion(id, options.after, version);
    const actualVersion =
      result.page.schema_version === "workflow-events/1"
        ? 1
        : result.page.schema_version === "workflow-events/2"
          ? 2
          : 3;
    const cursors = result.page.items.map((item) => item.cursor);
    if (result.page.next_cursor !== null) cursors.push(result.page.next_cursor);
    this.rememberEventVersion(id, actualVersion, cursors);
    return result.page;
  }

  async eventStream(
    id: string,
    after: string | null,
    signal: AbortSignal,
    receive: (event: WorkflowEvent) => void,
    connected?: () => void,
    schemaVersion?: 1 | 2 | 3,
  ): Promise<void> {
    if (after !== null && !isEventCursor(after)) throw new WorkflowEventCursorError();
    const version = this.eventVersion(id, after, schemaVersion);
    const token = await this.token("read", signal);
    if (signal.aborted) return;
    const connection = new AbortController();
    const abort = () => connection.abort();
    signal.addEventListener("abort", abort, { once: true });
    const connectTimeout = setTimeout(abort, 15_000);
    try {
      const response = await fetch(
        `/api/studio/cases/${encodeURIComponent(id)}/events/stream?schema_version=${version}`,
        {
          headers: {
            Authorization: `Bearer ${token}`,
            ...this.traceHeaders(),
            Accept: "text/event-stream",
            ...(after ? { "Last-Event-ID": after } : {}),
          },
          credentials: "omit",
          redirect: "error",
          cache: "no-store",
          signal: connection.signal,
        },
      );
      clearTimeout(connectTimeout);
      if (signal.aborted || connection.signal.aborted) return;
      if (response.status === 401 || response.status === 403) {
        throw new WorkflowClientError("Workflow event access is no longer available.", true);
      }
      if (response.status === 404) throw new WorkflowEventsNotFoundError();
      if (response.status === 422) throw new WorkflowEventCursorError();
      if (
        !response.ok ||
        !response.body ||
        !response.headers.get("content-type")?.toLowerCase().startsWith("text/event-stream")
      ) {
        throw new WorkflowClientError("The workflow event stream is unavailable.");
      }
      const reader = response.body.getReader();
      const decoder = new TextDecoder("utf-8", { fatal: true });
      let buffer = "";
      let confirmed = false;
      const confirm = () => {
        if (!confirmed) {
          if (after !== null) this.eventVersion(id, after, version);
          confirmed = true;
          connected?.();
          if (!signal.aborted && !connection.signal.aborted) {
            this.rememberEventVersion(id, version, after === null ? [] : [after]);
          }
        }
      };
      const processFrame = (frame: string) => {
        let name: string | undefined;
        let eventId: string | undefined;
        let data: string | undefined;
        for (const line of frame.replace(/\r\n/g, "\n").split("\n")) {
          if (line.startsWith(":")) continue;
          const separator = line.indexOf(":");
          const field = separator < 0 ? line : line.slice(0, separator);
          let value = separator < 0 ? "" : line.slice(separator + 1);
          if (value.startsWith(" ")) value = value.slice(1);
          if (field === "event" && name === undefined) name = value;
          else if (field === "id" && eventId === undefined) eventId = value;
          else if (field === "data" && data === undefined) data = value;
          else throw new WorkflowEventCursorError();
        }
        if (name === undefined && eventId === undefined && data === undefined) {
          confirm();
          return;
        }
        let parsed: unknown;
        try {
          parsed = JSON.parse(data ?? "");
        } catch {
          throw new WorkflowEventCursorError();
        }
        if (
          (name === "retry" || name === "unavailable") &&
          eventId === undefined &&
          isRecord(parsed) &&
          Object.keys(parsed).length === 0
        ) {
          if (name === "unavailable")
            throw new WorkflowClientError("Workflow event access is no longer available.", true);
          throw new WorkflowClientError("The workflow event stream is temporarily unavailable.");
        }
        if (
          name !== "workflow.event" ||
          !isWorkflowEvent(parsed) ||
          parsed.case_id !== id ||
          parsed.cursor !== eventId ||
          parsed.schema_version !== `workflow-event/${version}`
        ) {
          throw new WorkflowEventCursorError();
        }
        confirm();
        if (!signal.aborted && !connection.signal.aborted) {
          this.rememberEventVersion(id, version, [parsed.cursor]);
          receive(parsed);
        }
      };
      try {
        while (!signal.aborted) {
          let idleTimeout: ReturnType<typeof setTimeout> | undefined;
          const idle = new Promise<never>((_resolve, reject) => {
            idleTimeout = setTimeout(() => {
              connection.abort();
              reject(new WorkflowClientError("The workflow event stream timed out."));
            }, 20_000);
          });
          let part: ReadableStreamReadResult<Uint8Array>;
          try {
            part = await Promise.race([reader.read(), idle]);
          } finally {
            clearTimeout(idleTimeout);
          }
          if (part.done) {
            buffer += decoder.decode();
            if (buffer.length)
              throw new WorkflowClientError("The workflow event stream was interrupted.");
            break;
          }
          buffer += decoder.decode(part.value, { stream: true });
          let boundary = /\r?\n\r?\n/.exec(buffer);
          while (boundary && !signal.aborted) {
            const frame = buffer.slice(0, boundary.index);
            buffer = buffer.slice(boundary.index + boundary[0].length);
            if (frame.length > 65_536) throw new WorkflowEventCursorError();
            processFrame(frame);
            boundary = /\r?\n\r?\n/.exec(buffer);
          }
          if (signal.aborted) break;
          if (buffer.length > 65_536) throw new WorkflowEventCursorError();
        }
      } finally {
        void reader.cancel().catch(() => {});
      }
    } finally {
      clearTimeout(connectTimeout);
      signal.removeEventListener("abort", abort);
      connection.abort();
    }
  }

  isolatedCatalog(options: { signal?: AbortSignal } = {}): Promise<IsolatedCatalog> {
    return this.request("read", "/api/studio/tests", isIsolatedCatalog, options);
  }

  async runIsolatedCase(
    id: string,
    options: { signal?: AbortSignal } = {},
  ): Promise<IsolatedResult> {
    const result = await this.request(
      "read",
      `/api/studio/tests/${encodeURIComponent(id)}/run`,
      isIsolatedResult,
      { ...options, method: "POST" },
    );
    if (result.case_id !== id)
      throw new WorkflowClientError("The service returned a mismatched test result.");
    return result;
  }

  listHistory(
    options: {
      status?: WorkflowStatus;
      limit?: number;
      cursor?: string;
      signal?: AbortSignal;
    } = {},
  ): Promise<WorkflowHistoryPage> {
    const query = new URLSearchParams();
    if (options.status) query.set("status", options.status);
    if (options.limit !== undefined) query.set("limit", String(options.limit));
    if (options.cursor) query.set("cursor", options.cursor);
    const suffix = query.size ? `?${query.toString()}` : "";
    return this.request("read", `/api/cases${suffix}`, isHistoryPage, { signal: options.signal });
  }

  activity(
    id: string,
    options: { limit?: number; cursor?: string; signal?: AbortSignal } = {},
  ): Promise<WorkflowActivityPage> {
    const query = new URLSearchParams();
    if (options.limit !== undefined) query.set("limit", String(options.limit));
    if (options.cursor) query.set("cursor", options.cursor);
    const suffix = query.size ? `?${query.toString()}` : "";
    return this.request(
      "read",
      `/api/cases/${encodeURIComponent(id)}/activity${suffix}`,
      isActivityPage,
      { signal: options.signal },
    );
  }

  async activityStream(
    id: string,
    signal: AbortSignal,
    refresh: () => void,
    connected?: () => void,
  ): Promise<void> {
    const token = await this.token("read", signal);
    if (signal.aborted) return;
    const connection = new AbortController();
    const abort = () => connection.abort();
    signal.addEventListener("abort", abort, { once: true });
    const connectTimeout = setTimeout(abort, 15_000);
    try {
      const response = await fetch(`/api/cases/${encodeURIComponent(id)}/activity/stream`, {
        headers: {
          Authorization: `Bearer ${token}`,
          Accept: "text/event-stream",
          ...this.traceHeaders(),
        },
        credentials: "omit",
        redirect: "error",
        signal: connection.signal,
      });
      clearTimeout(connectTimeout);
      if ([401, 403, 404].includes(response.status)) {
        throw new WorkflowClientError("Activity access is no longer available.", true);
      }
      if (
        !response.ok ||
        !response.body ||
        !response.headers.get("content-type")?.startsWith("text/event-stream")
      ) {
        throw new WorkflowClientError("Live activity is unavailable.");
      }
      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";
      let confirmed = false;
      try {
        while (!signal.aborted) {
          let idleTimeout: ReturnType<typeof setTimeout> | undefined;
          const idle = new Promise<never>((_resolve, reject) => {
            idleTimeout = setTimeout(() => {
              reject(new WorkflowClientError("Live activity timed out."));
              connection.abort();
            }, 20_000);
          });
          let part: ReadableStreamReadResult<Uint8Array>;
          try {
            part = await Promise.race([reader.read(), idle]);
          } finally {
            clearTimeout(idleTimeout);
          }
          if (part.done) break;
          buffer += decoder.decode(part.value, { stream: true }).replace(/\r/g, "");
          if (buffer.length > 8192)
            throw new WorkflowClientError("Live activity returned an invalid response.");
          let boundary = buffer.indexOf("\n\n");
          while (boundary !== -1) {
            const event = buffer.slice(0, boundary);
            buffer = buffer.slice(boundary + 2);
            if (event === "event: activity.refresh\ndata: {}") refresh();
            else if (event === "event: unavailable\ndata: {}") {
              throw new WorkflowClientError("Activity access is no longer available.", true);
            } else if (event === "event: retry\ndata: {}") {
              throw new WorkflowClientError("Live activity is temporarily unavailable.");
            } else if (event !== ": heartbeat") {
              throw new WorkflowClientError("Live activity returned an invalid response.");
            }
            if (!confirmed) {
              confirmed = true;
              connected?.();
            }
            boundary = buffer.indexOf("\n\n");
          }
        }
      } finally {
        await reader.cancel();
      }
    } finally {
      clearTimeout(connectTimeout);
      signal.removeEventListener("abort", abort);
      connection.abort();
    }
  }

  decide(
    id: string,
    decision: "approved" | "rejected",
    binding?: DecisionBinding,
  ): Promise<WorkflowCase> {
    return this.request(
      "approve",
      `/api/cases/${encodeURIComponent(id)}/decision`,
      isWorkflowCase,
      {
        body: { decision, ...binding },
        measurePreparation: true,
      },
    );
  }
}
