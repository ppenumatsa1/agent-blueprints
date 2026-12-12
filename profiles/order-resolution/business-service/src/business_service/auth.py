"""Native FastMCP signature verification plus strict delegated-resource claim checks."""

import logging
import time
from dataclasses import dataclass
from urllib.parse import urlsplit
from uuid import UUID

from fastmcp.server.auth import AccessToken
from fastmcp.server.auth.providers.jwt import JWTVerifier
from pydantic import AnyHttpUrl


class AuthenticationRequired(Exception):
    """Missing, invalid or expired delegated business identity."""


class AccessDenied(Exception):
    """Authenticated identity lacks scope, entitlement or case access."""

    def __init__(self, *, required_scope: str | None = None) -> None:
        super().__init__("Read not authorized.")
        self.required_scope = required_scope


@dataclass(frozen=True)
class AuthSettings:
    tenant_id: str
    audience: str
    allowed_client_ids: frozenset[str]
    resource_url: str

    def __post_init__(self) -> None:
        UUID(self.tenant_id)
        if not self.audience or not self.allowed_client_ids:
            raise ValueError("An exact business audience and client allowlist are required.")
        for client_id in self.allowed_client_ids:
            UUID(client_id)
        url = urlsplit(self.resource_url)
        if url.scheme != "https" or not url.netloc or url.query or url.fragment or url.username:
            raise ValueError("The configured external resource URL must be HTTPS.")

    @property
    def issuer(self) -> str:
        return f"https://login.microsoftonline.com/{self.tenant_id}/v2.0"

    @property
    def jwks_uri(self) -> str:
        return f"https://login.microsoftonline.com/{self.tenant_id}/discovery/v2.0/keys"


@dataclass(frozen=True)
class Principal:
    tenant_id: str
    subject: str  # Entra oid, matching the existing workflow case identities.
    client_id: str
    scopes: frozenset[str]
    roles: frozenset[str]
    expires_at: int


class BusinessTokenVerifier(JWTVerifier):
    def __init__(
        self,
        settings: AuthSettings,
        *,
        public_key: str | None = None,
    ) -> None:
        self.settings = settings
        super().__init__(
            public_key=public_key,
            jwks_uri=None if public_key else settings.jwks_uri,
            issuer=settings.issuer,
            audience=settings.audience,
            algorithm="RS256",
            base_url=AnyHttpUrl(settings.resource_url),
        )
        # Native rejection logging includes attacker-controlled claim values. Suppress it
        # on this verifier instance; neither bearer tokens nor claims are logged here.
        self.logger = logging.Logger("business-service.jwt.redacted")
        self.logger.addHandler(logging.NullHandler())
        self.logger.propagate = False

    async def verify_token(self, token: str) -> AccessToken | None:
        if not token or len(token) > 16_384:
            return None
        access = await super().verify_token(token)
        if access is None:
            return None
        try:
            self.principal(access)
        except AuthenticationRequired:
            return None
        return access

    def principal(self, access: AccessToken) -> Principal:
        """Only call with the AccessToken returned by native verification, never input JSON."""
        claims = access.claims
        try:
            tenant = claims["tid"]
            subject = claims["oid"]
            client = claims["azp"]
            scopes = claims["scp"]
            roles = claims.get("roles", [])
            now = time.time()
            if (
                claims["ver"] != "2.0"
                or claims["iss"] != self.settings.issuer
                or claims["aud"] != self.settings.audience
                or tenant != self.settings.tenant_id
                or not isinstance(subject, str)
                or str(UUID(subject)) != subject
                or client not in self.settings.allowed_client_ids
                or claims.get("idtyp", "user") != "user"
                or not isinstance(claims.get("sub"), str)
                or not 1 <= len(claims["sub"]) <= 256
                or not isinstance(scopes, str)
                or not scopes.split()
                or not isinstance(roles, list)
                or any(not isinstance(role, str) for role in roles)
                or any(type(claims.get(key)) is not int for key in ("exp", "nbf", "iat"))
                or not claims["nbf"] <= now < claims["exp"]
                or not claims["iat"] <= now
                or not claims["iat"] < claims["exp"]
            ):
                raise AuthenticationRequired
            if {"act", "actor", "actort", "agentid", "agent_id"}.intersection(claims):
                raise AuthenticationRequired
            actor_facets = claims.get("xms_act_fct", "")
            subject_facets = claims.get("xms_sub_fct", "")
            if not isinstance(actor_facets, str) or not isinstance(subject_facets, str):
                raise AuthenticationRequired
            # Native OBO retains the human oid and exact agent azp. Autonomous
            # agent subjects/accounts must not be accepted as delegated humans.
            if {"11", "13"}.intersection(subject_facets.split()):
                raise AuthenticationRequired
            return Principal(
                tenant_id=tenant,
                subject=subject,
                client_id=client,
                scopes=frozenset(scopes.split()),
                roles=frozenset(roles),
                expires_at=claims["exp"],
            )
        except (KeyError, TypeError, ValueError):
            raise AuthenticationRequired from None


async def authenticate_header(values: list[str], verifier: BusinessTokenVerifier) -> Principal:
    if len(values) != 1:
        raise AuthenticationRequired
    scheme, separator, token = values[0].partition(" ")
    if scheme.lower() != "bearer" or not separator or not token or any(c.isspace() for c in token):
        raise AuthenticationRequired
    access = await verifier.verify_token(token)
    if access is None:
        raise AuthenticationRequired
    return verifier.principal(access)
