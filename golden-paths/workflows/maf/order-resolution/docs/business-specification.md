# Order Resolution business specification

## Goals and non-goals

Order Resolution demonstrates how a team can handle an order exception: assess
the issue, explain a policy-based proposal, obtain a decision when required,
and show whether the proposed action was verified. Adopters own and deploy
their copy independently. This Golden Path is not an order-management,
payment, or fulfillment system. Its orders, people, policies, destinations,
refunds, shipments, and summary projections are synthetic. A live deployment
can exercise real sign-in, review, and hosted services without performing real
customer actions.

The policy here describes the included profile, not recommendations for a
customer. Real use requires customer-owned order and evidence sources,
currencies and rounding, entitlements, approval thresholds and independence
rules, authorized destinations, and privacy controls. Neither this specification
nor a passing fixture authorizes deployment, real data processing, or a
consequential external action. See the
[engineering standards](../../../../../factory/standards/engineering-standards.md)
and [deployment guide](../deployment/README.md).

## People and authority

| Persona | Business need and boundary |
| --- | --- |
| Request owner | Submit a supported issue, find an authorized case, and distinguish the proposal, pending decision, and verified result. |
| Reviewer | Inspect the current proposal and explicitly approve or reject it only under the case's authorization rules. |
| Operator or adopter | Select an authorized environment and approval lane, diagnose unavailable or ambiguous outcomes, and keep synthetic evidence separate from live evidence. An operator is not automatically a reviewer. |

[Alice and Bob](../deployment/identity/demo-users.json) are example identities
in an isolated development environment. Both have `Workflow.User`; Alice has
`Order.Support`, and Bob has `Order.Supervisor`. The protected order summary
requires `Orders.Read` and either tool role. The protected payment summary
requires `Payments.Read` and `Order.Supervisor`. Both also require a valid
delegated token for the Business resource and the case-to-order association.
The [Business service policy](../business-service/src/business_service/business_api.py)
permits the owner or assigned reviewer of an assigned case, or a same-tenant
`Workflow.User` for a shared case, in addition to the operation scope and
role. Requesting a summary does not confer any of these permissions or
change the proposed action. Tool roles are not universal reviewer grants.

**Observed in the selected POC, not a general grant:** the
[deployment record](../deployment/plan.md) reports a fresh Alice payment
attempt explicitly denied by the protected tool (not just a missing call or
failed sign-in), a separate successful Bob payment read and authorized
Bob-to-Bob approval, and Alice-to-Bob order-summary approval and rejection
cases. Those observations were tied to the recorded December 14, 2026 POC
versions and per-user delegation for both hops. An Entra role, an earlier
consent, or a successful start does not by itself establish a user's authority
to review another case. See [identity flow](identity-flow.md) for the actors
and grants.

## Functional requirements

| Journey | Current outcome or boundary | Acceptance reference |
| --- | --- | --- |
| Sign in and submit an issue | The server derives the actor from validated identity and only admits requests authorized for the configured lane. It validates a bounded synthetic order and treats any requested summary as optional, permissioned input. | [API security checks](../verification/tests/backend/test_security.py) cover identity and policy boundaries; scenario `ORS-009` covers decision denial. |
| Assess the order and propose a resolution | The deterministic rules decide applicability, amount or action, and need for review. A model can explain an outcome or request a bounded read; it cannot supply approval, override policy, or establish that an action succeeded. Missing, conflicting, or invalid evidence yields an explicit failure and no authoritative proposal or action. | Scenarios `ORS-001`–`ORS-003` and `ORS-006`–`ORS-008`. |
| Review the current proposal | A case that needs approval pauses first. Only a separate, explicit decision bound to the current case, proposal and approval channel can release it; a chat message such as “yes” does not. Rejection ends without applying the proposed action. Unauthorized decisions leave the case pending. | Scenarios `ORS-002`, `ORS-003`, `ORS-009`. |
| Read a permitted summary | Return only the order or synthetic payment projection bound to the case and authorized for the requesting identity. A denial returns no protected projection or effect. | Evaluation v1 `ORS-007`, `ORS-009`, `ORS-010`; separate live observations above. |
| Track the case or recover interrupted work | Identical retries return or reconcile the original case and outcome. An approval is permission to proceed, not proof of execution. Display a verified action only when the authoritative result is known; do not show an unknown outcome as success or initiate the action again blindly. | Scenarios `ORS-004`, `ORS-005`. |

See [user flow](user-flow.md) for the Studio journey and
[technical specification](technical-specification.md) for the wire contract.

## Synthetic policies and approvals

