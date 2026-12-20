import asyncio
import json
import os
import ssl
import sys
import tempfile
import types
import unittest
from builtins import ExceptionGroup
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import patch

from order_resolution_langgraph.toolbox import (
    get_order_summary,
    get_payment_summary,
    verify_delegated_review,
)
from order_resolution_langgraph.tracing import record_toolbox_failure


class ToolboxTests(unittest.TestCase):
    def setUp(self):
        self.calls = []
        self.error = None
        self.token_calls = 0
        self.response = types.SimpleNamespace(
            isError=False, structuredContent={"authorized": True}
        )
        self.context = types.SimpleNamespace(
            user_id="user",
            session_id="session",
            call_id="call",
            platform_headers=lambda: {"x-agent-foundry-call-id": "call"},
        )
        test = self

        class Credential:
            def close(self):
                test.calls.append("close")

        class Auth:
            pass

        class HttpError(Exception):
            pass

        class McpError(Exception):
            pass

        class AzureError(Exception):
            pass

        class HttpClient:
            def __init__(self, **kwargs):
                test.calls.append(("http", kwargs))

            async def __aenter__(self):
                return self

            async def __aexit__(self, *args):
                pass

        class Session:
            def __init__(self, *args):
                pass

            async def __aenter__(self):
                return self

            async def __aexit__(self, *args):
                pass

            async def initialize(self):
                test.calls.append("initialize")

            async def call_tool(self, name, request):
                test.calls.append((name, request))
                if test.error:
                    raise test.error
                return test.response

        @asynccontextmanager
        async def transport(endpoint, *, http_client):
            test.calls.append(("endpoint", endpoint))
            yield (object(), object(), object())

        def token():
            self.token_calls += 1
            return f"token-{self.token_calls}"

        self.modules = {
            "azure.ai.agentserver.core": types.SimpleNamespace(
                get_request_context=lambda: self.context
            ),
            "azure.core.exceptions": types.SimpleNamespace(AzureError=AzureError),
            "azure.identity": types.SimpleNamespace(
                ManagedIdentityCredential=lambda **kwargs: Credential(),
                get_bearer_token_provider=lambda credential, scope: token,
            ),
            "httpx": types.SimpleNamespace(
                Auth=Auth, AsyncClient=HttpClient, HTTPError=HttpError
            ),
            "mcp": types.SimpleNamespace(ClientSession=Session),
            "mcp.client.streamable_http": types.SimpleNamespace(
                streamable_http_client=transport
            ),
            "mcp.shared.exceptions": types.SimpleNamespace(McpError=McpError),
        }
        self.env = {
            "FOUNDRY_PROJECT_ENDPOINT": "https://example.test/api/projects/project",
            "TOOLBOX_ENDPOINT": "https://example.test/api/projects/project/toolboxes/t/mcp?api-version=v1",
            "TOOLBOX_BUSINESS_SERVER_LABEL": "orders",
        }
        self.args = {
            "case_id": "4a706134-66e2-4821-9ae2-e5406b843b68",
            "handle": "handle",
            "proposal_version": 1,
            "decision": "approved",
            "caller_user_id": "user",
            "caller_session_id": "session",
            "caller_call_id": "call",
        }

    def invoke(self):
        with patch.dict(sys.modules, self.modules), patch.dict(os.environ, self.env):
            return asyncio.run(verify_delegated_review(**self.args))

    def invoke_read(self, operation):
        args = {
            key: self.args[key]
            for key in (
                "case_id",
                "caller_user_id",
                "caller_session_id",
                "caller_call_id",
            )
        }
        with patch.dict(sys.modules, self.modules), patch.dict(os.environ, self.env):
            return asyncio.run(operation(order_id="order-1", **args))

    def invoke_native(self, respond, operation=verify_delegated_review):
        import httpx

        async_client = httpx.AsyncClient
        credential = self.modules["azure.identity"].ManagedIdentityCredential()
        with (
            patch.dict(os.environ, self.env),
            patch("azure.ai.agentserver.core.get_request_context", return_value=self.context),
            patch("azure.identity.ManagedIdentityCredential", return_value=credential),
            patch("azure.identity.get_bearer_token_provider", return_value=lambda: "synthetic"),
            patch.object(
                httpx, "AsyncClient",
                side_effect=lambda **kwargs: async_client(
                    transport=httpx.MockTransport(respond), **kwargs
                ),
            ),
        ):
            args = dict(self.args)
            if operation != verify_delegated_review:
                for name in ("handle", "proposal_version", "decision"):
                    del args[name]
                args["order_id"] = "order-1"
            return asyncio.run(operation(**args))

    def test_order_endpoint_isolates_native_post_call_discovery(self):
        import httpx

        methods = []
        order_endpoint = (
            "https://example.test/api/projects/project/toolboxes/orders/versions/1/mcp?api-version=v1"
        )
        payload = {"order_id": "order-1", "status": "open", "customer_name": "Customer"}

        def respond(request):
            message = json.loads(request.content)
            method = message["method"]
            methods.append((str(request.url), method))
            if method == "notifications/initialized":
                return httpx.Response(202)
            if method == "initialize":
                result = {
                    "protocolVersion": message["params"]["protocolVersion"],
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": "synthetic", "version": "1"},
                }
            elif method == "tools/call":
                self.assertEqual(message["params"]["name"], "orders___get_order_summary")
                result = {"content": [], "structuredContent": payload}
            elif method == "tools/list":
                if str(request.url) != order_endpoint:
                    return httpx.Response(
                        200, json={"jsonrpc": "2.0", "id": message["id"],
                                   "error": {"code": -32006, "message": "synthetic discovery failure"}}
                    )
                result = {"tools": [{
                    "name": "orders___get_order_summary",
                    "inputSchema": {"type": "object"},
                    "outputSchema": {"type": "object", "required": list(payload),
                                     "properties": {key: {"type": "string"} for key in payload}},
                }]}
            else:
                self.fail(f"Unexpected MCP method: {method}")
            return httpx.Response(
                200, json={"jsonrpc": "2.0", "id": message["id"], "result": result}
            )

        with self.assertRaisesRegex(RuntimeError, "delegated business read failed"):
            self.invoke_native(respond, get_order_summary)
        self.assertEqual([method for _, method in methods], [
            "initialize", "notifications/initialized", "tools/call", "tools/list",
        ])
        methods.clear()
        self.env["TOOLBOX_ORDER_ENDPOINT"] = order_endpoint
        self.assertEqual(self.invoke_native(respond, get_order_summary), payload)
        self.assertEqual([method for _, method in methods], [
            "initialize", "notifications/initialized", "tools/call", "tools/list",
        ])
        self.assertTrue(all(endpoint == order_endpoint for endpoint, _ in methods))

    def test_order_endpoint_does_not_redirect_payment_or_review(self):
        self.env["TOOLBOX_ORDER_ENDPOINT"] = (
            "https://example.test/api/projects/project/toolboxes/orders/versions/1/mcp?api-version=v1"
        )
        self.invoke()
        self.assertEqual(self.calls[1], ("endpoint", self.env["TOOLBOX_ENDPOINT"]))
        self.calls.clear()
        self.response = types.SimpleNamespace(isError=False, structuredContent={
            "order_id": "order-1", "status": "paid", "captured_minor": 50,
            "refunded_minor": 0, "currency": "USD", "fake_reference": "synthetic",
        })
        self.invoke_read(get_payment_summary)
        self.assertEqual(self.calls[1], ("endpoint", self.env["TOOLBOX_ENDPOINT"]))

    def test_explicit_invalid_order_endpoint_never_falls_back(self):
        from order_resolution_langgraph.toolbox import validate_toolbox_configuration

        for endpoint in ("", "https://foreign.test/api/projects/project/toolboxes/orders/mcp?api-version=v1"):
            self.env["TOOLBOX_ORDER_ENDPOINT"] = endpoint
            with patch.dict(os.environ, self.env), self.assertRaises(ValueError):
                validate_toolbox_configuration()
            with self.assertRaises(ValueError):
                self.invoke_read(get_order_summary)
        self.assertEqual(self.calls, [])

    def test_toolbox_tls_uses_runtime_bundle_and_verifies_peer(self):
        import httpx
        from cryptography import x509
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import ec

        now = datetime.now(UTC)
        key = ec.generate_private_key(ec.SECP256R1())
        name = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, "localhost")])
        certificate = (
            x509.CertificateBuilder()
            .subject_name(name)
            .issuer_name(name)
            .public_key(key.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(now - timedelta(minutes=5))
            .not_valid_after(now + timedelta(hours=1))
            .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True)
            .add_extension(
                x509.SubjectAlternativeName([x509.DNSName("localhost")]),
                critical=False,
            )
            .sign(key, hashes.SHA256())
        )

        async def verify_connections(server_context, client_config):
            async def respond(reader, writer):
                try:
                    await reader.readuntil(b"\r\n\r\n")
                    writer.write(b"HTTP/1.1 204 No Content\r\nConnection: close\r\n\r\n")
                    await writer.drain()
                finally:
                    writer.close()
                    await writer.wait_closed()

            async with await asyncio.start_server(
                respond, "127.0.0.1", 0, ssl=server_context
            ) as server:
                port = server.sockets[0].getsockname()[1]
                async with httpx.AsyncClient(**client_config) as client:
                    response = await client.get(f"https://localhost:{port}")
                    self.assertEqual(response.status_code, 204)
                    with self.assertRaises(httpx.ConnectError):
                        await client.get(f"https://127.0.0.1:{port}")
                untrusted = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
                async with httpx.AsyncClient(
                    verify=untrusted, trust_env=False
                ) as client:
                    with self.assertRaises(httpx.ConnectError):
                        await client.get(f"https://localhost:{port}")

        with tempfile.TemporaryDirectory() as directory:
            cert_file = Path(directory) / "ca.pem"
            key_file = Path(directory) / "key.pem"
            cert_file.write_bytes(certificate.public_bytes(serialization.Encoding.PEM))
            key_file.write_bytes(
                key.private_bytes(
                    serialization.Encoding.PEM,
                    serialization.PrivateFormat.PKCS8,
                    serialization.NoEncryption(),
                )
            )
            server_context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            server_context.load_cert_chain(cert_file, key_file)
            self.env["SSL_CERT_FILE"] = str(cert_file)
            self.invoke()
            http = self.calls[0][1]
            self.assertFalse(http["trust_env"])
            self.assertTrue(http["verify"].check_hostname)
            self.assertEqual(http["verify"].verify_mode, ssl.CERT_REQUIRED)
            asyncio.run(
                verify_connections(
                    server_context, {key: http[key] for key in ("verify", "trust_env")}
                )
            )

    def test_toolbox_invalid_runtime_bundle_fails_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            self.env["SSL_CERT_FILE"] = str(Path(directory) / "missing.pem")
            with self.assertRaisesRegex(
                RuntimeError, r"^The delegated review verification failed\.$"
            ):
                self.invoke()
        self.assertEqual(self.calls, ["close"])

    def test_exact_review_and_context_forwarded(self):
        self.invoke()
        http = self.calls[0][1]
        self.assertEqual(http["headers"]["x-agent-foundry-call-id"], "call")
        self.assertEqual(http["headers"]["Foundry-Features"], "Toolboxes=V1Preview")
        self.assertFalse(http["trust_env"])
        self.assertEqual(
            self.calls[3],
            (
                "orders___verify_resume_review",
                {
                    "request": {
                        "case_id": self.args["case_id"],
                        "handle": "handle",
                        "proposal_version": 1,
                        "decision": "approved",
                    }
                },
            ),
        )
        self.assertEqual(self.calls[-1], "close")

    def test_auth_refreshes_per_http_request(self):
        self.invoke()
        auth = self.calls[0][1]["auth"]

        async def send():
            values = []
            for _ in range(2):
                request = types.SimpleNamespace(headers={})
                async for _ in auth.async_auth_flow(request):
                    values.append(request.headers["Authorization"])
            return values

        self.assertEqual(asyncio.run(send()), ["Bearer token-1", "Bearer token-2"])

    def test_delegated_review_uses_streamable_mcp_client(self):
        import httpx

        calls = []

        def respond(request):
            self.assertEqual(str(request.url), self.env["TOOLBOX_ENDPOINT"])
            self.assertEqual(request.headers["x-agent-foundry-call-id"], "call")
            self.assertEqual(request.headers["authorization"], "Bearer synthetic")
            self.assertEqual(request.method, "POST")
            message = json.loads(request.content)
            method = message["method"]
            calls.append(method)
            if method == "notifications/initialized":
                return httpx.Response(202)
            if method == "initialize":
                result = {
                    "protocolVersion": message["params"]["protocolVersion"],
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": "synthetic-toolbox", "version": "1"},
                }
            elif method == "tools/list":
                result = {
                    "tools": [
                        {
                            "name": "orders___verify_resume_review",
                            "inputSchema": {"type": "object"},
                            "outputSchema": {
                                "type": "object",
                                "properties": {"authorized": {"type": "boolean"}},
                                "required": ["authorized"],
                            },
                        }
                    ]
                }
            else:
                self.assertEqual(method, "tools/call")
                self.assertEqual(
                    message["params"],
                    {
                        "name": "orders___verify_resume_review",
                        "arguments": {
                            "request": {
                                "case_id": self.args["case_id"],
                                "handle": self.args["handle"],
                                "proposal_version": 1,
                                "decision": "approved",
                            }
                        },
                    },
                )
                result = {"content": [], "structuredContent": {"authorized": True}}
            return httpx.Response(
                200, json={"jsonrpc": "2.0", "id": message["id"], "result": result}
            )

        self.invoke_native(respond)

        self.assertEqual(calls[:2], ["initialize", "notifications/initialized"])
        self.assertEqual(calls.count("tools/call"), 1)
        self.assertEqual(self.calls, ["close"])

    def test_native_initialize_failures_keep_safe_leaf_and_original_normalization(self):
        import httpx

        from order_resolution_langgraph.privacy import install_logging_privacy

        install_logging_privacy()
        for status in (401, 403, 429, 500, None):
            with self.subTest(status=status):
                methods = []

                def respond(request):
                    methods.append(json.loads(request.content)["method"])
                    if status is None:
                        raise httpx.ConnectError("private-network-message", request=request)
                    return httpx.Response(
                        status, headers={"x-private": "private-response-header"},
                        json={"message": "private-response-body"},
                    )

                with self.assertLogs(level="INFO") as logs:
                    with self.assertRaisesRegex(
                        RuntimeError, r"^The delegated review verification failed\.$"
                    ):
                        self.invoke_native(respond)
                self.assertEqual(methods, ["initialize"])
                text = "\n".join(logs.output)
                leaf = "ConnectError" if status is None else "HTTPStatusError"
                code = "none" if status is None else str(status)
                self.assertIn(f"leaf={leaf} http_status={code}", text)
                self.assertNotIn("phase=toolbox_call", text)
                for private in (
                    "private-network-message", "private-response-header", "private-response-body",
                    self.env["TOOLBOX_ENDPOINT"], self.args["case_id"],
                ):
                    self.assertNotIn(private, text)

    def test_nested_failure_telemetry_is_bounded_and_ignores_response_data(self):
        import httpx

        request = httpx.Request("POST", "https://example.test/private-url")
        status_error = httpx.HTTPStatusError(
            "private-error-message", request=request,
            response=httpx.Response(403, content=b"private-body"),
        )
        error = ExceptionGroup("private-group", [
            ExceptionGroup("private-nested-group", [status_error]),
            ValueError("private-unallowlisted-error"),
        ])
        with self.assertLogs("order_resolution_langgraph.tracing", level="WARNING") as logs:
            record_toolbox_failure(error)
        text = "\n".join(record.getMessage() for record in logs.records)
        self.assertIn("leaf=HTTPStatusError http_status=403", text)
        self.assertIn("leaf=other http_status=none", text)
        self.assertNotIn("private-", text)
        with self.assertLogs("order_resolution_langgraph.tracing", level="WARNING") as bounded:
            record_toolbox_failure(ExceptionGroup("private-large-group", [error] * 100))
        self.assertLessEqual(len(bounded.records), 8)
        self.assertIn("truncated=True", "\n".join(record.getMessage() for record in bounded.records))

    def test_non_exact_authorization_and_tool_error_are_indeterminate(self):
        for error, value in (
            (False, {"authorized": 1}),
            (False, {"authorized": False}),
            (False, {"authorized": True, "extra": "private-detail"}),
            (False, None),
            (True, {"authorized": True}),
            (True, {"error": "private-detail"}),
            (None, {"authorized": True}),
        ):
            with self.subTest(error=error, value=value):
                self.response = types.SimpleNamespace(
                    isError=error, structuredContent=value
                )
                with self.assertLogs("order_resolution_langgraph.tracing", level="WARNING") as logs:
                    with self.assertRaisesRegex(
                        RuntimeError, r"^The delegated review verification failed\.$"
                    ):
                        self.invoke()
                text = "\n".join(record.getMessage() for record in logs.records)
                self.assertIn("phase=toolbox_result state=failed error=runtime_error", text)
                self.assertNotIn("private-detail", text)
                self.assertNotIn(self.args["handle"], text)
                self.assertNotIn(self.args["case_id"], text)

    def test_rejects_unbound_context_and_foreign_endpoint(self):
        self.args["caller_call_id"] = "other"
        with self.assertRaises(PermissionError):
            self.invoke()
        self.assertEqual(self.calls, [])
        self.args["caller_call_id"] = "call"
        self.env["TOOLBOX_ENDPOINT"] = (
            "https://other.test/api/projects/project/toolboxes/t/mcp?api-version=v1"
        )
        with self.assertRaises(ValueError):
            self.invoke()
        self.assertEqual(self.calls, [])

    def test_errors_are_sanitized_and_credential_closed(self):
        for error_type, category in (
            (RuntimeError, "runtime_error"),
            (self.modules["mcp.shared.exceptions"].McpError, "mcp"),
        ):
            with self.subTest(error_type=error_type):
                self.error = error_type("sensitive detail")
                with self.assertLogs("order_resolution_langgraph.tracing", level="WARNING") as logs:
                    with self.assertRaisesRegex(
                        RuntimeError, r"^The delegated review verification failed\.$"
                    ):
                        self.invoke()
                text = "\n".join(record.getMessage() for record in logs.records)
                self.assertIn(f"phase=toolbox_call state=failed error={category}", text)
                self.assertNotIn("sensitive detail", text)
                self.assertNotIn(self.args["handle"], text)
                self.assertNotIn(self.args["case_id"], text)
                self.assertEqual(self.calls[-1], "close")

    def test_summary_reads_are_case_and_order_bound(self):
        for operation, name, payload in (
            (
                get_order_summary,
                "get_order_summary",
                {"order_id": "order-1", "status": "open", "customer_name": "Customer"},
            ),
            (
                get_payment_summary,
                "get_payment_summary",
                {
                    "order_id": "order-1",
                    "status": "paid",
                    "captured_minor": 50,
                    "refunded_minor": 0,
                    "currency": "USD",
                    "fake_reference": "synthetic",
                },
            ),
        ):
            with self.subTest(tool=name):
                self.calls.clear()
                self.response = types.SimpleNamespace(
                    isError=False, structuredContent=payload
                )
                self.assertEqual(self.invoke_read(operation), payload)
                name_called, args = self.calls[3]
                self.assertEqual(name_called, f"orders___{name}")
                self.assertEqual(args["request"]["case_id"], self.args["case_id"])
                self.assertEqual(args["request"]["order_id"], "order-1")
                self.assertEqual(len(args["request"]["run_id"]), 32)
                self.assertEqual(self.calls[-1], "close")

    def test_summary_reads_fail_closed(self):
        payloads = (
            (
                get_order_summary,
                {"order_id": "order-1", "status": "open", "customer_name": "Customer"},
            ),
            (
                get_payment_summary,
                {
                    "order_id": "order-1",
                    "status": "paid",
                    "captured_minor": 50,
                    "refunded_minor": 0,
                    "currency": "USD",
                    "fake_reference": "synthetic",
                },
            ),
        )
        for operation, payload in payloads:
            for value, error in (
                ({**payload, "order_id": "another"}, False),
                ({**payload, "unknown": "value"}, False),
                ({**payload, "status": "x" * 8193}, False),
                (payload, True),
                (None, False),
            ):
                with self.subTest(tool=operation.__name__, value=value, error=error):
                    self.calls.clear()
                    self.response = types.SimpleNamespace(
                        isError=error, structuredContent=value
                    )
                    with self.assertRaises((ValueError, PermissionError)):
                        self.invoke_read(operation)
                    self.assertEqual(
                        sum(
                            isinstance(item, tuple)
                            and item[0].endswith(f"___{operation.__name__}")
                            for item in self.calls
                        ),
                        1,
                    )

            self.calls.clear()
            self.args["caller_call_id"] = "different"
            with (
                self.subTest(tool=operation.__name__, unbound=True),
                self.assertRaises(PermissionError),
            ):
                self.invoke_read(operation)
            self.assertEqual(self.calls, [])
            self.args["caller_call_id"] = "call"

    def test_order_only_source_does_not_change_payment_or_review_source(self):
        self.env["TOOLBOX_ORDER_SERVER_LABEL"] = "order_reads"
        self.response = types.SimpleNamespace(
            isError=False,
            structuredContent={"order_id": "order-1", "status": "open", "customer_name": "Customer"},
        )
        self.invoke_read(get_order_summary)
        self.assertEqual(self.calls[3][0], "order_reads___get_order_summary")
        self.assertEqual(
            self.calls[0][1]["headers"]["x-agent-foundry-call-id"], "call"
        )
        self.calls.clear()
        self.response = types.SimpleNamespace(
            isError=False,
            structuredContent={
                "order_id": "order-1", "status": "paid", "captured_minor": 50,
                "refunded_minor": 0, "currency": "USD", "fake_reference": "synthetic",
            },
        )
        self.invoke_read(get_payment_summary)
        self.assertEqual(self.calls[3][0], "orders___get_payment_summary")
        self.calls.clear()
        self.response = types.SimpleNamespace(isError=False, structuredContent={"authorized": True})
        self.invoke()
        self.assertEqual(self.calls[3][0], "orders___verify_resume_review")

    def test_invalid_order_source_does_not_fall_back_to_payment_source(self):
        for label in ("", "orders source", "orders/path"):
            with self.subTest(label=label):
                self.env["TOOLBOX_ORDER_SERVER_LABEL"] = label
                with self.assertRaises(ValueError):
                    self.invoke_read(get_order_summary)
                self.assertEqual(self.calls, [])

    def test_unexpected_error_is_not_swallowed(self):
        self.error = TypeError("programming error")
        with self.assertRaisesRegex(TypeError, "programming error"):
            self.invoke()
        self.assertEqual(self.calls[-1], "close")

    def test_exception_groups_only_sanitize_expected_failures(self):
        self.error = ExceptionGroup("transport", [OSError("sensitive detail")])
        with self.assertRaisesRegex(
            RuntimeError, r"^The delegated review verification failed\.$"
        ):
            self.invoke()
        self.error = ExceptionGroup(
            "mixed", [OSError("network"), TypeError("programming error")]
        )
        with self.assertRaises(ExceptionGroup) as raised:
            self.invoke()
        self.assertEqual(len(raised.exception.exceptions), 1)
        self.assertIsInstance(raised.exception.exceptions[0], TypeError)

    def test_payment_rejects_non_integer_amount(self):
        self.response = types.SimpleNamespace(
            isError=False,
            structuredContent={
                "order_id": "order-1",
                "status": "paid",
                "captured_minor": True,
                "refunded_minor": 0,
                "currency": "USD",
                "fake_reference": "synthetic",
            },
        )
        with self.assertRaises(ValueError):
            self.invoke_read(get_payment_summary)


if __name__ == "__main__":
    unittest.main()
