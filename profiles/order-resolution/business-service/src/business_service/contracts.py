"""Bounded proof DTOs, matching the unchanged canonical backend projections."""

from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ReadRequest(BaseModel):
    """Identifiers select records; they never confer access."""

    model_config = ConfigDict(extra="forbid")

    case_id: UUID
    order_id: Annotated[
        str, Field(strict=True, min_length=1, max_length=128, pattern=r"^[A-Za-z0-9._:-]+$")
    ]
    run_id: Annotated[str, Field(strict=True, min_length=1, max_length=256)]


class ResumeReviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    case_id: UUID
    handle: Annotated[str, Field(strict=True, min_length=1, max_length=256)]
    proposal_version: Annotated[int, Field(strict=True, ge=1, le=2_147_483_647)]
    decision: Literal["approved", "rejected"]


class ResumeReviewResult(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    authorized: Literal[True]


class OrderSummary(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    order_id: Annotated[str, Field(min_length=1, max_length=128)]
    status: Annotated[str, Field(min_length=1, max_length=128)]
    customer_name: Annotated[str, Field(min_length=1, max_length=256)]


class PaymentSummary(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    order_id: Annotated[str, Field(min_length=1, max_length=128)]
    status: Annotated[str, Field(min_length=1, max_length=128)]
    captured_minor: Annotated[int, Field(ge=0)]
    refunded_minor: Annotated[int, Field(ge=0)]
    currency: Annotated[str, Field(pattern=r"^[A-Z]{3}$")]
    fake_reference: Annotated[str, Field(min_length=1, max_length=256)]
