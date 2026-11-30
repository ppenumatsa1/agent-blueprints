export type Decision = "pending" | "approved" | "rejected";
export type Scope = "read" | "write" | "approve";
export type WorkflowStatus = "created" | "pending" | "approved" | "rejected" | "completed" | "failed";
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
export interface StudioView {
  schema_version: "workflow-studio/1";
  case_id: string;
  approval_required: boolean | null;
  latest_output: {
    state: "proposed" | "awaiting_review" | "applied" | "rejected" | "failed" | "unavailable";
    proposal: SafeProposal | null;
    verified_actions: VerifiedAction[];
    failure_code: "policy_evidence_missing" | "policy_evidence_invalid" | "policy_evidence_conflict" | "action_failed" | "workflow_failed" | null;
  };
  decision_availability: {
    allowed: boolean;
    reason: "eligible" | "not_pending" | "approval_not_required" | "not_authorized" | "proposal_unavailable" | "proposal_binding_invalid" | "proposal_expired" | "binding_unavailable";
  };
}
export interface StepEvent {
  event_id: string;
  stage_instance_id: string;
  invocation_id: string;
  phase: "start" | "resume";
  stage: "authorization" | "policy" | "proposal" | "approval" | "effect" | "persistence";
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
export type JsonValue = null | boolean | number | string | JsonValue[] | { [key: string]: JsonValue };
export interface IsolatedCase {
  id: string;
  title: string;
  payload: Record<string, JsonValue>;
  fields: Array<{ label: string; value: string }>;
  expected: {
    proposal_authoritative: boolean;
    proposed_action: Record<string, JsonValue> | null;
    approval_required: boolean | null;
    failure_code: "policy_evidence_missing" | "policy_evidence_conflict" | "policy_evidence_invalid" | null;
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
  submit(reviewer: string, payload: Record<string, unknown>, idempotencyKey: string): Promise<WorkflowCase>;
  read(id: string, options?: { signal?: AbortSignal }): Promise<WorkflowCase>;
  listHistory(options?: {
    status?: WorkflowStatus;
    limit?: number;
    cursor?: string;
  }): Promise<WorkflowHistoryPage>;
  activity(id: string, options?: { limit?: number; cursor?: string; signal?: AbortSignal }): Promise<WorkflowActivityPage>;
  activityStream?(id: string, signal: AbortSignal, refresh: () => void, connected?: () => void): Promise<void>;
  studioHistory?(options?: { status?: WorkflowStatus; limit?: number; cursor?: string; signal?: AbortSignal }): Promise<StudioHistoryPage>;
  studioView?(id: string, options?: { signal?: AbortSignal }): Promise<StudioView>;
  steps?(id: string, options?: { limit?: number; cursor?: string; signal?: AbortSignal }): Promise<StepsPage>;
  isolatedCatalog?(options?: { signal?: AbortSignal }): Promise<IsolatedCatalog>;
  runIsolatedCase?(id: string, options?: { signal?: AbortSignal }): Promise<IsolatedResult>;
  decide(
    id: string,
    decision: "approved" | "rejected",
    binding?: DecisionBinding,
  ): Promise<WorkflowCase>;
}

export class WorkflowClientError extends Error {
  constructor(message: string, readonly authorizationFailure = false) {
    super(message);
  }
}

class TokenWaitError extends Error {}

function waitForToken(token: Promise<string>, signal: AbortSignal): Promise<string> {
  return new Promise((resolve, reject) => {
    let timer: ReturnType<typeof setTimeout>;
    const cleanup = () => {
      clearTimeout(timer);
      signal.removeEventListener("abort", aborted);
    };
    const aborted = () => {
      cleanup();
      reject(new TokenWaitError("Token acquisition was cancelled."));
    };
    timer = setTimeout(() => {
      cleanup();
      reject(new TokenWaitError("Token acquisition timed out."));
    }, 15_000);
    token.then(
      (value) => { cleanup(); resolve(value); },
      (error: unknown) => { cleanup(); reject(error); },
    );
    if (signal.aborted) {
      aborted();
      return;
    }
    signal.addEventListener("abort", aborted, { once: true });
  });
}

function newTraceparent(): string | undefined {
  try {
    const bytes = crypto.getRandomValues(new Uint8Array(24));
    const hex = (part: Uint8Array) => Array.from(part, (value) => value.toString(16).padStart(2, "0")).join("");
    const trace = hex(bytes.subarray(0, 16));
    const parent = hex(bytes.subarray(16));
    if (/^0+$/.test(trace) || /^0+$/.test(parent)) return undefined;
    return `00-${trace}-${parent}-01`;
  } catch {
    return undefined;
  }
}

function isWorkflowCase(value: unknown): value is WorkflowCase {
  if (!value || typeof value !== "object") return false;
  const record = value as Record<string, unknown>;
  return (
    typeof record.id === "string" &&
    typeof record.correlation_id === "string" &&
    ["created", "pending", "approved", "rejected", "completed", "failed"].includes(String(record.status)) &&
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

const workflowStatuses: WorkflowStatus[] = ["created", "pending", "approved", "rejected", "completed", "failed"];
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

function isTimestamp(value: unknown): value is string {
  return typeof value === "string" && timestampPattern.test(value) && Number.isFinite(Date.parse(value));
}

function isCursor(value: unknown): value is string | null {
  return value === null || (typeof value === "string" && value.length > 0 && value.length <= 512);
}

function isHistoryPage(value: unknown): value is WorkflowHistoryPage {
  if (!isRecord(value) || !hasExactKeys(value, ["schema_version", "items", "next_cursor"])) return false;
  return (
    value.schema_version === "workflow-history/1" &&
    isCursor(value.next_cursor) &&
    Array.isArray(value.items) &&
    value.items.every((item) =>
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
  if (!isRecord(value) || !hasExactKeys(value, ["schema_version", "items", "next_cursor"])) return false;
  return (
    value.schema_version === "workflow-activity/1" &&
    isCursor(value.next_cursor) &&
    Array.isArray(value.items) &&
    value.items.every((item) =>
      isRecord(item) &&
      hasExactKeys(item, ["type", "created_at"]) &&
      activityTypes.includes(item.type as ActivityType) &&
      isTimestamp(item.created_at),
    )
  );
}

const isUuid = (value: unknown): value is string => typeof value === "string" && uuidPattern.test(value);
const nullableBool = (value: unknown): boolean => value === null || typeof value === "boolean";
const boundedText = (value: unknown, max: number): value is string => typeof value === "string" && value.length <= max;
const action = (value: unknown): boolean => value === "partial_refund_10" || value === "replacement_shipment";
const amount = (value: unknown): boolean => value === null || (typeof value === "string" && /^\d{1,18}\.\d{2}$/.test(value));
const policyFailure = (value: unknown): boolean => value === null || ["policy_evidence_missing", "policy_evidence_conflict", "policy_evidence_invalid"].includes(String(value));
const testId = (value: unknown): value is string => typeof value === "string" && /^ORS-[0-9]{3}(?:-(?:digest-invalid|expired|non-applicable))?$/.test(value);
function isJson(value: unknown, depth = 0): value is JsonValue {
  if (depth > 20) return false;
  if (value === null || typeof value === "boolean" || typeof value === "string") return true;
  if (typeof value === "number") return Number.isFinite(value);
  if (Array.isArray(value)) return value.length <= 1000 && value.every((item) => isJson(item, depth + 1));
  return isRecord(value) && Object.keys(value).length <= 1000 && Object.values(value).every((item) => isJson(item, depth + 1));
}
function stringList(value: unknown, max = 64): value is string[] {
  return Array.isArray(value) && value.length <= max && value.every((item) => boundedText(item, 512));
}
export function isStudioHistoryPage(value: unknown): value is StudioHistoryPage {
  return isRecord(value) && hasExactKeys(value, ["schema_version", "items", "next_cursor"])
    && value.schema_version === "workflow-history/2" && isCursor(value.next_cursor)
    && Array.isArray(value.items) && value.items.length <= 100
    && value.items.every((item) => isRecord(item)
      && hasExactKeys(item, ["id", "status", "decision", "created_at", "updated_at", "execution_complete", "approval_required", "input_summary"])
      && isUuid(item.id) && workflowStatuses.includes(item.status as WorkflowStatus)
      && (item.decision === null || item.decision === "approved" || item.decision === "rejected")
      && isTimestamp(item.created_at) && isTimestamp(item.updated_at) && typeof item.execution_complete === "boolean"
      && nullableBool(item.approval_required) && boundedText(item.input_summary, 160));
}
export function isStudioView(value: unknown): value is StudioView {
  if (!isRecord(value) || !hasExactKeys(value, ["schema_version", "case_id", "approval_required", "latest_output", "decision_availability"])
    || value.schema_version !== "workflow-studio/1" || !isUuid(value.case_id) || !nullableBool(value.approval_required)) return false;
  const output = value.latest_output;
  const availability = value.decision_availability;
  if (!isRecord(output) || !hasExactKeys(output, ["state", "proposal", "verified_actions", "failure_code"])
    || !["proposed", "awaiting_review", "applied", "rejected", "failed", "unavailable"].includes(String(output.state))
    || !(policyFailure(output.failure_code) || output.failure_code === "action_failed" || output.failure_code === "workflow_failed")
    || !Array.isArray(output.verified_actions) || output.verified_actions.length > 64
    || !output.verified_actions.every((item) => isRecord(item) && hasExactKeys(item, ["type", "amount", "currency", "quantity"])
      && action(item.type) && amount(item.amount) && (item.currency === null || item.currency === "USD")
      && (item.quantity === null || item.quantity === 1))) return false;
  const proposal = output.proposal;
  if (proposal !== null && !(isRecord(proposal) && hasExactKeys(proposal, ["version", "action", "amount", "currency"])
    && Number.isSafeInteger(proposal.version) && Number(proposal.version) >= 1 && action(proposal.action)
    && amount(proposal.amount) && (proposal.currency === null || proposal.currency === "USD"))) return false;
  return isRecord(availability) && hasExactKeys(availability, ["allowed", "reason"])
    && typeof availability.allowed === "boolean"
    && ["eligible", "not_pending", "approval_not_required", "not_authorized", "proposal_unavailable", "proposal_binding_invalid", "proposal_expired", "binding_unavailable"].includes(String(availability.reason))
    && (availability.allowed === (availability.reason === "eligible"));
}
export function isStepsPage(value: unknown): value is StepsPage {
  return isRecord(value) && hasExactKeys(value, ["schema_version", "items", "next_cursor", "completeness"])
    && value.schema_version === "workflow-steps/1" && isCursor(value.next_cursor)
    && ["complete", "incomplete", "legacy_lifecycle_only"].includes(String(value.completeness))
    && Array.isArray(value.items) && value.items.length <= 100
    && value.items.every((item) => isRecord(item)
      && hasExactKeys(item, ["event_id", "stage_instance_id", "invocation_id", "phase", "stage", "state", "created_at", "trace_id", "span_id", "error_type"])
      && isUuid(item.event_id) && isUuid(item.stage_instance_id) && isUuid(item.invocation_id)
      && (item.phase === "start" || item.phase === "resume")
      && ["authorization", "policy", "proposal", "approval", "effect", "persistence"].includes(String(item.stage))
      && ["started", "succeeded", "failed"].includes(String(item.state)) && isTimestamp(item.created_at)
      && ((item.trace_id === null && item.span_id === null) || (typeof item.trace_id === "string" && /^[0-9a-f]{32}$/.test(item.trace_id)
        && item.trace_id !== "0".repeat(32) && typeof item.span_id === "string" && /^[0-9a-f]{16}$/.test(item.span_id) && item.span_id !== "0".repeat(16)))
      && (item.error_type === null || (item.state === "failed" && typeof item.error_type === "string" && /^[A-Za-z_][A-Za-z0-9_.]{0,127}$/.test(item.error_type))));
}
export function isIsolatedCatalog(value: unknown): value is IsolatedCatalog {
  if (!isRecord(value) || !hasExactKeys(value, ["schema_version", "status", "scope", "scenario_set", "cases"])
    || value.schema_version !== "workflow-isolated-tests/1" || !["available", "unavailable"].includes(String(value.status))
    || value.scope !== "proposal_rules" || value.scenario_set !== "order-resolution-spec/0.1.0"
    || !Array.isArray(value.cases) || value.cases.length > 64 || (value.status === "unavailable" && value.cases.length > 0)) return false;
  return new Set(value.cases.map((item) => isRecord(item) ? item.id : null)).size === value.cases.length
    && value.cases.every((item) => {
      if (!isRecord(item) || !hasExactKeys(item, ["id", "title", "payload", "fields", "expected", "runnable", "not_covered"])
        || !testId(item.id) || !boundedText(item.title, 160) || !item.title.length
        || !isRecord(item.payload) || !isJson(item.payload) || typeof item.runnable !== "boolean"
        || !stringList(item.not_covered, 8) || !item.not_covered.length
        || !Array.isArray(item.fields) || item.fields.length > 8
        || !item.fields.every((field) => isRecord(field) && hasExactKeys(field, ["label", "value"])
          && boundedText(field.label, 120) && !!field.label.length && boundedText(field.value, 256))) return false;
      const expected = item.expected;
      return isRecord(expected) && hasExactKeys(expected, ["proposal_authoritative", "proposed_action", "approval_required", "failure_code"])
        && typeof expected.proposal_authoritative === "boolean" && nullableBool(expected.approval_required)
        && policyFailure(expected.failure_code)
        && (expected.proposed_action === null || (isRecord(expected.proposed_action) && isJson(expected.proposed_action)));
    });
}
export function isIsolatedResult(value: unknown): value is IsolatedResult {
  return isRecord(value) && hasExactKeys(value, ["schema_version", "case_id", "mode", "scope", "status", "checks", "not_covered", "error_type"])
    && value.schema_version === "workflow-isolated-test-result/1" && testId(value.case_id)
    && value.mode === "isolated" && value.scope === "proposal_rules" && ["passed", "failed", "not_covered"].includes(String(value.status))
    && stringList(value.not_covered, 8) && (value.error_type === null || value.error_type === "InvalidInput")
    && Array.isArray(value.checks) && value.checks.length <= 64
    && value.checks.every((item) => isRecord(item) && hasExactKeys(item, ["name", "expected", "observed", "passed"])
      && boundedText(item.name, 128) && isJson(item.expected) && isJson(item.observed) && typeof item.passed === "boolean")
    && (value.status !== "passed" || (value.checks.length > 0 && value.checks.every((item) => item.passed === true) && value.error_type === null))
    && (value.status !== "not_covered" || (value.checks.length === 0 && value.not_covered.length > 0));
}

export class HttpWorkflowClient implements WorkflowClient {
  constructor(private readonly tokenFor: (scope: Scope) => Promise<string>) {}

  private async token(scope: Scope, signal?: AbortSignal): Promise<string> {
    try {
      const token = this.tokenFor(scope);
      return await (signal ? waitForToken(token, signal) : token);
    } catch (reason) {
      if (reason instanceof TokenWaitError) throw new WorkflowClientError(reason.message);
      throw new WorkflowClientError("Sign in again or grant the required permission.", true);
    }
  }

  private async request<T>(
    scope: Scope,
    path: string,
    validate: (value: unknown) => value is T,
    options: { body?: unknown; method?: "POST"; idempotencyKey?: string; signal?: AbortSignal } = {},
  ): Promise<T> {
    const token = await this.token(scope, options.signal);
    let response: Response;
    try {
      const traceparent = newTraceparent();
      response = await fetch(path, {
        method: options.method ?? (options.body === undefined ? "GET" : "POST"),
        headers: {
          Authorization: `Bearer ${token}`,
          ...(options.body === undefined ? {} : { "Content-Type": "application/json" }),
          ...(options.idempotencyKey ? { "Idempotency-Key": options.idempotencyKey } : {}),
          ...(traceparent ? { traceparent } : {}),
        },
        body: options.body === undefined ? undefined : JSON.stringify(options.body),
        credentials: "omit",
        redirect: "error",
        signal: options.signal,
      });
    } catch {
      throw new WorkflowClientError("The service could not be reached. Check the record before retrying.");
    }
    if (!response.ok) {
      if (response.status === 401) throw new WorkflowClientError("Your session is invalid or expired.", true);
      if (response.status === 403) throw new WorkflowClientError("You are not authorized for this record.", true);
      if (response.status === 404) throw new WorkflowClientError("The record was not found.", true);
      if (response.status === 409) throw new WorkflowClientError("The request conflicts with the current record.");
      throw new WorkflowClientError("The request failed. Check the record before retrying.");
    }
    const data: unknown = await response.json();
    if (!validate(data)) throw new WorkflowClientError("The service returned an invalid response.");
    return data;
  }

  submit(reviewer: string, payload: Record<string, unknown>, idempotencyKey: string): Promise<WorkflowCase> {
    return this.request("write", "/api/cases", isWorkflowCase, {
      body: { reviewer_id: reviewer, payload },
      idempotencyKey,
    });
  }

  read(id: string, options: { signal?: AbortSignal } = {}): Promise<WorkflowCase> {
    return this.request("read", `/api/cases/${encodeURIComponent(id)}`, isWorkflowCase, options);
  }

  studioHistory(options: { status?: WorkflowStatus; limit?: number; cursor?: string; signal?: AbortSignal } = {}): Promise<StudioHistoryPage> {
    const query = new URLSearchParams();
    if (options.status) query.set("status", options.status);
    if (options.limit !== undefined) query.set("limit", String(options.limit));
    if (options.cursor) query.set("cursor", options.cursor);
    return this.request("read", `/api/studio/cases${query.size ? `?${query}` : ""}`, isStudioHistoryPage, options);
  }

  async studioView(id: string, options: { signal?: AbortSignal } = {}): Promise<StudioView> {
    const view = await this.request("read", `/api/studio/cases/${encodeURIComponent(id)}`, isStudioView, options);
    if (view.case_id !== id) throw new WorkflowClientError("The service returned a mismatched case.");
    return view;
  }

  steps(id: string, options: { limit?: number; cursor?: string; signal?: AbortSignal } = {}): Promise<StepsPage> {
    const query = new URLSearchParams();
    if (options.limit !== undefined) query.set("limit", String(options.limit));
    if (options.cursor) query.set("cursor", options.cursor);
    return this.request("read", `/api/studio/cases/${encodeURIComponent(id)}/steps${query.size ? `?${query}` : ""}`, isStepsPage, options);
  }

  isolatedCatalog(options: { signal?: AbortSignal } = {}): Promise<IsolatedCatalog> {
    return this.request("read", "/api/studio/tests", isIsolatedCatalog, options);
  }

  async runIsolatedCase(id: string, options: { signal?: AbortSignal } = {}): Promise<IsolatedResult> {
    const result = await this.request("read", `/api/studio/tests/${encodeURIComponent(id)}/run`, isIsolatedResult, { ...options, method: "POST" });
    if (result.case_id !== id) throw new WorkflowClientError("The service returned a mismatched test result.");
    return result;
  }

  listHistory(options: { status?: WorkflowStatus; limit?: number; cursor?: string } = {}): Promise<WorkflowHistoryPage> {
    const query = new URLSearchParams();
    if (options.status) query.set("status", options.status);
    if (options.limit !== undefined) query.set("limit", String(options.limit));
    if (options.cursor) query.set("cursor", options.cursor);
    const suffix = query.size ? `?${query.toString()}` : "";
    return this.request("read", `/api/cases${suffix}`, isHistoryPage);
  }

  activity(id: string, options: { limit?: number; cursor?: string; signal?: AbortSignal } = {}): Promise<WorkflowActivityPage> {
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

  async activityStream(id: string, signal: AbortSignal, refresh: () => void, connected?: () => void): Promise<void> {
    const token = await this.token("read", signal);
    if (signal.aborted) return;
    const connection = new AbortController();
    const abort = () => connection.abort();
    signal.addEventListener("abort", abort, { once: true });
    const connectTimeout = setTimeout(abort, 15_000);
    try {
      const response = await fetch(`/api/cases/${encodeURIComponent(id)}/activity/stream`, {
        headers: { Authorization: `Bearer ${token}`, Accept: "text/event-stream" },
        credentials: "omit",
        redirect: "error",
        signal: connection.signal,
      });
      clearTimeout(connectTimeout);
      if ([401, 403, 404].includes(response.status)) {
        throw new WorkflowClientError("Activity access is no longer available.", true);
      }
      if (!response.ok || !response.body || !response.headers.get("content-type")?.startsWith("text/event-stream")) {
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
          if (buffer.length > 8192) throw new WorkflowClientError("Live activity returned an invalid response.");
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
    return this.request("approve", `/api/cases/${encodeURIComponent(id)}/decision`, isWorkflowCase, {
      body: { decision, ...binding },
    });
  }
}
