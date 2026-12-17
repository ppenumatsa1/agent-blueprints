import { useEffect, useRef, useState, type FormEvent } from "react";

import {
  isStudioSubmissionCapabilities,
  isStudioView,
  WorkflowClientError,
  type ApprovalMode,
  type DecisionOutcome,
  type StudioView,
  type WorkflowCase,
  type WorkflowClient,
} from "../api";
import { abortableRead, studioReadTimeoutMs } from "../abortable-read";
import { decisionLabel } from "../decision-label";
import { parseRequestDraft, withSelectedRequestIntent } from "../request-intent";
import type { StudioUseCase, WorkflowStudioProfile } from "../studio-profile";
import { ApprovalPanel } from "./approval-panel";
import { CaseMetadataPanel } from "./case-metadata-panel";
import { CaseSummaryPanel } from "./case-summary-panel";
import { ActivityTimeline } from "./activity-timeline";
import { HistorySidebar } from "./history-sidebar";
import { RequestComposer } from "./request-composer";
import { EvidencePanel } from "./evidence-panel";
import { ProtocolContextPanel } from "./protocol-context-panel";
import { TestTools } from "./test-tools";
import { LatestOutput } from "./latest-output";

export interface StudioShellProps {
  profile: WorkflowStudioProfile;
  signedIn: boolean;
  signedInUser?: string;
  authBusy?: boolean;
  signIn(): Promise<void>;
  signInAgain?(): Promise<void>;
  signOut(): Promise<void>;
  client: WorkflowClient;
}

const uuid = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
const demoScenarioIds = new Set([
  "ORS-001",
  "ORS-002",
  "ORS-003",
  "ORS-006",
  "ORS-007",
  "ORS-008-digest-invalid",
  "ORS-008-expired",
  "ORS-008-non-applicable",
]);

function message(error: unknown): string {
  return error instanceof WorkflowClientError
    ? error.message
    : "The request could not be completed.";
}

