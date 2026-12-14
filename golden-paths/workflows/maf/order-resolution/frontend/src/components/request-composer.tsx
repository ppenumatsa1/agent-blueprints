import { useEffect, useRef, useState, type FormEvent } from "react";

import { parseRequestDraft, withSelectedRequestIntent } from "../request-intent";
import type { WorkflowStudioProfile } from "../studio-profile";
import { UseCaseEditor } from "./use-case-editor";

interface RequestComposerProps {
  profile: WorkflowStudioProfile;
  reviewer: string;
  payload: string;
  busy: boolean;
  reviewerRequired: boolean;
  submissionReady: boolean;
  sharedSubmission?: boolean;
  exampleId?: string;
  focusOnMount?: boolean;
  onClear(): void;
  onReviewerChange(value: string): void;
  onPayloadChange(value: string): void;
  onSubmit(event: FormEvent): void;
}

export function RequestComposer({
  profile,
  reviewer,
  payload,
  busy,
  reviewerRequired,
  submissionReady,
  sharedSubmission = false,
  exampleId = "",
  focusOnMount = false,
  onClear,
  onReviewerChange,
  onPayloadChange,
  onSubmit,
}: RequestComposerProps) {
  const initialExample = profile.useCaseCatalog?.cases.find((item) => item.id === exampleId);
  const [selectedId, setSelectedId] = useState(exampleId);
  const [loadedId, setLoadedId] = useState(exampleId);
  const [editorValue, setEditorValue] = useState<Record<string, unknown>>(
    initialExample ? structuredClone(initialExample.payload) : {},
  );
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => {
    if (focusOnMount) heading.current?.focus();
  }, [focusOnMount]);
  const catalog = profile.useCaseCatalog;
  const cases = catalog?.status === "available" ? catalog.cases : [];
  const selected = cases.find((item) => item.id === selectedId);
  const loaded = cases.find((item) => item.id === loadedId);
  const intent = profile.requestIntent;
  const draft = intent ? parseRequestDraft(payload) : undefined;
  const selectedIntent = intent?.options.find(({ value }) => value === draft?.[intent.field]);

  function updateStructuredPayload(value: Record<string, unknown>) {
    onPayloadChange(JSON.stringify(withSelectedRequestIntent(value, draft, intent), null, 2));
  }

  function loadUseCase() {
    if (!selected) return;
    updateStructuredPayload(selected.payload);
    setEditorValue(structuredClone(selected.payload));
    setLoadedId(selected.id);
  }

  const payloadControl = (
    <details className="advanced-input">
      <summary>Advanced: edit request JSON</summary>
      <label htmlFor="payload">{profile.labels.payload}</label>
      <textarea
        id="payload"
        value={payload}
        onChange={(event) => {
          setLoadedId("");
          onPayloadChange(event.target.value);
        }}
        rows={6}
        disabled={busy}
      />
    </details>
  );

  return (
    <section className="card request-composer" aria-labelledby="request-heading">
      <h2 id="request-heading" tabIndex={-1} ref={heading}>
        {profile.labels.newRequest}
      </h2>
      <p>
        {sharedSubmission
          ? "Review the input before submitting. Decision eligibility is determined separately for each case."
          : profile.labels.requestGuidance}
      </p>
      <form onSubmit={onSubmit}>
        {catalog?.status === "available" && (
          <div className="use-case-picker">
            <label htmlFor="use-case">Synthetic use case</label>
            <select
              id="use-case"
              value={selectedId}
              disabled={busy}
              onChange={(event) => setSelectedId(event.target.value)}
            >
              <option value="">Choose a use case</option>
              {cases.map((item) => (
                <option value={item.id} key={item.id}>
                  {item.id}: {item.title}
                </option>
              ))}
            </select>
            <button
              type="button"
              className="secondary"
              disabled={busy || !selected}
              onClick={loadUseCase}
            >
              Load use case
            </button>
            <p className="hint">
              Loading only prepares input; it does not run a test or submit a case.
            </p>
            {loaded && (
              <div className="use-case-preview">
                <p role="status">
                  <strong>Loaded: {loaded.id}</strong> — {loaded.title}
                </p>
                <p className="hint">
                  Synthetic policy inputs are not independently verified evidence.
                </p>
                <h3>Request inputs</h3>
                <UseCaseEditor
                  template={loaded.payload}
                  value={editorValue}
                  disabled={busy}
                  onChange={(value) => {
                    setEditorValue(value);
                    updateStructuredPayload(value);
                  }}
                />
              </div>
            )}
          </div>
        )}
        {catalog?.status === "unavailable" && (
          <p className="alert" role="status">
            Synthetic use cases are unavailable for the selected assets.
          </p>
        )}
        {intent && (
          <>
            <label htmlFor="request-intent">{intent.label}</label>
            <select
              id="request-intent"
              value={selectedIntent?.value ?? ""}
              disabled={busy || (!draft && payload.trim() !== "")}
              onChange={(event) => {
                const next = { ...draft };
                const value = event.target.value;
                if (value) next[intent.field] = value;
                else delete next[intent.field];
                onPayloadChange(JSON.stringify(next, null, 2));
              }}
              aria-describedby="request-intent-help"
            >
              <option value="">No summary requested</option>
              {intent.options.map(({ label, value }) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>
            <p id="request-intent-help" className="hint">
              This preference does not grant access or change approval rules.
            </p>
          </>
        )}
        {reviewerRequired && (
          <>
            <label htmlFor="reviewer">{profile.labels.reviewer}</label>
            <input
              id="reviewer"
              value={reviewer}
              onChange={(event) => onReviewerChange(event.target.value)}
              autoComplete="off"
              required
              disabled={busy}
              aria-describedby="reviewer-help"
            />
            <p id="reviewer-help" className="hint">
              The reviewer is authorized separately by the service.
            </p>
          </>
        )}
        {payloadControl}
        <div className="actions">
          <button type="submit" disabled={busy || !submissionReady}>
            {profile.labels.submit}
          </button>
          <button type="button" className="secondary" disabled={busy} onClick={onClear}>
            Clear
          </button>
        </div>
        {busy && <p role="status">Working…</p>}
      </form>
    </section>
  );
}
