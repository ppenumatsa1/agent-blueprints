from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.domain.errors import (
    AccessDenied,
    ActionError,
    AuthenticationFailed,
    AuthenticationUnavailable,
    CheckpointError,
    Conflict,
    HistoryScanLimitExceeded,
    HostedAccessDenied,
    HostedAuthenticationFailed,
    HostedExecutionFailed,
    HostedOperationPreviouslyRejected,
    HostedOutcomeUnknown,
    HostedWorkflowError,
    InvalidInput,
    NotFound,
    ToolReadUnavailable,
)


def install_exception_handlers(app: FastAPI) -> None:
    def register_hosted(error_type: type[Exception], code: str, detail: str) -> None:
        async def handler(_: Request, __: Exception) -> JSONResponse:
            return JSONResponse(status_code=503, content={"code": code, "detail": detail})

        app.add_exception_handler(error_type, handler)

    def register(
        error_type: type[Exception],
        status_code: int,
        detail: str,
        headers: dict[str, str] | None = None,
    ) -> None:
        async def handler(_: Request, __: Exception) -> JSONResponse:
            return JSONResponse(
                status_code=status_code, content={"detail": detail}, headers=headers
            )

        app.add_exception_handler(error_type, handler)

    register(AuthenticationFailed, 401, "Authentication failed.", {"WWW-Authenticate": "Bearer"})
    register(AuthenticationUnavailable, 503, "Authentication is temporarily unavailable.")
    register(AccessDenied, 403, "Access denied.")
    register(NotFound, 404, "Record not found.")
    register(Conflict, 409, "The request conflicts with the current record.")
    register(CheckpointError, 503, "Workflow recovery is unavailable.")
    register_hosted(
        HostedAuthenticationFailed,
        "hosted_authentication_failed",
        "The hosted service could not authenticate.",
    )
    register_hosted(
        HostedAccessDenied, "hosted_access_denied", "The hosted service denied the request."
    )
    register_hosted(
        HostedExecutionFailed, "hosted_execution_failed", "The hosted workflow reported a failure."
    )
    register_hosted(
        HostedOutcomeUnknown, "hosted_outcome_unknown", "The hosted workflow outcome is unknown."
    )
    register_hosted(
        HostedOperationPreviouslyRejected,
        "hosted_previously_rejected",
        "The hosted request was previously rejected and was not re-sent.",
    )
    register(HostedWorkflowError, 503, "Hosted workflow execution is unavailable.")
    register(ToolReadUnavailable, 503, "Requested summary is unavailable.")
    register(HistoryScanLimitExceeded, 503, "Workflow history scan budget exceeded.")
    register(ActionError, 503, "The configured action failed.")
    register(InvalidInput, 422, "Invalid request.")
    register(RequestValidationError, 422, "Invalid request.")
