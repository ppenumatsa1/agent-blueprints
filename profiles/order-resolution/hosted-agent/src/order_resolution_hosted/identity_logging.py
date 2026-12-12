"""Narrow Azure Identity 1.27 managed-identity logging privacy candidate.

Install before credentials are created or used. Filters run on the listed
originating loggers, including before handlers added later. Recheck after logging
reconfiguration. This does not cover other credential paths, other loggers, or
exceptions subsequently logged by callers. It does not configure logging or tracing.
Only reviewed successful managed-identity token messages are suppressed; unknown
formats, credential selection, retries and authentication failures remain visible.
Repeated exact environment/managed-identity configuration messages retain their
first bounded diagnostic per source and configuration; warnings are never deduplicated.
"""

import logging
import threading
from importlib.metadata import PackageNotFoundError, version
from uuid import UUID

from azure.core.exceptions import (
    ClientAuthenticationError,
    ServiceRequestError,
    ServiceResponseError,
)
from azure.identity import CredentialUnavailableError
from opentelemetry.trace import get_current_span

_LOGGERS = (
    "azure.identity._credentials.chained",
    "azure.identity._credentials.default",
    "azure.identity._credentials.environment",
    "azure.identity._credentials.managed_identity",
    "azure.identity._internal.decorators",
    "azure.identity._internal.get_token_mixin",
    "azure.identity._internal.managed_identity_client",
    "azure.identity._internal.msal_managed_identity_client",
    "azure.identity.aio._credentials.chained",
    "azure.identity.aio._credentials.default",
    "azure.identity.aio._credentials.environment",
    "azure.identity.aio._credentials.managed_identity",
    "azure.identity.aio._internal.decorators",
    "azure.identity.aio._internal.get_token_mixin",
)
_STANDARD_FIELDS = frozenset(logging.makeLogRecord({}).__dict__)
_CORRELATION_FIELDS = frozenset(
    {"otelTraceID", "otelSpanID", "otelTraceSampled", "otelServiceName"}
)
_EXCEPTION_TYPES = (
    CredentialUnavailableError,
    ClientAuthenticationError,
    ServiceRequestError,
    ServiceResponseError,
)
_TOKEN_CREDENTIALS = frozenset(
    {
        "ManagedIdentityCredential",
        "AppServiceCredential",
        "AzureArcCredential",
        "AzureMLCredential",
        "CloudShellCredential",
        "ImdsCredential",
        "ServiceFabricCredential",
        "TokenExchangeCredential",
    }
)
_TOKEN_METHODS = frozenset({"get_token", "get_token_info"})
_IDENTITY_CHOICES = frozenset(
    {
        "Service Fabric managed identity",
        "App Service managed identity",
        "Azure Arc managed identity",
        "Azure ML managed identity",
        "Cloud Shell managed identity",
        "workload identity",
        "IMDS",
    }
)


def _configuration_message(record: logging.LogRecord) -> str | None:
    if (
        record.levelno != logging.INFO
        or record.exc_info
        or record.exc_text
        or record.stack_info
        or record.args
        or type(record.msg) is not str
    ):
        return None
    if record.name.endswith("._credentials.environment"):
        return "environment.absent" if record.msg == "No environment configuration found." else None
    if not record.name.endswith("._credentials.managed_identity"):
        return None
    prefix = "ManagedIdentityCredential will use "
    if not record.msg.startswith(prefix):
        return None
    choice, separator, client_id = record.msg[len(prefix) :].partition(" with client_id: ")
    if choice not in _IDENTITY_CHOICES:
        return None
    if separator:
        try:
            if len(client_id) != 36:
                return None
            UUID(client_id)
        except ValueError:
            return None
    return choice


def _successful_token_message(record: logging.LogRecord) -> bool:
    if (
        record.name not in _LOGGERS
        or record.levelno not in (logging.DEBUG, logging.INFO)
        or record.exc_info
        or record.exc_text
        or record.stack_info
        or not isinstance(record.args, tuple)
    ):
        return False
    if record.name.endswith(("._credentials.default", "._credentials.chained")):
        return (
            record.msg == "%s acquired a token from %s"
            and len(record.args) == 2
            and record.args[0] in ("DefaultAzureCredential", "ChainedTokenCredential")
            and record.args[1] == "ManagedIdentityCredential"
        )
    if record.name.endswith("._internal.decorators"):
        return (
            record.msg == "%s succeeded"
            and len(record.args) == 1
            and type(record.args[0]) is str
            and record.args[0]
            in {
                "ManagedIdentityCredential.get_token",
                "ManagedIdentityCredential.get_token_info",
            }
        )
    if (
        not record.name.endswith(
            ("._internal.get_token_mixin", "._internal.msal_managed_identity_client")
        )
        or record.msg != "%s.%s succeeded"
        or len(record.args) != 2
    ):
        return False
    credential, method = record.args
    return (
        type(credential) is str
        and credential in _TOKEN_CREDENTIALS
        and type(method) is str
        and method in _TOKEN_METHODS
    )