export function StudioShell({
  profile,
  signedIn,
  signedInUser,
  authBusy = false,
  signIn,
  signInAgain,
  signOut,
  client,
}: StudioShellProps) {
  const [reviewer, setReviewer] = useState("");
  const [payload, setPayload] = useState("{}");
  const [recordId, setRecordId] = useState("");
  const [record, setRecord] = useState<WorkflowCase | null>(null);
  const [newRun, setNewRun] = useState(true);
  const [exampleId, setExampleId] = useState("");
  const [composerRevision, setComposerRevision] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [refreshError, setRefreshError] = useState("");
  const [historyRefresh, setHistoryRefresh] = useState(0);
  const [activityRefresh, setActivityRefresh] = useState(0);
  const [eventRefresh, setEventRefresh] = useState(0);
  const handledEventRefresh = useRef(0);
  const demoSubmission = useRef<AbortController | null>(null);
  const demoCaseToFocus = useRef<string | null>(null);
  const selectedRunHeading = useRef<HTMLHeadingElement>(null);
  const [demoRuns, setDemoRuns] = useState<Partial<Record<string, string | null>>>({});
  const [startingDemo, setStartingDemo] = useState<string | null>(null);
  const [demoError, setDemoError] = useState("");
  const submission = useRef<{ fingerprint: string; key: string } | null>(null);
  const recordRequest = useRef(0);
  const projectionGeneration = useRef(0);
  const verifiedProjectionGeneration = useRef(0);
  const eventRefreshTimer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  const [studio, setStudio] = useState<StudioView | null>(null);
  const [studioLoading, setStudioLoading] = useState(false);
  const [studioError, setStudioError] = useState("");
  const [capabilityRetry, setCapabilityRetry] = useState(0);
  const [submissionPolicy, setSubmissionPolicy] = useState<{
    client: WorkflowClient;
    retry: number;
    mode: ApprovalMode | null;
    error: string;
  } | null>(null);
  const policyEnabled = !!profile.studioSubmissionPolicy;
  const currentPolicy =
    signedIn &&
    policyEnabled &&
    submissionPolicy?.client === client &&
    submissionPolicy.retry === capabilityRetry
      ? submissionPolicy
      : null;
  const submissionMode = policyEnabled ? (currentPolicy?.mode ?? null) : "assigned_reviewer";
  const demoCases =
    submissionMode === "app_users" && profile.useCaseCatalog?.status === "available"
      ? profile.useCaseCatalog.cases.filter((item) => demoScenarioIds.has(item.id))
      : [];
  const studioViewVersion = profile.studioViewVersion;
  const studioEnabled = !!profile.studio && (!!client.studioView || studioViewVersion === 2);
  const selectedCaseId = record?.id;
  const view = studio?.case_id === selectedCaseId ? studio : null;

  useEffect(() => {
    setDemoRuns({});
    setStartingDemo(null);
    setDemoError("");
    return () => {
      demoSubmission.current?.abort();
      demoSubmission.current = null;
    };
  }, [client, signedIn]);

  useEffect(() => {
    if (selectedCaseId && demoCaseToFocus.current === selectedCaseId) {
      demoCaseToFocus.current = null;
      selectedRunHeading.current?.focus();
    }
  }, [selectedCaseId]);

  useEffect(() => {
    if (!signedIn || !policyEnabled) {
      setSubmissionPolicy(null);
      return;
    }
    let active = true;
    const request = new AbortController();
    const timeout = setTimeout(() => request.abort(), studioReadTimeoutMs);
    async function readPolicy() {
      try {
        if (!client.studioSubmissionCapabilities)
          throw new WorkflowClientError("Submission policy is not available in this client.");
        const result = await abortableRead(
          client.studioSubmissionCapabilities({ signal: request.signal }),
          request.signal,
        );
        if (!isStudioSubmissionCapabilities(result))
          throw new WorkflowClientError("The service returned an invalid submission policy.");
        if (active && !request.signal.aborted) {
          setSubmissionPolicy({
            client,
            retry: capabilityRetry,
            mode: result.approval_mode,
            error: "",
          });
        }
      } catch (reason) {
        if (active)
          setSubmissionPolicy({
            client,
            retry: capabilityRetry,
            mode: null,
            error: request.signal.aborted
              ? "Submission policy request timed out."
              : message(reason),
          });
      } finally {
        clearTimeout(timeout);
      }
    }
    void readPolicy();
    return () => {
      active = false;
      clearTimeout(timeout);
      request.abort();
    };
  }, [signedIn, policyEnabled, client, capabilityRetry]);

  useEffect(() => {
    setStudio(null);
    setStudioError("");
    if (!signedIn || !selectedCaseId || !studioEnabled) {
      setStudioLoading(false);
      return;
    }
    if (!client.studioView) {
      setStudioLoading(false);
      setStudioError("Authoritative decision availability is unavailable.");
      return;
    }
    let active = true;
    let timer: ReturnType<typeof setTimeout>;
    let controller: AbortController | undefined;
    let timeout: ReturnType<typeof setTimeout>;
    async function read() {
      const request = new AbortController();
      const requestGeneration = projectionGeneration.current;
      controller = request;
      setStudioLoading(true);
      const expired = new Promise<never>((_, reject) => {
        timeout = setTimeout(() => {
          request.abort();
          reject(new WorkflowClientError("Authoritative output refresh timed out."));
        }, 15_000);
      });
      try {
        const result = await Promise.race([
          client.studioView!(selectedCaseId!, {
            signal: request.signal,
            ...(studioViewVersion === 2 ? { schemaVersion: 2 as const } : {}),
          }),
          expired,
        ]);
        if (
          !isStudioView(result) ||
          result.case_id !== selectedCaseId ||
          (studioViewVersion !== 2 && result.schema_version !== "workflow-studio/1")
        ) {
          throw new WorkflowClientError("The service returned an invalid Studio response.");
        }
        if (active && projectionGeneration.current === requestGeneration) {
          verifiedProjectionGeneration.current = requestGeneration;
          setStudio(result);
          setStudioError("");
        }
      } catch (reason) {
        if (active && projectionGeneration.current === requestGeneration) {
          setStudio(null);
          setStudioError(message(reason));
          if (reason instanceof WorkflowClientError && reason.accessUnverified) {
            setRefreshError(message(reason));
            setRecord(null);
            return;
          }
        }
      } finally {
        clearTimeout(timeout);
        if (active && projectionGeneration.current === requestGeneration) setStudioLoading(false);
      }
      if (active) timer = setTimeout(() => void read(), 5_000);
    }
    void read();
    return () => {
      active = false;
      clearTimeout(timer);
      clearTimeout(timeout);
      controller?.abort();
    };
  }, [
    selectedCaseId,
    signedIn,
    studioEnabled,
    studioViewVersion,
    client,
    activityRefresh,
    eventRefresh,
  ]);

  useEffect(
    () => () => {
      clearTimeout(eventRefreshTimer.current);
      eventRefreshTimer.current = undefined;
    },
    [selectedCaseId, signedIn, client],
  );

  useEffect(() => {
    if (!signedIn || busy || !record) return;
    const refreshNow = eventRefresh !== handledEventRefresh.current;
    handledEventRefresh.current = eventRefresh;
    if (!refreshNow && record.execution_complete) return;
    const current = record;
    const requestNumber = recordRequest.current;
    let active = true;
    let timer: ReturnType<typeof setTimeout>;
    let timeout: ReturnType<typeof setTimeout>;
    let controller: AbortController | undefined;
    function schedule(delay = 5_000) {
      timer = setTimeout(() => {
        const request = new AbortController();
        controller = request;
        const expired = new Promise<never>((_resolve, reject) => {
          timeout = setTimeout(() => {
            request.abort();
            reject(new WorkflowClientError("Case refresh timed out."));
          }, 15_000);
        });
        const read = Promise.resolve().then(() =>
          client.read(current.id, { signal: request.signal }),
        );
        void Promise.race([read, expired])
          .then((updated) => {
            if (active && recordRequest.current === requestNumber) {
              if (updated.id !== current.id)
                throw new WorkflowClientError("The service returned a mismatched case.");
              setRefreshError("");
              setRecord(updated);
              if (
                updated.status !== current.status ||
                updated.decision !== current.decision ||
                updated.execution_complete !== current.execution_complete
              ) {
                setHistoryRefresh((value) => value + 1);
                setActivityRefresh((value) => value + 1);
              }
              if (!updated.execution_complete) schedule();
            }
          })
          .catch((reason: unknown) => {
            if (active && recordRequest.current === requestNumber) {
              if (reason instanceof WorkflowClientError && reason.accessUnverified) {
                setRecord(null);
              } else {
                if (!current.execution_complete) schedule();
              }
              setRefreshError(message(reason));
            }
          })
          .finally(() => {
            clearTimeout(timeout);
          });
      }, delay);
    }
    schedule(refreshNow ? 0 : 5_000);
    return () => {
      active = false;
      clearTimeout(timer);
      clearTimeout(timeout);
      controller?.abort();
    };
  }, [signedIn, busy, record, client, eventRefresh]);

  useEffect(() => {
    if (!signedIn || busy) return;
    const refreshVisible = () => {
      if (document.visibilityState === "visible") setHistoryRefresh((value) => value + 1);
    };
    document.addEventListener("visibilitychange", refreshVisible);
    return () => document.removeEventListener("visibilitychange", refreshVisible);
  }, [signedIn, busy]);

  async function run(operation: () => Promise<void>) {
    setError("");
    setRefreshError("");
    setBusy(true);
    try {
      await operation();
    } catch (reason) {
      setError(message(reason));
    } finally {
      setBusy(false);
    }
  }

  async function create(event: FormEvent) {
    event.preventDefault();
    if (demoSubmission.current) return;
    await run(async () => {
      if (!submissionMode)
        throw new WorkflowClientError("Submission policy is unavailable. Retry before submitting.");
      if (submissionMode === "assigned_reviewer" && !uuid.test(reviewer))
        throw new WorkflowClientError("Enter a reviewer object ID.");
      let data: unknown;
      try {
        data = JSON.parse(payload);
      } catch {
        throw new WorkflowClientError("Request data must be valid JSON.");
      }
      if (!data || typeof data !== "object" || Array.isArray(data)) {
        throw new WorkflowClientError("Request data must be a JSON object.");
      }
      const fingerprint = JSON.stringify({ reviewer, data });
      if (submission.current?.fingerprint !== fingerprint) {
        if (!globalThis.crypto?.randomUUID)
          throw new WorkflowClientError("Secure request IDs are unavailable.");
        submission.current = { fingerprint, key: globalThis.crypto.randomUUID() };
      }
      const result = await client.submit(
        submissionMode === "app_users" ? null : reviewer,
        data as Record<string, unknown>,
        submission.current.key,
      );
      recordRequest.current += 1;
      setRecord(result);
      setRecordId(result.id);
      setNewRun(false);
      setReviewer("");
      setPayload("{}");
      setExampleId("");
      submission.current = null;
      setComposerRevision((value) => value + 1);
      setHistoryRefresh((value) => value + 1);
    });
  }

  async function open(event: FormEvent) {
    event.preventDefault();
    const requestNumber = ++recordRequest.current;
    await run(async () => {
      if (!uuid.test(recordId)) throw new WorkflowClientError("Enter a valid case ID.");
      setRecord(null);
      const result = await client.read(recordId);
      if (recordRequest.current === requestNumber) {
        setRecord(result);
        setNewRun(false);
      }
    });
  }

  async function selectHistoryRecord(id: string) {
    const requestNumber = ++recordRequest.current;
    setRecordId(id);
    setRecord(null);
    await run(async () => {
      const result = await client.read(id);
      if (recordRequest.current === requestNumber) {
        setRecord(result);
        setNewRun(false);
      }
    });
  }

  async function startDemoCases(items: readonly StudioUseCase[]) {
    if (busy || demoSubmission.current || submissionMode !== "app_users") return;
    const controller = new AbortController();
    demoSubmission.current = controller;
    setDemoError("");
    try {
      for (const item of items) {
        if (controller.signal.aborted) return;
        if (item.id in demoRuns || !demoCases.includes(item)) continue;
        setStartingDemo(item.id);
        try {
          const result = await client.submit(null, item.payload, crypto.randomUUID(), {
            signal: AbortSignal.any([controller.signal, AbortSignal.timeout(120_000)]),
          });
          if (controller.signal.aborted) return;
          setDemoRuns((values) => ({ ...values, [item.id]: result.id }));
        } catch (reason) {
          if (controller.signal.aborted) return;
          setDemoRuns((values) => ({ ...values, [item.id]: null }));
          setDemoError(`${item.id}: ${message(reason)} The demo launch stopped.`);
          return;
        } finally {
          if (!controller.signal.aborted) setHistoryRefresh((value) => value + 1);
        }
      }
    } finally {
      if (demoSubmission.current === controller) {
        demoSubmission.current = null;
        setStartingDemo(null);
      }
    }
  }

  async function decide(decision: "approved" | "rejected") {
    if (
      !record ||
      !authorizedToDecide ||
      !allowedDecisions.includes(decision) ||
      (studioEnabled && verifiedProjectionGeneration.current !== projectionGeneration.current)
    )
      return;
    recordRequest.current += 1;
    const binding = profile.decisionBinding?.(record);
    await run(async () => {
      let updated: WorkflowCase;
      try {
        updated = binding
          ? await client.decide(record.id, decision, binding)
          : await client.decide(record.id, decision);
      } catch (reason) {
        // Unverified access must remove stale decision controls.
        if (reason instanceof WorkflowClientError && reason.accessUnverified) setRecord(null);
        throw reason;
      }
      setRecord(updated);
      setHistoryRefresh((value) => value + 1);
      setActivityRefresh((value) => value + 1);
    });
  }

  function startNewRun() {
    recordRequest.current += 1;
    setRecord(null);
    setStudio(null);
    setRecordId("");
    setNewRun(true);
    clearDraft();
  }

  function clearDraft() {
    setReviewer("");
    setPayload("{}");
    setExampleId("");
    submission.current = null;
    setComposerRevision((value) => value + 1);
    setError("");
    setRefreshError("");
  }

  function loadTestInput(input: StudioUseCase) {
    submission.current = null;
    setPayload(
      JSON.stringify(
        withSelectedRequestIntent(input.payload, parseRequestDraft(payload), profile.requestIntent),
        null,
        2,
      ),
    );
    setExampleId(input.id);
    setComposerRevision((value) => value + 1);
    setError("");
  }

  async function refreshWorkspace() {
    recordRequest.current += 1;
    projectionGeneration.current += 1;
    await run(async () => {
      if (policyEnabled) setCapabilityRetry((value) => value + 1);
      setHistoryRefresh((value) => value + 1);
      setActivityRefresh((value) => value + 1);
      if (record) {
        try {
          const updated = await client.read(record.id);
          if (updated.id !== record.id)
            throw new WorkflowClientError("The service returned a mismatched case.");
          setRecord(updated);
        } catch (reason) {
          if (reason instanceof WorkflowClientError && reason.accessUnverified) setRecord(null);
          throw reason;
        }
      }
    });
  }

  function workflowChanged() {
    if (studioEnabled) {
      projectionGeneration.current += 1;
      setStudio(null);
      setStudioLoading(true);
    }
    if (eventRefreshTimer.current) return;
    eventRefreshTimer.current = setTimeout(() => {
      eventRefreshTimer.current = undefined;
      setEventRefresh((value) => value + 1);
      setHistoryRefresh((value) => value + 1);
    }, 200);
  }

  const status =
    record?.status === "completed" && !record.execution_complete ? "recovering" : record?.status;
  const approvalRequired = studioEnabled
    ? (view?.approval_required ?? undefined)
    : record
      ? profile.approvalRequired?.(record)
      : undefined;
  const decision = record ? decisionLabel(record, approvalRequired, studioEnabled) : "";
  const currentBinding = record ? profile.decisionBinding?.(record) : undefined;
  const proposalMatchesBinding =
    !studioEnabled ||
    !profile.decisionBinding ||
    (!!view?.latest_output.proposal &&
      currentBinding?.proposal_version === view.latest_output.proposal.version &&
      currentBinding.action === view.latest_output.proposal.action);
  const canDecide =
    !!record &&
    record.status === "pending" &&
    record.decision === "pending" &&
    !record.failure_code &&
    (!profile.decisionBinding || !!currentBinding) &&
    proposalMatchesBinding &&
    (!profile.approvalRequired || approvalRequired === true);
  const authorizedToDecide =
    canDecide &&
    (!studioEnabled ||
      (!studioLoading &&
        !!view?.decision_availability.allowed &&
        view.decision_availability.reason === "eligible"));
  const allowedDecisions: readonly DecisionOutcome[] = !authorizedToDecide
    ? []
    : view?.schema_version === "workflow-studio/2"
      ? view.decision_availability.allowed_decisions
      : ["approved", "rejected"];
  const outcome =
    record?.failure_code || status === "failed"
      ? "The workflow reported a failure. Review the case before retrying."
      : status === "recovering"
        ? "Completion is recorded, but execution is not yet confirmed."
        : status === "rejected" || decision === "rejected"
          ? "The review decision was rejected."
          : status === "completed" && record?.execution_complete
            ? "The case record confirms workflow completion."
            : decision === "pending"
              ? "The workflow is waiting for its configured review decision."
              : decision === "approved"
                ? "Approval is recorded; execution is not yet confirmed."
                : "The workflow has not reported a final outcome.";
  return (
    <main className="shell">
      <header className="header">
        <div>
          <p className="eyebrow">{profile.eyebrow}</p>
          <h1>{profile.title}</h1>
          <p className="header-description">{profile.description}</p>
          {signedIn && signedInUser && (
            <p className="signed-in-user">Signed in as {signedInUser}</p>
          )}
        </div>
        {signedIn && (
          <div className="header-actions" role="group" aria-label="Workflow actions">
            <button type="button" onClick={startNewRun} disabled={busy}>
              New Run
            </button>
            <button
              type="button"
              className="secondary"
              disabled={busy || authBusy}
              onClick={() => void refreshWorkspace()}
            >
              Refresh
            </button>
            <button
              className="secondary"
              disabled={busy || authBusy}
              onClick={() => void run(signOut)}
            >
              Sign out
            </button>
          </div>
        )}
      </header>
      {signedIn && (
        <nav className="studio-nav" aria-label="Studio panels">
          {profile.capabilities.history && <a href="#history-heading">History</a>}
          <a href="#workflow-panel">{record ? "Selected run" : "Request workspace"}</a>
          {profile.panels?.testTools && <a href="#test-tools">Test Tools</a>}
          {record && <a href="#review-panel">Review details</a>}
        </nav>
      )}
      {(error || refreshError) && (
        <p className="alert" role="alert">
          {error || refreshError}
        </p>
      )}
      {authBusy && <p role="status">Completing sign-in…</p>}
      {signedIn && signInAgain && (
        <section className="card" aria-label="Session renewal">
          <p role="status">Sign in again to restore access to workflow data.</p>
          <button type="button" disabled={busy || authBusy} onClick={() => void run(signInAgain)}>
            Sign in again
          </button>
        </section>
      )}
      {!signedIn ? (
        <section className="card">
          <h2>Sign in to continue</h2>
          <p>Use an authorized Microsoft Entra account for this application.</p>
          <button disabled={busy || authBusy} onClick={() => void run(signIn)}>
            Sign in
          </button>
        </section>
      ) : (
        <div className={`layout${profile.capabilities.history ? "" : " without-history"}`}>
          {profile.capabilities.history && (
            <HistorySidebar
              profile={profile}
              client={client}
              selectedId={record?.id ?? null}
              refreshKey={historyRefresh}
              disabled={busy}
              onSelect={(id) => void selectHistoryRecord(id)}
            />
          )}
          <section
            className="workflow-main"
            id="workflow-panel"
            aria-label="Request workspace"
            tabIndex={-1}
          >
            <div className="composer-dock">
              <div id="composer-content">
                {policyEnabled &&
                  !submissionMode &&
                  (currentPolicy?.error ? (
                    <div className="alert" role="alert">
                      Submission policy is unavailable or invalid. New requests are disabled.
                      <p>{currentPolicy.error}</p>
                      <button
                        type="button"
                        className="secondary"
                        disabled={busy}
                        onClick={() => setCapabilityRetry((value) => value + 1)}
                      >
                        Retry submission policy
                      </button>
                    </div>
                  ) : (
                    <p role="status">Loading submission policy…</p>
                  ))}
                <RequestComposer
                  key={composerRevision}
                  profile={profile}
                  reviewer={reviewer}
                  payload={payload}
                  busy={busy}
                  reviewerRequired={submissionMode === "assigned_reviewer"}
                  submissionReady={!!submissionMode && !startingDemo}
                  sharedSubmission={submissionMode === "app_users"}
                  exampleId={exampleId}
                  focusOnMount={composerRevision > 0}
                  onClear={clearDraft}
                  onReviewerChange={(value) => {
                    if (value !== reviewer) submission.current = null;
                    setReviewer(value);
                  }}
                  onPayloadChange={(value) => {
                    if (value !== payload) submission.current = null;
                    setPayload(value);
                  }}
                  onSubmit={(event) => void create(event)}
                />
                {!profile.panels?.testTools && profile.capabilities.manualTests ? (
                  <section className="card" aria-label="Synthetic manual tests">
                    <h2>Synthetic manual tests</h2>
                    <p>
                      Unavailable: application-supplied test code is not isolated from real systems.
                    </p>
                  </section>
                ) : null}
              </div>
            </div>
            {profile.panels?.testTools && (
              <TestTools
                catalog={profile.useCaseCatalog}
                client={client}
                disabled={busy}
                onLoad={loadTestInput}
                demo={
                  demoCases.length
                    ? {
                        cases: demoCases,
                        runs: demoRuns,
                        starting: startingDemo,
                        error: demoError,
                        start: (items) => void startDemoCases(items),
                        open: (id) => {
                          demoCaseToFocus.current = id;
                          void selectHistoryRecord(id);
                        },
                      }
                    : undefined
                }
              />
            )}
            {newRun ? (
              <details className="card case-lookup">
                <summary>{profile.labels.openCase}</summary>
                <form onSubmit={open}>
                  <label htmlFor="record-id">{profile.labels.caseId}</label>
                  <div className="inline">
                    <input
                      id="record-id"
                      value={recordId}
                      onChange={(event) => setRecordId(event.target.value)}
                    />
                    <button className="secondary" type="submit" disabled={busy}>
                      {profile.labels.open}
                    </button>
                  </div>
                </form>
              </details>
            ) : record && status ? (
              <section className="card run-workspace" aria-labelledby="run-heading">
                <div className="run-heading">
                  <h2 id="run-heading" ref={selectedRunHeading} tabIndex={-1}>
                    Selected run
                  </h2>
                  <span
                    className={`status-badge status-${status}`}
                    role="status"
                    aria-label={`Case status: ${status}`}
                  >
                    {status}
                  </span>
                </div>
                <dl className="run-overview" aria-label="Run overview">
                  <div>
                    <dt>Case ID</dt>
                    <dd className="identifier" translate="no">
                      {record.id}
                    </dd>
                  </div>
                  <div>
                    <dt>Decision</dt>
                    <dd>{decision}</dd>
                  </div>
                  <div>
                    <dt>Execution record</dt>
                    <dd>{record.execution_complete ? "Complete" : "Not confirmed"}</dd>
                  </div>
                </dl>
                {record.failure_code && (
                  <p className="alert">
                    Recovery or action failed. Check the case before retrying.
                  </p>
                )}
                {profile.capabilities.history && (
                  <ActivityTimeline
                    caseId={record.id}
                    client={client}
                    profile={profile}
                    refreshKey={activityRefresh}
                    onWorkflowChange={workflowChanged}
                    onAuthorizationDenied={() => {
                      setRecord(null);
                      setRefreshError("Access to step observations could not be verified.");
                    }}
                  />
                )}
                {profile.panels?.protocol !== false && (
                  <ProtocolContextPanel key={record.id} record={record} profile={profile} />
                )}
                <details className="case-lookup">
                  <summary>Open another case by ID</summary>
                  <form onSubmit={open}>
                    <label htmlFor="record-id">{profile.labels.caseId}</label>
                    <div className="inline">
                      <input
                        id="record-id"
                        value={recordId}
                        onChange={(event) => setRecordId(event.target.value)}
                      />
                      <button className="secondary" type="submit" disabled={busy}>
                        {profile.labels.open}
                      </button>
                    </div>
                  </form>
                </details>
              </section>
            ) : (
              <section className="card" aria-live="polite">
                <h2>{busy ? "Loading workflow" : "No case selected"}</h2>
                {busy && <p role="status">Working…</p>}
                {!busy && <p>Select a case from history or start a new run.</p>}
              </section>
            )}
          </section>
          <aside
            className="review-rail"
            id="review-panel"
            aria-label="Workflow review"
            tabIndex={-1}
          >
            {record && status ? (
              <>
                <section className="card">
                  <p className="eyebrow">Human-in-the-loop</p>
                  <ApprovalPanel
                    record={record}
                    approvalRequired={approvalRequired}
                    authoritative={studioEnabled}
                    pending={authorizedToDecide}
                    allowedDecisions={allowedDecisions}
                    busy={busy}
                    profile={profile}
                    onDecide={(value) => void decide(value)}
                  />
                  {studioEnabled && view && !view.decision_availability.allowed && (
                    <p className="hint">
                      Decision availability:{" "}
                      {view.decision_availability.reason.replaceAll("_", " ")}.
                    </p>
                  )}
                </section>
                <LatestOutput view={view} loading={studioLoading} legacySummary={outcome} />
                {studioError && (
                  <p role="alert" className="alert">
                    {studioError}
                  </p>
                )}
                <section className="card">
                  <CaseSummaryPanel record={record} profile={profile} />
                </section>
                {profile.panels?.metadata !== false && (
                  <section className="card">
                    <CaseMetadataPanel record={record} status={status} decision={decision} />
                  </section>
                )}
                {profile.panels?.evidence === false ? null : profile.capabilities.evidence &&
                  profile.projectEvidence ? (
                  <section className="card">
                    <EvidencePanel record={record} project={profile.projectEvidence} />
                  </section>
                ) : (
                  <section className="card evidence-unavailable">
                    <h2>Evidence</h2>
                    <p>Evidence is not available for this workflow.</p>
                  </section>
                )}
              </>
            ) : (
              <>
                <section className="card approval-empty">
                  <h2>Human-in-the-loop</h2>
                  <p>Select a workflow to view its approval state.</p>
                </section>
                <section className="card">
                  <h2>Latest Output</h2>
                  <p>Select a workflow to inspect its output. No execution receipt is available.</p>
                </section>
              </>
            )}
          </aside>
        </div>
      )}
    </main>
  );
}
