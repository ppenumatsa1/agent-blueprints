import time
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch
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
