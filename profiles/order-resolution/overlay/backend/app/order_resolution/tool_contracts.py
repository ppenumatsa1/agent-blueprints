"""Portable request, response and binding types for the order read tools."""

from dataclasses import dataclass
from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ReadRequest(BaseModel):
    """Target claims must match independently verified server-side authority."""

    model_config = ConfigDict(extra="forbid")

    case_id: UUID
    order_id: Annotated[
        str,
        Field(strict=True, min_length=1, max_length=128, pattern=r"^[A-Za-z0-9._:-]+$"),
    ]
    run_id: Annotated[str, Field(strict=True, min_length=1, max_length=256)]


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


@dataclass(frozen=True)
class VerifiedReadBinding:
    """Data from a verifier; constructing this object does not itself establish trust."""

    tenant_id: str
    subject: str
    case_id: UUID
    order_id: str
    conversation_id: str
    channel: str
    run_id: str
    purpose: str
    issued_at: datetime
    expires_at: datetime
