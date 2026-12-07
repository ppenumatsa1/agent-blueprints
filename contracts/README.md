# Contract applicability review

Review scope: all seven schemas and all twelve examples in this directory,
the three maturity policies, local validators, evidence producers, generator,
CI consumers, canonical scenarios, and dependent tests. This review explains
existing boundaries; it is not another acceptance contract or release gate.
Paths below are repository-relative unless stated otherwise.

## Selection and authority

POC 1 is assessed against its selected scenario and applicable safeguards in
`factory/maturity/poc.yaml`. That catalog is human-reviewed, not an executable
validator. None of these schemas selects an operation or maturity target.
The formal validator accepts only `prototype`, `production_candidate`, and
`customer_validated`. Do not substitute `prototype` for POC 1 or claim a POC
validator pass. A formal unverified result is not itself a POC failure unless
that assessment is separately required by the selected scope or policy.

JSON Schema `required`, types, enums, patterns, conditional schemas, and closed
objects enforce document shape when a consumer validates that document.
Titles and descriptions explain meaning; they do not activate checks.
Requirement statements, procedures, manifest claims, and evidence references
are declarations, not proof of execution. Namespaced `extensions` are
supplementary metadata, never policy overrides. Maturity YAML and advisory
documentation are not imported as executable rules.

## Per-contract inventory

| Contract | Purpose and consumers | Enforcement and applicability | Review disposition |
| --- | --- | --- | --- |
| `blueprint-manifest.schema.json` | Blueprint identity, capabilities, execution strategy, and host compatibility; `tests/test_contracts.py` validates synthetic catalog examples. Copied by `scripts/instantiate_maf.py`; no runtime registry consumer was found. | Shape validation at any maturity. Explicit verified hosting needs protocol, pinned framework version, and execution evidence; unsupported hosting needs documentation. Planned capabilities are not required POC capabilities. Schema validation cannot verify hosting or promote maturity. | Retain compatibility-claim integrity; clarify catalog-only purpose. |
| `verification-contract.schema.json` | Formal requirement/check definitions and per-target policies; consumed by `readiness/validator.py`, canonical scenario tests, and generated evidence/evaluation configuration. | Schema checks classifications, domains, checks, freshness bounds, and all three gate declarations. Validator uses only the selected target, checks unique IDs and baseline changes, and verifies decisions/evidence. Production domain coverage is required only for production/customer assessments. No POC target. | Retain formal approval, classification protections, and self-contained definitions; clarify selection boundary. |
| `readiness-input.schema.json` | Normalized results, assessment context, and signed decision envelopes; consumed by `readiness/validator.py`; produced by default/profile backend evidence runners. | Shape and supported target validation first; validator checks result/evidence scope, bytes, freshness, outcome corroboration, and signed decisions. All formal targets require trusted approval and result attestations for a pass. Not a generic POC evidence format. | Retain typed inputs and trust boundary; clarify formal-only scope. |
| `readiness-report.schema.json` | Computed formal assessment, disclosures, results, approvals, and scoped risk decisions; emitted and validated by `readiness/validator.py`, consumed by generated verification and `.github/workflows/ci.yml`. | Schema enforces local pass invariants; validator computes cross-file results. Prototype permits disclosed non-blocking adverse results. Production/customer additionally need risk acceptance for those results; customer needs customer approval. No POC target. | Retain distinct actual outcomes and conditional policies; clarify formal-only scope. |
| `readiness-trust.schema.json` | Baseline digest and trusted public-key identities/roles; consumed by `readiness/validator.py`; scenario fixtures deliberately contain no keys. | Shape validation plus validator-enforced baseline hash, key uniqueness, role, signature, scope, validity and revocation. Independent administration and real human authority are external controls, not established by JSON. Applies to formal assessments, not automatically POC 1. | Retain fail-closed trust configuration; clarify administration limit. |
| `release-evidence.schema.json` | Diagnostic implementation, Azure-runtime, and production dimensions; consumed by `readiness/release.py`; produced by `scripts/build_release_evidence.py` and the Order Resolution runner; used by manual cloud validation. | Schema checks dimension/evidence shape. Validator checks bytes, revisions, environment, outcomes, and required evidence kinds. Implementation can pass while cloud is unverified and production blocked. Aggregate covers all dimensions, not POC acceptance. Production claims remain blocked; diagnostic evidence cannot authorize release. | Retain existing dimensions, aggregate/exit semantics, and mandatory workflow assertions. Clarify scope and correct the valid example's incomplete production-blocker explanation. |
| `telemetry-event.schema.json` | Allowlisted privacy-safe event shape; consumed by blueprint `backend/tests/test_telemetry.py` and schema example tests; emitter is `backend/app/infrastructure/telemetry.py`. Copied into generated verification. | Shape/types/allowlists reject extra raw payload fields. Applies to emitted events at any maturity; it does not require every event, model/tool call, deployment field, exporter, dashboard, or production topology. Actual export/privacy acceptance needs observations. | Retain payload restrictions; clarify that event vocabulary is not a capability checklist. |

