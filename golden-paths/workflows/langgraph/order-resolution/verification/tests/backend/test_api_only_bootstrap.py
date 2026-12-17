import time
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch
from uuid import UUID, uuid4

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient

from app.composition import create_app
from app.config import HOSTED_SERVICE_APP_ROLE, Settings
from app.infrastructure.identity import EntraIdentity
from app.order_resolution.application import build_application
from app.order_resolution.persistence import OrderResolutionStore


class APIOnlyBootstrapTests(unittest.TestCase):
    def test_native_summaries_do_not_mount_or_initialize_legacy_tools(self):
        settings = Settings(
            str(UUID(int=1)),
            str(UUID(int=2)),
            "postgresql://fixture@localhost/fixture",
            host_mode="hosted",
            hosted_workflow_endpoint="https://synthetic.example/responses?api-version=fixture",
            hosted_conversation_endpoint="https://synthetic.example/conversations?api-version=fixture",
            hosted_workflow_scope="https://ai.azure.com/.default",
            api_managed_identity_client_id=str(UUID(int=3)),
            hosted_service_principal_id=str(UUID(int=4)),
            hosted_service_app_role=HOSTED_SERVICE_APP_ROLE,
            database_tls_mode="verify-full",
            database_tls_root_cert="system",
        )
        components = build_application()
        with (
            patch.dict(
                "os.environ",
                {
                    "ORDER_RESOLUTION_NATIVE_SUMMARIES_ENABLED": "true",
                    "ORDER_RESOLUTION_TOOL_MCP_ENABLED": "false",
                    "ORDER_RESOLUTION_HOSTED_TOOLS_ENABLED": "false",
                },
                clear=True,
            ),
            patch("app.order_resolution.order_mcp.create_order_mcp") as legacy_mount,
            patch(
                "app.order_resolution.order_mcp.validate_mcp_schema"
            ) as legacy_validate,
            patch("app.composition.create_lifespan") as lifespan,
        ):
            app = create_app(
                settings,
                components,
                store=Mock(spec=OrderResolutionStore),
                identity=Mock(),
                hosted_host=Mock(start=AsyncMock()),
            )
        client = TestClient(app)
        self.addCleanup(client.close)
        self.assertEqual(client.get("/api/order-tools/mcp").status_code, 404)
        self.assertIs(lifespan.call_args.args[1].initialize, components.initialize)
        legacy_mount.assert_not_called()
        legacy_validate.assert_not_called()

    def test_signed_requests_cannot_submit_decide_or_call_back(self):
        tenant, api, actor = (str(UUID(int=n)) for n in (1, 2, 3))
        settings = Settings(tenant, api, "postgresql://fixture@localhost/fixture")
        key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        identity = EntraIdentity(
            settings,
            SimpleNamespace(
                get_signing_key_from_jwt=lambda _: SimpleNamespace(key=key.public_key())
            ),
        )
        store = Mock(spec=OrderResolutionStore)
        now = int(time.time())
        claims = {
            "iss": f"https://login.microsoftonline.com/{tenant}/v2.0",
            "aud": api,
            "tid": tenant,
            "oid": actor,
            "sub": "fixture",
            "ver": "2.0",
            "iat": now,
            "nbf": now,
            "exp": now + 300,
        }

        def headers(extra):
            token = jwt.encode(
                {**claims, **extra}, key, algorithm="RS256", headers={"kid": "fixture"}
            )
            return {"Authorization": f"Bearer {token}"}

        with patch.dict(
            "os.environ",
            {"ORDER_RESOLUTION_NATIVE_BUSINESS_ENABLED": "false"},
            clear=True,
        ):
            client = TestClient(
                create_app(
                    settings, build_application(), store=store, identity=identity
                )
            )
            store.reset_mock()
            human = headers(
                {
                    "scp": "workflow.read workflow.write workflow.approve",
                    "roles": ["Workflow.Approver"],
                }
            )
            case_id = uuid4()
            submit = client.post(
                "/api/cases",
                headers={**human, "Idempotency-Key": "fixture"},
                json={"payload": {}},
            )
            decision = client.post(
                f"/api/cases/{case_id}/decision",
                headers=human,
                json={"decision": "approved"},
            )
            callback = client.post(
                f"/api/internal/hosted/v1/cases/{case_id}/workflow/thread",
                headers=headers({"roles": [HOSTED_SERVICE_APP_ROLE]}),
                json={
                    "platform_user_id": "fixture",
                    "platform_session_id": "fixture",
                    "platform_call_id": "fixture",
                    "conversation_id": "fixture",
                    "channel": "foundry-responses",
                },
            )
            self.assertEqual(submit.status_code, 503, submit.text)
            self.assertEqual(decision.status_code, 503, decision.text)
            self.assertEqual(callback.status_code, 401, callback.text)
            self.assertEqual(store.mock_calls, [])
            client.close()


if __name__ == "__main__":
    unittest.main()
