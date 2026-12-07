# Agent Blueprints architecture

## Design

Agent Blueprints provides independent, technology-specific project blueprints.
Each generated project owns its runtime, dependencies, tests, configuration,
and deployment assets. It does not import this repository at runtime.
Frameworks use their native workflow, checkpoint, and hosting capabilities;
business policy and authorization stay application-owned.

## Ownership

| Owner | Authority |
| --- | --- |
| Factory | Universal instructions, shared contracts, maturity catalog, and engineering standards |
| Platform | Azure architecture, identity, network, and shared platform safeguards |
| Framework | Native implementation, framework procedures, and verification |
| Project | Business policy, canonical scenarios, and application acceptance |
| Execution | Selected operations, scoped authorization, current blockers, and evidence |

The [maturity catalog](../factory/maturity/README.md) defines framework-neutral
outcomes. The [readiness contract](readiness-contract.md) defines evidence and
decision semantics. A plan selects work; it does not authorize it.

## Component boundaries

| Layer | Responsibility |
| --- | --- |
| Agent definition | Instructions, goals, tools, skills, and permissions |
| Framework | Native agent and workflow primitives |
| Execution strategy | Agent, explicit workflow, or harness |
| Runtime and hosting | Sessions, checkpoints, recovery, and compute location |
| Application | Business policy, identity, durable records, and authorized effects |

Conversation history, workflow checkpoints, business records, audit history,
and human approval are distinct state. A model recommendation is not
authorization.

## Reference owners

- [MAF architecture](../blueprints/maf/workflow/docs/architecture.md) and
  [MAF design](../blueprints/maf/workflow/docs/design/architecture.md) describe
  framework components and interactions.
- [Azure infrastructure](azure-foundry/infrastructure.md) and
  [application security](azure-foundry/application-security.md) describe
  platform boundaries. The [deployment skill](../.github/skills/azure-poc-deploy/SKILL.md)
  owns Azure procedures.
- The [Order Resolution profile](../profiles/order-resolution/README.md) and
  [canonical scenarios](../scenarios/order-resolution/README.md) own project
  policy and acceptance criteria.
- The [active deployment plan](../.azure/deployment-plan.md) selects current
  operations and checks. The [change history](issues-fixes-changes.md) retains
  dated evidence; historical results do not describe the current candidate.
