import logging
import json
import os
import subprocess
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from azure.core.exceptions import ClientAuthenticationError
from order_resolution_hosted.identity_logging import (
    _LOGGERS,
    _IdentityPrivacyFilter,
    assert_identity_logging_privacy_installed,
    install_identity_logging_privacy,
)


class _Capture(logging.Handler):
    def __init__(self):
        super().__init__()
        self.records = []
        self.rendered = []

    def emit(self, record):
        self.records.append(record)
        self.rendered.append(self.format(record))


class IdentityLoggingPrivacyTests(unittest.TestCase):
    def test_exact_repeated_configuration_and_managed_token_chain_noise(self):
        privacy_filter = _IdentityPrivacyFilter()
        for name, message in (
            ("azure.identity._credentials.environment", "No environment configuration found."),
            ("azure.identity.aio._credentials.environment", "No environment configuration found."),
            (
                "azure.identity._credentials.managed_identity",
                "ManagedIdentityCredential will use App Service managed identity",
            ),
        ):
            for expected in (True, False, False):
                record = logging.LogRecord(name, logging.INFO, __file__, 1, message, (), None)
                self.assertEqual(privacy_filter.filter(record), expected)
            warning = logging.LogRecord(name, logging.WARNING, __file__, 1, message, (), None)
            self.assertTrue(privacy_filter.filter(warning))
        for client_id in (
            "4e4329ec-a063-472e-9018-325f26dc049a",
            "4e4329ec-a063-472e-9018-325f26dc049b",
        ):
            record = logging.LogRecord(
                "azure.identity._credentials.managed_identity",
                logging.INFO,
                __file__,
                1,
                f"ManagedIdentityCredential will use App Service managed identity with client_id: {client_id}",
                (),
                None,
            )
            self.assertTrue(privacy_filter.filter(record))
            self.assertNotIn(client_id, str(record.__dict__))
        for name in (
            "azure.identity._credentials.default",
            "azure.identity.aio._credentials.chained",
        ):
            record = logging.LogRecord(
                name,
                logging.INFO,
                __file__,
                1,
                "%s acquired a token from %s",
                ("DefaultAzureCredential", "ManagedIdentityCredential"),
                None,
            )
            self.assertFalse(privacy_filter.filter(record))
            unknown = logging.LogRecord(
                name,
                logging.INFO,
                __file__,
                1,
                "%s acquired a token from %s",
                ("DefaultAzureCredential", "unknown-canary"),
                None,
            )
            self.assertTrue(privacy_filter.filter(unknown))
            self.assertNotIn("canary", str(unknown.__dict__))
        for message in (
            "No environment configuration found. changed-canary",
            "ManagedIdentityCredential will use unknown-canary",
        ):
            record = logging.LogRecord(
                "azure.identity._credentials.environment",
                logging.INFO,
                __file__,
                1,
                message,
                (),
                None,
            )
            self.assertTrue(privacy_filter.filter(record))
            self.assertNotIn("canary", str(record.__dict__))

    def test_real_managed_identity_success_noise_reduction_keeps_auth_failure(self):
        from azure.core.credentials import AccessToken
        from azure.identity import ManagedIdentityCredential

        logger = logging.getLogger("azure.identity._internal.decorators")
        original_filters = {name: logging.getLogger(name).filters[:] for name in _LOGGERS}
        original_level, original_propagate = logger.level, logger.propagate
        for name, filters in original_filters.items():
            self.addCleanup(logging.getLogger(name).filters.__setitem__, slice(None), filters)
        self.addCleanup(logger.setLevel, original_level)
        self.addCleanup(setattr, logger, "propagate", original_propagate)
        capture = _Capture()
        logger.addHandler(capture)
        self.addCleanup(logger.removeHandler, capture)
        logger.setLevel(logging.INFO)
        logger.propagate = False
        credential = ManagedIdentityCredential.__new__(ManagedIdentityCredential)
        token = AccessToken("private-token-canary", 4102444800)
        credential._credential = SimpleNamespace(get_token=lambda *a, **k: token)
        for _ in range(2):
            self.assertIs(credential.get_token("https://scope-canary/.default"), token)
        self.assertEqual(len(capture.records), 2)
        capture.records.clear()
        capture.rendered.clear()

        install_identity_logging_privacy()
        for _ in range(3):
            self.assertIs(credential.get_token("https://scope-canary/.default"), token)
        self.assertEqual(capture.records, [])
        error = ClientAuthenticationError("private-error-canary")
        error.response = SimpleNamespace(status_code=401)

        def fail(*args, **kwargs):
            raise error

        credential._credential = SimpleNamespace(get_token=fail)
        with self.assertRaises(ClientAuthenticationError) as caught:
            credential.get_token("https://scope-canary/.default")
        self.assertIs(caught.exception, error)
        self.assertEqual(len(capture.records), 1)
        self.assertEqual(capture.records[0].levelno, logging.WARNING)
        self.assertIn("exception=ClientAuthenticationError; status=401", capture.rendered[0])
        self.assertNotIn("canary", str(capture.records[0].__dict__))

    def test_only_reviewed_managed_identity_success_messages_are_suppressed(self):
        privacy_filter = _IdentityPrivacyFilter()
        for name in (
            "azure.identity._internal.get_token_mixin",
            "azure.identity.aio._internal.get_token_mixin",
            "azure.identity._internal.msal_managed_identity_client",
        ):
            for level in (logging.INFO, logging.DEBUG):
                record = logging.LogRecord(
                    name,
                    level,
                    __file__,
                    1,
                    "%s.%s succeeded",
                    ("ImdsCredential", "get_token_info"),
                    None,
                )
                self.assertFalse(privacy_filter.filter(record))
        for name in (
            "azure.identity._internal.decorators",
            "azure.identity.aio._internal.decorators",
        ):
            record = logging.LogRecord(
                name,
                logging.INFO,
                __file__,
                1,
                "%s succeeded",
                ("ManagedIdentityCredential.get_token",),
                None,
            )
            self.assertFalse(privacy_filter.filter(record))

    def test_success_shaped_warnings_failures_and_unknown_formats_are_preserved(self):
        privacy_filter = _IdentityPrivacyFilter()
        for level, template, args, exception in (
            (logging.WARNING, "%s.%s succeeded", ("ImdsCredential", "get_token"), None),
            (logging.INFO, "%s.%s succeeded", ("private-canary", "get_token"), None),
            (logging.INFO, "%s.%s succeeded", ("ImdsCredential", "private-canary"), None),
            (logging.INFO, "new format %s", ("private-canary",), None),
            (logging.INFO, "%s failed: %s", ("ImdsCredential", "private-canary"), None),
            (
                logging.INFO,
                "%s.%s succeeded",
                ("ImdsCredential", "get_token"),
                (ClientAuthenticationError, ClientAuthenticationError("private-canary"), None),
            ),
        ):
            record = logging.LogRecord(
                "azure.identity._internal.get_token_mixin",
                level,
                __file__,
                1,
                template,
                args,
                exception,
            )
            self.assertTrue(privacy_filter.filter(record))
            self.assertNotIn("private-canary", str(record.__dict__))
            self.assertEqual(record.levelno, level)
            self.assertIsNone(record.exc_info)

    def test_version_guard_and_reconfiguration_check(self):
        originals = {name: logging.getLogger(name).filters[:] for name in _LOGGERS}
        for name, filters in originals.items():
            self.addCleanup(logging.getLogger(name).filters.__setitem__, slice(None), filters)
        with patch("order_resolution_hosted.identity_logging.version", return_value="1.28.0"):
            with self.assertRaises(RuntimeError):
                install_identity_logging_privacy()
        self.assertEqual({name: logging.getLogger(name).filters[:] for name in _LOGGERS}, originals)
        install_identity_logging_privacy()
        assert_identity_logging_privacy_installed()
        logging.getLogger(_LOGGERS[0]).filters.clear()
        with self.assertRaises(RuntimeError):
            assert_identity_logging_privacy_installed()

    def test_late_handlers_keep_safe_status_severity_and_correlation(self):
        from opentelemetry.instrumentation.logging import LoggingInstrumentor
        from opentelemetry.instrumentation.logging.handler import LoggingHandler
        from opentelemetry.sdk._logs import LoggerProvider
        from opentelemetry.sdk._logs.export import (
            InMemoryLogRecordExporter,
            SimpleLogRecordProcessor,
        )
        from opentelemetry.sdk.trace import TracerProvider

        logger = logging.getLogger("azure.identity.aio._internal.get_token_mixin")
        original_filters = {name: logging.getLogger(name).filters[:] for name in _LOGGERS}
        original_level, original_propagate = logger.level, logger.propagate
        for name, filters in original_filters.items():
            self.addCleanup(logging.getLogger(name).filters.__setitem__, slice(None), filters)
        self.addCleanup(logger.setLevel, original_level)
        self.addCleanup(setattr, logger, "propagate", original_propagate)
        logger.setLevel(logging.INFO)
        logger.propagate = False

        install_identity_logging_privacy()
        count = len(logger.filters)
        install_identity_logging_privacy()
        self.assertEqual(len(logger.filters), count)

        provider = TracerProvider()
        instrumentor = LoggingInstrumentor()
        instrumentor.instrument(
            tracer_provider=provider,
            inject_trace_context=True,
            enable_log_auto_instrumentation=False,
        )
        self.addCleanup(provider.shutdown)
        self.addCleanup(instrumentor.uninstrument)
        exporter = InMemoryLogRecordExporter()
        log_provider = LoggerProvider()
        log_provider.add_log_record_processor(SimpleLogRecordProcessor(exporter))
        capture = _Capture()
        capture.setFormatter(logging.Formatter("%(otelTraceID)s %(otelSpanID)s %(message)s"))
        handler = LoggingHandler(logger_provider=log_provider)
        logger.addHandler(capture)
        logger.addHandler(handler)
        self.addCleanup(logger.removeHandler, capture)
        self.addCleanup(logger.removeHandler, handler)
        self.addCleanup(log_provider.shutdown)

        error = ClientAuthenticationError("path-canary?query-canary")
        error.response = SimpleNamespace(status_code=403)
        with provider.get_tracer("test").start_as_current_span("request") as span:
            context = span.get_span_context()
            try:
                raise error
            except ClientAuthenticationError:
                logger.exception(
                    "failure %s",
                    "path-canary?query-canary",
                    extra={"private": "query-canary"},
                    stack_info=True,
                )
            logger.warning("%s failed: %s", "credential", error)

        self.assertEqual(
            [record.levelno for record in capture.records], [logging.ERROR, logging.WARNING]
        )
        for record, rendered in zip(capture.records, capture.rendered):
            self.assertIn("exception=ClientAuthenticationError; status=403", rendered)
            self.assertNotIn("canary", f"{rendered} {record.__dict__}")
            self.assertIsNone(record.exc_info)
            self.assertIsNone(record.exc_text)
            self.assertIsNone(record.stack_info)
            self.assertEqual(record.otelTraceID, f"{context.trace_id:032x}")
            self.assertEqual(record.otelSpanID, f"{context.span_id:016x}")
        for exported in exporter.get_finished_logs():
            self.assertEqual(exported.log_record.trace_id, context.trace_id)
            self.assertEqual(exported.log_record.span_id, context.span_id)
            self.assertNotIn("canary", str(exported.log_record.body))
            self.assertNotIn("canary", str(exported.log_record.attributes))

    def test_agentserver_and_managed_identity_failures(self):
        probe = r"""
import asyncio
import inspect
import json
import logging
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch

import microsoft.opentelemetry as distro
import azure.ai.agentserver.core._tracing as agent_tracing
from azure.ai.agentserver.core.storage import FoundryStateStore
from azure.core.exceptions import ClientAuthenticationError, ServiceRequestError
from azure.core.pipeline.transport import AioHttpTransport, RequestsTransport
from azure.core.settings import settings
from azure.core.tracing.ext.opentelemetry_span import OpenTelemetrySpan
from azure.identity import ManagedIdentityCredential
from azure.identity.aio import ManagedIdentityCredential as AsyncManagedIdentityCredential
from azure.monitor.opentelemetry.exporter.export.logs._exporter import _convert_log_to_envelope
from opentelemetry import trace
from opentelemetry.sdk._logs.export import InMemoryLogRecordExporter, SimpleLogRecordProcessor
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from order_resolution_hosted.host import _configure_host_observability
from order_resolution_hosted.identity_logging import install_identity_logging_privacy

for key in (
    "IDENTITY_SERVER_THUMBPRINT", "IMDS_ENDPOINT", "MSI_ENDPOINT", "MSI_SECRET",
    "AZURE_FEDERATED_TOKEN_FILE", "AZURE_TENANT_ID", "AZURE_CLIENT_ID",
    "FOUNDRY_AGENT365_TRACING_ENABLED", "APPLICATIONINSIGHTS_CONNECTION_STRING",
    "OTEL_EXPORTER_OTLP_ENDPOINT", "OTEL_EXPORTER_OTLP_TRACES_ENDPOINT",
    "OTEL_EXPORTER_OTLP_LOGS_ENDPOINT",
):
    os.environ.pop(key, None)

class Server(BaseHTTPRequestHandler):
    def do_GET(self):
        data = json.dumps({"error": "denied", "error_description": "path-canary query-canary"}).encode()
        self.send_response(403)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *_args):
        pass

class Capture(logging.Handler):
    def __init__(self):
        super().__init__()
        self.records = []

    def emit(self, record):
        self.records.append((record.name, record.levelno, self.format(record), dict(record.__dict__)))

server = ThreadingHTTPServer(("127.0.0.1", 0), Server)
thread = threading.Thread(target=server.serve_forever)
thread.start()
os.environ.update(
    IDENTITY_ENDPOINT=f"http://127.0.0.1:{server.server_port}/path-canary",
    IDENTITY_HEADER="synthetic-header",
    AZURE_TOKEN_CREDENTIALS="ManagedIdentityCredential",
    AZURE_TRACING_ENABLED="true",
    FOUNDRY_HOSTING_ENVIRONMENT="1",
)

spans = InMemorySpanExporter()
logs = InMemoryLogRecordExporter()
real_setup = distro.use_microsoft_opentelemetry
implementation = inspect.getmodule(real_setup)

def setup_with_capture(**kwargs):
    kwargs["span_processors"].append(SimpleSpanProcessor(spans))
    kwargs["log_record_processors"].append(SimpleLogRecordProcessor(logs))
    return real_setup(**kwargs)

def failure(request):
    return ServiceRequestError("failure " + str(request.url))

def sync_failure(_transport, request, **_kwargs):
    raise failure(request)

async def async_failure(_transport, request, **_kwargs):
    raise failure(request)

async def no_sleep(*_args, **_kwargs):
    pass

def sync_call(fail_transport):
    credential = ManagedIdentityCredential(retry_total=0)
    try:
        if fail_transport:
            with patch.object(RequestsTransport, "send", sync_failure):
                credential.get_token_info("https://resource-canary.invalid/.default")
        else:
            credential.get_token_info("https://resource-canary.invalid/.default")
    except Exception as exc:
        return exc
    finally:
        credential.close()
    raise AssertionError("expected an identity failure")

async def async_call(kind, fail_transport):
    store = None
    if kind == "agentserver":
        store = FoundryStateStore(
            "synthetic", endpoint="https://synthetic.invalid/api/projects/example"
        )
        credential = store._credential
    else:
        credential = AsyncManagedIdentityCredential(retry_total=0)
    try:
        if fail_transport:
            with (
                patch.object(AioHttpTransport, "send", async_failure),
                patch("azure.core.pipeline.policies.AsyncRetryPolicy.sleep", no_sleep),
            ):
                await credential.get_token_info("https://resource-canary.invalid/.default")
        else:
            await credential.get_token_info("https://resource-canary.invalid/.default")
    except Exception as exc:
        return exc
    finally:
        if store:
            await store.aclose()
        else:
            await credential.close()
    raise AssertionError("expected an identity failure")

try:
    install_identity_logging_privacy()
    root = logging.getLogger()
    console = Capture()
    root.addHandler(console)
    with (
        patch.object(distro, "use_microsoft_opentelemetry", side_effect=setup_with_capture),
        patch.object(agent_tracing, "_append_managed_otlp_components", return_value=False),
        patch.object(implementation, "_append_console_components"),
        patch.object(implementation, "_append_otlp_components"),
    ):
        _configure_host_observability(log_level="INFO")
    settings.tracing_implementation = OpenTelemetrySpan
    assert any(type(handler).__name__ == "LoggingHandler" for handler in root.handlers)

    # This handler did not exist when the privacy control was installed.
    late_console = Capture()
    root.addHandler(late_console)
    for kind in ("sync", "async", "agentserver"):
        for fail_transport in (False, True):
            spans.clear()
            logs.clear()
            console.records.clear()
            late_console.records.clear()
            with trace.get_tracer("identity-test").start_as_current_span("parent") as parent:
                parent_context = parent.get_span_context()
                if kind == "sync":
                    exc = sync_call(fail_transport)
                else:
                    exc = asyncio.run(async_call(kind, fail_transport))

            if fail_transport and kind != "agentserver":
                assert isinstance(exc, ServiceRequestError)
                assert "path-canary" in str(exc)
            if kind == "agentserver":
                assert isinstance(exc, ClientAuthenticationError)
                assert "canary" in str(exc)

            records = [
                item for item in console.records if item[0].startswith("azure.identity.")
            ]
            late_records = [
                item for item in late_console.records if item[0].startswith("azure.identity.")
            ]
            assert any(item[1] >= logging.WARNING for item in records)
            assert len(records) == len(late_records)
            assert all("canary" not in str(item) for item in records + late_records)
            if kind == "async" and not fail_transport:
                assert any(
                    "exception=ClientAuthenticationError; status=403" in item[2]
                    for item in records
                )
            exported = [
                item for item in logs.get_finished_logs()
                if item.instrumentation_scope.name.startswith("azure.identity.")
            ]
            assert any(
                item.log_record.trace_id == parent_context.trace_id
                and item.log_record.span_id == parent_context.span_id
                and item.log_record.severity_number.value >= 13
                for item in exported
            )
            assert all("canary" not in str(_convert_log_to_envelope(item)) for item in exported)
            if not fail_transport:
                assert any(
                    span.parent
                    and span.parent.span_id == parent_context.span_id
                    and 403 in span.attributes.values()
                    for span in spans.get_finished_spans()
                )

    # The control deliberately does not alter exceptions or other loggers.
    downstream = Capture()
    app_logger = logging.getLogger("application.example")
    app_logger.addHandler(downstream)
    try:
        app_logger.error("downstream failure: %s", exc)
        assert any("canary" in item[2] for item in downstream.records)
    finally:
        app_logger.removeHandler(downstream)
finally:
    server.shutdown()
    server.server_close()
    thread.join()
"""
        environment = os.environ.copy()
        environment["PYTHONDONTWRITEBYTECODE"] = "1"
        result = subprocess.run(
            [sys.executable, "-B", "-c", probe],
            env=environment,
            capture_output=True,
            text=True,
            timeout=90,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_storage_identity_and_framework_failure_chain(self):
        probe = r"""
import asyncio
import inspect
import json
import logging
import os
import sys
import threading
import time
from contextlib import nullcontext
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch

import azure.ai.agentserver.core._tracing as agent_tracing
import microsoft.opentelemetry as distro
from agent_framework import WorkflowBuilder, executor
from azure.ai.agentserver.core.storage import FoundryStateStore
from azure.ai.agentserver.responses.hosting._observability import start_create_span
from azure.ai.agentserver.responses.store._foundry_provider import FoundryStorageProvider
from azure.ai.agentserver.responses.store._foundry_settings import FoundryStorageSettings
from azure.core.exceptions import ServiceRequestError
from azure.core.pipeline.policies import AsyncRetryPolicy, RequestIdPolicy
from azure.core.pipeline.transport import AioHttpTransport
from azure.core.settings import settings
from azure.monitor.opentelemetry.exporter.export.logs._exporter import _convert_log_to_envelope
from azure.monitor.opentelemetry.exporter.export.trace._exporter import _convert_span_to_envelope
from opentelemetry import trace
from opentelemetry.sdk._logs.export import InMemoryLogRecordExporter, SimpleLogRecordProcessor
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from order_resolution_hosted.azure_core_tracing import (
    install_azure_core_tracing_privacy,
    install_foundry_storage_log_privacy,
)
from order_resolution_hosted.host import _configure_host_observability
from order_resolution_hosted.identity_logging import install_identity_logging_privacy
from order_resolution_hosted.observability import InvokeAgentSpanHook

for key in (
    "IDENTITY_SERVER_THUMBPRINT", "IMDS_ENDPOINT", "MSI_ENDPOINT", "MSI_SECRET",
    "AZURE_FEDERATED_TOKEN_FILE", "AZURE_TENANT_ID", "AZURE_CLIENT_ID",
    "FOUNDRY_AGENT365_TRACING_ENABLED", "APPLICATIONINSIGHTS_CONNECTION_STRING",
    "OTEL_EXPORTER_OTLP_ENDPOINT", "OTEL_EXPORTER_OTLP_TRACES_ENDPOINT",
    "OTEL_EXPORTER_OTLP_LOGS_ENDPOINT",
):
    os.environ.pop(key, None)

path_id = "130b4e14-b079-4efb-9207-4af9657fa44f"
query_id = "9ced6cc8-81d0-4642-956b-0b068032ee9a"
header_id = "c5257282-197d-47f3-af76-c6d3e2ef832a"
canaries = (path_id, query_id, header_id)
mode = sys.argv[1]
phase = {
    "name": "identity", "identity_requests": 0, "storage_attempts": 0,
    "identity_canaries_seen": False, "storage_canaries_seen": False,
}
identity_traceparents = []
storage_traceparents = []

class IdentityServer(BaseHTTPRequestHandler):
    def do_GET(self):
        phase["identity_requests"] += 1
        phase["identity_canaries_seen"] = (
            path_id in self.path and query_id in self.path
            and self.headers.get("x-ms-client-request-id") == header_id
        )
        identity_traceparents.append(self.headers.get("traceparent"))
        if phase["name"] == "identity":
            status = 403
            payload = {"error": "denied", "error_description": self.path}
        else:
            status = 200
            payload = {
                "access_token": "synthetic-token",
                "expires_on": str(int(time.time()) + 3600),
                "resource": "https://ai.azure.com",
            }
        data = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *_args):
        pass

class Capture(logging.Handler):
    def __init__(self):
        super().__init__()
        self.records = []

    def emit(self, record):
        self.records.append({
            "name": record.name,
            "module": record.module,
            "level": record.levelno,
            "leak": any(value in self.format(record) or value in str(record.__dict__) for value in canaries),
            "unrelated_unchanged": (
                record.name == "privacy.probe.unrelated"
                and record.getMessage() == "Unrelated warning preserved"
                and record.levelno == logging.WARNING
            ),
        })

server = ThreadingHTTPServer(("127.0.0.1", 0), IdentityServer)
thread = threading.Thread(target=server.serve_forever)
thread.start()
os.environ.update(
    IDENTITY_ENDPOINT=f"http://127.0.0.1:{server.server_port}/identity/{path_id}?probe={query_id}",
    IDENTITY_HEADER="synthetic-header",
    AZURE_TOKEN_CREDENTIALS="ManagedIdentityCredential",
    AZURE_TRACING_ENABLED="true",
    FOUNDRY_HOSTING_ENVIRONMENT="1",
)
storage_base = f"https://127.0.0.1:{server.server_port}/storage/"
spans = InMemorySpanExporter()
logs = InMemoryLogRecordExporter()
real_setup = distro.use_microsoft_opentelemetry
implementation = inspect.getmodule(real_setup)
real_send = AioHttpTransport.send
real_request_id = RequestIdPolicy.on_request

def setup_with_capture(**kwargs):
    kwargs["span_processors"].append(SimpleSpanProcessor(spans))
    kwargs["log_record_processors"].append(SimpleLogRecordProcessor(logs))
    return real_setup(**kwargs)

async def send(self, request, *args, **kwargs):
    if str(request.url).startswith(storage_base):
        phase["storage_attempts"] += 1
        phase["storage_canaries_seen"] = (
            path_id in request.url and query_id in request.url
            and request.headers.get("x-ms-client-request-id") == header_id
        )
        storage_traceparents.append(request.headers.get("traceparent"))
        raise ServiceRequestError("failure " + request.url)
    if str(request.url).startswith(f"http://127.0.0.1:{server.server_port}/identity/{path_id}"):
        return await real_send(self, request, *args, **kwargs)
    raise AssertionError("Unexpected non-loopback request blocked")

def request_id(self, request):
    real_request_id(self, request)
    request.http_request.headers["x-ms-client-request-id"] = header_id
    if str(request.http_request.url).startswith(storage_base):
        separator = "&" if "?" in request.http_request.url else "?"
        request.http_request.url += separator + "probe=" + query_id

async def no_sleep(*_args, **_kwargs):
    pass

@executor(id="identity-storage-probe")
async def workflow_executor(_text: str) -> str:
    logging.getLogger("privacy.probe.unrelated").warning("Unrelated warning preserved")
    store = FoundryStateStore("synthetic", endpoint=storage_base)
    provider = FoundryStorageProvider(
        store._credential, FoundryStorageSettings(storage_base_url=storage_base)
    )
    try:
        await provider.get_response(path_id)
    finally:
        await provider.aclose()
        await store.aclose()
    return "unreachable"

async def run_workflow():
    anchor = start_create_span("create_response", {}, InvokeAgentSpanHook({}))
    try:
        await WorkflowBuilder(start_executor=workflow_executor, name="identity-storage-probe").build().run("input")
    except Exception as exc:
        anchor.end(exc)
        chain = []
        seen = set()
        while exc is not None and id(exc) not in seen:
            seen.add(id(exc))
            chain.append({"type": type(exc).__name__, "has_canary": any(v in str(exc) for v in canaries)})
            exc = exc.__cause__ or exc.__context__
        return chain
    anchor.end()
    raise AssertionError("workflow failure was swallowed")

def ancestor_is_framework(span, by_id):
    current = span.parent
    while current and current.span_id in by_id:
        parent = by_id[current.span_id]
        if parent.instrumentation_scope.name.startswith("agent_framework"):
            return True
        current = parent.parent
    return False

try:
    capture = Capture()
    logging.getLogger().addHandler(capture)
    with (
        patch.object(distro, "use_microsoft_opentelemetry", side_effect=setup_with_capture),
        patch.object(agent_tracing, "_append_managed_otlp_components", return_value=False),
        patch.object(implementation, "_append_console_components"),
        patch.object(implementation, "_append_otlp_components"),
        patch.object(RequestIdPolicy, "on_request", request_id),
        patch.object(AioHttpTransport, "send", send),
        patch.object(AsyncRetryPolicy, "sleep", no_sleep),
        patch("order_resolution_hosted.host._install_logging_privacy")
        if mode == "baseline" else nullcontext(),
        patch("order_resolution_hosted.host._assert_privacy_controls")
        if mode == "baseline" else nullcontext(),
    ):
        _configure_host_observability(log_level="INFO")
        settings.tracing_enabled = True
        install_azure_core_tracing_privacy(allowed_hosts=("127.0.0.1",))
        if mode == "privacy":
            install_identity_logging_privacy()
            install_foundry_storage_log_privacy()
        late_capture = Capture()
        logging.getLogger().addHandler(late_capture)
        results = []
        for case in ("identity", "storage"):
            phase.update(
                name=case, identity_requests=0, storage_attempts=0,
                identity_canaries_seen=False, storage_canaries_seen=False,
            )
            identity_traceparents.clear()
            storage_traceparents.clear()
            spans.clear()
            logs.clear()
            capture.records.clear()
            late_capture.records.clear()
            exceptions = asyncio.run(run_workflow())
            finished = spans.get_finished_spans()
            exported = logs.get_finished_logs()
            by_id = {span.context.span_id: span for span in finished}
            anchors = [s for s in finished if s.name == "invoke_agent"]
            framework = [s for s in finished if s.instrumentation_scope.name.startswith("agent_framework")]
            clients = [s for s in finished if s.kind.name == "CLIENT"]
            local = capture.records + late_capture.records
            results.append({
                "case": case,
                "exceptions": exceptions,
                "identity_requests": phase["identity_requests"],
                "storage_attempts": phase["storage_attempts"],
                "identity_canaries_seen": phase["identity_canaries_seen"],
                "storage_canaries_seen": phase["storage_canaries_seen"],
                "local_leaks": [r["name"] for r in local if r["leak"]],
                "unrelated_local": all(
                    any(r["unrelated_unchanged"] for r in handler.records)
                    for handler in (capture, late_capture)
                ),
                "unrelated_exported": any(
                    r.instrumentation_scope.name == "privacy.probe.unrelated"
                    and str(r.log_record.body) == "Unrelated warning preserved"
                    for r in exported
                ),
                "identity_warnings": sum(
                    r["level"] >= logging.WARNING and r["name"].startswith("azure.identity.")
                    for r in capture.records
                ),
                "storage_errors": sum(
                    r["level"] >= logging.ERROR and r["module"] == "_foundry_logging_policy"
                    for r in capture.records
                ),
                "export_leaks": [
                    r.instrumentation_scope.name for r in exported
                    if any(value in str(_convert_log_to_envelope(r)) for value in canaries)
                ],
                "correlated_identity_warning": any(
                    r.instrumentation_scope.name.startswith("azure.identity.")
                    and r.log_record.severity_number.value >= 13
                    and anchors and r.log_record.trace_id == anchors[0].context.trace_id
                    and r.log_record.span_id in by_id
                    for r in exported
                ),
                "correlated_storage_error": any(
                    r.instrumentation_scope.name == "azure.ai.agentserver"
                    and r.log_record.severity_number.value >= 17
                    and anchors and r.log_record.trace_id == anchors[0].context.trace_id
                    and r.log_record.span_id in by_id
                    for r in exported
                ),
                "span_leaks": [
                    s.instrumentation_scope.name for s in finished
                    if any(value in s.to_json() or value in str(_convert_span_to_envelope(s)) for value in canaries)
                ],
                "anchor_count": len(anchors),
                "framework_count": len(framework),
                "client_count": len(clients),
                "clients_under_framework": bool(clients) and all(ancestor_is_framework(s, by_id) for s in clients),
                "client_statuses": [s.attributes.get("http.response.status_code") for s in clients],
                "client_errors": sum(s.status.status_code.name == "ERROR" for s in clients),
                "traceparents_match_clients": bool(clients) and all(
                    value and len(value.split("-")) == 4
                    and anchors and value.split("-")[1] == f"{anchors[0].context.trace_id:032x}"
                    and int(value.split("-")[2], 16) in {s.context.span_id for s in clients}
                    for value in identity_traceparents + storage_traceparents
                ),
            })
        print(json.dumps(results))
finally:
    server.shutdown()
    server.server_close()
    thread.join()
"""
        environment = os.environ.copy()
        environment["PYTHONDONTWRITEBYTECODE"] = "1"
        results = {}
        for mode in ("baseline", "privacy"):
            result = subprocess.run(
                [sys.executable, "-B", "-c", probe, mode],
                env=environment,
                capture_output=True,
                text=True,
                timeout=90,
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            results[mode] = json.loads(result.stdout.strip())

        baseline_identity, baseline_storage = results["baseline"]
        identity, storage = results["privacy"]
        self.assertTrue(baseline_identity["local_leaks"], baseline_identity)
        self.assertTrue(baseline_identity["export_leaks"], baseline_identity)
        self.assertTrue(baseline_storage["local_leaks"], baseline_storage)
        self.assertTrue(baseline_storage["export_leaks"], baseline_storage)
        for case in (identity, storage):
            self.assertTrue(case["exceptions"], case)
            self.assertTrue(any(item["has_canary"] for item in case["exceptions"]), case)
            self.assertTrue(case["identity_canaries_seen"], case)
            self.assertEqual(case["local_leaks"], [], case)
            self.assertEqual(case["export_leaks"], [], case)
            self.assertEqual(case["span_leaks"], [], case)
            self.assertEqual(case["anchor_count"], 1, case)
            self.assertGreater(case["framework_count"], 0, case)
            self.assertGreater(case["client_count"], 0, case)
            self.assertTrue(case["clients_under_framework"], case)
            self.assertTrue(case["traceparents_match_clients"], case)
            self.assertTrue(case["unrelated_local"], case)
            self.assertTrue(case["unrelated_exported"], case)
        self.assertGreater(identity["identity_requests"], 0, identity)
        self.assertEqual(identity["storage_attempts"], 0, identity)
        self.assertEqual(identity["exceptions"][0]["type"], "ClientAuthenticationError", identity)
        self.assertGreater(identity["identity_warnings"], 0, identity)
        self.assertTrue(identity["correlated_identity_warning"], identity)
        self.assertIn(403, identity["client_statuses"], identity)
        self.assertGreater(identity["client_errors"], 0, identity)
        self.assertGreater(storage["storage_attempts"], 0, storage)
        self.assertTrue(storage["storage_canaries_seen"], storage)
        self.assertEqual(storage["exceptions"][0]["type"], "ServiceRequestError", storage)
        self.assertGreater(storage["storage_errors"], 0, storage)
        self.assertTrue(storage["correlated_storage_error"], storage)
        self.assertIn(200, storage["client_statuses"], storage)
        self.assertGreater(storage["client_errors"], 0, storage)


if __name__ == "__main__":
    unittest.main()
