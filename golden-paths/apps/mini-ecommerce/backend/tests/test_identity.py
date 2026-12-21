import json
import logging
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import jwt
import pytest
from conftest import TestTokens
from fastapi.testclient import TestClient
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker
from test_checkout import BASE, add, pay, product

from mini_ecommerce.auth import CONSUMER_TENANT, EntraTokenVerifier
from mini_ecommerce.errors import ApiError
from mini_ecommerce.models import InventoryAdjustment, Product, User


def test_missing_invalid_and_wrong_audience_tokens_do_not_onboard(
    client: TestClient, tokens: TestTokens, sessions: sessionmaker[Session]
) -> None:
    headers = [
        {},
        {"Authorization": "Bearer not-a-token"},
        tokens.headers(aud="different-api"),
        tokens.headers(iss="https://invalid.example"),
        tokens.headers(exp=datetime.now(UTC) - timedelta(minutes=5)),
        tokens.headers(oid="not-an-object-id"),
        tokens.headers(ver="1.0"),
        tokens.headers(tid="not-a-tenant"),
        tokens.headers(tid=str(CONSUMER_TENANT)),
    ]
    for header in headers:
        response = client.get(f"{BASE}/me", headers=header)
        assert response.status_code == 401
        assert response.headers["WWW-Authenticate"] == "Bearer"
    with sessions() as db:
        assert db.scalar(select(func.count()).select_from(User)) == 0


def test_signature_validation_is_not_bypassed(
    verifier: EntraTokenVerifier, settings: object, tokens: TestTokens
) -> None:
    header, payload, _ = tokens.token().split(".")
    unsigned = f"{header}.{payload}.invalid-signature"
    with pytest.raises(ApiError) as failure:
        verifier.verify(unsigned)
    assert failure.value.status == 401


@pytest.mark.parametrize("scope", ["", "other_scope", None])
def test_delegated_scope_required(
    client: TestClient, tokens: TestTokens, scope: str | None
) -> None:
    response = client.get(f"{BASE}/me", headers=tokens.headers(scp=scope))
    assert response.status_code == 403


def test_admin_is_signed_role_not_body_or_customer_claim(
    client: TestClient, tokens: TestTokens, sessions: sessionmaker[Session]
) -> None:
    item = product(client, tokens)
    assert client.get(f"{BASE}/me", headers=tokens.headers()).json()["roles"] == ["Customer"]
    assert client.get(f"{BASE}/admin/orders", headers=tokens.headers()).status_code == 403
    response = client.patch(
        f"{BASE}/admin/products/{item['id']}/inventory",
        headers={**tokens.headers(), "X-Role": "Admin"},
        json={"quantity": 0, "reason": "Not permitted"},
    )
    assert response.status_code == 403
    foreign_tenant = uuid4()
    foreign_admin = tokens.headers(
        "admin",
        tid=str(foreign_tenant),
        iss=f"https://login.microsoftonline.com/{foreign_tenant}/v2.0",
    )
    assert client.get(f"{BASE}/admin/orders", headers=foreign_admin).status_code == 403
    with sessions() as db:
        assert (
            db.scalar(select(Product.stock_qty).where(Product.sku == item["sku"]))
            == item["stock_qty"]
        )
        assert db.scalar(select(func.count()).select_from(InventoryAdjustment)) == 0


def test_trusted_admin_adjustment_is_audited_and_affects_catalog(
    client: TestClient, tokens: TestTokens, sessions: sessionmaker[Session]
) -> None:
    item = product(client, tokens)
    assert client.get(f"{BASE}/me", headers=tokens.headers("admin")).json()["roles"] == [
        "Customer",
        "Admin",
    ]
    response = client.patch(
        f"{BASE}/admin/products/{item['id']}/inventory",
        headers=tokens.headers("admin"),
        json={"quantity": 42, "reason": "Synthetic restock"},
    )
    assert response.status_code == 200
    assert response.json()["stock_qty"] == 42
    assert (
        client.get(f"{BASE}/products/{item['id']}", headers=tokens.headers()).json()["stock_qty"]
        == 42
    )
    with sessions() as db:
        audit = db.scalars(select(InventoryAdjustment)).one()
        actor = db.get(User, audit.actor_id)
        assert actor.object_id == tokens.admin
        assert audit.reason == "Synthetic restock"


