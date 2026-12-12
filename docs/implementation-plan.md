# Implementation plan

The [master checklist](master-checklist.md) is the project plan and tracker.
Use the [active POC 1 plan](../.azure/deployment-plan.md) for its selected work.

## Cross-cutting PR acceptance gates

The authoritative gate is in [engineering standards](engineering-standards.md#authorization-and-change-control).
The following links preserve existing consumers of this document.

| Work package | Governing requirement |
| --- | --- |
| P0: consequential external side effects | [Engineering standards](engineering-standards.md#correctness-and-recovery): service-specific authorization, downstream idempotency, authoritative reconciliation, fail closed, manual resolution, outbox only persists intent, deduplication, and lost acknowledgment. |
| P1-07 | [Master checklist](master-checklist.md#tracked-deliverables-and-dependencies). |
