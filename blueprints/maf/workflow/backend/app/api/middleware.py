import logging
import re
from time import time_ns
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from opentelemetry.trace import SpanKind, Status, StatusCode
from starlette.routing import Route

from app.infrastructure.telemetry import Telemetry

logger = logging.getLogger("blueprint.api")
_POLL_ROUTES = frozenset({"/api/cases", "/api/cases/{case_id}", "/api/cases/{case_id}/activity"})
_BROWSER_ROUTES = frozenset({"/api/cases", "/api/cases/{case_id}/decision"})


def install_request_middleware(app: FastAPI, telemetry: Telemetry | None = None) -> None:
    @app.middleware("http")
    async def safe_errors(request: Request, call_next):
        request_id = str(uuid4())
        response_traceparent = None
        if telemetry is None or request.url.path == "/healthz":
            try:
                response = await call_next(request)
            except Exception as exc:
                logger.error("Request %s failed (%s).", request_id, type(exc).__name__)
                response = JSONResponse(
                    status_code=500, content={"detail": "Internal server error."}
                )
        else:
            prepare_ms = request.headers.get("X-Workflow-Browser-Prepare-Ms", "")
            received_at = (
                time_ns()
                if request.method == "POST"
                and request.headers.get("Sec-Fetch-Site") == "same-origin"
                and re.fullmatch(r"[0-9]{1,5}", prepare_ms)
                and int(prepare_ms) <= 30_000
                else None
            )
            with telemetry.request_scope(request_id):
                with telemetry.operation(
                    "http.request",
                    kind=SpanKind.SERVER,
                    parent=telemetry.parent_from_headers(request.headers),
                ) as span:
                    span.set_attribute("http.request.method", request.method)
                    failed = False
                    try:
                        response = await call_next(request)
                    except Exception as exc:
                        failed = True
                        logger.error("Request %s failed (%s).", request_id, type(exc).__name__)
                        span.fail(exc)
                        response = JSONResponse(
                            status_code=500, content={"detail": "Internal server error."}
                        )
                    telemetry.bind_case(request.path_params.get("case_id"))
                    case_id = telemetry.correlation_fields().get("case_id")
                    if case_id is not None:
                        span.set_attribute("blueprint.case.id", case_id)
                    span.set_attribute("http.response.status_code", response.status_code)
                    route = request.scope.get("route")
                    route_path = route.path if isinstance(route, Route) else None
                    if route_path is not None:
                        span.set_http_route(route_path)
                    if (
                        received_at is not None
                        and route_path in _BROWSER_ROUTES
                        and getattr(request.state, "authenticated_user", False)
                        and 200 <= response.status_code < 300
                    ):
                        telemetry.record_browser_preparation(received_at, int(prepare_ms))
                    span.quiet_success = request.method == "GET" and route_path in _POLL_ROUTES
                    if response.status_code >= 500 and not failed:
                        span.set_status(Status(StatusCode.ERROR))
                    response_traceparent = span.traceparent()
        response.headers["X-Correlation-ID"] = request_id
        if response_traceparent is not None:
            response.headers["traceparent"] = response_traceparent
        return response
