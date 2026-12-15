# Testing and evidence

For an operator-triggered, network-isolated test of the bundled native approval
graph, see [offline synthetic manual tests](offline-synthetic-tests.md).
This fixed runner is separate from application tests below and does not
enable browser callbacks, same-user approval, business effects or recovery.

The [build-attestation preflight](build-attestations.md) has credential-free
unit tests for strict policy, source, signer, predicate and subject matching:

```text
python -m unittest discover -s verification/tests/deployment -p test_verify_build_attestations.py -v
```

These mock CLI results are not cryptographic or deployment evidence. A
separate local check verified one real public GitHub-signed OCI attestation
and rejected an incorrect pinned repository ID; it did not verify any target
deployment image. Successful preflight results never authorize a release.

Use the `maf-core` job in [CI](../../../../../.github/workflows/ci.yml) for
the locked backend and Business dependencies, import paths, and regression
commands. The backend discovery path is `verification/tests/backend`, not
`backend/tests`. Set `MAF_TEST_DATABASE_URL` to a disposable, isolated
PostgreSQL database. For lint, format, and type checks, see
[development](development.md#static-checks).

On Windows, the real asynchronous PostgreSQL security tests use Python's
`asyncio.run(loop_factory=...)` and AnyIO/TestClient's `loop_factory` option
to select the native Selector loop. Discovery needs no outer event-loop-policy
override, and other platforms keep their default loop selection. The tests
assert that the process-wide policy is unchanged. A real loopback Uvicorn HTTP
test exercises the same supported
Windows startup option documented in [development](development.md), including
authorized activity delivery and unauthorized-reader denial.

Complete backend discovery includes hosted failure-runner regression tests. SSE tests
use synthetic signing keys/HTTP transports and disposable PostgreSQL; they
exercise cancellation of a locked read, HTTP resource cleanup, capacity
recovery, server deadlines, read-only connections, token expiry, and policy
revocation. They do not prove bounded DNS resolver shutdown or recovery from
real network black holes. Synchronous polling remains a reliability limitation.

Tests create and drop isolated schemas and roles; the test identity requires
`CREATEROLE`. They fail if the database is unavailable; do not point them at
production data. They use synthetic identities and no Azure credentials or
model. The suite covers authorization, native checkpoint recovery,
privacy-safe telemetry, migrations, evidence
normalization, and actual worker termination after decision persistence and
after a database action commits. They do not prove live Entra/OBO, external
effect exactly-once delivery, or hosted recovery.

The external-effect tests use a separate durable SQLite database as a
synthetic downstream that independently hashes and atomically stores both a
key-bound request and a representative effect. Its authorizer applies a
fixed synthetic policy to the exact request, not a real human authorization.
The tests exercise authorization,
rejection, concurrent sends and retries, conflicting bindings, ambiguous
reconciliation, bounded SQLite lock waits, failures before the effect and a
timeout after the effect but before acknowledgment, and worker termination
before the local ledger commits. A timeout does not imply absence; retries
require request-bound downstream reconciliation. Conflicting database
decisions race in synchronized threads; each crash barrier verifies the exact
downstream effect before and after recovery. They do not prove any
real service's durability, retention, authorization, or reconciliation
guarantees; the fixture's policy is not a production authorizer.

The official PostgreSQL container's initialization server can accept Unix
socket connections before its final TCP server starts. Source/generated CI
waits and the Compose health check probe loopback TCP with bounded failure.
Issue [#38](https://github.com/ppenumatsa1/agent-blueprints/issues/38)
records the transient socket-ready/TCP-unready observation on disposable
PostgreSQL 16.15 and 17 and an initial failed `createdb`; a TCP-gated retry
passed 72 source and 72 generated backend tests on historical head `8b3c357`.
These local checks do not establish managed PostgreSQL readiness.

After the [workspace install](development.md#static-checks), run from the
Golden Path root:

```text
npm test --workspace frontend
npm run build --workspace frontend
npm run check-csp --workspace frontend
```

The automated accessibility check does not assess color contrast. The CSP
check compares the inline theme script against the reverse-proxy policy.

Use the [infrastructure guide](../infra/README.md#validate-from-the-golden-path-root)
for offline template validation. Compiled templates do not prove role
propagation, endpoint behavior, connectivity, or a successful deployment.
The [Factory verification guide](../../../../../factory/verification/README.md)
owns the separate contract and formal readiness checks. Synthetic approval
is not human approval and schema validity alone is not a release gate.
Retain failed and unverified results as such.

## Evaluation extension tests

`tests.test_evaluation` exercises explicit versioned synthetic dataset and
rubric configuration through MAF's native `@evaluator`, `LocalEvaluator`, and
`evaluate_agent()` path, then checks inclusive configured-threshold edges,
multiple criteria per readiness check, trace mapping, missing and unavailable
results, failed/canceled/unknown native run statuses, malformed and oversized
thresholds/scores, unknown and duplicate
configured check IDs, unknown evaluator criteria, unknown and duplicate
observations, out-of-case scores, and propagated evaluator failures. Native
aggregate item failure is mapped to the evaluator score that failed when
available, without marking unrelated passing criteria as failed.
The source test derives the complete known-check tuple from the repository's
selected verification contract; the generated-copy test derives it from that
copy's `verification/scenarios/order-adjustment/verification-contract.json`.
The clearly synthetic fixture's check IDs must be in that derived tuple, and a
matching but unknown dataset/rubric ID is rejected before evaluator invocation.
This tuple is not trusted authorization. Native evaluation uses explicit
synthetic responses and does not invoke a live model or establish evaluation
quality. Source and generated CI run the same tests; the synthetic results do
not produce or attest readiness evidence or browser behavior.
