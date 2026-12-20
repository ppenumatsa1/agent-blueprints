# Isolated Azure foundation

This template defines only the foundation, not end-to-end application release
or current acceptance status. It creates
a dedicated resource group, Basic ACR, a Consumption Container Apps
environment, Entra-only PostgreSQL 17 (B2s, 32 GiB), a Foundry account and
project with the specified GlobalStandard model, and Azure Monitor resources.
It does not create application registrations, Container Apps, hosted agent,
Blueprint, Agent Identity, Toolbox, database runtime roles or application
images. Those dependencies must be implemented and verified before an
application rollout.

The project has separate recorded Azure application/hosted releases and live
observations. Use the [application runbook](../deployment/applications.md)
and [acceptance table](../docs/parity-matrix.md#acceptance-tracker) for that
evidence; do not infer deployment of the latest source from these declarations
or rerun this fresh-foundation template against the existing environment.

Run `az bicep build --file .\infra\main.bicep --stdout` from this project
directory to validate the template locally. Azure CLI uses the operator's
already authenticated account; do not log in on another person's behalf.

Before any cloud write, independently verify the subscription, tenant,
principal, region, absence of the dedicated group, resource names, model
version and quota, cost, administrator, firewall rules and the complete
subscription-scope what-if result. Keep parameter and evidence files private.
The deployment includes role assignments for ACR pulls, Foundry model access
and Foundry telemetry; review their principals and scopes. A successful build
or what-if is not deployment authorization or proof of service availability.
Do not use this template to reconcile an existing resource group.

The read-only `deployment\preview-foundation.ps1` accepts explicit subscription,
tenant, fresh resource group and private ARM JSON parameter file. It checks
the current account and requires every previewed change to be a create within
that group. Its resource-ID-only output does not review resource properties:
inspect the full parameter file and a full-payload preview separately before
an authorized deployment. It does not create resources.

PostgreSQL permits no clients until reviewed egress IP ranges are supplied.
Do not use the Azure-services-wide firewall exception as a substitute for
reviewed egress. Runtime identities need separately verified database
principals and least-privilege grants. Clients must use Entra tokens and
hostname-verifying TLS (`sslmode=verify-full` with a trusted CA). Container
Apps outbound IPs may change; verify the actual egress before granting access.
