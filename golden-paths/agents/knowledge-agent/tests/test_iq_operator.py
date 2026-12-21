import io
import json
import unittest
from unittest.mock import Mock, patch

from knowledge_agent.iq_operator import (
    API_VERSION,
    ARM,
    CA_POLICIES,
    SOURCE_NAMES,
    OperationStopped,
    _apply,
    _send,
    _verified_target,
    main,
)

SUBSCRIPTION = "10000000-0000-4000-8000-000000000001"
TENANT = "20000000-0000-4000-8000-000000000002"
TARGET = {"subscriptionId": SUBSCRIPTION, "tenantId": TENANT, "state": "Enabled"}
CONFIG = {"subscription_id": SUBSCRIPTION, "tenant_id": TENANT}
SEARCH = "https://synthetic.search.windows.net"


class KnowledgeOperatorTests(unittest.TestCase):
    def test_refuses_to_touch_infrastructure_when_conditional_access_is_enabled(self) -> None:
        reader = Mock()
        reader.get.side_effect = [
            TARGET,
            {"value": [{"state": "disabled"}], "@odata.nextLink": f"{CA_POLICIES}&$skip=1"},
            {"value": [{"state": "enabled"}]},
        ]
        with self.assertRaisesRegex(OperationStopped, "Conditional Access"):
            _verified_target(CONFIG, reader)
        self.assertEqual(reader.get.call_count, 3)
        self.assertEqual(
            reader.get.call_args_list[0].args[0],
            f"{ARM}/subscriptions/{SUBSCRIPTION}?api-version=2022-12-01",
        )

    def test_refuses_mismatched_target_before_reading_tenant_policy(self) -> None:
        reader = Mock()
        reader.get.return_value = TARGET | {"tenantId": SUBSCRIPTION}
        with self.assertRaisesRegex(OperationStopped, "not confirmed"):
            _verified_target(CONFIG, reader)
        self.assertEqual(reader.get.call_count, 1)

    @patch("knowledge_agent.iq_operator._apply")
    @patch("knowledge_agent.iq_operator._verified_target")
    @patch("knowledge_agent.iq_operator.AzureCliCredential")
    @patch("knowledge_agent.iq_operator.Path.read_text", return_value=json.dumps(CONFIG))
    @patch("sys.argv", ["iq_operator", "--config", "private.json", "--stage", "hr", "--apply"])
    def test_apply_cannot_skip_verified_target(
        self, _read: Mock, credential: Mock, verify: Mock, apply: Mock
    ) -> None:
        verify.side_effect = OperationStopped("Conditional Access is enabled.")
        with patch("sys.stderr"):
            self.assertEqual(main(), 2)
        credential.assert_called_once_with(tenant_id=TENANT, process_timeout=30)
        apply.assert_not_called()

    @patch("knowledge_agent.iq_operator._apply")
    @patch("knowledge_agent.iq_operator._body")
    @patch("knowledge_agent.iq_operator.AzureReader")
    @patch("knowledge_agent.iq_operator.AzureCliCredential")
    @patch("knowledge_agent.iq_operator.Path.read_text", return_value=json.dumps(CONFIG))
    @patch("sys.argv", ["iq_operator", "--config", "private.json", "--stage", "hr", "--apply"])
    def test_ca_cli_outcome_is_not_reported_as_a_live_indexer_failure(
        self, _read: Mock, _credential: Mock, reader: Mock, body: Mock, apply: Mock
    ) -> None:
        reader.return_value.get.side_effect = [
            TARGET,
            {"value": [{"state": "enabled"}]},
        ]
        stderr = io.StringIO()
        with patch("sys.stderr", stderr):
            self.assertEqual(main(), 2)
        self.assertIn("Preflight stopped before Search submission", stderr.getvalue())
        self.assertIn("documented as unsupported", stderr.getvalue())
        body.assert_not_called()
        apply.assert_not_called()
        self.assertEqual(reader.return_value.get.call_count, 2)

    def test_conflict_does_not_retry_or_overwrite(self) -> None:
        client = Mock()
        client.send_request.return_value.status_code = 412
        url = f"{SEARCH}/knowledgesources('{SOURCE_NAMES[0]}')?api-version={API_VERSION}"
        with self.assertRaisesRegex(OperationStopped, "Reconcile"):
            _send(client, "PUT", url, {"name": SOURCE_NAMES[0]})
        client.send_request.assert_called_once()
        request = client.send_request.call_args.args[0]
        self.assertEqual(request.headers["If-None-Match"], "*")
        self.assertEqual(request.url, url)

    @patch("knowledge_agent.iq_operator._send")
    def test_kb_waits_for_successful_ingestion_from_all_three_sources(self, send: Mock) -> None:
        success = {
            "kind": "indexedSharePoint",
            "lastSynchronizationState": {
                "status": "success",
                "endTime": "2026-01-01T10:00:00Z",
                "itemsUpdatesFailed": 0,
            },
        }
        name = "knowledge-agent-kb"
        credential = Mock()
        send.side_effect = [success, success, {"kind": "indexedSharePoint"}]
        with self.assertRaisesRegex(OperationStopped, "synchronized"):
            _apply(credential, SEARCH, 3, {"name": name})
        self.assertEqual([call.args[1] for call in send.call_args_list], ["GET", "GET", "GET"])

        send.reset_mock()
        send.side_effect = [success, success, success, {"name": name}]
        _apply(credential, SEARCH, 3, {"name": name})
        self.assertEqual(
            [call.args[1] for call in send.call_args_list],
            ["GET", "GET", "GET", "PUT"],
        )
