import hashlib
import json
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any

from app.domain.errors import InvalidInput

_POLICY_BY_ISSUE = {
    "late_delivery": "POLICY-LATE@1",
    "damaged_item": "POLICY-DAMAGED@1",
}
POLICY_FAILURE_CODES = frozenset(
    {"policy_evidence_missing", "policy_evidence_conflict", "policy_evidence_invalid"}
)


def _canonical(value: object) -> bytes:
    return json.dumps(
        value,
        allow_nan=False,
        ensure_ascii=False,
        separators=(",", ":"),
        sort_keys=True,
    ).encode("utf-8")


def _required_string(value: object, name: str) -> str:
    if not isinstance(value, str) or not value or len(value) > 128:
        raise InvalidInput(f"{name} must be a non-empty string of at most 128 characters.")
    return value


def _summary_intent(value: object) -> str:
    if not isinstance(value, str) or value not in ("order_summary", "payment_summary"):
        raise InvalidInput("summary_intent must be order_summary or payment_summary.")
    return value


def _valid_policy_evidence(evidence: list[Any], policy_id: str) -> list[dict[str, object]] | None:
    if len(evidence) != 1 or not isinstance(evidence[0], dict):
        return None
    item = evidence[0]
    if (
        item.get("policy") != policy_id
        or item.get("current") is not True
        or item.get("applicable") is not True
        or item.get("digest_valid") is not True
    ):
        return None
    return [
        {
            "policy": policy_id,
            "current": True,
            "applicable": True,
            "digest_valid": True,
        }
    ]


