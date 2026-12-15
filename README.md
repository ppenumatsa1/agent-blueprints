# Agent Blueprints

Agent Blueprints gives teams independently buildable examples for developing,
operating, and verifying agentic applications. The **Factory** owns shared
engineering safeguards, maturity policy, and verification tooling. Each
**Golden Path** is a self-contained reference application with its own
framework, runtime, configuration, deployment assets, tests, and evaluations.
No Golden Path needs a generator or Factory code at runtime.

## Getting started

- **Run or adapt an example:** Start with the [Order Resolution Golden
  Path](golden-paths/workflows/maf/order-resolution/README.md), a Microsoft Agent
  Framework (MAF) workflow for synthetic refunds and replacements. Its project
  index leads to local setup, architecture, verification, and Azure operations.
- **Compare options:** The [blueprint catalog and hosting
  matrix](factory/docs/blueprint-catalog.md) separate available implementations
  from planned or unverified combinations. LangGraph workflows, harnesses,
  and web applications have reserved directories but no runnable Golden Path
  here yet.
- **Contribute or operate:** Start with [AGENTS.md](AGENTS.md) and the
  [engineering standards](factory/standards/engineering-standards.md).
  Select the scope and checks in the approved task plan before making changes.

## Architecture

```mermaid
flowchart LR
    subgraph Factory
        Standards["Instructions and engineering standards"]
        Policy["Maturity policy"]
        Verification["Contracts and verification tools"]
    end
    subgraph GoldenPath["Independent Golden Path"]
        App["Application: identity, business policy and durable state"]
        Runtime["Native agent, workflow or harness runtime"]
        Delivery["Project tests, evaluations and deployment assets"]
        App --> Runtime
        Delivery --> App
    end
    Standards -.->|guides| App
    Policy -.->|governs selected maturity scope| Delivery
    Verification -.->|checks applicable evidence| Delivery
```

The dotted lines are guidance and verification boundaries, not runtime
dependencies. See [component and ownership
boundaries](factory/docs/agent-blueprints-architecture.md) and the
[Factory overview](factory/docs/software-factory-overview.md) for design
context. The [original architecture HTML](docs/software-factory.html) is a
historical reference.

## Delivery lifecycle

```mermaid
flowchart LR
    Scope["Select scope, policy, cases and checks"] --> Auth["Confirm scoped authorization"]
    Auth --> Work["Implement the selected change"]
    Work --> Check["Run selected and applicable checks"]
    Check --> Live{"Authorized deployment in scope?"}
    Live -->|Yes| Deploy["Deploy affected components and verify selected live cases"]
    Live -->|No| Report["Record evidence, limits and next action"]
    Deploy --> Report
```

This is an orientation map, not a gate list. The selected maturity policy and
applicable contracts own their requirements. A plan selects work; it does not
grant authorization, waive safeguards, or turn an earlier result into a
current pass.

## Governance, verification, and evidence

| What you need | Source of truth |
| --- | --- |
| Contributor workflow and universal safeguards | [Repository instructions](AGENTS.md), [Copilot entry point](.github/copilot-instructions.md), and [engineering standards](factory/standards/engineering-standards.md). |
| Maturity-specific flows and gates | Select [POC](factory/maturity/poc.yaml) or [Prototype](factory/maturity/prototype.yaml); see the [maturity guide](factory/maturity/README.md) for applicability. These YAML policies are not deployment scripts or approvals. |
| Procedures and plans | Use the approved task plan to select operations, dependencies, and checks. Use only the skills and project procedures relevant to those operations, such as the [Azure POC deployment skill](.github/skills/azure-poc-deploy/SKILL.md) for an authorized, selected Azure update. The [Factory implementation plan](factory/docs/implementation-plan.md) maps work packages; it does not select the current task. |
| Verification and evaluations | Use the [Factory verification commands](factory/verification/README.md) and [contract inventory](factory/verification/contracts/README.md) for Factory work. Each Golden Path owns its application checks, evals, and live evidence; see Order Resolution's [checks](golden-paths/workflows/maf/order-resolution/README.md#verify-changes) and [dataset and rubric](golden-paths/workflows/maf/order-resolution/verification/evaluations/README.md). Fixture results are not provider model, live identity, or telemetry evidence. |
| Formal readiness, when applicable | The [readiness contract](factory/docs/readiness-contract.md) defines evidence and decision semantics; the [validator guide](factory/docs/readiness-validator.md) describes the tooling. A POC result is not a formal readiness assessment. |
| Status and historical evidence | The [master checklist](factory/docs/master-checklist.md) tracks acceptance and next actions; the [change history](factory/docs/issues-fixes-changes.md) records dated findings and limits. Neither is authorization or a source of extra gates. |
