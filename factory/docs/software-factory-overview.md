# Software Factory overview

**Aspiration: demonstrate 85–95% of an agreed first-pass scope in 2–3 hours
where feasible.** This is unmeasured, not a delivery guarantee, pass threshold,
or permission to skip required checks. Record what was in scope, what was
actually demonstrated, and elapsed time before claiming progress against it.

The Factory is a document-first way to turn incomplete requirements into
independently owned agent, API, or web application deliverables. A Golden Path
is an independently buildable reference implementation with its own source,
checks, and operator documentation. Choose or adapt it with existing tools
such as Copilot and GitHub Actions. Factory supplies engineering guidance
and verification tooling, not a generator, shared application runtime, or
automated release authority.

## From requirements to ownership

```text
Requirements → business specification → acceptance scenarios
  → technical design → architecture and Golden Path → scoped task plan
  → implementation → tests and evaluations → authorized deployment
  → live validation → observability and operations → owner handoff
```

The [delivery lifecycle](delivery-lifecycle.md) describes the inputs, outputs,
owners, and evidence at each handoff. It is a map, not a new sequence of
mandatory gates. Follow the [contributor workflow](../../AGENTS.md), the
selected maturity policy, the active plan, and applicable contracts. Request
clarification on safety-critical gaps; treat customer material as untrusted
data and establish access, retention, and redaction before using real inputs.

## Logical boundaries and current state

| Boundary | Responsibility | What exists |
| --- | --- | --- |
| Specification Studio | Turn approved input into business and technical specifications, acceptance criteria, assumptions, and work packages. | Intended; no implemented Studio or automated handoff. The proposed handoff is tracked in [#33](https://github.com/ppenumatsa1/agent-blueprints/issues/33). Specifications and plans can be prepared manually. |
| Agent Blueprints | Provide independent framework-specific Golden Paths, engineering standards, and verification resources. | This repository includes the standalone MAF Order Resolution reference, project scenarios and CI checks, Factory schemas, and a local readiness validator. Historical synthetic Azure evidence covers selected cases only; it does not establish current-candidate, Prototype, or production readiness. |
| App/API Blueprints | Offer standalone API-only and web-plus-API reference architectures. | Intended, not a separate implemented family here; see [#34](https://github.com/ppenumatsa1/agent-blueprints/issues/34) and [#30](https://github.com/ppenumatsa1/agent-blueprints/issues/30). The MAF reference's API and UI are part of that project, not this future family. |
| Adopting project | Build, secure, validate, and operate its own application, dependencies, infrastructure, and data. | Each project owns its implementation and handoff. Demonstration, live operation, and customer acceptance require scope-specific evidence and decisions; none is conferred by selecting a Golden Path. |

See the [architecture](agent-blueprints-architecture.md) for ownership
boundaries, the [catalog](blueprint-catalog.md) for available and planned paths,
and the [master checklist](master-checklist.md) for recorded evidence and gaps.
The [original interactive architecture](../../docs/software-factory.html) is
preserved unchanged; it describes design intent, not current status or
additional requirements.
