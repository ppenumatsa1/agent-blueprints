from typing import Any

from azure.identity import ManagedIdentityCredential
from sqlalchemy import Engine, create_engine, event
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

from mini_ecommerce.config import DatabaseSettings


def build_engine(settings: DatabaseSettings) -> Engine:
    url = make_url(settings.database_url)
    if settings.db_auth_mode == "managed_identity":
        if url.password is not None:
            raise ValueError("Managed identity database URLs must not contain passwords")
        query = dict(url.query)
        query.update(sslmode="verify-full", sslrootcert="system")
        url = url.set(query=query)
    engine = create_engine(
        url,
        pool_pre_ping=True,
        pool_size=5,
        max_overflow=5,
        pool_timeout=10,
        hide_parameters=True,
        connect_args={"connect_timeout": 10, "options": "-c statement_timeout=15000"},
    )
    if settings.db_auth_mode == "managed_identity":
        credential = ManagedIdentityCredential(client_id=settings.azure_client_id)

        @event.listens_for(engine, "do_connect")
        def provide_token(
            dialect: Any, connection_record: Any, args: Any, params: dict[str, Any]
        ) -> None:
            params["password"] = credential.get_token(
                "https://ossrdbms-aad.database.windows.net/.default"
            ).token

        @event.listens_for(engine, "engine_disposed")
        def close_credential(disposed: Engine) -> None:
            credential.close()

    return engine


def session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(engine, expire_on_commit=False)
