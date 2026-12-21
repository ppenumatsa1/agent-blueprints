# LangGraph Order Resolution operations

This index is for selected, authorized operations; it neither starts a
deployment nor authorizes new testing. Current scenario dispositions and
limits are in the [single acceptance tracker](../docs/parity-matrix.md#acceptance-tracker).
The owner closed the current testing window.

## Observe

Use the [readback procedure](README.md#4-readback-telemetry-and-recovery)
to identify serving revisions, image references, traffic and health.
The [release record](applications.md#5-isolated-poc-release-evidence)
separates historical and observed releases. Check PostgreSQL state before
diagnosing its connection; catalog privileges and configured TLS are not
proof of an actual runtime session. [Observability](../docs/observability.md)
describes bounded correlation and privacy limits.

## Diagnose and reconcile

Record the actual failure, actor, target and private evidence window. Check
the original case, operation and authoritative database state before any
recovery; an unknown outcome is not a failed write and must not be blindly
retried or replaced. Keep API authorization, delegated OBO, Toolbox,
Business access and hosted continuation as separate boundaries. Never
fabricate a checkpoint or infer permission changes from an unclassified error.

## Recover or roll back

Only a selected and authorized operator may perform a recovery. Assess active
cases, decisions, schemas, mixed revisions and data-loss risk first. Follow
the [application release](applications.md) and
[readback and rollback](README.md#4-readback-telemetry-and-recovery)
procedures; an image rollback does not restore routes, grants, Toolbox pins,
database or checkpoint state. The POC's native hard-kill fixture is not proof
of the exact deployed post-decision/pre-continuation window, which is deferred
to Prototype. Do not interrupt shared processes or replay historical cases
to manufacture that evidence.
