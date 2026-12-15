# Implementation planning

Create an approved task plan for each change. This page maps planning inputs
to their owners; it is neither an active task plan nor a set of release gates.
Use the [lightweight task plan](creating-a-golden-path.md#lightweight-task-plan)
and the [delivery lifecycle](delivery-lifecycle.md) as references.

| Planning decision | Source or record |
| --- | --- |
| Define scope and authority | Follow the [contributor workflow](../../AGENTS.md), [engineering standards](../standards/engineering-standards.md), and selected [POC](../maturity/poc.yaml) or [Prototype](../maturity/prototype.yaml) policy. Record goals, non-goals, acceptance scenarios, dependencies, authorization, and stop conditions in the task plan. |
| Choose the implementation slice | Use the selected [Golden Path](blueprint-catalog.md) and its business and technical specifications. Record affected components, required operations, selected procedures, and which checks apply. |
| Choose evidence and recovery | Use [Factory verification](../verification/README.md), project verification guidance, and applicable contracts. For a deployment, the owning project's procedures describe prerequisites, sequencing, and recovery, not what is authorized for the task. |
| Review the outcome | Record acceptance criteria, evidence or gaps, owner decisions, and the next action in the [master checklist](master-checklist.md). Keep dated results in [change history](issues-fixes-changes.md). |

Prior work-package labels and release sequences are [historical records](issues-fixes-changes.md#historical-sources),
not requirements to import into a new task.
