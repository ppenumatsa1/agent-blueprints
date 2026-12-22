# Blueprint catalog and compatibility

[Order Resolution](../../golden-paths/workflows/maf/order-resolution/README.md)
is the implemented, independently buildable MAF workflow Golden Path. The
Knowledge Agent is an owner-accepted bounded POC with documented exceptions;
it is not a fully accepted Golden Path or a production acceptance. LangGraph
Order Resolution is an independent integration candidate and does not inherit
MAF acceptance. Mini E-commerce is a standalone web-application POC candidate;
its deployed acceptance remains pending and does not inherit other entries'
evidence. The remaining entries are planned.
Use [Creating a Golden Path](creating-a-golden-path.md) to add a reference.
There is no Factory generator or shared application runtime.

| Priority | Blueprint | Framework / execution | Availability |
| --- | --- | --- | --- |
| P0 | MAF Workflow | Microsoft Agent Framework / explicit workflow | Accepted and locked at POC maturity for the existing isolated synthetic environment. See [baseline and limitations](master-checklist.md#current-work). |
| P1 | MAF Harness | Microsoft Agent Framework / harness | Planned |
| P1 | [Knowledge Agent](../../golden-paths/agents/knowledge-agent/README.md) | Foundry Projects Python SDK / ordinary prompt agent with native IQ | Owner-accepted bounded POC (December 20, 2026) with documented exceptions; not full Golden Path or production acceptance. See the [canonical acceptance report](../../golden-paths/agents/knowledge-agent/verification/core-acceptance-report.md#closeout-decision-and-documented-exceptions). |
| P1 | LangGraph Workflow | LangGraph / stateful graph | [Order Resolution integration candidate](../../golden-paths/workflows/langgraph/order-resolution/README.md); [parity evidence](../../golden-paths/workflows/langgraph/order-resolution/docs/parity-matrix.md). |
| P1 | [Mini E-commerce POC](../../golden-paths/apps/mini-ecommerce/README.md) | React + TypeScript / FastAPI synthetic web application | Implementation candidate; deployed POC acceptance pending. |
| P2 | Deep Agents | Deep Agents / harness | Planned |
| P2 | Copilot SDK Harness | GitHub Copilot SDK / harness | Planned |
| Unscheduled | Web application archetype | SPA and backend API / application runtime | Mini E-commerce is the current implementation candidate; no separate API-only Golden Path |

## Golden Path entry points

For the standalone Mini E-commerce POC, start with its
[project README](../../golden-paths/apps/mini-ecommerce/README.md),
[business specification](../../golden-paths/apps/mini-ecommerce/docs/business-specification.md),
[technical design](../../golden-paths/apps/mini-ecommerce/docs/technical-design.md),
and [acceptance results](../../golden-paths/apps/mini-ecommerce/verification/acceptance-results.md).
The implementation and deployed checks remain in progress; consult the
acceptance record for current evidence and limitations.

For LangGraph, start with its project-owned
[README](../../golden-paths/workflows/langgraph/order-resolution/README.md),
[business specification](../../golden-paths/workflows/langgraph/order-resolution/docs/business-specification.md),
[4+1 architecture](../../golden-paths/workflows/langgraph/order-resolution/docs/architecture.md)
and [parity matrix](../../golden-paths/workflows/langgraph/order-resolution/docs/parity-matrix.md).
An integration candidate is not an accepted Golden Path.

For the selected operation in Order Resolution, follow its project-owned
[development guide](../../golden-paths/workflows/maf/order-resolution/docs/development.md),
[scenario definitions](../../golden-paths/workflows/maf/order-resolution/verification/scenarios/order-resolution/),
[deployment guide](../../golden-paths/workflows/maf/order-resolution/deployment/README.md),
or [operations guide](../../golden-paths/workflows/maf/order-resolution/deployment/operations.md).
These guides do not select operations or authorize cloud changes. The
[delivery lifecycle](delivery-lifecycle.md) explains how to use a reference
without inheriting its past readiness claims or deployment assumptions.

## Hosting matrix

`Verified` requires a reproducible result for the specified blueprint,
revision, configuration, and environment. `Unsupported` requires an
authoritative source for the specific combination. `Requires validation`
includes documented platform support that has not been tested for our
blueprint. `N/A` means the combination is not the selected architecture. No
entry establishes current-candidate readiness or readiness for customer use.

| Blueprint | Local development | Foundry Hosted Agent | Azure Container Apps | Foundry prompt agent |
| --- | --- | --- | --- | --- |
| MAF Workflow | Independent Compose smoke checked; fixture checks do not prove live identity | Scoped synthetic POC evidence only; see [recorded results and limits](master-checklist.md#current-work) | Workflow hosting fallback requires validation; this is separate from the deployed API/SPA | N/A: prompt agents do not host the custom workflow |
| MAF Harness | Requires validation | Requires validation | Requires validation | N/A |
| Knowledge Agent | Offline application/SDK checks only; see project evidence | N/A: no custom hosted agent selected | Bounded isolated web candidate observed; this does not establish production readiness | Ordinary Prompt agent version 2 used by the bounded isolated candidate; full deployment/authorization acceptance remains incomplete; indexed SharePoint target has documented CA incompatibility |
| LangGraph Workflow | Requires validation | Requires validation; LangGraph hosting is documented | Requires validation | N/A |
| Mini E-commerce POC | Component-level local validation passed; integrated end-to-end acceptance pending | N/A | Requires validation; no deployment or live acceptance recorded | N/A |
| Deep Agents | Requires validation | Requires validation; hosting through the LangGraph adapter is documented | Requires validation | N/A |
| Copilot SDK Harness | Requires validation | Requires validation; a reference reports a historical deployment | Requires validation | N/A; SDK harness is not the Foundry prompt-agent harness |
| Web application | Requires validation | N/A | Requires validation | N/A |

No combination is marked unsupported merely because it has not been tried.
Foundry prompt agents are declarative managed agents; Foundry Hosted Agents run
custom code. A Foundry prompt agent's optional managed Copilot harness is not
the same product boundary as embedding the GitHub Copilot SDK.

## Sources and constraints

- [MAF Foundry hosting](https://learn.microsoft.com/en-us/agent-framework/hosting/foundry-hosted-agent):
  native Python workflows, request-aware factories, and host-managed
  checkpoints; Python hosting integration is prerelease.
- [LangGraph and Deep Agents hosting](https://learn.microsoft.com/en-us/azure/foundry/how-to/develop/langchain-hosted-agents):
  documented Responses/Invocations adapter paths.
- [Foundry prompt agents](https://learn.microsoft.com/en-us/azure/foundry/agents/concepts/prompt-agents):
  managed prompt runtime versus hosted custom code.
- [Copilot SDK documentation](https://github.com/microsoft/copilot-sdk/tree/main/docs):
  runtime, authentication, provider, and deployment choices require their own
  compatibility review.
- [Reference analysis](reference-repository-analysis.md): implementation and
  historical evidence, with pinned revisions and limitations.

For each future verified entry, record package/runtime versions, protocol,
identity, state storage, network mode, test or deployment run, and revision.
Private-network compatibility is deliberately deferred.
