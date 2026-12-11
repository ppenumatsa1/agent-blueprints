"""HTTP projection adapter; all business authorization lives in BusinessAPI."""

import logging
from urllib.parse import urlsplit, urlunsplit

import anyio
from pydantic import ValidationError
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Route

from business_service.auth import (
    AccessDenied,
    AuthenticationRequired,
    BusinessTokenVerifier,
    authenticate_header,
)
from business_service.business_api import BusinessAPI
from business_service.contracts import ReadRequest

logger = logging.getLogger(__name__)


def create_routes(api: BusinessAPI, verifier: BusinessTokenVerifier) -> list[Route]:
    async def read(request: Request) -> Response:
        resource = urlsplit(verifier.settings.resource_url)
        metadata_url = urlunsplit(
            (
                resource.scheme,
                resource.netloc,
                "/.well-known/oauth-protected-resource" + resource.path.rstrip("/") + "/mcp",
                "",
                "",
            )
        )
        challenge = 'Bearer resource_metadata="' + metadata_url + '"'
        try:
            principal = await authenticate_header(
                request.headers.getlist("authorization"), verifier
            )
            try:
                target = ReadRequest.model_validate(
                    {
                        "case_id": request.path_params["case_id"],
                        "order_id": request.path_params["order_id"],
                        "run_id": request.query_params.get("run_id"),
                    }
                )
            except ValidationError:
                return JSONResponse({"detail": "Invalid read target."}, status_code=422)
            operation = (
                api.get_payment_summary
                if request.url.path.endswith("/payment-summary")
                else api.get_order_summary
            )
            result = await anyio.to_thread.run_sync(operation, principal, target)
            return JSONResponse(result.model_dump(), headers={"Cache-Control": "no-store"})
        except AuthenticationRequired:
            return JSONResponse(
                {"detail": "Authentication required."},
                status_code=401,
                headers={"WWW-Authenticate": challenge, "Cache-Control": "no-store"},
            )
        except AccessDenied as exc:
            headers = {"Cache-Control": "no-store"}
            if exc.required_scope:
                headers["WWW-Authenticate"] = (
                    challenge + f', error="insufficient_scope", scope="{exc.required_scope}"'
                )
            return JSONResponse(
                {"detail": "Read not authorized."}, status_code=403, headers=headers
            )
        except Exception as exc:
            logger.error("business_read_failed", extra={"error_type": type(exc).__name__})
            return JSONResponse({"detail": "Business read unavailable."}, status_code=503)

    return [
        Route("/cases/{case_id}/orders/{order_id}/summary", read, methods=["GET"]),
        Route("/cases/{case_id}/orders/{order_id}/payment-summary", read, methods=["GET"]),
    ]
