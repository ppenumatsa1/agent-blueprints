import json
import os
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import uuid4

import jwt
import pytest
from alembic import command
from alembic.config import Config
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

from mini_ecommerce.api import create_app
from mini_ecommerce.auth import EntraTokenVerifier
from mini_ecommerce.config import Settings
from mini_ecommerce.db import build_engine, session_factory
from mini_ecommerce.models import Base
from mini_ecommerce.seed import seed_products


@pytest.fixture(scope="session")
def settings() -> Settings:
    url = os.environ.get("TEST_DATABASE_URL")
    if not url or not (make_url(url).database or "").endswith("_test"):
        raise RuntimeError("Set TEST_DATABASE_URL to an isolated PostgreSQL database ending _test")
    return Settings(
        database_url=url,
        db_auth_mode="local",
        entra_audience="mini-ecommerce-local-tests",
        entra_admin_tenant_id=uuid4(),
    )


@pytest.fixture(scope="session")
def engine(settings: Settings) -> Iterator[Engine]:
    engine = build_engine(settings)
    config = Config()
    config.set_main_option(
        "script_location",
        str(Path(__file__).parents[1] / "src" / "mini_ecommerce" / "migrations"),
    )
    with engine.begin() as connection:
        config.attributes["connection"] = connection
        command.upgrade(config, "head")
        command.upgrade(config, "head")
    yield engine
    engine.dispose()


@pytest.fixture
def sessions(engine: Engine) -> sessionmaker[Session]:
    sessions = session_factory(engine)
    with sessions.begin() as db:
        for table in reversed(Base.metadata.sorted_tables):
            db.execute(table.delete())
        seed_products(db)
    return sessions


class TestTokens:
    __test__ = False

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        self.tenant = settings.entra_admin_tenant_id
        self.alice = uuid4()
        self.bob = uuid4()
        self.admin = uuid4()
        self.jwk = jwt.PyJWK.from_dict(
            {
                **json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(self.private_key.public_key())),
                "kid": "isolated-test-key",
                "issuer": "https://login.microsoftonline.com/{tenantid}/v2.0",
            }
        )

    def token(self, person: str = "alice", **changes: Any) -> str:
        now = datetime.now(UTC)
        claims = {
            "tid": str(self.tenant),
            "oid": str(getattr(self, person)),
            "sub": "isolated-test-subject",
            "iss": f"https://login.microsoftonline.com/{self.tenant}/v2.0",
            "aud": self.settings.entra_audience,
            "exp": now + timedelta(minutes=5),
            "nbf": now - timedelta(seconds=1),
            "iat": now,
            "ver": "2.0",
            "scp": "access_as_user",
            "roles": ["Admin"] if person == "admin" else [],
            **changes,
        }
        return jwt.encode(
            claims, self.private_key, algorithm="RS256", headers={"kid": "isolated-test-key"}
        )

    def headers(self, person: str = "alice", **changes: Any) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.token(person, **changes)}"}


@pytest.fixture
def tokens(settings: Settings) -> TestTokens:
    return TestTokens(settings)


@pytest.fixture
def verifier(
    settings: Settings, tokens: TestTokens, monkeypatch: pytest.MonkeyPatch
) -> EntraTokenVerifier:
    verifier = EntraTokenVerifier(settings)
    monkeypatch.setattr(verifier.keys, "get_signing_key_from_jwt", lambda token: tokens.jwk)
    return verifier


@pytest.fixture
def client(
    settings: Settings,
    engine: Engine,
    sessions: sessionmaker[Session],
    verifier: EntraTokenVerifier,
) -> Iterator[TestClient]:
    with TestClient(create_app(settings, verifier=verifier, engine=engine)) as client:
        yield client