def test_ownership_isolation_including_same_object_in_another_tenant(
    client: TestClient, tokens: TestTokens
) -> None:
    item = product(client, tokens)
    add(client, tokens, item["id"])
    accepted = pay(client, tokens).json()
    foreign_tenant = uuid4()
    actors = [
        tokens.headers("bob"),
        tokens.headers(
            tid=str(foreign_tenant),
            iss=f"https://login.microsoftonline.com/{foreign_tenant}/v2.0",
        ),
    ]
    for actor in actors:
        assert client.get(f"{BASE}/orders/{accepted['order_id']}", headers=actor).status_code == 404
        assert client.get(f"{BASE}/orders", headers=actor).json() == []
        assert client.get(f"{BASE}/notifications", headers=actor).json() == []
        assert client.get(f"{BASE}/cart", headers=actor).json()["items"] == []
    assert (
        client.get(
            f"{BASE}/admin/orders/{accepted['order_id']}", headers=tokens.headers("admin")
        ).status_code
        == 200
    )
    assert len(client.get(f"{BASE}/orders", headers=tokens.headers()).json()) == 1


def test_jwks_outage_is_visible_and_not_invalid_credentials(
    verifier: EntraTokenVerifier, tokens: TestTokens, monkeypatch: pytest.MonkeyPatch
) -> None:
    def unavailable(token: str) -> None:
        raise jwt.PyJWKClientConnectionError("Synthetic outage")

    monkeypatch.setattr(verifier.keys, "get_signing_key_from_jwt", unavailable)
    with pytest.raises(ApiError) as failure:
        verifier.verify(tokens.token())
    assert failure.value.status == 503


def test_key_issuer_is_bound_to_validated_token_tenant(
    verifier: EntraTokenVerifier, tokens: TestTokens, monkeypatch: pytest.MonkeyPatch
) -> None:
    key = jwt.PyJWK.from_dict(
        {
            **json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(tokens.private_key.public_key())),
            "issuer": f"https://login.microsoftonline.com/{uuid4()}/v2.0",
        }
    )
    monkeypatch.setattr(verifier.keys, "get_signing_key_from_jwt", lambda token: key)
    with pytest.raises(ApiError) as failure:
        verifier.verify(tokens.token())
    assert failure.value.status == 401


def test_correlation_and_privacy_safe_application_logs(
    client: TestClient, tokens: TestTokens, caplog: pytest.LogCaptureFixture
) -> None:
    correlation_id = str(uuid4())
    token = tokens.token()
    with caplog.at_level(logging.INFO, logger="mini_ecommerce"):
        response = client.get(
            f"{BASE}/cart",
            headers={"Authorization": f"Bearer {token}", "X-Correlation-ID": correlation_id},
        )
    assert response.headers["X-Correlation-ID"] == correlation_id
    events = [
        json.loads(record.message) for record in caplog.records if record.name == "mini_ecommerce"
    ]
    assert events[-1]["correlation_id"] == correlation_id
    assert token not in caplog.text
    assert str(tokens.alice) not in caplog.text
    assert str(tokens.tenant) not in caplog.text


def test_catalog_requires_token_but_returns_static_public_image_paths(
    client: TestClient, tokens: TestTokens
) -> None:
    assert client.get(f"{BASE}/products").status_code == 401
    products = client.get(f"{BASE}/products", headers=tokens.headers()).json()
    assert [item["image_url"] for item in products] == [
        f"/products/demo-{number:03d}.svg" for number in range(1, 21)
    ]
    detail = client.get(f"{BASE}/products/{products[0]['id']}", headers=tokens.headers()).json()
    assert detail["image_url"] == "/products/demo-001.svg"
    assert client.get(f"{BASE}/products/{products[0]['id']}/image").status_code == 404


@pytest.mark.parametrize(
    "filename",
    ["", "../demo-001.svg", "demo/001.svg", "https://x.test/a.svg", "demo.png", "DEMO.svg"],
)
def test_database_rejects_non_static_svg_image_filenames(
    sessions: sessionmaker[Session], filename: str
) -> None:
    with pytest.raises(IntegrityError), sessions.begin() as db:
        db.execute(update(Product).where(Product.sku == "DEMO-001").values(image_filename=filename))
    with sessions() as db:
        stored = db.scalar(select(Product.image_filename).where(Product.sku == "DEMO-001"))
        assert stored == "demo-001.svg"
