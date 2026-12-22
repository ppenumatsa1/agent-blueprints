# Mini E-commerce POC

## Overview

- **Problem and intended users:** Demonstrate an independently buildable synthetic storefront with customer, administrator, and scheduled-fulfillment workflows.
- **Scope, non-goals, and maturity:** React/TypeScript storefront with bundled synthetic product images, FastAPI API, PostgreSQL, Entra organizational sign-in, Azure Container Apps, and scheduled fulfillment. This POC uses public endpoints without Blob Storage, VNet integration, or private endpoints; authentication, authorization, HTTPS, and tenant policies still apply. No real payments, shipping, external product feeds, email/SMS, or AI agents.
- **Canonical maturity policy and compliance manifest:** [`factory/maturity/poc.yaml`](../../../factory/maturity/poc.yaml); [`project-compliance.json`](project-compliance.json).
- **Owner and support contact:** Project owner/operator; use the repository's project channel. Tenant-specific identities and personal contact details are not committed here.
- **POC delivery objective:** Measure the user-specified 2–3 hour objective and report actual elapsed, active, waiting, and coordination time. The target never bypasses required checks.

## Quickstart

- **Prerequisites:** Node.js 22.22 or later for the frontend mock preview. The API-backed local path additionally needs Python 3.12 and an isolated PostgreSQL 17 database. Docker, Azure CLI, and Bicep are needed only for their respective container and infrastructure checks.
- **Stack and dependency versions:** See [`docs/technical-design.md`](docs/technical-design.md) and the committed frontend/backend lockfiles.
- **Mock-only UI preview:** From `frontend`, run:

  ```powershell
  npm ci
  npm run dev:mock
  ```

  Open `http://127.0.0.1:5173`. This uses in-memory synthetic data and mock sign-in; it does not call the API or exercise Entra.
- **API-backed local UI:** Follow [`backend/README.md`](backend/README.md) to configure an isolated local database, migrate and seed synthetic products, and start the API on port 8000. In a separate `frontend` shell, set the public app-registration values and start Vite:

  ```powershell
  $env:VITE_ENTRA_SPA_CLIENT_ID = '<spa-app-guid>'
  $env:VITE_ENTRA_API_SCOPE = 'api://<api-app-guid>/access_as_user'
  npm run dev
  ```

  Register `http://localhost:5173/` as the SPA redirect URI. Vite proxies `/api` to `http://127.0.0.1:8000`; use only public client/scope identifiers here, never secrets. The full command list is in the [frontend README](frontend/README.md).
- **Build/test:** Run the component commands in the [frontend README](frontend/README.md), [backend README](backend/README.md), and [fulfillment guide](jobs/README.md). Local mocks and isolated tests do not prove live Entra, managed identity, database connectivity, or deployed static-image delivery.
- **Expected flow:** Sign in as a Customer, browse products, add an item, submit a simulated successful checkout, then view the returned order and its history.

## Architecture and documentation

- [Business specification](docs/business-specification.md)
- [Technical design](docs/technical-design.md): includes the component/trust-boundary diagram, all 4+1 views, user journey, technical/data flow, and one canonical identity flow.
- [Operations runbook](docs/operations-runbook.md)
- [Decision history](docs/decision-history.md)
- [Acceptance results](verification/acceptance-results.md)

## Verification and delivery

- The selected POC profile applies. Run project tests and the structural validator from the repository root:
  `python factory/verification/scripts/validate_project_compliance.py golden-paths/apps/mini-ecommerce`
- CI covers the standalone component checks and existing repository security workflows. Required secret, SAST, and dependency checks are not waived.
- Run deployed end-to-end cases and collect privacy-safe telemetry as described in the acceptance matrix. Structural compliance is not application acceptance.
- Deployment is selected. Follow the runbook and the repository's Azure POC procedure; resource, identity, migration, and deployment operations must use the authorized operator and target.
- AI/model/agent evaluations are not applicable because this is a conventional non-AI application.
- **Current delivery:** The POC is deployed; database-backed Customer/Admin flows and real scheduled delivery are verified. All17 selected POC requirement rows and all15 native-browser cases pass within the [acceptance results](verification/acceptance-results.md)' stated scope, including genuine Charlie access and Alice's returning-session history. Exhaustive live Admin-endpoint HTTP coverage and native worker distributed tracing remain explicit limits. Tool-driven browser journeys are not execution of the original Playwright suite. Runtime sources, immutable images and each publication head's hosted results are tracked separately; the PR remains draft/unmerged and no Production-readiness claim is made.
