"""Verify hosted API composition without opening Azure or PostgreSQL connections."""

import os
from pathlib import Path

from business_service.app import create_app as create_business_app
from order_resolution_hosted import bridge, client, credentials

from app.composition import create_app
from app.config import Settings
from app.order_resolution.application import build_application
from app.order_resolution.persistence import OrderResolutionStore


package_root = Path(bridge.__file__).resolve().parent
for module in (client, credentials):
    if Path(module.__file__).resolve().parent != package_root:
        raise RuntimeError(
            "Generated API bridge dependencies did not resolve from one image package."
        )

settings = Settings(
    tenant_id="10000000-0000-4000-8000-000000000001",
    api_client_id="20000000-0000-4000-8000-000000000002",
    database_url=(
        "postgresql://runtime@database.postgres.database.azure.com/app"
        "?sslmode=verify-full&sslrootcert=system"
    ),
    checkpoint_root=None,
    host_mode="hosted",
    hosted_workflow_endpoint=(
        "https://project.services.ai.azure.com/api/projects/project/"
        "openai/responses?api-version=2025-11-15-preview"
    ),
    hosted_conversation_endpoint=(
        "https://project.services.ai.azure.com/api/projects/project/"
        "openai/conversations?api-version=2025-11-15-preview"
    ),
    hosted_workflow_scope="https://ai.azure.com/.default",
    api_managed_identity_client_id="30000000-0000-4000-8000-000000000003",
    hosted_service_principal_id="40000000-0000-4000-8000-000000000004",
    hosted_service_app_role="Hosted.Workflow.Invoke",
    database_auth_mode="managed-identity",
    database_managed_identity_client_id="30000000-0000-4000-8000-000000000003",
    database_tls_mode="verify-full",
    database_tls_root_cert="system",
)
store = object.__new__(OrderResolutionStore)
application = create_app(
    settings,
    build_application(),
    store=store,
    identity=object(),
)
host = application.state.service.host
if type(host).__module__ != "order_resolution_hosted.bridge":
    raise RuntimeError("Hosted API composition did not select the generated Responses bridge.")

print(f"{type(host).__module__}:{type(host).__name__}")

os.environ.update(
    ORDER_RESOLUTION_NATIVE_BUSINESS_ENABLED="true",
    BUSINESS_RESOURCE_URL="https://synthetic.example.invalid/api/business",
    BUSINESS_ALLOWED_HOSTS="synthetic.example.invalid",
    BUSINESS_ALLOWED_CLIENT_IDS="70000000-0000-4000-8000-000000000007",
    BUSINESS_DATABASE_DSN=(
        "postgresql://reader@database.postgres.database.azure.com/app"
        "?sslmode=verify-full&sslrootcert=system"
    ),
    BUSINESS_DATABASE_MI_CLIENT_ID="80000000-0000-4000-8000-000000000008",
)
native = create_app(
    settings,
    build_application(),
    store=store,
    identity=object(),
)
paths = {getattr(route, "path", "") for route in native.routes}
assert "/api/business" in paths
assert "/.well-known/oauth-protected-resource/api/business/mcp" in paths
assert callable(create_business_app)
print("business_service.app:create_app mounted in existing API process; no live I/O")
