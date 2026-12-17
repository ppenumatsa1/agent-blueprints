# Technology stack

The selected standalone path is LangGraph in a Foundry hosted agent using
Responses 2.0 and Toolbox custom MCP with delegated user authorization.
Azure Container Apps Consumption hosts the web/API and Business boundary;
the candidate foundation provides Basic ACR, PostgreSQL Flexible Server 17
(B2s, 32 GiB), Application Insights and Log Analytics in East US 2.
The candidate model is GPT-4.1-mini GlobalStandard, subject to verified
regional availability and quota. Public endpoints require authentication,
authorization and TLS; no private endpoint is included.

The current infrastructure candidate is foundation-only. It is not evidence
that application packaging, database access, OBO, hosted publication,
telemetry or end-to-end behavior works.
