"""Privacy-safe logging for HTTPX's own ``httpx`` logger.

Successful HTTPX request INFO logs and HTTP Core DEBUG logs are suppressed;
unexpected statuses, unknown formats, warnings and errors remain filtered and
correlated. Explicitly stricter logger levels are respected. This does not protect
other loggers or application logs that report HTTPX exceptions themselves.
The service-name log field is blanked because its value is not constrained.
"""

import logging
import threading

import httpx
from opentelemetry.trace import get_current_span

_REQUEST_FORMAT = 'HTTP Request: %s %s "%s %d %s"'
_METHODS = frozenset({"GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "TRACE"})
_HTTP_VERSIONS = frozenset({"HTTP/1.0", "HTTP/1.1", "HTTP/2", "HTTP/3"})
_STANDARD_FIELDS = frozenset(logging.makeLogRecord({}).__dict__)
_CORRELATION_FIELDS = frozenset(
    {"otelTraceID", "otelSpanID", "otelTraceSampled", "otelServiceName"}
)
_EXCEPTION_TYPES = (
    httpx.HTTPStatusError,
    httpx.ConnectTimeout,
    httpx.ReadTimeout,
    httpx.WriteTimeout,
    httpx.PoolTimeout,
    httpx.ConnectError,
    httpx.ReadError,
    httpx.WriteError,
    httpx.NetworkError,
    httpx.TimeoutException,
    httpx.RequestError,
    httpx.HTTPError,
)


def _status(value: object) -> str:
    return str(value) if type(value) is int and 100 <= value <= 599 else "unknown"


def _sanitize_correlation(record: logging.LogRecord) -> None:
    if not (_CORRELATION_FIELDS & record.__dict__.keys()):
        return
    context = get_current_span().get_span_context()
    trace_id = f"{context.trace_id:032x}" if context.is_valid else "0"
    span_id = f"{context.span_id:016x}" if context.is_valid else "0"
    sampled = bool(context.trace_flags.sampled) if context.is_valid else False
    for field, expected, fallback in (
        ("otelTraceID", trace_id, "0"),
        ("otelSpanID", span_id, "0"),
        ("otelTraceSampled", sampled, False),
    ):
        if field in record.__dict__:
            value = record.__dict__[field]
            record.__dict__[field] = (
                expected if type(value) is type(expected) and value == expected else fallback
            )
    if "otelServiceName" in record.__dict__:
        record.otelServiceName = ""


class _HttpxPrivacyFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        message = "HTTPX diagnostic (details redacted)"
        if (
            record.msg == _REQUEST_FORMAT
            and isinstance(record.args, tuple)
            and len(record.args) == 5
        ):
            method, _, version, status, _ = record.args
            if (
                record.levelno == logging.INFO
                and not record.exc_info
                and not record.exc_text
                and type(status) is int
                and 200 <= status <= 299
                and type(method) is str
                and method in _METHODS
                and type(version) is str
                and version in _HTTP_VERSIONS
            ):
                return False
            method = method if type(method) is str and method in _METHODS else "OTHER"
            version = (
                version if type(version) is str and version in _HTTP_VERSIONS else "HTTP/unknown"
            )
            message = f'HTTP Request: {method} [redacted] "{version} {_status(status)}"'

        if record.exc_info and isinstance(record.exc_info, tuple):
            exception = record.exc_info[1]
            exception_name = next(
                (kind.__name__ for kind in _EXCEPTION_TYPES if isinstance(exception, kind)),
                "Exception",
            )
            message += f"; exception={exception_name}"
            if isinstance(exception, httpx.HTTPStatusError):
                message += f"; status={_status(exception.response.status_code)}"

        record.msg = message
        record.args = ()
        record.exc_info = None
        record.exc_text = None
        record.stack_info = None
        _sanitize_correlation(record)
        for field in set(record.__dict__) - _STANDARD_FIELDS - _CORRELATION_FIELDS:
            del record.__dict__[field]
        return True


_FILTER = _HttpxPrivacyFilter()
_INSTALL_LOCK = threading.Lock()


def assert_httpx_logging_privacy_installed() -> None:
    logger = logging.getLogger("httpx")
    if (
        _FILTER not in logger.filters
        or logger.level < logging.INFO
        or logging.getLogger("httpcore").level < logging.INFO
    ):
        raise RuntimeError("HTTPX logging privacy is not installed.")


def install_httpx_logging_privacy() -> None:
    """Install the idempotent filter before HTTPX requests or logging begin."""
    with _INSTALL_LOCK:
        logger = logging.getLogger("httpx")
        logger.addFilter(_FILTER)
        if logger.level < logging.INFO:
            logger.setLevel(logging.INFO)
        core_logger = logging.getLogger("httpcore")
        if core_logger.level < logging.INFO:
            core_logger.setLevel(logging.INFO)
        assert_httpx_logging_privacy_installed()
