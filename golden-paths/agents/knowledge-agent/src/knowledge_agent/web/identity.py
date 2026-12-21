from __future__ import annotations

import time
from typing import cast
from uuid import UUID

import msal
from azure.core.credentials import AccessToken
from azure.identity import ManagedIdentityCredential
from django.conf import settings
from django.http import HttpRequest


class SignInRequired(Exception):
    pass


class DownstreamConsentRequired(SignInRequired):
    pass


def client(request: HttpRequest) -> msal.ConfidentialClientApplication:
    cache = msal.SerializableTokenCache()
    if serialized := request.session.get("token_cache"):
        cache.deserialize(serialized)
    return msal.ConfidentialClientApplication(
        settings.ENTRA_CLIENT_ID,
        authority=f"https://login.microsoftonline.com/{settings.ENTRA_TENANT_ID}",
        client_credential={"client_assertion": managed_identity_assertion},
        token_cache=cache,
        enable_pii_log=False,
        timeout=30,
    )


def managed_identity_assertion() -> str:
    with ManagedIdentityCredential(
        client_id=settings.MANAGED_IDENTITY_CLIENT_ID,
        connection_timeout=10,
        read_timeout=10,
        retry_total=0,
    ) as credential:
        assertion = credential.get_token("api://AzureADTokenExchange/.default").token
        if not isinstance(assertion, str) or not assertion:
            raise SignInRequired("Managed identity assertion unavailable.")
        return assertion


def persist_cache(request: HttpRequest, app: msal.ConfidentialClientApplication) -> None:
    request.session["token_cache"] = app.token_cache.serialize()


def principal(claims: dict[str, object]) -> str:
    if claims.get("tid") != settings.ENTRA_TENANT_ID:
        raise SignInRequired("Wrong tenant.")
    try:
        oid = str(UUID(str(claims["oid"])))
    except (KeyError, ValueError):
        raise SignInRequired("Missing target-tenant object identity.") from None
    return f"{settings.ENTRA_TENANT_ID}:{oid}"


def token(request: HttpRequest, scopes: list[str]) -> AccessToken:
    if not request.user.is_authenticated:
        raise SignInRequired("Sign in first.")
    app = client(request)
    accounts = app.get_accounts()
    expected = request.session.get("home_account_id")
    if not isinstance(expected, str) or not expected:
        raise SignInRequired("No account bound to this session.")
    account = next((item for item in accounts if item.get("home_account_id") == expected), None)
    if account is None:
        raise SignInRequired("No account bound to this session.")
    actor = principal({"tid": account.get("realm"), "oid": account.get("local_account_id")})
    if actor != request.user.get_username():
        raise SignInRequired("Delegated account does not match the signed-in user.")
    acquired_at = int(time.time())
    result = app.acquire_token_silent(scopes, account=account)
    persist_cache(request, app)
    if not isinstance(result, dict) or not isinstance(result.get("access_token"), str):
        raise SignInRequired("Delegated authorization required; sign in with the required consent.")
    lifetime = result.get("expires_in")
    if isinstance(lifetime, bool) or not isinstance(lifetime, (int, str)):
        raise SignInRequired("Delegated token lifetime missing.")
    try:
        expires_in = int(lifetime)
    except ValueError:
        raise SignInRequired("Delegated token lifetime invalid.") from None
    expires_on = acquired_at + expires_in
    if expires_on <= time.time() + 30:
        raise SignInRequired("Delegated token expired.")
    return AccessToken(cast(str, result["access_token"]), expires_on)


class DelegatedCredential:
    """Only an already authenticated user's AI token; never an app-identity fallback."""

    def __init__(self, request: HttpRequest) -> None:
        self.request = request

    def get_token(self, *scopes: str, **kwargs: object) -> AccessToken:
        if set(scopes) != set(settings.AI_SCOPES):
            raise SignInRequired("Unexpected credential audience.")
        return token(self.request, settings.AI_SCOPES)
