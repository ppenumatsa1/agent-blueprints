import unittest
from unittest.mock import Mock, patch

from knowledge_agent.preflight import (
    AzureReader,
    Config,
    ReadFailure,
    check_licenses,
    collect,
    report,
    run,
)

TENANT = "10000000-0000-4000-8000-000000000001"
SUBSCRIPTION = "20000000-0000-4000-8000-000000000002"


def config_raw() -> dict[str, object]:
    return {
        "tenant_id": TENANT,
        "subscription_id": SUBSCRIPTION,
        "personas": {
            "employee_a": "employee-a@example.invalid",
            "employee_b": "employee-b@example.invalid",
            "primary": "primary@example.invalid",
        },
        "preserved_deployments": [],
    }


def license_rows() -> list[dict[str, object]]:
    return [
        {
            "servicePlans": [
                {"servicePlanName": name, "provisioningStatus": "Success"}
                for name in ("SHAREPOINTENTERPRISE", "TEAMS1")
            ]
        }
    ]


class PreflightTests(unittest.TestCase):
    def test_exact_distinct_upns_required(self) -> None:
        for upn in ("employee-a@example.invalid/", "employee-a@example.invalid ", "not-a-upn"):
            raw = config_raw()
            raw["personas"] = {
                "employee_a": upn,
                "employee_b": "employee-b@example.invalid",
                "primary": "primary@example.invalid",
            }
            with self.subTest(upn=upn), self.assertRaises(ValueError):
                Config.parse(raw)

    def test_enabled_ca_blocks_but_does_not_skip_other_reads(self) -> None:
        reader = Mock()
        reader.get.side_effect = [
            {"subscriptionId": SUBSCRIPTION, "tenantId": TENANT, "state": "Enabled"},
            {"value": [{"state": "enabled"}]},
            *[{"value": license_rows()} for _ in range(3)],
            {"allowUserRequestsForAppAccess": True},
        ]
        checks = run(Config.parse(config_raw()), reader)
        indexed = {check.id: check for check in checks}
        self.assertEqual(indexed["indexed-sharepoint-ca"].status, "blocked")
        self.assertEqual(indexed["license-primary"].status, "passed")
        self.assertEqual(indexed["teams-settings"].status, "unverified")
        self.assertFalse(report(checks)["phase_1_accepted"])
        self.assertFalse(report(checks)["authorizes_mutation"])

    def test_guest_upn_is_allowed_and_encoded_in_the_graph_path(self) -> None:
        raw = config_raw()
        guest = "synthetic_example.invalid#EXT#@tenant.example.invalid"
        raw["personas"] = {
            "employee_a": "employee-a@example.invalid",
            "employee_b": "employee-b@example.invalid",
            "primary": guest,
        }
        reader = Mock()
        reader.get.side_effect = ReadFailure(403, "HttpError")
        run(Config.parse(raw), reader)
        urls = [call.args[0] for call in reader.get.call_args_list]
        self.assertTrue(any("synthetic_example.invalid%23EXT%23%40tenant" in url for url in urls))
        self.assertTrue(all("#" not in url for url in urls))

    def test_missing_scope_is_unverified_and_does_not_imply_denial(self) -> None:
        reader = Mock()
        reader.get.side_effect = ReadFailure(403, "HttpError")
        checks = run(Config.parse(config_raw()), reader)
        self.assertTrue(all(check.status == "unverified" for check in checks))
        self.assertTrue(any("HTTP 403" in check.detail for check in checks))

    def test_actual_successful_service_plans_not_marketing_sku(self) -> None:
        self.assertTrue(check_licenses(license_rows()))
        self.assertFalse(
            check_licenses(
                [
                    {
                        "skuPartNumber": "MICROSOFT_365_E7",
                        "servicePlans": [
                            {"servicePlanName": "TEAMS1", "provisioningStatus": "Disabled"}
                        ],
                    }
                ]
            )
        )

    def test_pagination_cannot_forward_credentials(self) -> None:
        for next_link in (
            "https://attacker.invalid/steal",
            "http://graph.microsoft.com/v1.0/items",
            "https://graph.microsoft.com/v1.0/other",
        ):
            reader = Mock()
            reader.get.return_value = {"value": [], "@odata.nextLink": next_link}
            with self.subTest(next_link=next_link), self.assertRaises(ReadFailure):
                collect(reader, "https://graph.microsoft.com/v1.0/items")
            reader.get.assert_called_once()

    def test_duplicate_pages_do_not_loop_forever(self) -> None:
        reader = Mock()
        url = "https://graph.microsoft.com/v1.0/items"
        reader.get.return_value = {"value": [], "@odata.nextLink": url}
        with self.assertRaises(ReadFailure):
            collect(reader, url)
        reader.get.assert_called_once()

    def test_read_url_must_be_canonical_before_token_acquisition(self) -> None:
        token = Mock()
        reader = AzureReader(token)
        for url in (
            "https://graph.microsoft.com.attacker.invalid/users",
            "https://graph.microsoft.com:8443/users",
            "http://graph.microsoft.com/users",
            "https://user:password@graph.microsoft.com/users",
        ):
            with self.subTest(url=url), self.assertRaises(ValueError):
                reader.get(url)
        token.assert_not_called()

    def test_response_body_and_token_not_in_http_error(self) -> None:
        from urllib.error import HTTPError

        reader = AzureReader(lambda _: "sensitive-access-token")
        with patch("urllib.request.OpenerDirector.open") as open_:
            open_.side_effect = HTTPError(
                "https://graph.microsoft.com/v1.0/users", 403, "sensitive-error", {}, None
            )
            with self.assertRaises(ReadFailure) as result:
                reader.get("https://graph.microsoft.com/v1.0/users")
        self.assertEqual(str(result.exception), "Read failed (HTTP 403, HttpError).")


if __name__ == "__main__":
    unittest.main()
