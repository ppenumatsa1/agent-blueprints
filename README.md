# Software Factory

The Software Factory helps application developers, engineering leads, and
coding agents turn a customer's requirements into a working reference
application with a documented build, deployment, and verification path. It
exists so the next project can reuse proven decisions and checks instead of
rediscovering them. The vision is to deliver **85–95% production-ready
prototypes in 2–3 hours**. That's an aspiration, not a measured delivery
benchmark or a production-readiness claim.

The **Factory** supplies engineering standards, maturity policies,
verification tooling, and a catalog. A **Golden Path** is a concrete,
independently buildable and deployable application. It owns its business
rules, framework, dependencies, configuration, infrastructure, tests, and
operations. There is no generator, shared application runtime, or automatic
Factory orchestrator.

## Start here

| Goal | Start with |
| --- | --- |
| Run or study the available example | [Order Resolution](golden-paths/workflows/maf/order-resolution/README.md), a Microsoft Agent Framework (MAF) workflow for synthetic refunds and replacements. It demonstrates a React SPA, FastAPI, local workflow execution, and an Azure Foundry hosted lane. |
| Perform owner-led browser acceptance for Order Resolution | [Manual browser acceptance guide](golden-paths/workflows/maf/order-resolution/verification/manual-testing.md). The owner performs the selected checks. |
| Compare supported and planned options | [Blueprint catalog](factory/docs/blueprint-catalog.md). Other frameworks such as LangGraph and Deep Agents, SDK or custom harnesses, and regular SPA/API applications are replication targets, not runnable Golden Paths. There is no separate API-only Golden Path. |
| Create a Golden Path | [Authoring guide](factory/docs/creating-a-golden-path.md): start with customer acceptance, choose the stack and maturity, then build and verify one independent application. |
| Contribute or operate | Read [AGENTS.md](AGENTS.md) and the [engineering standards](factory/standards/engineering-standards.md), then use the approved plan, selected maturity policy, and relevant procedures. Coding agents follow the same path. |

## How delivery works

Customer requirements → business specification and acceptance criteria →
technical specification and architecture → approved implementation plan →
implementation → verification and evaluations → authorized deployment →
live acceptance → observability and operations → owner acceptance.

This is the intended [delivery lifecycle](factory/docs/delivery-lifecycle.md),
not a mandatory checklist for every change. The repository currently provides
one runnable Golden Path, automated checks and evaluations, and documented
Azure POC operations. It does not automate end-to-end delivery or establish
production readiness. POC evidence covers only the cases and environments
actually verified; the [current tracker](factory/docs/master-checklist.md)
records their disposition and limits.

## Factory reference

| Topic | Authoritative source |
| --- | --- |
| Purpose, responsibilities, and design | [Overview](factory/docs/software-factory-overview.md) · [Factory architecture](factory/docs/agent-blueprints-architecture.md) |
| Universal behavior and security | [Contributor workflow](AGENTS.md) · [Copilot entry point](.github/copilot-instructions.md) · [Engineering standards](factory/standards/engineering-standards.md) |
| Maturity and execution | [Maturity policies](factory/maturity/README.md) define applicable flows and gates. An approved task plan selects the scope, relevant skills and checks; it does not grant authorization. |
| Verification and formal readiness | [Verification commands and contracts](factory/verification/README.md) · [Readiness contract](factory/docs/readiness-contract.md) when applicable |
| Decisions and previous evidence | [Change history](factory/docs/issues-fixes-changes.md) · [Original architecture illustration](docs/software-factory.html) (historical) |
