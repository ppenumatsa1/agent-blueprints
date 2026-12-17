import { AbstractAgent, EventType, type BaseEvent, type RunAgentInput } from "@ag-ui/client";
import { Observable } from "rxjs";

import { WorkflowEventCursorError } from "./api";
import { isWorkflowEvent, type WorkflowEvent } from "./workflow-events";

type ObservationSource = (
  signal: AbortSignal,
  receive: (event: WorkflowEvent) => void,
  connected: () => void,
) => Promise<void>;

const customEventName = "agent-blueprints.workflow-event";
const observerMetadata = { "agent-blueprints": { kind: "read-only-observer-subscription" } };

export class WorkflowObserverValidationError extends WorkflowEventCursorError {}

export class WorkflowEventObserver extends AbstractAgent {
  private cancelCurrent?: () => void;
  private failCurrent?: (reason: unknown) => void;
  private acknowledgeStarted?: () => void;
  private acknowledgeCurrent?: () => void;
  private failed = false;
  private failure: unknown;

  constructor(
    private readonly caseId: string,
    private readonly source: ObservationSource,
    private readonly signal: AbortSignal,
    private readonly receive: (event: WorkflowEvent) => void,
    private readonly connected: () => void,
  ) {
    super({ description: "Read-only subscription to recorded workflow events" });
    this.subscribe({
      onRunStartedEvent: () => {
        if (this.failed) return;
        try {
          this.connected();
          this.acknowledgeStarted?.();
        } catch (reason) {
          this.failCurrent?.(reason);
        }
      },
      onCustomEvent: ({ event }) => {
        if (this.failed) return;
        try {
          if (
            event.name !== customEventName ||
            !isWorkflowEvent(event.value) ||
            event.value.schema_version === "workflow-event/1" ||
            event.value.case_id !== this.caseId
          ) {
            throw new WorkflowObserverValidationError();
          }
          this.receive(event.value);
          this.acknowledgeCurrent?.();
        } catch (reason) {
          this.failCurrent?.(reason);
        }
      },
    });
  }

  run(input: RunAgentInput): Observable<BaseEvent> {
    return new Observable<BaseEvent>((subscriber) => {
      const controller = new AbortController();
      let started = false;
      let startDelivered = false;
      let sourceEnded = false;
      let inFlight = false;
      // The SSE callback is synchronous, but AG-UI subscribers apply events asynchronously.
      const pending: WorkflowEvent[] = [];
      this.failed = false;
      this.failure = undefined;

      const deliverNext = () => {
        if (
          !startDelivered ||
          inFlight ||
          this.failed ||
          subscriber.closed ||
          controller.signal.aborted
        )
          return;
        const event = pending.shift();
        if (event) {
          inFlight = true;
          subscriber.next({ type: EventType.CUSTOM, name: customEventName, value: event });
        } else if (sourceEnded) {
          subscriber.next({
            type: EventType.RUN_FINISHED,
            threadId: input.threadId,
            runId: input.runId,
            metadata: observerMetadata,
          });
          subscriber.complete();
        }
      };
      const fail = (reason: unknown) => {
        if (this.failed || subscriber.closed) return;
        this.failed = true;
        this.failure = reason;
        controller.abort();
        subscriber.next({
          type: EventType.RUN_ERROR,
          message: "Observer subscription failed.",
          code: "OBSERVER_SUBSCRIPTION_FAILED",
          metadata: observerMetadata,
        });
        subscriber.complete();
      };
      const cancel = () => {
        if (subscriber.closed) return;
        controller.abort();
        subscriber.error(new DOMException("Observer subscription cancelled.", "AbortError"));
      };
      const start = () => {
        if (started || subscriber.closed || controller.signal.aborted) return;
        started = true;
        subscriber.next({
          type: EventType.RUN_STARTED,
          threadId: input.threadId,
          runId: input.runId,
          protocolVersion: "1.0",
          metadata: observerMetadata,
        });
      };
      this.cancelCurrent = cancel;
      this.failCurrent = fail;
      this.acknowledgeStarted = () => {
        startDelivered = true;
        deliverNext();
      };
      this.acknowledgeCurrent = () => {
        inFlight = false;
        deliverNext();
      };
      this.signal.addEventListener("abort", cancel, { once: true });

      if (this.signal.aborted) {
        cancel();
      } else {
        void Promise.resolve()
          .then(() => {
            if (controller.signal.aborted) return;
            return this.source(
              controller.signal,
              (event) => {
                if (subscriber.closed || controller.signal.aborted) return;
                if (
                  !started ||
                  !isWorkflowEvent(event) ||
                  event.schema_version === "workflow-event/1" ||
                  event.case_id !== this.caseId
                ) {
                  const reason = new WorkflowObserverValidationError();
                  fail(reason);
                  throw reason;
                }
                if (pending.length + Number(inFlight) >= 100) {
                  const reason = new Error("Observer subscription exceeded its event buffer.");
                  fail(reason);
                  throw reason;
                }
                pending.push(event);
                deliverNext();
              },
              start,
            );
          })
          .then(() => {
            if (subscriber.closed || controller.signal.aborted) return;
            if (!started) {
              fail(new Error("Observer subscription ended before confirmation."));
              return;
            }
            sourceEnded = true;
            deliverNext();
          }, fail);
      }

      return () => {
        this.signal.removeEventListener("abort", cancel);
        controller.abort();
        if (this.cancelCurrent === cancel) {
          this.cancelCurrent = undefined;
          this.failCurrent = undefined;
          this.acknowledgeStarted = undefined;
          this.acknowledgeCurrent = undefined;
        }
      };
    });
  }

  abortRun(): void {
    this.cancelCurrent?.();
  }

  throwIfFailed(): void {
    if (this.failed) throw this.failure;
  }
}

export async function observeWorkflowEvents(
  caseId: string,
  source: ObservationSource,
  signal: AbortSignal,
  receive: (event: WorkflowEvent) => void,
  connected: () => void,
): Promise<void> {
  const observer = new WorkflowEventObserver(caseId, source, signal, receive, connected);
  await observer.runAgent();
  observer.throwIfFailed();
}
