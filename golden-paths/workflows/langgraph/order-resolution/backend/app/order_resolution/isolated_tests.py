"""Pure proposal-rule checks against generated synthetic fixtures, not workflow runs."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, JsonValue, StrictBool

from app.domain.errors import InvalidInput, NotFound
from app.order_resolution.rules import OrderResolutionRules


class FixtureModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class DisplayField(FixtureModel):
    label: str = Field(min_length=1, max_length=120)
    value: str = Field(max_length=256)


class RuleExpectation(FixtureModel):
    proposal_authoritative: StrictBool
    proposed_action: dict[str, JsonValue] | None
    approval_required: StrictBool | None
    failure_code: (
        Literal["policy_evidence_missing", "policy_evidence_conflict", "policy_evidence_invalid"]
        | None
    )


class IsolatedCase(FixtureModel):
    id: str = Field(pattern=r"^ORS-[0-9]{3}(?:-(?:digest-invalid|expired|non-applicable))?$")
    title: str = Field(min_length=1, max_length=160)
    payload: dict[str, JsonValue]
    fields: list[DisplayField] = Field(max_length=8)
    expected: RuleExpectation
    runnable: StrictBool
    not_covered: list[str] = Field(min_length=1, max_length=8)


class IsolatedCatalog(FixtureModel):
    schema_version: Literal["workflow-isolated-tests/1"] = "workflow-isolated-tests/1"
    status: Literal["available", "unavailable"]
    scope: Literal["proposal_rules"] = "proposal_rules"
    scenario_set: Literal["order-resolution-spec/0.1.0"]
    cases: list[IsolatedCase] = Field(max_length=64)


class RuleCheck(FixtureModel):
    name: str
    expected: JsonValue
    observed: JsonValue
    passed: bool


class IsolatedResult(FixtureModel):
    schema_version: Literal["workflow-isolated-test-result/1"] = "workflow-isolated-test-result/1"
    case_id: str
    mode: Literal["isolated"] = "isolated"
    scope: Literal["proposal_rules"] = "proposal_rules"
    status: Literal["passed", "failed", "not_covered"]
    checks: list[RuleCheck]
    not_covered: list[str]
    error_type: Literal["InvalidInput"] | None = None


@lru_cache(maxsize=1)
def load_catalog() -> IsolatedCatalog:
    path = Path(__file__).with_name("isolated_cases.json")
    if path.stat().st_size > 1_000_000:
        raise ValueError("The isolated fixture catalog exceeds its size limit.")
    catalog = IsolatedCatalog.model_validate_json(path.read_text(encoding="utf-8"))
    if len({item.id for item in catalog.cases}) != len(catalog.cases):
        raise ValueError("The isolated fixture catalog contains duplicate IDs.")
    if catalog.status == "unavailable" and catalog.cases:
        raise ValueError("An unavailable fixture catalog cannot contain executable cases.")
    return catalog


def run_case(catalog: IsolatedCatalog, case_id: str) -> IsolatedResult:
    fixture = next((item for item in catalog.cases if item.id == case_id), None)
    if fixture is None:
        raise NotFound("The isolated test case is unavailable.")
    if not fixture.runnable:
        return IsolatedResult(
            case_id=case_id, status="not_covered", checks=[], not_covered=fixture.not_covered
        )
    try:
        normalized = OrderResolutionRules().validate(fixture.payload)
    except InvalidInput:
        return IsolatedResult(
            case_id=case_id,
            status="failed",
            checks=[],
            not_covered=fixture.not_covered,
            error_type="InvalidInput",
        )
    proposal = normalized.get("proposal")
    action = None
    approval = None
    if proposal is not None:
        approval = proposal["approval_required"]
        action = (
            {
                "type": proposal["action"],
                "amount": proposal["amount"],
                "currency": proposal["currency"],
            }
            if proposal["action"] == "partial_refund_10"
            else {"type": proposal["action"], "quantity": 1}
        )
    observed = {
        "proposal_authoritative": proposal is not None,
        "proposed_action": action,
        "approval_required": approval,
        "failure_code": normalized.get("resolution_failure"),
    }
    checks = [
        RuleCheck(
            name=name, expected=expected, observed=observed[name], passed=expected == observed[name]
        )
        for name, expected in fixture.expected.model_dump(mode="json").items()
    ]
    return IsolatedResult(
        case_id=case_id,
        status="passed" if all(check.passed for check in checks) else "failed",
        checks=checks,
        not_covered=fixture.not_covered,
    )
