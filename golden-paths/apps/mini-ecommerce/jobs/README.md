# Fulfillment job

Scope: approved Mini E-commerce POC, local implementation and acceptance
preparation only. Baseline: `2563c14256e0e8f61fd7b5ca9623d70e2dcedffd`.
No cloud operations, credentials, migrations, commits or deployment are performed
by this workstream. Backend, frontend, infrastructure, shared CI and Factory
records are owned by the coordinating workstreams.

## Backend integration contract

Python 3.12; standard-library policy core, no runtime dependency on Factory.
The sole scheduled entry point is `python -m fulfillment`, which imports
`repository_from_environment` directly from `mini_ecommerce.fulfillment`, then
calls `run_tick(repository)` inside its context manager. Add this `jobs` directory
to the image's Python import path beside the installed backend package. The CLI
uses the backend's existing locked dependencies; there is no second dependency
or connection stack. The backend owns construction/disposal of its database
engine/session and its managed-identity connection. There is no unauthenticated tick API,
second ORM model, schema, migration runner, token acquisition or connection code.

`FulfillmentRepository` and `Candidate` in `fulfillment/worker.py` are canonical:

- `Candidate` is a read-only structural protocol; the backend's frozen candidate
  record satisfies it directly without a cast, duplicate ORM model or job import
  in the backend.
- `list_candidates(before, limit)` returns successful/paid orders in Accepted,
  Processing or Scheduled whose latest status change is strictly before `before`.
  Use stable oldest-first ordering and honor the limit.
- `advance(...)` runs ONE backend-owned database transaction: lock or conditionally
  update the order; recheck paid success, expected status and `updated_at < before`;
  update status and `updated_at = occurred_at`; insert the order-status event and
  in-app notification for the order's stored recipient. Enforce unique business
  transition `(order_id, to_status)` and unique recipient/event key using the
  backend's existing migration path. Return `True` only after commit; return
  `False` for stale/ineligible/already-applied work, and roll back every effect
  on failure. Never swallow a storage failure as a stale candidate.
- `event_key = fulfillment:{order_id}:{next_status}` is stable across retries.
  Payment success must be rechecked transactionally, not trusted from a snapshot.
  Notification recipient comes from the stored order, not a job-supplied user.

The worker floors the UTC time to epoch-aligned intervals (default 60 seconds)
and uses that boundary as the strict eligibility cutoff. Updating the timestamp
at commit prevents another invocation in the same interval from advancing the
order again, even if it reads the new status. Older invocations cannot catch up
or regress an order. Each eligible order advances one state per invocation, never
more than once per tick: Accepted -> Processing -> Scheduled -> Delivered.
Failed/unpaid, unknown and terminal states have no transition.

Use `Settings.from_environ(os.environ)` to select `FULFILLMENT_INTERVAL_SECONDS`
(default `60`, positive integer) and `FULFILLMENT_BATCH_SIZE` (default `1000`,
integer 1..1000, matching the backend query limit).
The scheduler must use the same interval for all workers. The ACA schedule is
owned by infrastructure, with `* * * * *` for the one-minute default. ACA cron
has minute granularity; subminute configuration needs a suitable local caller,
not an unsupported ACA seconds field. Do not change intervals mid-run without
quiescing/reconciling the old schedule. The batch size limits each query, not
the number of eligible orders advanced: the worker drains eligible batches with
the same cutoff, so a busy tick does not arbitrarily skip the remaining orders.
An adapter that repeatedly returns the same full, ineligible batch fails visibly
instead of spinning or silently claiming completion.
Platform owner reports the schedule is disabled by default; deployed acceptance
requires actual authorized schedule activation and run evidence, not merely
successful Bicep compilation.

No automatic retry occurs here. After an ambiguous commit, reconcile the original
order/event/notification in the backend before any operator replay; do not generate
a replacement event key. Overlapping workers are safe only if the real adapter
implements the transaction/cutoff/uniqueness contract. The in-memory fixture is
not proof that PostgreSQL, permissions or deployed concurrency is correct.

The worker emits a structured `fulfillment.tick` outcome with UTC cutoff and
counts only. Configure the backend's native logging/OTel handler for export and
correlation; no exporter or telemetry success is implied by local logging.
The jobs CLI handles only `ImportError`, `OSError`, `RuntimeError`, `ValueError`,
and the real backend's `AzureError`/`SQLAlchemyError`. These failures produce exit
`1` and a structured `fulfillment.failed` containing error type and reconcile
action, never raw database errors/URLs or sensitive exception text. Unexpected
programming errors propagate rather than being hidden by a broad catch.
It makes no automatic retry.

