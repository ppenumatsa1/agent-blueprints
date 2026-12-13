from importlib import import_module
import os
from contextlib import asynccontextmanager
from dataclasses import replace
from typing import cast
from urllib.parse import parse_qs, urlsplit
from uuid import UUID

from fastapi import FastAPI
from psycopg import ProgrammingError
from psycopg.conninfo import conninfo_to_dict

from app.api.app import create_api_app
from app.api.routes.hosted_service import router as hosted_service_router
from app.api.routes.acceptance import router as acceptance_router
from app.api.routes.studio import capabilities_router, router as studio_router
from app.api.routes.isolated_tests import router as isolated_tests_router
from app.application import ApplicationComponents
from app.config import Settings
from app.domain.errors import HostedWorkflowError
from app.domain.models import StateRepository, WorkflowHost
from app.infrastructure.delegation import OnBehalfOf
from app.infrastructure.identity import EntraIdentity, IdentityProvider
from app.infrastructure.store import PostgresStore
from app.infrastructure.telemetry import Telemetry
from app.lifecycle import create_lifespan
from app.order_resolution.host import OrderResolutionWorkflowHost
from app.order_resolution.action import RecordOrderResolutionAction
from app.order_resolution.acceptance import AcceptanceFaults
from app.order_resolution.hosted_authority import PostgresHostedAuthorityBindings
from app.order_resolution.hosted_journal import PostgresOperationJournal
from app.order_resolution.persistence import OrderResolutionStore
from app.order_resolution.poc import poc_self_decision_enabled
from app.order_resolution.approval_policy import (
    OrderResolutionAccessPolicy,
    approval_mode,
)
from app.order_resolution.rules import OrderResolutionRules
from app.order_resolution.service import OrderResolutionService
from app.usecases.service import WorkflowService
from app.workflows.host import LocalWorkflowHost


def _native_business_app(settings: Settings):
    """Use the same API resource and database, with a distinct reader identity."""
    from business_service.app import create_app as create_business_app

    if (
        settings.database_auth_mode != "managed-identity"
        or settings.database_tls_mode != "verify-full"
        or settings.database_tls_root_cert != "system"
        or settings.database_password
    ):
        raise ValueError(
            "Native business reads require the existing MI verify-full/system database."
        )
    configured = os.environ.copy()
    try:
        writer = conninfo_to_dict(settings.database_url)
        reader = conninfo_to_dict(configured["BUSINESS_DATABASE_DSN"])
        reader_client_id = str(UUID(configured["BUSINESS_DATABASE_MI_CLIENT_ID"]))
    except (KeyError, ProgrammingError, ValueError):
        raise ValueError("Native business reads require a valid reader DSN and identity.") from None
    if (
        any(writer.get(key) != reader.get(key) for key in ("host", "dbname"))
        or writer.get("port", "5432") != reader.get("port", "5432")
        or not reader.get("user")
        or writer.get("user") == reader["user"]
        or reader_client_id == settings.database_managed_identity_client_id
    ):
        raise ValueError("Business reads require a separate identity on the same database.")
    configured["BUSINESS_DATABASE_MI_CLIENT_ID"] = reader_client_id
    bound = {
        "BUSINESS_TENANT_ID": settings.tenant_id,
        "BUSINESS_AUDIENCE": settings.api_client_id,
        "BUSINESS_ALLOWED_ORIGINS": ",".join(settings.cors_origins),
    }
    if any(key in configured and configured[key] != value for key, value in bound.items()):
        raise ValueError(
            "Native business configuration must match the cohosted API resource/database."
        )
    configured.update(bound)
    resource = urlsplit(configured.get("BUSINESS_RESOURCE_URL", ""))
    hosts = configured.get("BUSINESS_ALLOWED_HOSTS", "").split(",")
    clients = configured.get("BUSINESS_ALLOWED_CLIENT_IDS", "").split(",")
    if (
        resource.scheme != "https"
        or resource.path != "/api/business"
        or resource.query
        or resource.fragment
        or resource.username
        or not resource.hostname
        or resource.hostname not in hosts
        or any(not host or host != host.strip() or "*" in host for host in hosts)
        or any(not client or client != client.strip() for client in clients)
    ):
        raise ValueError(
            "Native business reads require an HTTPS /api/business URL and exact client/host lists."
        )
    return create_business_app(environ=configured)