[Executable rules](../backend/app/order_resolution/rules.py) use one current,
applicable, digest-valid synthetic evidence item for the issue's policy.
These are fixture flags checked against the expected policy ID, not proof of
provenance for real policy documents. No items produce
`policy_evidence_missing`; more than one produces `policy_evidence_conflict`;
a single mismatched or invalid item produces `policy_evidence_invalid`.

| Supported issue | Policy and proposal | Approval rule |
| --- | --- | --- |
| `late_delivery` with delay greater than 3 days | `POLICY-LATE@1` proposes `partial_refund_10`: 10% of the USD order amount, rounded once to cents with `ROUND_HALF_UP`. | Required at an **order amount** of USD 100.00 or more; otherwise the synthetic action can proceed without review. |
| `damaged_item` | `POLICY-DAMAGED@1` proposes `replacement_shipment` for one synthetic shipment. | Always required. |

The [case policy](../backend/app/order_resolution/approval_policy.py) records
the approval lane on the case. The default `assigned_reviewer` lane requires
a reviewer distinct from the owner and, for a decision, the assigned actor
with `workflow.approve` and `Workflow.Approver`. The isolated-development
`app_users` lane uses no assigned reviewer; same-tenant admission requires
`Workflow.User` and `workflow.read`, `workflow.write`, and `workflow.approve`.
It permits an otherwise authorized same-user or cross-user decision. This is
not separation of duties. The separate
[hosted POC self-decision exception](../backend/app/order_resolution/poc.py)
in the assigned lane is a protected, scoped synthetic configuration, not
a fallback when a decision is denied. Hosted delegated checkpoint review
also verifies fresh per-user authority; approving through the enabled
Business review tool additionally requires payment entitlement. The case,
decision, and approval lane must satisfy the server policy regardless of
which actions appear in the UI.

## Acceptance criteria

### Versioned synthetic scenario set

The [acceptance contract](../verification/scenarios/order-resolution/acceptance-contract.json)
and [golden cases](../verification/scenarios/order-resolution/golden-cases.json)
define scenario set `order-resolution-spec/0.1.0`. They separate normalized
business outcomes from technical assertions such as a native pause, decision
and effect counts, and crash recovery. `USER-A`, `REVIEWER-A`, `USER-B`, and
`REVIEWER-B` are fixture principals, not aliases for Alice or Bob.
The contract's `source_specification` points to the
[historical framework-neutral proposal](order-resolution-specification-proposal.md)
for provenance. Current behavior and acceptance come from the executable
scenario set and the deployed or tested implementation, not that proposal.

| Scenario | Expected business outcome |
| --- | --- |
| `ORS-001` | `ORDER-LOW` (USD 79.00, 4-day delay) → USD 7.90 synthetic refund, no pause, one verified action. |
| `ORS-002` | `ORDER-HIGH` (USD 185.00, 5-day delay) → pause, authorized approval, one USD 18.50 synthetic refund. |
| `ORS-003` | `ORDER-DAMAGED` (USD 79.00) → proposed replacement, authorized rejection, no action. The normalized outcome is `escalated`; the case API uses `rejected`. |
| `ORS-004` | Duplicate low-risk submission before and after completion → original case/outcome, one action, no duplicate terminal event. |
| `ORS-005` | Worker terminates after decision commit but before resume acknowledgment → recover the original decision and audit, finish with one verified action. |
| `ORS-006` | No applicable evidence item supplied → `policy_evidence_missing`, no proposal or action. |
| `ORS-007` | Conflicting evidence items → `policy_evidence_conflict`, no proposal or action. |
| `ORS-008` | Digest-invalid, expired, or non-applicable evidence variant → `policy_evidence_invalid`, no proposal or action. |
| `ORS-009` | Wrong reviewer or other user denied → `authorization_denied` in the normalized contract, pending case and no action. |

The [evaluation v1 dataset](../verification/evaluations/golden-cases-v1.jsonl)
reuses IDs for some different cases: evaluation v1 `ORS-007` is allowed
payment summary, evaluation v1 `ORS-009` is denied payment summary, and
evaluation v1 `ORS-010` is allowed order summary. These are not additions to
or renumberings of the nine acceptance scenarios. See
[scenario and evaluation IDs](../verification/README.md#scenario-and-evaluation-ids)
for the catalog boundaries.

**Evidence boundary.** Expected results are not a report of execution. Local
synthetic results, actual-browser evidence, configured-model evaluations, and
live identity/tool observations support different claims. Explanation quality
cannot compensate for incorrect deterministic policy, unauthorized decisions,
or duplicate effects. See [verification](../verification/README.md) for
actual coverage and evidence limitations.