def _safe_exception(record: logging.LogRecord) -> tuple[str, int | None] | None:
    exception = None
    if isinstance(record.exc_info, tuple) and len(record.exc_info) == 3:
        exception = record.exc_info[1]
    if exception is None and isinstance(record.args, tuple):
        exception = next(
            (arg for arg in reversed(record.args) if isinstance(arg, BaseException)), None
        )
    if exception is None:
        return None

    name = next(
        (kind.__name__ for kind in _EXCEPTION_TYPES if isinstance(exception, kind)),
        "Exception",
    )
    status = None
    if isinstance(exception, ClientAuthenticationError):
        code = getattr(exception.response, "status_code", None)
        if type(code) is int and 100 <= code <= 599:
            status = code
    return name, status


def _sanitize_correlation(record: logging.LogRecord) -> None:
    context = get_current_span().get_span_context()
    for field, expected, fallback in (
        ("otelTraceID", f"{context.trace_id:032x}" if context.is_valid else "0", "0"),
        ("otelSpanID", f"{context.span_id:016x}" if context.is_valid else "0", "0"),
        (
            "otelTraceSampled",
            bool(context.trace_flags.sampled) if context.is_valid else False,
            False,
        ),
    ):
        if field in record.__dict__:
            value = record.__dict__[field]
            record.__dict__[field] = (
                expected if type(value) is type(expected) and value == expected else fallback
            )
    if "otelServiceName" in record.__dict__:
        record.otelServiceName = ""


class _IdentityPrivacyFilter(logging.Filter):
    def __init__(self) -> None:
        super().__init__()
        self._seen_configuration: set[tuple[str, str]] = set()
        self._configuration_lock = threading.Lock()

    def filter(self, record: logging.LogRecord) -> bool:
        if _successful_token_message(record):
            return False
        configuration = _configuration_message(record) if record.name in _LOGGERS else None
        # A supplied client ID may denote a different configuration. Do not retain it
        # or use the redacted configuration alone to decide whether to drop the log.
        if configuration is not None and " with client_id: " not in record.msg:
            key = (record.name, configuration)
            with self._configuration_lock:
                if key in self._seen_configuration:
                    return False
                self._seen_configuration.add(key)
        diagnostic = _safe_exception(record)
        message = "Azure Identity diagnostic (details redacted)"
        if configuration is not None:
            message = f"Azure Identity configuration; kind={configuration}"
        if diagnostic:
            name, status = diagnostic
            message += f"; exception={name}"
            if status is not None:
                message += f"; status={status}"
        record.msg = message
        record.args = ()
        record.exc_info = None
        record.exc_text = None
        record.stack_info = None
        _sanitize_correlation(record)
        for field in set(record.__dict__) - _STANDARD_FIELDS - _CORRELATION_FIELDS:
            del record.__dict__[field]
        return True


_FILTER = _IdentityPrivacyFilter()
_INSTALL_LOCK = threading.Lock()


def _assert_supported_version() -> None:
    try:
        identity_version = version("azure-identity")
    except PackageNotFoundError as exc:
        raise RuntimeError(
            "Azure Identity logging privacy requires azure-identity 1.27.0."
        ) from exc
    if identity_version != "1.27.0":
        raise RuntimeError("Azure Identity logging privacy requires azure-identity 1.27.0.")


def assert_identity_logging_privacy_installed() -> None:
    """Detect unsupported SDK versions and removed source filters."""
    _assert_supported_version()
    if any(_FILTER not in logging.getLogger(name).filters for name in _LOGGERS):
        raise RuntimeError(
            "Azure Identity logging privacy is not installed on every source logger."
        )


def install_identity_logging_privacy() -> None:
    """Install idempotently on the known managed-identity source loggers."""
    with _INSTALL_LOCK:
        _assert_supported_version()
        for name in _LOGGERS:
            logging.getLogger(name).addFilter(_FILTER)
        assert_identity_logging_privacy_installed()
