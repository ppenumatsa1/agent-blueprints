"""Install the accepted, version-checked privacy controls before SDK startup."""

import logging
import os
import threading
from urllib.parse import urlsplit

from azure.ai.agentserver.core import configure_observability
from azure.identity import AzureAuthorityHosts

from .azure_core_tracing import (
    assert_agentserver_startup_log_privacy_installed,
    assert_azure_core_tracing_privacy_installed,
    assert_foundry_storage_log_privacy_installed,
    install_agentserver_startup_log_privacy,
    install_azure_core_tracing_privacy,
    install_foundry_storage_log_privacy,
)
from .httpx_logging import assert_httpx_logging_privacy_installed, install_httpx_logging_privacy
from .httpx_tracing import HttpxPrivacyMeterProvider, HttpxPrivacyTracerProvider
from .identity_logging import (
    assert_identity_logging_privacy_installed,
    install_identity_logging_privacy,
)

_LOCK = threading.RLock()
_PRIVACY_ENV = {
    "ENABLE_SENSITIVE_DATA": "false",
    "ENABLE_MESSAGE_EVENTS": "false",
    "OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT": "false",
    "AZURE_TRACING_GEN_AI_INSTRUMENT_RESPONSES_API": "false",
    "OTEL_INSTRUMENTATION_HTTP_CAPTURE_HEADERS_CLIENT_REQUEST": "",
    "OTEL_INSTRUMENTATION_HTTP_CAPTURE_HEADERS_CLIENT_RESPONSE": "",
    "OTEL_INSTRUMENTATION_HTTP_CAPTURE_HEADERS_SERVER_REQUEST": "",
    "OTEL_INSTRUMENTATION_HTTP_CAPTURE_HEADERS_SERVER_RESPONSE": "",
}
_STANDARD_FIELDS = frozenset(logging.makeLogRecord({}).__dict__)
_SDK_LOGGERS = (
    "azure.ai.agentserver",
    "azure.ai.agentserver.core",
    "azure.ai.agentserver.core._experimental",
    "azure.ai.agentserver.core._tracing",
    "azure.ai.agentserver.core.storage._generated._utils.model_base",
    "azure.ai.agentserver.streaming",
    "azure.ai.agentserver.tasks",
    "azure.ai.agentserver.tasks.taskapi",
    "azure.ai.agentserver.responses.agentserver",
    "azure.ai.agentserver.responses.acceptance",
    "azure.ai.agentserver.responses.hosting._runtime_state",
    "azure.ai.agentserver.responses.streaming._event_stream",
)


class _SDKLogPrivacy(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        if not record.name.startswith("azure.ai.agentserver"):
            return True
        record.msg = "AgentServer diagnostic (details redacted)"
        record.args = ()
        record.exc_info = None
        record.exc_text = None
        record.stack_info = None
        for key in tuple(record.__dict__):
            if key not in _STANDARD_FIELDS:
                del record.__dict__[key]
        return True


_SDK_FILTER = _SDKLogPrivacy()


def install_logging_privacy() -> None:
    os.environ.update(_PRIVACY_ENV)
    install_agentserver_startup_log_privacy()
    install_foundry_storage_log_privacy()
    install_httpx_logging_privacy()
    install_identity_logging_privacy()
    for name in _SDK_LOGGERS:
        logger = logging.getLogger(name)
        if _SDK_FILTER in logger.filters:
            logger.removeFilter(_SDK_FILTER)
        logger.addFilter(_SDK_FILTER)
    handlers = list(logging.getLogger().handlers)
    for name in _SDK_LOGGERS:
        handlers.extend(logging.getLogger(name).handlers)
    if logging.lastResort is not None:
        handlers.append(logging.lastResort)
    for handler in handlers:
        if _SDK_FILTER not in handler.filters:
            handler.addFilter(_SDK_FILTER)


def _configured_hosts() -> tuple[str, ...]:
    hosts = {"169.254.169.254"}
    if not os.environ.get("AZURE_AUTHORITY_HOST"):
        hosts.add(AzureAuthorityHosts.AZURE_PUBLIC_CLOUD)
    for name in (
        "FOUNDRY_PROJECT_ENDPOINT", "IDENTITY_ENDPOINT", "MSI_ENDPOINT",
        "IMDS_ENDPOINT", "AZURE_AUTHORITY_HOST",
    ):
        value = os.environ.get(name)
        if not value:
            continue
        parsed = urlsplit(value)
        if (
            parsed.scheme not in ("http", "https")
            or not parsed.hostname
            or parsed.username is not None
            or parsed.password is not None
            or parsed.fragment
        ):
            raise ValueError(f"{name} must be a credential-free HTTP(S) endpoint.")
        hosts.add(parsed.hostname)
    return tuple(sorted(hosts))


def configure_privacy_observability(
    *, connection_string=None, log_level=None, enable_sensitive_data=False
) -> None:
    del enable_sensitive_data
    with _LOCK:
        install_logging_privacy()
        hosts = _configured_hosts()
        project = os.environ.get("FOUNDRY_PROJECT_ENDPOINT")
        httpx_provider = HttpxPrivacyTracerProvider(
            allowed_hosts=hosts, foundry_project_endpoint=project
        )
        configure_observability(
            connection_string=connection_string,
            log_level=log_level,
            enable_sensitive_data=False,
            instrumentation_options={
                "azure_sdk": {"enabled": True},
                "fastapi": {"enabled": False},
                "httpx": {
                    "enabled": True,
                    "meter_provider": HttpxPrivacyMeterProvider(),
                    "tracer_provider": httpx_provider,
                },
                "openai_agents": {"enabled": False},
                "urllib": {"enabled": False},
            },
        )
        install_azure_core_tracing_privacy(
            allowed_hosts=hosts, foundry_project_endpoint=project
        )
        assert_agentserver_startup_log_privacy_installed()
        assert_foundry_storage_log_privacy_installed()
        assert_identity_logging_privacy_installed()
        assert_httpx_logging_privacy_installed()
        assert_azure_core_tracing_privacy_installed()
        httpx_provider.assert_installed()