## Provenance, independence, tools, and acceptance

Formal readiness's signed result attestation and independent trust
administration are stronger than POC-11's separate check/evaluator. Keep both
truthful: a local check may compare observed outcomes with declared expectations
without proving independent human oversight or a trusted signing service.
Likewise, artifact digests establish byte integrity, not producer identity or
source-to-image provenance. Operation-specific component-reuse provenance
requirements remain applicable even though POC does not inherit formal
readiness.

POC-04/07 protect exposed tool boundaries that access protected data/resources
or have protected/consequential effects, even when a selected case makes no
tool call. A no-call is not an authorization denial. Harmless computation does
not require its own identity layer; purpose, inputs and resource bounds still
apply. POC-06/08 apply whenever separate actors or role controls are required
by the selected workflow or policy, not merely because they appear as POC 2
examples. Existing enabled protected endpoints are not made inapplicable by
omitting model/tool execution from the demonstration.

The canonical all-nine Order Resolution acceptance contract and its separate
formal readiness contract are not the selected shared-user POC subset.
`profiles/order-resolution/verification/readiness-evidence.json` describes the
full producer's expected local results and release gaps; it is copied metadata,
not an extra POC gate. The evidence runner deliberately emits a `prototype`
assessment for that formal example, not a POC assessment. Its local matrix
and formal readiness result answer different questions. Do not edit the
canonical scenarios, reclassify their critical provenance requirement, or
relabel missing observations to make a selected POC appear formally ready.

## Dependency and consolidation decisions

No schema, example, policy, validator, or fixture was removed. Similar
evidence/identifier definitions in input, report, release, and telemetry serve
different wire formats and keep independently copied schemas self-contained.
Replacing them with cross-file references would introduce resolver and
distribution dependencies without removing an acceptance requirement.

All twelve examples were inspected: the blueprint pair exercises compatibility
claims; the verification pair exercises required criteria; the four readiness
reports distinguish unverified, prototype, and production policies; the release
pair exercises dimension evidence; the telemetry pair exercises payload
allowlisting. Placeholder hashes, `fixture://` references, and reviewer names
remain synthetic, not trusted evidence. Input/trust fixtures already live with
the default scenario; duplicating them here is unnecessary.

`tests/test_contracts.py` now discovers every schema rather than maintaining a
five-schema list that omitted input/trust from its common schema check. It
continues to validate the existing example pairs. Added regressions reject POC
aliases in formal inputs/reports/gates and distinguish prototype-only
assessments from production controls and risk/customer decisions.

The generator copies `contracts/`, `readiness/`, and the selected scenario/tests
into independently owned verification assets. No generator, application,
runtime, workflow, lockfile, hashed contract, or trust-anchor bytes changed by
this task.
All schema edits are annotations only: no version migration or consumer
adapter is required. Existing CI contract, generated acceptance, security, and
cloud-workflow assertions remain unchanged.

