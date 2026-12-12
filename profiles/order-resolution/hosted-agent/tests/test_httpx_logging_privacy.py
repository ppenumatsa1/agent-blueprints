import asyncio
import logging
import unittest

import httpx
from order_resolution_hosted.httpx_logging import install_httpx_logging_privacy


class _Capture(logging.Handler):
    def __init__(self):
        super().__init__()
        self.records = []
        self.rendered = []

    def emit(self, record):
        self.records.append(record)
        self.rendered.append(self.format(record))


class HttpxLoggingPrivacyTests(unittest.TestCase):
    def setUp(self):
        self.logger = logging.getLogger("httpx")
        self.original_filters = self.logger.filters[:]
        self.original_level = self.logger.level
        self.original_propagate = self.logger.propagate
        self.core_logger = logging.getLogger("httpcore")
        self.original_core_level = self.core_logger.level
        self.capture = _Capture()
        self.logger.addHandler(self.capture)
        self.logger.setLevel(logging.INFO)
        self.logger.propagate = False
        install_httpx_logging_privacy()
        self.addCleanup(self.restore_logger)

    def restore_logger(self):
        self.logger.removeHandler(self.capture)
        self.logger.filters[:] = self.original_filters
        self.logger.setLevel(self.original_level)
        self.logger.propagate = self.original_propagate
        self.core_logger.setLevel(self.original_core_level)

    def assert_private(self):
        for record, rendered in zip(self.capture.records, self.capture.rendered):
            output = f"{rendered} {record.__dict__}"
            for value in (
                "case-canary",
                "query-canary",
                "user-canary",
                "password-canary",
                "reason-canary",
            ):
                self.assertNotIn(value, output)
            self.assertIsNone(record.exc_info)
            self.assertIsNone(record.exc_text)
            self.assertIsNone(record.stack_info)

    def test_unproven_success_and_async_failure_remain_visible(self):
        url = (
            "https://user-canary:password-canary@example.test/cases/case-canary?token=query-canary"
        )

        def respond(request):
            return httpx.Response(
                503 if request.method == "POST" else 200,
                extensions={"reason_phrase": b"reason-canary"},
            )

        with httpx.Client(transport=httpx.MockTransport(respond)) as client:
            self.assertEqual(client.get(url).status_code, 200)

        async def send():
            async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
                return await client.post(url)

        self.assertEqual(asyncio.run(send()).status_code, 503)
        self.assertEqual(len(self.capture.records), 2)
        self.assertIn('HTTP/1.1 200"', self.capture.rendered[0])
        self.assertIn('HTTP/1.1 503"', self.capture.rendered[1])
        self.assert_private()

    def test_unexpected_and_unknown_results_are_not_suppressed(self):
        for status in (101, 302, 401, 403, 404, 409, 429, 500, 503, None, True, 600):
            with self.subTest(status=status):
                record = self.logger.makeRecord(
                    "httpx",
                    logging.INFO,
                    __file__,
                    1,
                    'HTTP Request: %s %s "%s %d %s"',
                    (
                        "GET",
                        "https://example.test/case-canary",
                        "HTTP/1.1",
                        status,
                        "reason-canary",
                    ),
                    None,
                )
                self.logger.handle(record)
                self.assertIn("HTTP Request: GET", self.capture.rendered[-1])
        self.assertEqual(len(self.capture.records), 12)
        self.logger.info("new format %s", "case-canary")
        self.assertIn("HTTPX diagnostic", self.capture.rendered[-1])
        self.assert_private()

    def test_warning_or_exception_on_success_status_is_preserved(self):
        for level, exception in (
            (logging.WARNING, None),
            (logging.INFO, (httpx.ReadError, httpx.ReadError("query-canary"), None)),
        ):
            record = self.logger.makeRecord(
                "httpx",
                level,
                __file__,
                1,
                'HTTP Request: %s %s "%s %d %s"',
                ("GET", "case-canary", "HTTP/1.1", 200, "reason-canary"),
                exception,
            )
            self.logger.handle(record)
        self.assertEqual(len(self.capture.records), 2)
        self.assertIn("exception=ReadError", self.capture.rendered[-1])
        self.assert_private()

    def test_real_failures_logged_with_exceptions_keep_safe_diagnostics(self):
        url = (
            "https://user-canary:password-canary@example.test/cases/case-canary?token=query-canary"
        )

        def fail(request):
            raise httpx.ConnectError(f"failed to connect to {request.url}", request=request)

        with httpx.Client(transport=httpx.MockTransport(fail)) as client:
            try:
                client.get(url)
            except httpx.ConnectError:
                self.logger.exception(
                    "Request failed at %s", url, extra={"url": url}, stack_info=True
                )
            else:
                self.fail("expected connection failure")

        with httpx.Client(
            transport=httpx.MockTransport(lambda request: httpx.Response(503))
        ) as client:
            try:
                client.get(url).raise_for_status()
            except httpx.HTTPStatusError:
                self.logger.exception("HTTP status failure at %s", url)
            else:
                self.fail("expected HTTP status failure")

        self.assertEqual([r.levelno for r in self.capture.records], [40, 20, 40])
        self.assertIn("exception=ConnectError", self.capture.rendered[0])
        self.assertIn("exception=HTTPStatusError; status=503", self.capture.rendered[2])
        self.assert_private()

    def test_install_is_idempotent_and_preserves_warning_level(self):
        count = len(self.logger.filters)
        install_httpx_logging_privacy()
        self.assertEqual(len(self.logger.filters), count)
        self.assertEqual(self.logger.level, logging.INFO)
        self.assertGreaterEqual(self.core_logger.level, logging.INFO)
        self.logger.warning("warning: %s", "https://example.test/case-canary?query-canary")
        self.assertEqual(len(self.capture.records), 1)
        self.assertEqual(self.capture.records[0].levelno, logging.WARNING)
        self.assertIn("HTTPX diagnostic", self.capture.rendered[0])
        self.assert_private()
        self.logger.setLevel(logging.ERROR)
        install_httpx_logging_privacy()
        self.assertEqual(self.logger.level, logging.ERROR)

    def test_preformatted_exception_and_untrusted_fields_are_removed(self):
        record = self.logger.makeRecord(
            "httpx",
            logging.ERROR,
            __file__,
            1,
            'HTTP Request: %s %s "%s %d %s"',
            ("case-canary", "case-canary", "query-canary", 404, "reason-canary"),
            None,
            extra={"http_url": "https://example.test/case-canary"},
        )
        record.exc_text = "query-canary"
        record.stack_info = "case-canary"
        self.logger.handle(record)
        self.assertIn('OTHER [redacted] "HTTP/unknown 404"', self.capture.rendered[0])
        self.assert_private()

    def test_instrumented_log_preserves_valid_active_correlation(self):
        from opentelemetry.instrumentation.logging import LoggingInstrumentor
        from opentelemetry.instrumentation.logging.handler import LoggingHandler
        from opentelemetry.sdk._logs import LoggerProvider
        from opentelemetry.sdk._logs.export import (
            InMemoryLogRecordExporter,
            SimpleLogRecordProcessor,
        )
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.sdk.trace import TracerProvider

        provider = TracerProvider(resource=Resource.create({"service.name": "case-canary"}))
        instrumentor = LoggingInstrumentor()
        instrumentor.instrument(
            tracer_provider=provider,
            inject_trace_context=True,
            enable_log_auto_instrumentation=False,
        )
        self.addCleanup(provider.shutdown)
        self.addCleanup(instrumentor.uninstrument)
        logs = InMemoryLogRecordExporter()
        logs_provider = LoggerProvider()
        logs_provider.add_log_record_processor(SimpleLogRecordProcessor(logs))
        handler = LoggingHandler(logger_provider=logs_provider)
        self.logger.addHandler(handler)
        self.addCleanup(logs_provider.shutdown)
        self.addCleanup(self.logger.removeHandler, handler)
        self.capture.setFormatter(
            logging.Formatter(
                "%(otelTraceID)s %(otelSpanID)s %(otelTraceSampled)s "
                "%(otelServiceName)s %(message)s"
            )
        )

        with provider.get_tracer("privacy-test").start_as_current_span("request") as span:
            context = span.get_span_context()
            with httpx.Client(
                transport=httpx.MockTransport(lambda request: httpx.Response(200))
            ) as client:
                client.get("https://example.test/cases/case-canary?token=query-canary")
            self.logger.warning(
                "HTTPX warning: %s", "https://example.test/cases/case-canary?token=query-canary"
            )

        record = self.capture.records[0]
        self.assertEqual(record.otelTraceID, f"{context.trace_id:032x}")
        self.assertEqual(record.otelSpanID, f"{context.span_id:016x}")
        self.assertIs(record.otelTraceSampled, context.trace_flags.sampled)
        self.assertEqual(record.otelServiceName, "")
        self.assertIn(record.otelTraceID, self.capture.rendered[0])
        self.assertIn(record.otelSpanID, self.capture.rendered[0])
        exported = logs.get_finished_logs()
        self.assertEqual(len(exported), 2)
        for item in exported:
            self.assertEqual(item.log_record.trace_id, context.trace_id)
            self.assertEqual(item.log_record.span_id, context.span_id)
            self.assertNotIn("case-canary", str(item))
            self.assertNotIn("query-canary", str(item))
        self.assert_private()

    def test_forged_correlation_values_and_other_extras_are_redacted(self):
        from opentelemetry.sdk.trace import TracerProvider

        provider = TracerProvider()
        self.addCleanup(provider.shutdown)
        with provider.get_tracer("privacy-test").start_as_current_span("request"):
            self.logger.error(
                "failed: %s",
                "https://example.test/case-canary?token=query-canary",
                extra={
                    "otelTraceID": "a" * 32,
                    "otelSpanID": "b" * 16,
                    "otelTraceSampled": "query-canary",
                    "otelServiceName": "case-canary",
                    "arbitrary": "query-canary",
                },
            )
        record = self.capture.records[0]
        self.assertEqual(record.otelTraceID, "0")
        self.assertEqual(record.otelSpanID, "0")
        self.assertIs(record.otelTraceSampled, False)
        self.assertEqual(record.otelServiceName, "")
        self.assertNotIn("arbitrary", record.__dict__)
        self.assert_private()


if __name__ == "__main__":
    unittest.main()