class OrderResolutionRules:
    """Evaluate the deterministic synthetic profile in distinct workflow stages."""

    def normalize_input(self, payload: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(payload, dict):
            raise InvalidInput("The payload must be a JSON object.")
        order = payload.get("order")
        evidence = payload.get("policy_evidence")
        if not isinstance(order, dict):
            raise InvalidInput("order must be a JSON object.")
        if not isinstance(evidence, list):
            raise InvalidInput("policy_evidence must be a JSON array.")

        order_id = _required_string(order.get("id"), "order.id")
        issue = _required_string(order.get("issue"), "order.issue")
        currency = _required_string(order.get("currency"), "order.currency")
        amount_value = order.get("amount")
        if not isinstance(amount_value, str):
            raise InvalidInput("order.amount must be a decimal string.")
        try:
            amount = Decimal(amount_value)
        except InvalidOperation as exc:
            raise InvalidInput("order.amount must be a decimal string.") from exc
        if not amount.is_finite() or amount <= 0 or amount.as_tuple().exponent < -2:
            raise InvalidInput("order.amount must be a positive two-decimal amount.")
        if currency != "USD":
            raise InvalidInput("Only USD is supported by the synthetic profile.")

        if issue == "late_delivery":
            delay_days = order.get("delay_days")
            if not isinstance(delay_days, int) or isinstance(delay_days, bool) or delay_days <= 3:
                raise InvalidInput("late_delivery requires an integer delay_days greater than 3.")
        elif issue == "damaged_item":
            if "delay_days" in order:
                raise InvalidInput("damaged_item does not accept delay_days.")
            delay_days = None
        else:
            raise InvalidInput("The issue is not supported by this Order Resolution profile.")

        normalized_order: dict[str, object] = {
            "id": order_id,
            "amount": f"{amount:.2f}",
            "currency": currency,
            "issue": issue,
        }
        if delay_days is not None:
            normalized_order["delay_days"] = delay_days
        normalized = {"order": normalized_order, "policy_evidence": evidence}
        if "summary_intent" in payload:
            normalized["summary_intent"] = _summary_intent(payload["summary_intent"])
        encoded = _canonical(normalized)
        if len(encoded) > 16_384:
            raise InvalidInput("The payload exceeds the 16 KiB limit.")
        return json.loads(encoded)

    def request_identity(self, source: dict[str, Any]) -> dict[str, Any]:
        """Ignore only extras on one valid item; graph stages still evaluate the source."""
        policy_id = _POLICY_BY_ISSUE[source["order"]["issue"]]
        evidence = _valid_policy_evidence(source["policy_evidence"], policy_id)
        if evidence is None:
            return source
        return {**source, "policy_evidence": evidence}

    def triage(self, source: dict[str, Any]) -> dict[str, str]:
        issue = source["order"]["issue"]
        if issue == "late_delivery":
            return {
                "policy_id": _POLICY_BY_ISSUE[issue],
                "reason_code": "late_delivery_over_3_days",
            }
        if issue == "damaged_item":
            return {"policy_id": _POLICY_BY_ISSUE[issue], "reason_code": "damaged_item"}
        raise InvalidInput("The issue is not supported by this Order Resolution profile.")

    def evaluate_policy(self, source: dict[str, Any], triage: dict[str, str]) -> dict[str, Any]:
        if triage != self.triage(source):
            raise InvalidInput("The triage result does not match the stored order.")
        evidence = source["policy_evidence"]
        if not evidence:
            return {"failure": "policy_evidence_missing"}
        if len(evidence) != 1:
            return {"failure": "policy_evidence_conflict"}
        normalized_evidence = _valid_policy_evidence(evidence, triage["policy_id"])
        if normalized_evidence is None:
            return {"failure": "policy_evidence_invalid"}
        return {
            "evidence": normalized_evidence,
            "digest": hashlib.sha256(_canonical(normalized_evidence)).hexdigest(),
        }

    def resolve(
        self, source: dict[str, Any], triage: dict[str, str], policy: dict[str, Any]
    ) -> dict[str, Any]:
        if policy != self.evaluate_policy(source, triage):
            raise InvalidInput("The policy result does not match the stored evidence.")
        order = source["order"]
        if "failure" in policy:
            return self._with_summary_intent(
                source, self._failure(order, source["policy_evidence"], policy["failure"])
            )

        amount = Decimal(order["amount"])
        if order["issue"] == "late_delivery":
            action = "partial_refund_10"
            action_amount = (amount * Decimal("0.10")).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
            approval_required = amount >= Decimal("100.00")
        else:
            action = "replacement_shipment"
            action_amount = None
            approval_required = True

        evidence = policy["evidence"]
        input_digest = hashlib.sha256(
            _canonical({"order": order, "policy_evidence": evidence})
        ).hexdigest()
        proposal: dict[str, object] = {
            "version": 1,
            "input_digest": input_digest,
            "policy_id": triage["policy_id"],
            "policy_evidence_digest": policy["digest"],
            "action": action,
            "destination_id": (
                "synthetic-refund" if action == "partial_refund_10" else "synthetic-fulfillment"
            ),
            "approval_required": approval_required,
            "reason_codes": [triage["reason_code"]],
        }
        if action_amount is not None:
            proposal["amount"] = f"{action_amount:.2f}"
            proposal["currency"] = order["currency"]
        normalized = {
            "order": order,
            "policy_evidence": evidence,
            "proposal": proposal,
        }
        return self._with_summary_intent(source, normalized)

    @staticmethod
    def _with_summary_intent(source: dict[str, Any], result: dict[str, Any]) -> dict[str, Any]:
        if "summary_intent" in source:
            result["summary_intent"] = _summary_intent(source["summary_intent"])
        if len(_canonical(result)) > 16_384:
            raise InvalidInput("The payload exceeds the 16 KiB limit.")
        return result

    def validate(self, payload: dict[str, Any]) -> dict[str, Any]:
        source = self.normalize_input(payload)
        triage = self.triage(source)
        policy = self.evaluate_policy(source, triage)
        return self.resolve(source, triage, policy)

    @staticmethod
    def _failure(order: dict[str, object], evidence: list[object], code: str) -> dict[str, Any]:
        return {
            "order": order,
            "policy_evidence": evidence,
            "proposal": None,
            "resolution_failure": code,
        }