def _build_hosted_workflow_host(
    settings: Settings,
    repository: OrderResolutionStore,
    delegation: OnBehalfOf,
) -> WorkflowHost:
    try:
        module = import_module("order_resolution_hosted.bridge")
        factory = getattr(module, "build_workflow_host")
    except (AttributeError, ImportError) as exc:
        raise HostedWorkflowError(
            "Hosted mode requires the integrated Agent A Responses workflow adapter "
            "from the canonical hosted-agent package."
        ) from exc
    host = factory(
        settings,
        repository,
        PostgresHostedAuthorityBindings(repository),
        PostgresOperationJournal(repository),
        delegation=delegation,
    )
    return cast(WorkflowHost, host)


def create_app(
    settings: Settings,
    components: ApplicationComponents,
    *,
    store: StateRepository | None = None,
    identity: IdentityProvider | None = None,
    hosted_host: WorkflowHost | None = None,
) -> FastAPI:
    order_resolution = isinstance(components.rules, OrderResolutionRules)
    poc_enabled = poc_self_decision_enabled()
    mode = approval_mode() if order_resolution else "assigned_reviewer"
    policy = OrderResolutionAccessPolicy(mode) if order_resolution else components.policy
    token_provider = None
    if poc_enabled:
        database = urlsplit(settings.database_url)
        if (
            type(components.rules) is not OrderResolutionRules
            or type(components.action) is not RecordOrderResolutionAction
            or store is not None
            or identity is not None
            or hosted_host is not None
            or settings.host_mode != "hosted"
            or settings.database_auth_mode != "managed-identity"
            or settings.database_tls_mode != "verify-full"
            or not settings.database_managed_identity_client_id
            or not (database.hostname or "").endswith(".postgres.database.azure.com")
            or set(parse_qs(database.query, keep_blank_values=True)) - {"sslmode", "sslrootcert"}
        ):
            raise ValueError("POC self-decisions require the hosted profile and verified MI TLS.")
        from app.order_resolution.poc import ManagedIdentityOnly

        token_provider = ManagedIdentityOnly(settings.database_managed_identity_client_id)
    repository = (
        store
        if store is not None
        else (
            OrderResolutionStore.from_settings(settings, token_provider=token_provider)
            if order_resolution
            else PostgresStore.from_settings(settings)
        )
    )
    identity_provider = identity if identity is not None else EntraIdentity(settings)
    telemetry = Telemetry(
        settings.telemetry_mode,
        settings.applicationinsights_connection_string,
        agent_version=settings.agent_version,
        deployment_revision=settings.deployment_revision,
    )
    delegation = OnBehalfOf(settings, telemetry=telemetry)
    try:
        if isinstance(repository, OrderResolutionStore):
            repository.approval_mode = mode
            repository.poc_enabled = poc_enabled
            repository.acceptance_faults = AcceptanceFaults(
                enabled=settings.acceptance_mode,
                deployment_revision=settings.deployment_revision,
            )
        action = (
            components.action.bind(repository)
            if order_resolution and isinstance(components.action, RecordOrderResolutionAction)
            else components.action
        )
        if settings.host_mode == "local":
            host_type = OrderResolutionWorkflowHost if order_resolution else LocalWorkflowHost
            workflow_host = host_type(
                repository,
                action,
                settings.checkpoint_root,
                components.workflow_factory,
                telemetry=telemetry,
            )
        else:
            if not isinstance(repository, OrderResolutionStore):
                raise HostedWorkflowError(
                    "Hosted mode requires the integrated Agent A Responses workflow adapter "
                    "and Order Resolution PostgreSQL persistence."
                )
            workflow_host = hosted_host or _build_hosted_workflow_host(
                settings, repository, delegation
            )
        if isinstance(repository, PostgresStore):
            repository.telemetry = telemetry
        if order_resolution:
            if not isinstance(repository, OrderResolutionStore):
                raise TypeError("The Order Resolution persistence adapter is required.")
            service = OrderResolutionService(
                repository,
                workflow_host,
                components.rules,
                policy,
                hosted_mode=settings.host_mode == "hosted",
            )
        else:
            service = WorkflowService(
                repository, workflow_host, components.rules, components.policy
            )
        mcp_app = None
        mcp_lifespan = None
        business_app = None
        if order_resolution:
            native_enabled = os.environ.get("ORDER_RESOLUTION_NATIVE_BUSINESS_ENABLED", "false")
            if native_enabled not in ("true", "false"):
                raise ValueError("Invalid native business configuration.")
            if native_enabled == "true":
                business_app = _native_business_app(settings)
            mcp_enabled = os.environ.get("ORDER_RESOLUTION_TOOL_MCP_ENABLED", "false")
            if mcp_enabled not in ("true", "false"):
                raise ValueError("Invalid Order Resolution MCP configuration.")
            hosted_tools = os.environ.get("ORDER_RESOLUTION_HOSTED_TOOLS_ENABLED", "false")
            if hosted_tools not in ("true", "false") or (
                hosted_tools == "true" and (mcp_enabled != "true" or settings.host_mode != "hosted")
            ):
                raise ValueError("Hosted tools require hosted mode and the MCP opt-in.")
            if mcp_enabled == "true":
                from app.order_resolution.order_mcp import (
                    create_order_mcp,
                    validate_mcp_schema,
                )

                from app.order_resolution.hosted_tools import (
                    HostedToolRepository,
                    enabled,
                )

                mcp_app, mcp_lifespan = create_order_mcp(
                    service,
                    identity_provider,
                    hosted_repository=HostedToolRepository(repository) if enabled() else None,
                )
                initialize = components.initialize

                def initialize_with_mcp(store):
                    initialize(store)
                    validate_mcp_schema(store)

                components = replace(components, initialize=initialize_with_mcp)
        lifespan = create_lifespan(
            repository,
            components,
            workflow_host,
            telemetry,
            close_store=store is None,
            recover_workflows=settings.host_mode == "local",
        )
        if mcp_lifespan is not None:
            from app.order_resolution.order_mcp import with_mcp_lifespan

            lifespan = with_mcp_lifespan(lifespan, mcp_lifespan)
        if business_app is not None:
            parent_lifespan = lifespan

            @asynccontextmanager
            async def native_business_lifespan(app):
                async with parent_lifespan(app):
                    async with business_app.router.lifespan_context(business_app):
                        yield

            lifespan = native_business_lifespan
        api = create_api_app(
            settings,
            service,
            identity_provider,
            delegation,
            lifespan,
            telemetry,
            additional_routers=(hosted_service_router, acceptance_router),
            public_routers=(
                (studio_router, capabilities_router, isolated_tests_router)
                if order_resolution
                else ()
            ),
        )
        if mcp_app is not None:
            api.mount("/api/order-tools", mcp_app)
        if business_app is not None:
            from starlette.routing import Route

            # RFC 9728 metadata is rooted at the origin, not under the business mount.
            # Dispatch to the same native app/provider so metadata is not reimplemented.
            api.router.routes.append(
                Route(
                    "/.well-known/oauth-protected-resource/api/business/mcp",
                    endpoint=business_app,
                    methods=["GET"],
                )
            )
            api.mount("/api/business", business_app)
        return api
    except BaseException:
        telemetry.shutdown()
        raise
