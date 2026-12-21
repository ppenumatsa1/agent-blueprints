from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from threading import Barrier
from uuid import UUID

import pytest
from conftest import TestTokens
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker
from test_checkout import add, pay, product

from mini_ecommerce.fulfillment import FulfillmentRepository
from mini_ecommerce.models import Notification, Order, StatusEvent


def test_paid_sequence_has_one_event_and_notification_per_state_and_no_replay(
    client: TestClient, tokens: TestTokens, sessions: sessionmaker[Session]
) -> None:
    item = product(client, tokens)
    add(client, tokens, item["id"])
    result = pay(client, tokens).json()
    repository = FulfillmentRepository(sessions)
    cutoff = datetime.now(UTC) + timedelta(seconds=1)
    expected = "Accepted"
    for next_status in ("Processing", "Scheduled", "Delivered"):
        candidates = repository.list_candidates(before=cutoff, limit=100)
        assert [(candidate.order_id, candidate.status) for candidate in candidates] == [
            (result["order_id"], expected)
        ]
        assert candidates[0].payment_succeeded
        arguments = {
            "order_id": result["order_id"],
            "expected_status": expected,
            "next_status": next_status,
            "before": cutoff,
            "occurred_at": cutoff,
            "event_key": f"fulfillment:{result['order_id']}:{next_status}",
            "message": f"Your simulated order is {next_status}.",
        }
        assert repository.advance(**arguments)
        assert not repository.advance(**arguments)
        assert repository.list_candidates(before=cutoff, limit=100) == []
        expected = next_status
        cutoff += timedelta(seconds=60)
    assert repository.list_candidates(before=cutoff, limit=100) == []
    with sessions() as db:
        order = db.get(Order, UUID(result["order_id"]))
        assert order.status == "Delivered"
        assert db.scalar(select(func.count()).select_from(StatusEvent)) == 4
        assert db.scalar(select(func.count()).select_from(Notification)) == 4


def test_decline_is_never_candidate_and_illegal_transition_fails(
    client: TestClient, tokens: TestTokens, sessions: sessionmaker[Session]
) -> None:
    item = product(client, tokens)
    add(client, tokens, item["id"])
    assert pay(client, tokens, scenario="decline").status_code == 402
    repository = FulfillmentRepository(sessions)
    cutoff = datetime.now(UTC) + timedelta(minutes=1)
    assert repository.list_candidates(before=cutoff, limit=100) == []
    accepted = pay(client, tokens, key="new-success").json()
    with pytest.raises(ValueError, match="Invalid fulfillment"):
        repository.advance(
            order_id=accepted["order_id"],
            expected_status="Accepted",
            next_status="Delivered",
            before=cutoff,
            occurred_at=cutoff,
            event_key=f"fulfillment:{accepted['order_id']}:Delivered",
            message="Illegal skipped step",
        )


def test_concurrent_ticks_share_atomic_transition(
    client: TestClient, tokens: TestTokens, sessions: sessionmaker[Session]
) -> None:
    item = product(client, tokens)
    add(client, tokens, item["id"])
    order_id = pay(client, tokens).json()["order_id"]
    repository = FulfillmentRepository(sessions)
    cutoff = datetime.now(UTC) + timedelta(minutes=1)
    barrier = Barrier(2)

    def tick(_: int) -> bool:
        barrier.wait(timeout=10)
        return repository.advance(
            order_id=order_id,
            expected_status="Accepted",
            next_status="Processing",
            before=cutoff,
            occurred_at=cutoff,
            event_key=f"fulfillment:{order_id}:Processing",
            message="Your simulated order is processing.",
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(tick, range(2))) == [False, True]
    with sessions() as db:
        assert db.scalar(select(func.count()).select_from(StatusEvent)) == 2
        assert db.scalar(select(func.count()).select_from(Notification)) == 2


def test_database_rejects_noninitial_null_from_status(
    client: TestClient, tokens: TestTokens, sessions: sessionmaker[Session]
) -> None:
    item = product(client, tokens)
    add(client, tokens, item["id"])
    order_id = pay(client, tokens).json()["order_id"]
    with pytest.raises(IntegrityError), sessions.begin() as db:
        db.add(StatusEvent(order_id=UUID(order_id), from_status=None, to_status="Delivered"))
        db.flush()
    with sessions() as db:
        assert db.scalar(select(func.count()).select_from(StatusEvent)) == 1
