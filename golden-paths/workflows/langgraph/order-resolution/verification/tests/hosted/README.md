# Responses and PostgreSQL compatibility probe

This guide describes local probes and fixtures, not the current Azure
candidate's acceptance. Use the
[single acceptance table](../../../docs/parity-matrix.md#acceptance-tracker)
for actual scenario results and the
[offline guide](../../../docs/offline-synthetic-tests.md) for check selection.
The locked hosted CI runs Python 3.13 separately from the Python 3.12 API
fixture; the compatibility command below describes its local Python 3.12 lane.

This synthetic local integration test uses the native Azure AgentServer
Responses adapter, LangGraph interrupts, and `AsyncPostgresSaver`. It starts a
new server process for each request and verifies that the SDK sees distinct
caller IDs while the same application-mapped thread accepts typed approval
and rejection. Invalid decisions are rejected before resumption.

The test host is **not a deployable agent**. Its thread mapping is a test
fixture and its headers are not authenticated. Passing this probe does not
establish application authorization, Toolbox delegation, Foundry hosting,
production recovery, or telemetry export.

Use an isolated PostgreSQL database with a dedicated test identity. The test
creates LangGraph checkpoint tables and leaves synthetic checkpoint records in
that database. Do not point it at a shared or production database.

From the repository root, in a Python 3.12 environment:

```powershell
python -m pip install --require-hashes -r golden-paths\workflows\langgraph\order-resolution\verification\tests\hosted\requirements.txt
$env:PROBE_DATABASE_URL = '<isolated PostgreSQL connection string>'
python -m unittest discover -s golden-paths\workflows\langgraph\order-resolution\verification\tests\hosted -p test_compatibility.py -v
```

Without `PROBE_DATABASE_URL` the test is skipped, not passed. On Windows the
test host selects an event loop supported by psycopg.

The native runtime also has a PostgreSQL test using synthetic callbacks.
After installing the runtime's hash-locked dependencies, set `PYTHONPATH` to
`golden-paths\workflows\langgraph\order-resolution\hosted-agent\src` and run:

```powershell
python -m unittest discover -s golden-paths\workflows\langgraph\order-resolution\verification\tests\hosted -p test_runtime_postgres.py -v
```

This exercises new saver connections and native approval and rejection, not
managed-identity authentication, real authorization, or process recovery.

The full hosted suite includes a separate-process hard-kill recovery fixture
against the real FastAPI and PostgreSQL implementations. Install the hosted
and backend locks in separate environments, set `PROBE_DATABASE_URL`,
`LANGGRAPH_API_FIXTURE_ROOT` to this case root and `LANGGRAPH_API_PYTHON` to
the backend environment's Python, and run unittest discovery in this
directory. The fixture seeds verified delegation; live identity, Toolbox,
network TLS and Foundry ingress remain unverified. Hosted package tests also
include a synthetic-canary privacy probe of SDK logging and in-memory exports.
