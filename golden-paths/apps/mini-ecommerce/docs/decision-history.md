# Decisions and change history

## Decision records

| ID / date | Owner and context | Options considered | Decision and rationale | Consequences / revisit trigger |
| --- | --- | --- | --- | --- |
| D-001 / 2026-12-21 | Owner-approved POC scope | Full application vs. smaller slice | Implement all stated F1–F9/N1–N8; the 2–3 hour objective is measured, not a cutoff | Stop at POC acceptance; do not expand into Prototype |
| D-002 / 2026-12-21 | Business checkout | Real payment integration vs. deterministic synthetic outcome | Use `success` and `decline` scenarios only | No real payment method or provider |
| D-003 / 2026-12-21 | Business inventory | Reservation on cart vs. decrement on accepted checkout | Decrement atomically only on successful checkout | Cart edits do not reserve inventory |
| D-004 / 2026-12-21 | Delivery workflow | Manual or multi-step job advancement | Configurable one-minute ticks; one eligible order state transition per tick | Job effects and notifications must be idempotent |
| D-005 / 2026-12-21 | Hosting | Azure Container Apps vs. alternate host | Use ACA, PostgreSQL Flexible Server, private Blob, Entra, Bicep, and App Insights as initially approved | Image/network topology superseded by D-010; East US 2 remains subject to policy and capacity |
| D-006 / 2026-12-21 | Identity | Seeded/fictional customers vs. existing principals | Reuse Alice, Bob, Daisy, and Elvia as ordinary Customers and owner as app Admin; no identity creation or impersonation | Superseded by D-009 |
| D-007 / 2026-12-21 | Security boundary | Public storage/shared key vs. private access | Initially use authenticated API access, managed identity, and private networking | Image/network topology superseded by D-010; tenant-policy compliance remains required |
| D-008 / 2026-12-21 | Acceptance model | Additional approval/review gates vs. selected POC policy | Use existing applicable POC requirements only | No separate verifier approval, Prototype gate, or merge authorization |
| D-009 / 2026-12-21 | Owner correction | Replace Daisy/Elvia test identities while retaining existing designated actors | Use Alice and Bob as Customers, replace Daisy/Elvia with existing Charlie and Dana as Customers, and use existing `ppenumatsa` as the app Admin; create no users | Current actor scope superseded by D-013 |
| D-010 / 2026-12-21 | Owner-approved networking baseline | Private Blob/network dependencies vs. bundled synthetic assets and public POC endpoints | Bundle same-origin product SVGs with the frontend, remove Blob and private-network provisioning, and update N7; use the Factory POC networking defaults | Authentication, authorization, HTTPS, tenant policies, customer isolation, and narrow database access remain required; Production private networking is not weakened |
| D-011 / 2026-12-21 | Environment readiness lesson | Discover constraints late vs. early parallel checks | Run Environment Readiness Preflight alongside independent implementation using existing safeguards; use authorized Azure CLI while the owner checks MCP identity | Advisory operational improvement, not an additional formal gate; inspect other US regions without changing the target before approval |
| D-012 / 2026-12-21 | Owner's autonomous-execution authorization | Repeated routine approvals vs. bounded end-to-end execution | Authorize scoped provisioning, app-specific identity setup, validation with up to three targeted fix cycles, publication, draft PR/hosted scans, migration/seeding, scheduling and live acceptance; an actual East US 2 allocation failure permits a cost-comparable approved US fallback/equivalent development SKU | Supersedes D-011's routine target-change approval dependency under those conditions; document the actual failure/selection, preserve controls and existing users, record human-only sign-in restrictions, and never merge |
| D-013 / 2026-12-21 | Owner's subsequent identity correction | Wait for Dana vs. exclude the deliberately disabled account | Current actors are existing Alice, Bob and Charlie as Customers and `ppenumatsa` as Admin; exclude Dana and remove only the superseded app assignment created for this POC | Dana remains disabled and is not blocked/deferred acceptance work; four retained assignments verified with no user mutation |
| D-014 / 2026-12-21 | Actual database allocation and name-reservation failures | Move all resources vs. independent PostgreSQL region/name | After East US 2 `SkuNotAvailable` at 15:51 CST, try South Central US with the same PostgreSQL 17/B1ms/32-GiB configuration; use a new database-only name after the original name produced `InvalidResourceLocation` at 16:20 CST despite provider GET 404 | Keep application resources/prefix in East US 2; retain Entra/TLS/narrow firewall. Retail compute is USD 0.0204/hour vs. USD 0.017/hour, about USD 2.48 more per 730-hour month before storage/tax; actual allocation remains separately verified |

## Applicability and deferred controls

- Selected maturity: POC. All six engineering standards apply; the cross-cutting documentation role is recorded in the compliance manifest.
- AI/model/agent evaluation is inapplicable because this is a conventional non-AI application.
- Second-tenant onboarding proof, app-role assignment lifecycle tests, comprehensive concurrency/fault injection, broad load/security testing, and formal readiness are outside this POC.
- Identity, quota, network, and policy limitations remain visible in the acceptance record until resolved; unverified is not pass.

## Change history

| Date | Revision or deployment reference | Change / reason | Decision or acceptance evidence |
| --- | --- | --- | --- |
| 2026-12-21 | Approved implementation baseline `2563c14256e0e8f61fd7b5ca9623d70e2dcedffd` | Start standalone Mini E-commerce POC from verified `main` | Owner-approved plan; implementation and deployed acceptance pending |