The backend factory reads only its database settings (`DATABASE_URL`,
`DB_AUTH_MODE=managed_identity` by default, `AZURE_CLIENT_ID` for the scoped job
managed identity). The wrapper does not load application-user/Entra frontend
configuration, acquire interactive credentials or run migrations. Backend owner
confirmed that status update, unique status event and stored-recipient
notification share one transaction with the payment/status/cutoff recheck;
this workstream type-checked the actual adapter, but did not connect to a DB.

## Job container

The jobs-only `Dockerfile` requires `BACKEND_IMAGE` with no default. Use the
exact published backend digest selected by the platform owner, not a floating
tag. The backend runtime must supply `/app` as its working directory,
`/app/.venv/bin` on `PATH`, the installed `mini_ecommerce.fulfillment` package,
and non-root user `10001:10001`. This thin image inherits that runtime, its
locked dependencies and SSL/CA configuration unchanged. It copies only the
three fulfillment module files allowed by `.dockerignore` into
`/app/fulfillment`, then replaces the backend command with
`python -m fulfillment`. It adds no packages, connection implementation or
migration step.

Build template, from `golden-paths\apps\mini-ecommerce`, **only after the
coordinator authorizes the exact build and published backend digest**:

```powershell
$backendImage = '<registry>/<backend-repository>@sha256:<published-backend-digest>'
$jobImage = 'mini-ecommerce-fulfillment:local'
docker build --build-arg "BACKEND_IMAGE=$backendImage" --file .\jobs\Dockerfile --tag $jobImage .\jobs
```

Keep the build context at `.\jobs`; do not widen it to the project root.
The backend image itself intentionally does not contain these job files.

For the deployed Container Apps Job, select the resulting job image by its
published digest and leave command/argument overrides unset so its `CMD` runs
one tick and exits. Attach the **distinct job managed identity**, not the
backend or migration identity. Supply `DATABASE_URL` for the existing database,
`DB_AUTH_MODE=managed_identity`, `AZURE_CLIENT_ID` for that attached job identity,
`FULFILLMENT_INTERVAL_SECONDS=60` and `FULFILLMENT_BATCH_SIZE=1000`. Setting the
client ID alone does not attach an identity or grant database access.
The platform owner configures identity, existing least-privilege database
grants, one-minute scheduling and activation; the image performs none of them.
Keep the inherited SSL configuration and backend database TLS validation.

The equivalent container invocation, **only on an authorized runner already
configured to expose that job managed identity to the container**, is:

```powershell
docker run --rm --env DATABASE_URL --env DB_AUTH_MODE=managed_identity --env AZURE_CLIENT_ID --env FULFILLMENT_INTERVAL_SECONDS=60 --env FULFILLMENT_BATCH_SIZE=1000 $jobImage
```

`DATABASE_URL` and `AZURE_CLIENT_ID` must already be set to the authorized job
configuration; do not put credentials in the image or command. Ordinary Docker
Desktop does not expose a Container Apps managed-identity endpoint, so this is
not a credential-free local smoke test. Invocation writes real database state;
do not run it as a build check or replay an ambiguous failure automatically.

Container follow-up scope is these jobs-only files. No build, test, install,
container run or cloud operation has been executed for this wrapper; image
build/runtime, inherited non-root/TLS settings and F8/N3 execution remain
unverified pending the coordinator's batched validation consent.

## Local checks

From the project directory:

```powershell
$env:PYTHONPATH = (Resolve-Path .\jobs).Path
python -m unittest discover -s .\jobs\tests -v
python -m ruff check .\jobs .\verification
python -m ruff check .\jobs .\verification --extend-select I,BLE,B,UP,S
python -m ruff format --check .\jobs .\verification
$env:MYPYPATH = (Resolve-Path .\backend\src).Path
python -m mypy --strict --follow-imports=silent --python-executable .\backend\.venv\Scripts\python.exe .\jobs\fulfillment
```

The type command uses the backend owner's existing isolated environment and
source to check the direct adapter import, not to change/install backend files.
The explicit Ruff selection also exercises integration import-order and
broad-exception rules when no parent project configuration is present.
The unit suite itself runs without backend or database dependencies through an
explicit injected repository factory. Running `python -m fulfillment` without
that injection is the real scheduled DB operation and is **not** a local smoke
command to run without the appropriate environment and authorization.

Acceptance preparation and live-evidence gaps are tracked in
`../verification/README.md`. These checks do not claim deployed F8/N3/N4 acceptance.