Removing signed formal provenance, critical classification safeguards,
applicable protected-tool checks, canonical acceptance cases, or mandatory CI
would be a material policy/acceptance change requiring separate approval.
No such change was made. Shared-file handoff is limited to this review's
master-checklist row and history entry; instruction files, the active POC
plan, Session 3 reference documentation, and original architecture HTML are
unchanged by this task. No Azure operations were performed.

## Change accounting and regression evidence

The reviewed baseline is `dc1a0bab17fb28cad4048b6f707b9bb8d751d0aa`.
Only `description` annotations changed in the schemas; recursive comparison
after removing those annotations confirmed identical validation constraints.
All three maturity YAML policies are byte-identical to that baseline.

| Contract or example | Lines added | Lines deleted |
| --- | ---: | ---: |
| `blueprint-manifest.schema.json` | 1 | 1 |
| `readiness-input.schema.json` | 1 | 0 |
| `readiness-report.schema.json` | 1 | 1 |
| `readiness-trust.schema.json` | 1 | 0 |
| `release-evidence.schema.json` | 1 | 1 |
| `telemetry-event.schema.json` | 1 | 0 |
| `verification-contract.schema.json` | 2 | 1 |
| `examples/release-evidence.valid.json` | 2 | 2 |
| Other eleven examples | 0 | 0 |

Removed files: **none**. Additional changes are this review, fourteen added
lines in the maturity README, the common schema-inventory cleanup and two
applicability regressions, and an isolated tracker row/history entry.

| Evidence category | Result and coverage | Remaining limits |
| --- | --- | --- |
| Root regression tests | Passed: 128 run, 126 passed, two adapter-dependent skips. Used Python 3.12.10, a new venv with pinned `requirements-dev.txt`, OpenSSL from Git, and canonical Windows temp paths. Ran on an external baseline snapshot overlaid with only this task's changed contract/catalog/test assets. | No application adapters selected; no live acceptance claim. |
| Independent generated verification | Passed: default 54 run/53 passed/one adapter skip; Order Resolution 63 run/61 passed/two adapter skips. Both generated outside the checkout; verified imports resolved inside each generated verification tree. Temporary projects removed after execution. | Contract/validator verification, not application builds or full-stack execution. |
| Schema and policy preservation | Passed: all seven schemas preserve enforcement; three YAML policies preserve exact bytes; twelve examples exercised by root/generated suites. | Descriptions do not create machine-enforced POC gates. |
| Security checks | Existing negative schema/readiness, signature, classification, evidence-integrity, and security-gate unit tests passed in the isolated root suite. | No new live security assessment, dependency scan, or exact-head GitHub gate result. |
| Agent evaluations | Not run: no model, rubric, evaluator, or application behavior changed. | Synthetic contract fixtures are not model-quality evidence. |
| Telemetry | Schema allowlist example validation passed. | No emitter changes, exported telemetry observation, or live correlation claim. |
| Application builds | Inapplicable to this slice: executable blueprint/generator/runtime inputs and dependency manifests unchanged by this task. | Concurrent instruction/reference edits are owned and validated separately. |

The initial root run hit an unchanged Windows short-path/full-path assertion;
canonical temp paths resolved it without modifying that test. A subsequent
shared-worktree run had one error and one failure while another session removed
`blueprints/maf/workflow/docs/deployment.md` and changed its references. Those
files were not changed or repaired by this task. The isolated root run above
excludes those concurrent edits and passed; the combined worktree's full-suite
result is not claimed as passed. Handoff: the instruction/reference owners
retain their edits and must reconcile their document tests/links and obtain
combined exact-head CI. This task commits only the owned contract changes and
its tracker/history additions.

Evidence is local to the reviewed candidate, not an exact-head GitHub security
pass, live POC acceptance, or production/release authorization.
