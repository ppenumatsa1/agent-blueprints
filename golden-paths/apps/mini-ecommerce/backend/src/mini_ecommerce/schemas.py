from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

Status = Literal["Accepted", "Processing", "Scheduled", "Delivered"]
Scenario = Literal["success", "decline"]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class QuantityInput(Input):
    quantity: int = Field(strict=True, ge=1, le=100)


class InventoryInput(Input):
    quantity: int = Field(strict=True, ge=0, le=1_000_000)
    reason: str = Field(min_length=1, max_length=500, pattern=r"\S")


class CheckoutInput(Input):
    payment_scenario: Scenario


class ErrorResponse(BaseModel):
    code: str
    message: str
    correlation_id: str


class PaymentDeclined(ErrorResponse):
    payment_id: UUID
    total_minor: int
    currency: str
    payment_outcome: Literal["decline"] = "decline"


class ProductResponse(BaseModel):
    id: UUID
    sku: str
    name: str
    description: str
    price_minor: int
    currency: str
    stock_qty: int
    image_url: str
    active: bool


class CartItemResponse(BaseModel):
    product_id: UUID
    name: str
    quantity: int
    unit_price_minor: int
    line_total_minor: int
    stock_qty: int


class CartResponse(BaseModel):
    items: list[CartItemResponse]
    subtotal_minor: int
    total_minor: int
    currency: str


class OrderItemResponse(BaseModel):
    product_id: UUID
    name: str
    quantity: int
    unit_price_minor: int
    line_total_minor: int


class StatusEventResponse(BaseModel):
    from_status: Status | None
    to_status: Status
    occurred_at: datetime


class OrderResponse(BaseModel):
    id: UUID
    status: Status
    total_minor: int
    currency: str
    created_at: datetime
    updated_at: datetime
    items: list[OrderItemResponse]
    history: list[StatusEventResponse]


class CheckoutSuccess(BaseModel):
    payment_id: UUID
    order_id: UUID
    status: Literal["Accepted"] = "Accepted"
    total_minor: int
    currency: str
    payment_outcome: Literal["success"] = "success"


class PaymentAttemptResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    order_id: UUID | None
    outcome: Scenario
    scenario: Scenario
    total_minor: int
    currency: str
    created_at: datetime


class AdminOrdersResponse(BaseModel):
    orders: list[OrderResponse]
    attempts: list[PaymentAttemptResponse]


class NotificationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    order_id: UUID
    event_key: str
    message: str
    read_at: datetime | None
    created_at: datetime


class MeResponse(BaseModel):
    id: UUID
    roles: list[Literal["Customer", "Admin"]]
