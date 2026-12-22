# Deployment and operations runbook

> Use only when deployment or ongoing operation is selected. Remove steps that do not apply; a local-only project need not create this artifact.

## Scope and authorization
- Environment/target and supported deployment scope:
- Authorized operator, approval, and stop/reconcile conditions:
- Required credentials/roles and safe configuration sources (never record secret values):
- Prerequisites, dependencies, and owning team:
- For Azure when selected, link the [preflight and PostgreSQL guidance](../../../.github/skills/azure-poc-deploy/SKILL.md#preflight), selected project deployment procedure, environment inputs and applicable recovery conditions:
- Exact runtime/tool versions and lockfiles, or their canonical technical-design reference:
- Canonical end-to-end identity-flow reference (do not create a second flow):

## CI/CD and infrastructure
- CI quality, secrets/SAST/dependency, required test/evaluation, and structural-compliance commands/jobs:
- CD command/workflow, target configuration, and IaC entry points for applicable infrastructure:
- Expected command output/status and retained evidence for each step:
- Local-only/no-managed-infrastructure applicability and deployment claims not made:

## Deploy
1. Identify the exact source revision and build artifact/digest.
2. Confirm target, configuration, authorization, and applicable checks.
   Blocking scan findings, unknown severity, or missing required evidence stop dependent operations; investigate, remediate, and retest within authorized scope, without bypass or suppression.
3. Run: `<project deployment command or linked procedure>`.
4. Record observed deployment revision/image digest and timestamp.

## Smoke and verify
- Health/availability check:
- Minimal authorized smoke scenario and expected result:
- Confirm authoritative state/effects where relevant; record evidence and gaps.
- Privacy-safe logs, traces, error visibility, and correlation/query references:
- Prototype only: enhanced metrics/dashboards and independent deployment provenance/verification where applicable:

## Rollback and recovery
- Rollback trigger and authorized decision owner:
- Procedure and verification of restored state/version:
- Data/state reconciliation and limits; do not blindly retry ambiguous effects:

## Troubleshooting and escalation
| Symptom | Diagnostic evidence | Safe action / stop condition | Escalation owner |
| --- | --- | --- | --- |
| | | | |

## Operations ownership
- Operating owner, monitoring/signals, support route, and known gaps:
- Applicable existing formal readiness/release-safeguard references for Production scope; do not import those controls into POC:
