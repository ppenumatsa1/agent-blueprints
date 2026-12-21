from dataclasses import dataclass
from typing import Any, Protocol
from uuid import UUID

import jwt
from jwt import PyJWKClient

from mini_ecommerce.config import Settings
from mini_ecommerce.errors import ApiError

CONSUMER_TENANT = UUID("9188040d-6c67-4c5b-b112-36a304b66dad")


@dataclass(frozen=True)
class Principal:
    tenant_id: UUID
    object_id: UUID
    is_admin: bool


class TokenVerifier(Protocol):
    def verify(self, token: str) -> Principal: ...


class EntraTokenVerifier:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.keys = PyJWKClient(
            "https://login.microsoftonline.com/common/discovery/v2.0/keys",
            cache_jwk_set=True,
            lifespan=3600,
            timeout=10,
        )

    def verify(self, token: str) -> Principal:
        try:
            untrusted = jwt.decode(token, options={"verify_signature": False})
            tenant = UUID(untrusted["tid"])
            if tenant == CONSUMER_TENANT:
                raise ValueError("Organizational accounts required")
            issuer = f"https://login.microsoftonline.com/{tenant}/v2.0"
            key = self.keys.get_signing_key_from_jwt(token)
            # Entra common JWKS keys can be issuer-scoped; enforce that binding too.
            key_issuer = key._jwk_data.get("issuer")
            if key_issuer is not None and key_issuer.replace("{tenantid}", str(tenant)) != issuer:
                raise ValueError("Signing key issuer mismatch")
            claims: dict[str, Any] = jwt.decode(
                token,
                key.key,
                algorithms=["RS256"],
                audience=self.settings.entra_audience,
                issuer=issuer,
                options={"require": ["exp", "nbf", "iat", "iss", "aud", "tid", "oid", "sub"]},
                leeway=30,
            )
            if claims["ver"] != "2.0" or UUID(claims["tid"]) != tenant:
                raise ValueError("Access token version or tenant mismatch")
            object_id = UUID(claims["oid"])
            scopes = claims.get("scp")
            if not isinstance(scopes, str) or self.settings.entra_scope not in scopes.split():
                raise ApiError(403, "insufficient_scope", "Delegated API access scope required")
            roles = claims.get("roles", [])
            is_admin = (
                tenant == self.settings.entra_admin_tenant_id
                and isinstance(roles, list)
                and "Admin" in roles
            )
            return Principal(tenant, object_id, is_admin)
        except jwt.PyJWKClientConnectionError as exc:
            raise ApiError(503, "identity_unavailable", "Identity key service unavailable") from exc
        except (jwt.PyJWTError, ValueError, KeyError, TypeError, AttributeError) as exc:
            raise ApiError(
                401, "invalid_token", "A valid organizational access token is required"
            ) from exc
