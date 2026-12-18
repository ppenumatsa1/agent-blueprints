from __future__ import annotations

import logging
from collections.abc import Callable
from pathlib import Path

from azure.core.exceptions import AzureError
from django.conf import settings
from django.contrib.auth import get_user_model, login, logout
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_http_methods, require_POST
from openai import OpenAIError

from knowledge_agent.preflight import ReadFailure
from knowledge_agent.web.diagnostics import NativeDiagnostic, new_correlation, record_unverified
from knowledge_agent.web.history import conversation_history
from knowledge_agent.web.identity import (
    DownstreamConsentRequired,
    SignInRequired,
    client,
    persist_cache,
    principal,
)
from knowledge_agent.web.services import answer, documents, read_agent
from knowledge_agent.web.tracing import native_read_trace

logger = logging.getLogger(__name__)


class SecurityHeaders:
    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        response = self.get_response(request)
        response["Content-Security-Policy"] = (
            "default-src 'none'; script-src 'self'; style-src 'self'; "
            "img-src 'self'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
        )
        response["Referrer-Policy"] = "same-origin"
        response["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        response["Cache-Control"] = "no-store"
        return response


@never_cache
@require_GET
def sign_in(request: HttpRequest) -> HttpResponse:
    app = client(request)
    flow = app.initiate_auth_code_flow(
        settings.AI_SCOPES,
        redirect_uri=settings.ENTRA_REDIRECT_URI,
    )
    request.session["auth_flow"] = flow
    request.session["auth_purpose"] = "sign_in"
    persist_cache(request, app)
    return redirect(flow["auth_uri"])


@never_cache
@require_GET
def source_access(request: HttpRequest) -> HttpResponse:
    if not request.user.is_authenticated:
        return HttpResponse("Sign-in required.", status=401)
    app = client(request)
    flow = app.initiate_auth_code_flow(
        settings.GRAPH_SCOPES,
        redirect_uri=settings.ENTRA_REDIRECT_URI,
    )
    request.session["auth_flow"] = flow
    request.session["auth_purpose"] = "source_access"
    persist_cache(request, app)
    return redirect(flow["auth_uri"])


@never_cache
@require_GET
def callback(request: HttpRequest) -> HttpResponse:
    app = client(request)
    flow = request.session.pop("auth_flow", None)
    purpose = request.session.pop("auth_purpose", None)
    if flow is None or purpose not in {"sign_in", "source_access"}:
        return HttpResponse("Sign-in state missing. Start sign-in again.", status=400)
    try:
        result = app.acquire_token_by_auth_code_flow(flow, request.GET.dict())
        claims = result.get("id_token_claims")
        if not isinstance(claims, dict):
            raise SignInRequired("Sign-in or required consent was not completed.")
        actor = principal(claims)
        account = next(
            (
                item
                for item in app.get_accounts()
                if item.get("local_account_id") == str(claims["oid"])
                and item.get("realm") == settings.ENTRA_TENANT_ID
            ),
            None,
        )
        if account is None:
            raise SignInRequired("Target account not found in delegated cache.")
        if purpose == "source_access" and (
            not request.user.is_authenticated
            or request.user.get_username() != actor
            or request.session.get("home_account_id") != account.get("home_account_id")
            or not isinstance(result.get("access_token"), str)
        ):
            raise SignInRequired("Source authorization must use the signed-in account.")
    except (ValueError, SignInRequired):
        return HttpResponse("Sign-in failed. No source or conversation access granted.", status=401)
    if purpose == "source_access":
        persist_cache(request, app)
        return redirect("/")
    # A new login must not inherit another actor's conversation or cached credentials.
    request.session.flush()
    user, _ = get_user_model().objects.get_or_create(username=actor)
    if not user.is_active:
        return HttpResponse("Application access denied.", status=403)
    login(request, user, backend="django.contrib.auth.backends.ModelBackend")
    request.session["home_account_id"] = account["home_account_id"]
    account_label = claims.get("preferred_username")
    if not isinstance(account_label, str) or not account_label.strip():
        account_label = account.get("username")
    if not isinstance(account_label, str) or not account_label.strip():
        account_label = actor
    display_name = claims.get("name")
    request.session["identity_account"] = account_label.strip()
    request.session["identity_name"] = (
        display_name.strip() if isinstance(display_name, str) and display_name.strip() else ""
    )
    persist_cache(request, app)
    return redirect("/")


@require_POST
def sign_out(request: HttpRequest) -> HttpResponse:
    logout(request)
    return redirect("/")


@never_cache
@require_http_methods(["GET", "POST"])
def home(request: HttpRequest) -> HttpResponse:
    if not request.user.is_authenticated:
        if request.method == "POST":
            return HttpResponse("Sign-in required.", status=401)
        return render(request, "home.html", {})
    context: dict[str, object] = {}
    status = 200
    correlation: str | None = None

    def render_home(body: dict[str, object], response_status: int) -> HttpResponse:
        if correlation:
            body["diagnostic_correlation"] = correlation
        response = render(request, "home.html", body, status=response_status)
        if correlation:
            response["X-Knowledge-Diagnostic"] = correlation
        return response

    try:
        if request.method == "POST":
            if request.POST.get("action") == "reset":
                if set(request.POST) - {"csrfmiddlewaretoken", "action"}:
                    return HttpResponse("Unexpected request fields.", status=400)
                request.session.pop("agent_conversation_id", None)
            else:
                question = request.POST.get("question", "").strip()
                if not question or len(question) > 4000:
                    return HttpResponse("A question of 1-4000 characters is required.", status=400)
                # Conversation identifiers and actor claims are never accepted from the browser.
                if set(request.POST) - {"csrfmiddlewaretoken", "question"}:
                    return HttpResponse("Unexpected request fields.", status=400)
                if settings.MCP_DIAGNOSTIC_ENABLED:
                    correlation = new_correlation()
                diagnostic = NativeDiagnostic() if correlation else None
                try:
                    context["answer"] = answer(request, question, diagnostic)
                except (ReadFailure, AzureError, OpenAIError) as error:
                    # Record the failure class, never prompts, tokens or service error bodies.
                    code = error.code if isinstance(error, ReadFailure) else None
                    category = (
                        code
                        if code
                        in {
                            "NativeGroundingTooLarge",
                            "InvalidNativeGrounding",
                            "UnsupportedNativeGrounding",
                            "UnsuccessfulNativeToolCall",
                            "IncompleteAgentResponse",
                        }
                        else "unclassified"
                    )
                    logger.warning(
                        "Native agent unavailable (%s; category=%s).",
                        type(error).__name__,
                        category,
                    )
                    context["error"] = (
                        "The agent is unavailable. No fallback or automatic retry was used."
                    )
                    status = 503
                finally:
                    if correlation:
                        record_unverified(correlation, diagnostic)
        try:
            context["documents"] = documents(request)
        except (ReadFailure, AzureError, OpenAIError) as error:
            logger.warning("Document listing unavailable (%s).", type(error).__name__)
            context.setdefault(
                "error", "Document listing is unavailable. No automatic retry was used."
            )
            return render_home(context, 503)
    except DownstreamConsentRequired:
        return render_home(
            {
                "error": (
                    "The agent requires downstream consent, which this application "
                    "cannot complete yet."
                )
            },
            401,
        )
    except SignInRequired:
        return render_home(
            {
                "error": "Source authorization or sign-in required. No answer is available.",
                "authorization_required": True,
            },
            401,
        )
    return render_home(context, status)


@never_cache
@require_GET
def history(request: HttpRequest) -> HttpResponse:
    if not request.user.is_authenticated:
        return HttpResponse("Sign-in required.", status=401)
    if request.GET:
        return HttpResponse("Unexpected request fields.", status=400)
    try:
        messages = conversation_history(request)
    except SignInRequired:
        return render(
            request,
            "home.html",
            {
                "error": "Source authorization or sign-in required. No history is available.",
                "authorization_required": True,
            },
            status=401,
        )
    except (ReadFailure, AzureError, OpenAIError) as error:
        logger.warning("Conversation history unavailable (%s).", type(error).__name__)
        return render(
            request,
            "home.html",
            {"error": "Conversation history is unavailable. No automatic retry was used."},
            status=503,
        )
    return render(request, "home.html", {"history": messages})


@require_GET
def health(request: HttpRequest) -> HttpResponse:
    return HttpResponse(status=204)


@never_cache
@require_GET
def native_read_probe(request: HttpRequest) -> HttpResponse:
    if not settings.NATIVE_READ_PROBE_ENABLED or not settings.TELEMETRY_ENABLED:
        return HttpResponse(status=404)
    if not request.user.is_authenticated:
        return HttpResponse("Sign-in required.", status=401)
    if request.GET:
        return HttpResponse("Unexpected request fields.", status=400)
    try:
        with native_read_trace() as observation:
            read_agent(request, response_hook=observation.observe_response)
    except SignInRequired:
        return HttpResponse("Sign-in required.", status=401)
    except (ReadFailure, AzureError, OpenAIError) as error:
        logger.warning("Native agent read unavailable (%s).", type(error).__name__)
        return HttpResponse("Native agent read unavailable.", status=503)
    return HttpResponse("Native agent read completed.", content_type="text/plain")


@require_GET
def asset(request: HttpRequest, name: str) -> HttpResponse:
    directory = Path(__file__).parent / "assets"
    selected = {
        "theme.js": (directory / "theme.js", "text/javascript"),
        "app.css": (directory / "app.css", "text/css"),
    }.get(name)
    if selected is None:
        return HttpResponse(status=404)
    path, content_type = selected
    return HttpResponse(path.read_bytes(), content_type=content_type)
