from typing import Literal
from urllib.parse import urlsplit
from uuid import UUID

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class DatabaseSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=None, extra="ignore")

    database_url: str
    db_auth_mode: Literal["managed_identity", "local"] = "managed_identity"
    azure_client_id: str | None = None

    @field_validator("database_url")
    @classmethod
    def postgres_only(cls, value: str) -> str:
        if not value.startswith("postgresql+psycopg://"):
            raise ValueError("DATABASE_URL must use postgresql+psycopg")
        return value


class Settings(DatabaseSettings):
    entra_audience: str
    entra_admin_tenant_id: UUID
    entra_scope: str = "access_as_user"
    cors_origins: list[str] = []
    applicationinsights_connection_string: str | None = None

    @field_validator("cors_origins")
    @classmethod
    def explicit_origins(cls, origins: list[str]) -> list[str]:
        for origin in origins:
            parts = urlsplit(origin)
            if (
                parts.scheme not in {"http", "https"}
                or not parts.netloc
                or "*" in origin
                or parts.path
                or parts.query
                or parts.fragment
                or parts.username is not None
            ):
                raise ValueError("CORS_ORIGINS requires exact HTTP(S) origins without wildcards")
        return origins
