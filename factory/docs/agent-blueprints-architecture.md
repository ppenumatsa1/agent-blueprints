# Agent Blueprints architecture

## Design

Agent Blueprints provides independent, technology-specific Golden Paths.
Each Golden Path owns its runtime, dependencies, tests, configuration,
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

The [POC](../maturity/poc.yaml) and
[Prototype](../maturity/prototype.yaml) policies define
framework-neutral maturity flows and gates. The
[readiness contract](readiness-contract.md) retains its formal evidence and
decision semantics for explicitly applicable scopes. A plan selects work and
project acceptance; it does not authorize operations or waive safeguards.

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

- [MAF architecture](../../golden-paths/workflows/maf/order-resolution/docs/architecture.md)
  and [MAF design](../../golden-paths/workflows/maf/order-resolution/docs/design/architecture.md)
  describe framework components and interactions.
- [Azure infrastructure](../../golden-paths/workflows/maf/order-resolution/docs/azure-foundry/infrastructure.md)
  and [application security](../../golden-paths/workflows/maf/order-resolution/docs/azure-foundry/application-security.md)
  describe platform boundaries. The [deployment skill](../../.github/skills/azure-poc-deploy/SKILL.md)
  owns Azure procedures.
- The [Order Resolution Golden Path](../../golden-paths/workflows/maf/order-resolution/README.md)
  and its [scenarios](../../golden-paths/workflows/maf/order-resolution/verification/scenarios/order-resolution/)
  own project policy and acceptance criteria.
- The [active deployment plan](../../golden-paths/workflows/maf/order-resolution/deployment/plan.md) selects current
  operations and checks. The [change history](issues-fixes-changes.md) retains
  dated evidence; historical results do not describe the current candidate.
