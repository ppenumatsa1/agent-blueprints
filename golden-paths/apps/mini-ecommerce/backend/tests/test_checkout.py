from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from typing import Any
from uuid import UUID

import pytest
from conftest import TestTokens
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from mini_ecommerce.models import Notification, Order, Payment, Product, StatusEvent

BASE = "/api/v1"


def product(client: TestClient, tokens: TestTokens) -> dict[str, Any]:
    return client.get(f"{BASE}/products", headers=tokens.headers()).json()[0]


def add(
    client: TestClient, tokens: TestTokens, id: str, quantity: int = 2, person: str = "alice"
) -> dict[str, Any]:
    response = client.put(
        f"{BASE}/cart/items/{id}", json={"quantity": quantity}, headers=tokens.headers(person)
    )
    assert response.status_code == 200
    return response.json()


def pay(
    client: TestClient,
    tokens: TestTokens,
    key: str = "checkout-1",
    scenario: str = "success",
    person: str = "alice",
) -> Any:
    return client.post(
        f"{BASE}/checkout",
        json={"payment_scenario": scenario},
        headers={**tokens.headers(person), "Idempotency-Key": key},
    )


def test_cart_totals_updates_removal_and_success(
    client: TestClient, tokens: TestTokens, sessions: sessionmaker[Session]
) -> None:
    item = product(client, tokens)
    cart = add(client, tokens, item["id"], 3)
    assert cart["total_minor"] == cart["subtotal_minor"] == item["price_minor"] * 3
    assert add(client, tokens, item["id"], 2)["items"][0]["quantity"] == 2
    response = pay(client, tokens)
    assert response.status_code == 201
    result = response.json()
    assert result["total_minor"] == item["price_minor"] * 2
    assert result["status"] == "Accepted"
    assert client.get(f"{BASE}/cart", headers=tokens.headers()).json()["items"] == []
    detail = client.get(f"{BASE}/orders/{result['order_id']}", headers=tokens.headers()).json()
    assert detail["history"][0]["to_status"] == "Accepted"
    assert detail["items"][0]["unit_price_minor"] == item["price_minor"]
    assert len(client.get(f"{BASE}/notifications", headers=tokens.headers()).json()) == 1
    with sessions() as db:
        assert db.get(Product, UUID(item["id"])).stock_qty == item["stock_qty"] - 2
        assert db.scalar(select(func.count()).select_from(Payment)) == 1
    add(client, tokens, item["id"])
    removed = client.delete(f"{BASE}/cart/items/{item['id']}", headers=tokens.headers())
    assert removed.json()["total_minor"] == 0


def test_success_replays_after_cart_changes_and_conflicts_on_new_scenario(
    client: TestClient, tokens: TestTokens, sessions: sessionmaker[Session]
) -> None:
    item = product(client, tokens)
    add(client, tokens, item["id"])
    first = pay(client, tokens)
    add(client, tokens, item["id"], 1)
    replay = pay(client, tokens)
    assert replay.status_code == 201
    assert replay.json() == first.json()
    assert replay.headers["X-Idempotent-Replay"] == "true"
    assert client.get(f"{BASE}/cart", headers=tokens.headers()).json()["items"][0]["quantity"] == 1
    assert pay(client, tokens, scenario="decline").status_code == 409
    with sessions() as db:
        assert db.scalar(select(func.count()).select_from(Order)) == 1
        assert db.scalar(select(func.count()).select_from(StatusEvent)) == 1
        assert db.get(Product, UUID(item["id"])).stock_qty == item["stock_qty"] - 2


def test_decline_is_durable_and_has_no_order_or_inventory_effect(
    client: TestClient, tokens: TestTokens, sessions: sessionmaker[Session]
) -> None:
    item = product(client, tokens)
    add(client, tokens, item["id"])
    first = pay(client, tokens, scenario="decline")
    assert first.status_code == 402
    add(client, tokens, item["id"], 3)
    replay = pay(client, tokens, scenario="decline")
    assert replay.status_code == 402
    assert replay.json()["payment_id"] == first.json()["payment_id"]
    assert replay.json()["total_minor"] == first.json()["total_minor"]
    assert replay.headers["X-Idempotent-Replay"] == "true"
    assert pay(client, tokens, scenario="success").status_code == 409
    with sessions() as db:
        assert db.get(Product, UUID(item["id"])).stock_qty == item["stock_qty"]
        for model in (Order, StatusEvent, Notification):
            assert db.scalar(select(func.count()).select_from(model)) == 0
        assert db.scalar(select(func.count()).select_from(Payment)) == 1
    attempts = client.get(f"{BASE}/admin/orders", headers=tokens.headers("admin")).json()
    assert attempts["orders"] == []
    assert attempts["attempts"][0]["outcome"] == "decline"


