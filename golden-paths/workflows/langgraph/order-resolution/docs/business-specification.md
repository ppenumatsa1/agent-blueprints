# LangGraph Order Resolution business specification

## Purpose and non-goals

A request owner reports an order exception, receives a policy-based proposal,
and can distinguish waiting for review from a verified result. An eligible
reviewer explicitly approves or rejects the current proposal. An operator
diagnoses incomplete or ambiguous execution without creating duplicate effects.

Orders, policy evidence, refunds, replacement shipments and protected payment
projections are synthetic. This application is not a payment processor,
fulfillment system or authority to process customer data. A real deployment
needs customer-owned entitlements, policy provenance, currency rules,
authorized destinations, retention and downstream effect safeguards.

## Personas and trust

| Persona | Intended capability | Required boundary |
| --- | --- | --- |
| Request owner | Submit and inspect authorized cases | Validated identity and server-side case/tenant authorization |
| Reviewer | Inspect the proposal and decide explicitly | Current case, proposal and configured approval-lane authorization |
| Operator | Configure an authorized environment and investigate errors | Operational access is not an implicit business-review grant |

In the isolated Alice/Bob deployment, Alice is the support persona
(`Workflow.User`, `Order.Support`); Bob is the supervisor persona
(`Workflow.User`, `Order.Supervisor`). Alice may submit and inspect permitted
cases and request permitted order context, but cannot approve a refund without
`Order.Supervisor`. Neither API test-client pre-authorization nor a successful
sign-in grants her that role, `Payments.Read`, or new downstream consent.
Bob's review uses Bob's fresh identity, not Alice's stored credentials.
See the [identity flow](identity-flow.md) for the distinct API, Foundry,
Toolbox and Business boundaries.

Protected order summaries require the order-read scope and an allowed
support/supervisor role. Protected payment summaries require the payment-read
scope and supervisor role. Each read must also validate the Business token
audience and actor/case/order relationship. Neither a prompt nor a hidden UI
button substitutes for enforcement at the actual protected boundary.

The default assigned-reviewer lane requires the assigned, distinct reviewer.
An explicitly selected synthetic shared-app-users lane may allow the same
authorized person to submit and review; this is not independent oversight.
Do not silently enable a POC self-review exception after an authorization
failure or transfer an exception from the MAF deployment.

## Policy and proposal

| Issue | Applicability and proposal | Review |
| --- | --- | --- |
| `late_delivery` | Delay greater than three days; `POLICY-LATE@1`; refund 10% of the USD order amount, rounded once to cents using `ROUND_HALF_UP` | Required when the **order amount** is at least USD 100.00 |
| `damaged_item` | `POLICY-DAMAGED@1`; propose one synthetic replacement shipment | Always required |

Use exactly one current, applicable, digest-valid synthetic evidence item.
No evidence yields `policy_evidence_missing`; conflicting evidence yields
`policy_evidence_conflict`; mismatched, expired, non-applicable or invalid
evidence yields `policy_evidence_invalid`. These fixture checks do not prove
real document provenance. Failure must not create an authoritative proposal
or effect, and a model must not fill the gap with a plausible policy.

Model explanations are subordinate to deterministic policy. Tool reads may
provide authorized context; they do not increase the refund, change the
destination, authorize review or establish that a synthetic action succeeded.

## Journeys and API parity

| Journey | Contract to preserve |
| --- | --- |
| Submit an issue | `POST /api/cases`; validated identity, bounded input and durable idempotency binding |
| Find and inspect work | `GET /api/cases`, `GET /api/cases/{case_id}`, authorized activity and Studio projections |
| Review | `POST /api/cases/{case_id}/decision`; explicit decision bound to the current proposal and authorized reviewer |
| Observe progress | Case activity and Studio event streams; safe history, step, tool and output projections |
| Probe liveness | `/healthz`; no protected business disclosure |

These are the shared business journeys; exact LangGraph request and response
shapes are in the [technical specification](technical-specification.md).
Route names alone are not parity evidence. Internal hosted routes must be
workload-authenticated and cannot be exposed as anonymous browser shortcuts.

## Acceptance scenarios

The [scenario catalog](../verification/evaluations/scenario-cases-v1.json)
is `order-resolution-spec/0.1.0`, preserving the business meaning of the
[accepted MAF specification](../../../maf/order-resolution/docs/business-specification.md)
without inheriting its execution results. The rules are implemented in
[OrderResolutionRules](../backend/app/order_resolution/rules.py); this
document defines intended behavior, not a second executable policy.

| ID | Input or fault | Expected business outcome |
| --- | --- | --- |
| ORS-001 | USD 79.00 order, four-day late delivery | USD 7.90 synthetic refund, no review, one verified effect |
| ORS-002 | USD 185.00 order, five-day late delivery | Native pause, eligible explicit approval, one USD 18.50 effect |
| ORS-003 | Damaged USD 79.00 order, explicit rejection | No replacement; normalized `escalated`, case API `rejected` |
| ORS-004 | Concurrent same-key requests, post-completion replay and changed payload | One case/effect and terminal event; replay returns original; changed payload conflicts |
| ORS-005 | Termination after decision commit, before resume acknowledgment | Recover original decision/audit and continuation, finish with one effect |
| ORS-006 | Missing applicable policy evidence | `policy_evidence_missing`; no proposal/effect |
| ORS-007 | Conflicting policy evidence | `policy_evidence_conflict`; no proposal/effect |
| ORS-008 | Invalid, expired or non-applicable evidence | `policy_evidence_invalid`; no proposal/effect |
| ORS-009 | Wrong reviewer or unauthorized other user | Denied decision, case still pending, no effect or protected disclosure |

The selected POC bar matches MAF: sequential pre-completion ORS-004 replay,
the exact deployed post-decision/pre-acknowledgment ORS-005 kill, missing-scope
denial and exhaustive fault injection are Prototype follow-ups. The local
native hard-kill fixture meets the selected POC recovery bar. A confirmed
normal-flow Toolbox authorization denial can satisfy the payment-denial
criterion; it need not be forced through Business MCP. Malformed arguments,
expired handles and generic transport failures are not authorization evidence.
Only the [acceptance table](parity-matrix.md#acceptance-tracker) assigns
verified status.

Evaluation catalogs may reuse ORS identifiers for different tool scenarios.
Always report catalog and version along with the ID. In particular, MAF
evaluation v1 ORS-007/009/010 denote allowed payment, denied payment and allowed
order summaries, not acceptance ORS-007/009 or a new acceptance ORS-010.

## Acceptance evidence and limits

Acceptance requires observed outcomes, decision/effect counts and failure
semantics across the boundaries actually claimed. A browser fixture does not
prove live sign-in. A model evaluation does not establish business authorization.
An approved decision does not establish an applied effect. A database ledger
does not prove exactly-once behavior for an external refund or shipment.

Keep functional results, protected-boundary tests, model evaluations and
telemetry results separate and revision-bound. Report missing evidence as
`unverified`, not parity achieved. The
[parity matrix](parity-matrix.md) is the integration acceptance checklist.
