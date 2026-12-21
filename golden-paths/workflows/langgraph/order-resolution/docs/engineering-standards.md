# LangGraph Order Resolution engineering practices

The repository's [engineering standards](../../../../../factory/standards/engineering-standards.md)
and [contributor workflow](../../../../../AGENTS.md) define the required
cross-project safeguards. This page maps the project-specific implementation
to those canonical rules; it adds no separate policy or release gate.

## Project-specific invariants

- Keep workflow orchestration LangGraph-native: `StateGraph`, its PostgreSQL
  saver, native `interrupt` and resume. Do not port MAF runtime, checkpoint,
  or conversation semantics into this path.
- Keep current identity and authority at their owning boundaries. Studio
  visibility is not authorization; API callbacks validate case and decision
  bindings; delegated Toolbox reads do not authorize a review decision.
- Bind a decision to the current proposal version, action, destination and
  unexpired handle. The application persists a hosted decision intent only
  after confirming the case is pending and the proposal is current. In shared
  `app_users` mode, an approved decision requires `Order.Supervisor` before
  intent insertion. A decision intent, checkpoint, and action receipt remain
  distinct records.
- Keep the API's application records and LangGraph checkpoint schema separate,
  including when they share PostgreSQL infrastructure. The saver-owned
  connection lock coordinates runtime claim/resume/recovery; application row
  locks and constraints protect business state independently.
- Treat lost acknowledgments and unknown effects as reconciliation work.
  Recovery is limited to the recorded pre-effect continuation and verified
  waiting checkpoint; after `effect_started`, do not automatically take over.
  The synthetic effect ledger does not prove external exactly-once behavior.
- Keep source runnable from an independent project copy. Python locks belong
  to their component; `package-lock.json` belongs to the project-root npm
  workspace. See [technology stack](technology-stack.md).

## Check ownership

The project jobs are declared in the repository
[CI workflow](../../../../../.github/workflows/ci.yml) and summarized in
[development and verification](development.md). These enforcing steps cover
only the named scopes:

| CI job | Existing scripts or checks | Evidence boundary |
| --- | --- | --- |
| `langgraph-infrastructure` | Bicep builds and `deployment/tests/configure-poc-access.Tests.ps1`, `configure-test-client-preauthorization.Tests.ps1` | Offline mocked provisioning; not a live permission or deployment check. |
| `langgraph-backend` | `verification/tests/backend` against disposable PostgreSQL 17 | Synthetic API and data checks; not live Entra or Foundry. |
| `langgraph-hosted` | `hosted-agent/tests`, `verification/tests/hosted`, locked image build | Seeded delegation and native recovery; not live OBO or the exact deployed interruption window. |
| `langgraph-business` | `verification/tests/business-service/test_service.py` and Ruff on Business source/tests | Independent-copy synthetic Business behavior; not a live delegated token. |
| `langgraph-frontend`, `langgraph-browser` | Root npm lint/format, frontend unit/build/CSP and isolated Playwright Studio/history/responsive fixtures | Not live sign-in or human authorization. |
| `langgraph-compose` | Independent-copy Compose build, migration and API-only smoke | No graph execution or live infrastructure. |
| `langgraph-evidence-tools` | `verification/evaluations` and `verification/telemetry` tests | Synthetic tooling only; not live model quality or telemetry delivery. |

Repository [security checks](../../../../../.github/workflows/security-gate.yml)
run separately. The Factory-wide and MAF type-debt reporting steps marked
`continue-on-error` are diagnostics, not enforcing LangGraph checks; no full
LangGraph Python type-check is claimed here. A job definition is not a
recorded pass. Deployment procedures and live authorization remain separate;
use the relevant
[deployment runbooks](../deployment/README.md) only for explicitly selected
and authorized operations.
