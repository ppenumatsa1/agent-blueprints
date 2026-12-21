# Knowledge Agent business specification

## Outcome, scope and acceptance authority

The Knowledge Agent answers questions over synthetic HR, Finance and
Operations files in SharePoint. It must use the authenticated person's
document authority, ground corpus facts in native retrieval, and provide
usable citations to the original files. The web experience is a standalone
ordinary Foundry Prompt agent reference; it is not the MAF Order Resolution
application, a LangGraph implementation, or a shared Factory runtime.

On December 20, 2026, the owner accepted the demonstrated functionality as a
**bounded POC with documented exceptions**, not a fully accepted Golden Path.
The immutable review baseline is
[`60f786b`](https://github.com/ppenumatsa1/agent-blueprints/commit/60f786be83164cc61325638f5505e0bacd8edd6a).
The unchanged [K01-K09 five-column table](../verification/core-acceptance-report.md#result-at-a-glance)
is the sole case-by-case status tracker. This specification describes intended
behavior; it does not upgrade a Partial, Failed, Unverified or Deferred
assertion, establish full-case acceptance, or replace its evidence.

## People and authority

| Persona | Intended source boundary | Business need |
|---|---|---|
| Daisy | HR | Ask HR questions and open authorized original HR documents. |
| Elvia | Finance and Operations | Ask about scanned financial records, tables, figures and procedures, with original links. |
| Primary/Admin | HR, Finance and Operations | Answer cross-department questions using ordinary delegated source access. |

These are source-library boundaries, not permissions granted by a prompt,
persona label, department filter or application-wide token. The live
authorization evidence and its limits are in K04/K05 of the acceptance table.
The POC does not accept a privileged application bypass.

## Business behavior

| Journey | Expected behavior | Acceptance reference |
|---|---|---|
| Find accessible sources | Show only documents the signed-in person can list; a listing is not retrieval authorization or a citation. | K05; [`web runtime`](../src/knowledge_agent/web/README.md) |
| Ask a grounded question | Answer with accurate facts from native Foundry IQ retrieval. Abstain when evidence does not support an answer; do not invent facts or citations. | K01-K04, K08; [`cases.json`](../verification/cases.json) |
| Cite original material | Render only supported, policy-approved native links; open the exact original SharePoint item under the same persona. A marker, guessed URL, Graph listing URL or knowledge-base fallback alone is insufficient for the original-file criterion. | K01-K04; [`core-acceptance-report.md`](../verification/core-acceptance-report.md) |
| Continue a conversation | Return to the same user's history and use native short-term context for an earlier user statement within the same valid signed-in session. | K07 |
| Isolate users | Do not accept browser-supplied actor or conversation IDs; do not reveal another user's conversation. Native source authorization remains independent. | K05, K07 |
| Operate safely | Fail explicitly on missing/expired downstream authority or unsuccessful retrieval; do not substitute app identity, replay an ambiguous operation, or log private content. | K05, K08, K09 |

## Acceptance, exclusions and limitations

The business case definitions and expected outputs remain in
[`verification/cases.json`](../verification/cases.json); observed results and
the owner's explicit exceptions remain only in the
[acceptance report](../verification/core-acceptance-report.md#result-at-a-glance).
The accepted unsupported-answer behavior is abstention without fabricated
facts or citations. The separate strict zero-citation assertion remains
**Failed** because the observed abstention included one genuine authorized
handbook citation.

The POC does not claim complete model, tool-calling, agentic or business
evaluation coverage; direct web-to-native authorization causality; Finance
initial-page citation rendering; full citation-to-claim/passage grading; or
full Golden Path acceptance. Teams, Voice, long-term memory and deeper
verification remain in the
[Prototype backlog](delivery-plan.md#prototype-backlog), not additional POC
gates. Do not edit the acceptance table or expected thresholds as a result of
this documentation.
