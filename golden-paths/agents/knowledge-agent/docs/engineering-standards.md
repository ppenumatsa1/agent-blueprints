# Knowledge Agent engineering standards applicability

This Golden Path follows the repository-wide
[engineering standards](../../../../factory/standards/engineering-standards.md),
[contributor workflow](../../../../AGENTS.md), and selected
[POC maturity policy](../../../../factory/maturity/poc.yaml). These sources
remain authoritative; this page explains how they apply here and does not
create extra gates or replace them.

## Project-specific application

| Standard area | Application to this project |
|---|---|
| Standalone ownership | Own application code, dependency lock, IaC, tests and operator procedures. No Factory runtime or MAF/LangGraph dependency. |
| Identity and authorization | Derive the actor from validated Entra identity. Use delegated user authority for Graph and the native agent endpoint; keep ingestion and Search service identities separate. Do not filter ACLs in prompts or substitute app identity. |
| Untrusted model/tool data | Treat prompts, retrieved documents, native results and errors as untrusted. Validate known response shapes and links; unknown or unsuccessful tool output is not an authorized empty result. |
| Conversation and data state | Bind native conversation mapping to the server-side actor session. Distinguish conversation history from source ACLs, data deletion and long-term memory. |
| Privacy | Use the closed telemetry projection and no content capture. Keep credentials, account identifiers, raw receipts and deployment configuration out of Git. |
| Dependencies and reproducibility | Use the pinned project requirements and lockfile; run the documented isolated synthetic checks. Dev-only packages and licenses remain distinct from runtime. |
| Verification and reporting | Keep business assertions, native authorization controls, offline tests, evaluations, deployment observations and telemetry evidence separate. Preserve every failed/unverified assertion and its threshold. |
| Cloud change control | Cloud provisioning, deployment, grants, consent, live submissions and traffic changes require scoped authorization. The current bounded acceptance does not authorize them. |

## Current acceptance status

The owner accepted the demonstrated functionality on December 20, 2026 as a
bounded POC with explicit exceptions, not full Golden Path acceptance. The
five-column [K01-K09 report](../verification/core-acceptance-report.md#result-at-a-glance)
is the sole status tracker. This documentation does not add acceptance cases,
change evaluator thresholds or promote any Partial/Failed result.

The initial POC control definitions are not all project-specific gates.
Apply only what the selected scope and
[POC policy](../../../../factory/maturity/poc.yaml) require; do not import
Prototype-only controls from another guide. Conversely, do not use
documentation parity, green CI, or a bounded owner exception to waive
applicable security or authorization requirements.

## Change checklist

For code or infrastructure changes, update affected implementation, tests,
contracts and documentation together; run the selected/required project and
CI checks; report the exact revision and evidence limits. For documentation
only, validate links, anchors, diagrams, navigation and consistency without
re-running live acceptance. Keep PR #71 unmerged and do not promote traffic
without explicit owner approval.