@pytest.mark.parametrize("quantity", [0, -1, 101, 1.5, True, "2"])
def test_invalid_quantities_rejected(client: TestClient, tokens: TestTokens, quantity: Any) -> None:
    item = product(client, tokens)
    response = client.put(
        f"{BASE}/cart/items/{item['id']}", json={"quantity": quantity}, headers=tokens.headers()
    )
    assert response.status_code == 422
    assert set(response.json()) == {"code", "message", "correlation_id"}


def test_rejects_browser_totals_empty_cart_and_stock_without_partial_effect(
    client: TestClient, tokens: TestTokens, sessions: sessionmaker[Session]
) -> None:
    assert pay(client, tokens).status_code == 409
    item = product(client, tokens)
    add(client, tokens, item["id"], item["stock_qty"] + 1)
    assert pay(client, tokens).status_code == 409
    response = client.post(
        f"{BASE}/checkout",
        json={"payment_scenario": "success", "total_minor": 1},
        headers={**tokens.headers(), "Idempotency-Key": "tampered"},
    )
    assert response.status_code == 422
    with sessions() as db:
        assert db.get(Product, UUID(item["id"])).stock_qty == item["stock_qty"]
        assert db.scalar(select(func.count()).select_from(Payment)) == 0


def test_concurrent_same_key_has_exactly_one_effect(
    client: TestClient, tokens: TestTokens, sessions: sessionmaker[Session]
) -> None:
    item = product(client, tokens)
    add(client, tokens, item["id"], 1)
    barrier = Barrier(4)

    def submit(_: int) -> Any:
        barrier.wait(timeout=10)
        return pay(client, tokens)

    with ThreadPoolExecutor(max_workers=4) as pool:
        responses = list(pool.map(submit, range(4)))
    assert [response.status_code for response in responses] == [201] * 4
    assert len({response.json()["order_id"] for response in responses}) == 1
    with sessions() as db:
        assert db.get(Product, UUID(item["id"])).stock_qty == item["stock_qty"] - 1
        assert db.scalar(select(func.count()).select_from(Payment)) == 1
        assert db.scalar(select(func.count()).select_from(Notification)) == 1


def test_concurrent_customers_cannot_oversell_last_unit(
    client: TestClient, tokens: TestTokens, sessions: sessionmaker[Session]
) -> None:
    item = product(client, tokens)
    response = client.patch(
        f"{BASE}/admin/products/{item['id']}/inventory",
        json={"quantity": 1, "reason": "Synthetic last-unit concurrency case"},
        headers=tokens.headers("admin"),
    )
    assert response.status_code == 200
    for person in ("alice", "bob"):
        add(client, tokens, item["id"], 1, person)
    barrier = Barrier(2)

    def submit(person: str) -> Any:
        barrier.wait(timeout=10)
        return pay(client, tokens, person=person)

    with ThreadPoolExecutor(max_workers=2) as pool:
        responses = list(pool.map(submit, ("alice", "bob")))
    assert sorted(response.status_code for response in responses) == [201, 409]
    with sessions() as db:
        assert db.get(Product, UUID(item["id"])).stock_qty == 0
        assert db.scalar(select(func.count()).select_from(Order)) == 1


def test_same_key_for_different_customers_is_independent(
    client: TestClient, tokens: TestTokens, sessions: sessionmaker[Session]
) -> None:
    item = product(client, tokens)
    for person in ("alice", "bob"):
        add(client, tokens, item["id"], 1, person)
    alice = pay(client, tokens)
    bob = pay(client, tokens, person="bob")
    assert alice.status_code == bob.status_code == 201
    assert alice.json()["order_id"] != bob.json()["order_id"]
    with sessions() as db:
        assert db.get(Product, UUID(item["id"])).stock_qty == item["stock_qty"] - 2
        assert db.scalar(select(func.count()).select_from(Payment)) == 2
