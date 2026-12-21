# Deployment and operations runbook

> Use only when deployment or ongoing operation is selected. Remove steps that do not apply; a local-only project need not create this artifact.

## Scope and authorization
- Environment/target and supported deployment scope:
- Authorized operator, approval, and stop/reconcile conditions:
- Required credentials/roles and safe configuration sources (never record secret values):
- Prerequisites, dependencies, and owning team:

## Deploy
1. Identify the exact source revision and build artifact/digest.
2. Confirm target, configuration, authorization, and applicable checks.
3. Run: `<project deployment command or linked procedure>`.
4. Record observed deployment revision/image digest and timestamp.

## Smoke and verify
- Health/availability check:
- Minimal authorized smoke scenario and expected result:
- Confirm authoritative state/effects where relevant; record evidence and gaps.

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
