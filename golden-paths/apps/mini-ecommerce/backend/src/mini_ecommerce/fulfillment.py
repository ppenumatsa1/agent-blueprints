from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from mini_ecommerce.config import DatabaseSettings
from mini_ecommerce.db import build_engine, session_factory
from mini_ecommerce.models import Notification, Order, Payment, StatusEvent

TRANSITIONS = {"Accepted": "Processing", "Processing": "Scheduled", "Scheduled": "Delivered"}


@dataclass(frozen=True)
class Candidate:
    order_id: str
    status: str
    payment_succeeded: bool


class FulfillmentRepository:
    def __init__(self, sessions: sessionmaker[Session]) -> None:
        self.sessions = sessions

    def list_candidates(self, *, before: datetime, limit: int) -> Sequence[Candidate]:
        if before.tzinfo is None or not 1 <= limit <= 1000:
            raise ValueError("An aware UTC cutoff and a limit in 1..1000 are required")
        with self.sessions() as db:
            return [
                Candidate(str(order.id), order.status, True)
                for order in db.scalars(
                    select(Order)
                    .join(Payment, Payment.order_id == Order.id)
                    .where(
                        Payment.outcome == "success",
                        Order.status.in_(TRANSITIONS),
                        Order.updated_at < before,
                    )
                    .order_by(Order.updated_at, Order.id)
                    .limit(limit)
                )
            ]

    def advance(
        self,
        *,
        order_id: str,
        expected_status: str,
        next_status: str,
        before: datetime,
        occurred_at: datetime,
        event_key: str,
        message: str,
    ) -> bool:
        identifier = UUID(order_id)
        if (
            TRANSITIONS.get(expected_status) != next_status
            or event_key != f"fulfillment:{identifier}:{next_status}"
            or before.tzinfo is None
            or occurred_at.tzinfo is None
            or occurred_at < before
            or not 1 <= len(message) <= 500
        ):
            raise ValueError("Invalid fulfillment transition")
        with self.sessions.begin() as db:
            order = db.scalar(
                select(Order)
                .join(Payment, Payment.order_id == Order.id)
                .where(
                    Order.id == identifier,
                    Order.status == expected_status,
                    Order.updated_at < before,
                    Payment.outcome == "success",
                )
                .with_for_update(of=Order)
            )
            if order is None:
                return False
            order.status = next_status
            order.updated_at = occurred_at
            db.add(
                StatusEvent(
                    order_id=order.id,
                    from_status=expected_status,
                    to_status=next_status,
                    occurred_at=occurred_at,
                )
            )
            db.add(
                Notification(
                    user_id=order.user_id,
                    order_id=order.id,
                    event_key=event_key,
                    message=message,
                    created_at=occurred_at,
                )
            )
            return True


@contextmanager
def repository_from_environment() -> Iterator[FulfillmentRepository]:
    engine = build_engine(DatabaseSettings())
    try:
        yield FulfillmentRepository(session_factory(engine))
    finally:
        engine.dispose()
