"""Deterministic synthetic Order Resolution policy; model output is not authority."""

import hashlib
import json
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any


POLICIES = {"late_delivery": "POLICY-LATE@1", "damaged_item": "POLICY-DAMAGED@1"}


def canonical(value: object) -> bytes:
    return json.dumps(
        value, allow_nan=False, ensure_ascii=False, separators=(",", ":"), sort_keys=True
    ).encode("utf-8")


def normalize(payload: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(payload, dict) or not isinstance(payload.get("order"), dict):
        raise ValueError("An order object is required.")
    order = payload["order"]
    evidence = payload.get("policy_evidence")
    if not isinstance(evidence, list):
        raise ValueError("Policy evidence must be an array.")
    for key in ("id", "issue", "currency"):
        if not isinstance(order.get(key), str) or not order[key] or len(order[key]) > 128:
            raise ValueError(f"Order {key} is invalid.")
    if not isinstance(order.get("amount"), str):
        raise ValueError("Order amount must be a decimal string.")
    try:
        amount = Decimal(order["amount"])
    except InvalidOperation as exc:
        raise ValueError("Order amount must be a decimal string.") from exc
    if not amount.is_finite() or amount <= 0 or amount.as_tuple().exponent < -2:
        raise ValueError("Order amount must be positive with at most two decimal places.")
    if order["currency"] != "USD" or order["issue"] not in POLICIES:
        raise ValueError("Unsupported synthetic currency or issue.")
    normalized_order = {
        "id": order["id"],
        "amount": f"{amount:.2f}",
        "currency": order["currency"],
        "issue": order["issue"],
    }
    if order["issue"] == "late_delivery":
        delay = order.get("delay_days")
        if not isinstance(delay, int) or isinstance(delay, bool) or delay <= 3:
            raise ValueError("Late delivery requires a delay greater than three days.")
        normalized_order["delay_days"] = delay
    elif "delay_days" in order:
        raise ValueError("A damaged order cannot include delay days.")
    result: dict[str, Any] = {"order": normalized_order, "policy_evidence": evidence}
    if "summary_intent" in payload:
        if payload["summary_intent"] not in ("order_summary", "payment_summary"):
            raise ValueError("Unsupported summary intent.")
        result["summary_intent"] = payload["summary_intent"]
    encoded = canonical(result)
    if len(encoded) > 16_384:
        raise ValueError("Order payload exceeds its size limit.")
    return json.loads(encoded)


def triage(source: dict[str, Any]) -> dict[str, str]:
    issue = source["order"]["issue"]
    if issue not in POLICIES:
        raise ValueError("Unsupported order issue.")
    return {
        "policy_id": POLICIES[issue],
        "reason_code": "late_delivery_over_3_days" if issue == "late_delivery" else "damaged_item",
    }


def evaluate_policy(source: dict[str, Any], category: dict[str, str]) -> dict[str, Any]:
    if category != triage(source):
        raise ValueError("Triage does not match the order.")
    evidence = source["policy_evidence"]
    if not evidence:
        return {"failure": "policy_evidence_missing"}
    if len(evidence) != 1:
        return {"failure": "policy_evidence_conflict"}
    item = evidence[0]
    required = {
        "policy": category["policy_id"],
        "current": True,
        "applicable": True,
        "digest_valid": True,
    }
    if not isinstance(item, dict) or any(
        item.get(key) is not value if isinstance(value, bool) else item.get(key) != value
        for key, value in required.items()
    ):
        return {"failure": "policy_evidence_invalid"}
    normalized = [required]
    return {"evidence": normalized, "digest": hashlib.sha256(canonical(normalized)).hexdigest()}


def resolve(
    source: dict[str, Any], category: dict[str, str], policy: dict[str, Any]
) -> dict[str, Any]:
    if policy != evaluate_policy(source, category):
        raise ValueError("Policy does not match the order.")
    order = source["order"]
    if "failure" in policy:
        result = {
            "order": order,
            "policy_evidence": source["policy_evidence"],
            "proposal": None,
            "resolution_failure": policy["failure"],
        }
    else:
        late = order["issue"] == "late_delivery"
        amount = Decimal(order["amount"])
        evidence = policy["evidence"]
        proposal = {
            "version": 1,
            "input_digest": hashlib.sha256(
                canonical({"order": order, "policy_evidence": evidence})
            ).hexdigest(),
            "policy_id": category["policy_id"],
            "policy_evidence_digest": policy["digest"],
            "action": "partial_refund_10" if late else "replacement_shipment",
            "destination_id": "synthetic-refund" if late else "synthetic-fulfillment",
            "approval_required": amount >= Decimal("100.00") if late else True,
            "reason_codes": [category["reason_code"]],
        }
        if late:
            proposal["amount"] = f'{(amount * Decimal("0.10")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP):.2f}'
            proposal["currency"] = order["currency"]
        result = {"order": order, "policy_evidence": evidence, "proposal": proposal}
    if "summary_intent" in source:
        result["summary_intent"] = source["summary_intent"]
    if len(canonical(result)) > 16_384:
        raise ValueError("Resolution exceeds its size limit.")
    return result
