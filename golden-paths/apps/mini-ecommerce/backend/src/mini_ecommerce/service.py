import hashlib
import json
from datetime import UTC, datetime
from typing import cast
from uuid import UUID, uuid4

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from mini_ecommerce.auth import Principal
from mini_ecommerce.errors import ApiError
from mini_ecommerce.models import (
    Cart,
    CartItem,
    InventoryAdjustment,
    Notification,
    Order,
    OrderItem,
    Payment,
    Product,
    StatusEvent,
    User,
)
from mini_ecommerce.schemas import (
    CartItemResponse,
    CartResponse,
    InventoryInput,
    OrderItemResponse,
    OrderResponse,
    ProductResponse,
    Scenario,
    Status,
    StatusEventResponse,
)


def current_user(db: Session, principal: Principal) -> User:
    db.execute(
        insert(User)
        .values(id=uuid4(), tenant_id=principal.tenant_id, object_id=principal.object_id)
        .on_conflict_do_nothing(index_elements=["tenant_id", "object_id"])
    )
    # This lock serializes cart edits and checkouts for one validated identity,
    # including concurrent first-login and same-key submissions.
    return db.scalars(
        select(User)
        .where(User.tenant_id == principal.tenant_id, User.object_id == principal.object_id)
        .with_for_update()
    ).one()


def product_response(product: Product) -> ProductResponse:
    return ProductResponse(
        id=product.id,
        sku=product.sku,
        name=product.name,
        description=product.description,
        price_minor=product.price_minor,
        currency=product.currency,
        stock_qty=product.stock_qty,
        image_url=f"/products/{product.image_filename}",
        active=product.active,
    )


def get_product(db: Session, product_id: UUID, *, admin: bool = False) -> Product:
    statement = select(Product).where(Product.id == product_id)
    if not admin:
        statement = statement.where(Product.active.is_(True))
    product = db.scalar(statement)
    if product is None:
        raise ApiError(404, "not_found", "Product not found")
    return product


def get_cart(db: Session, user: User) -> Cart:
    cart = db.scalar(select(Cart).where(Cart.user_id == user.id))
    if cart is None:
        cart = Cart(user_id=user.id)
        db.add(cart)
        db.flush()
    return cart


def cart_response(db: Session, user: User) -> CartResponse:
    cart = get_cart(db, user)
    items = [
        CartItemResponse(
            product_id=product.id,
            name=product.name,
            quantity=item.quantity,
            unit_price_minor=product.price_minor,
            line_total_minor=product.price_minor * item.quantity,
            stock_qty=product.stock_qty if product.active else 0,
        )
        for item, product in db.execute(
            select(CartItem, Product)
            .join(Product, Product.id == CartItem.product_id)
            .where(CartItem.cart_id == cart.id)
            .order_by(Product.id)
        )
    ]
    total = sum(item.line_total_minor for item in items)
    return CartResponse(items=items, subtotal_minor=total, total_minor=total, currency="USD")


def set_cart_item(db: Session, user: User, product_id: UUID, quantity: int) -> CartResponse:
    product = get_product(db, product_id)
    if product.currency != "USD":
        raise ApiError(409, "unsupported_currency", "Only USD products can be purchased")
    cart = get_cart(db, user)
    db.execute(
        insert(CartItem)
        .values(cart_id=cart.id, product_id=product_id, quantity=quantity)
        .on_conflict_do_update(
            index_elements=["cart_id", "product_id"], set_={"quantity": quantity}
        )
    )
    cart.updated_at = datetime.now(UTC)
    db.flush()
    return cart_response(db, user)


def remove_cart_item(db: Session, user: User, product_id: UUID) -> CartResponse:
    cart = get_cart(db, user)
    db.execute(
        delete(CartItem).where(CartItem.cart_id == cart.id, CartItem.product_id == product_id)
    )
    cart.updated_at = datetime.now(UTC)
    db.flush()
    return cart_response(db, user)


def checkout(db: Session, user: User, key: str, scenario: Scenario) -> tuple[Payment, bool]:
    existing = db.scalar(
        select(Payment).where(Payment.user_id == user.id, Payment.idempotency_key == key)
    )
    if existing is not None:
        if existing.scenario != scenario:
            raise ApiError(
                409, "idempotency_conflict", "Key was already used for a different intent"
            )
        return existing, True

    cart = get_cart(db, user)
    rows = list(
        db.execute(
            select(CartItem, Product)
            .join(Product, Product.id == CartItem.product_id)
            .where(CartItem.cart_id == cart.id)
            .order_by(Product.id)
            .with_for_update(of=Product)
        )
    )
    if not rows:
        raise ApiError(409, "empty_cart", "Add products before checking out")
    for item, product in rows:
        if not product.active or item.quantity > product.stock_qty:
            raise ApiError(409, "insufficient_stock", "One or more products are unavailable")
        if product.currency != "USD":
            raise ApiError(409, "unsupported_currency", "Only USD products can be purchased")
    total = sum(item.quantity * product.price_minor for item, product in rows)
    fingerprint = hashlib.sha256(
        json.dumps(
            {
                "scenario": scenario,
                "currency": "USD",
                "items": [
                    [str(product.id), item.quantity, product.price_minor] for item, product in rows
                ],
            },
            sort_keys=True,
            separators=(",", ":"),
        ).encode()
    ).hexdigest()

    order: Order | None = None
    if scenario == "success":
        order = Order(
            user_id=user.id,
            status="Accepted",
            total_minor=total,
            currency="USD",
            idempotency_key=key,
        )
        db.add(order)
        db.flush()
        for item, product in rows:
            product.stock_qty -= item.quantity
            db.add(
                OrderItem(
                    order_id=order.id,
                    product_id=product.id,
                    name=product.name,
                    quantity=item.quantity,
                    unit_price_minor=product.price_minor,
                )
            )
        db.add(StatusEvent(order_id=order.id, from_status=None, to_status="Accepted"))
        db.add(
            Notification(
                user_id=user.id,
                order_id=order.id,
                event_key=f"checkout:{order.id}:Accepted",
                message="Your simulated order was accepted.",
            )
        )
        db.execute(delete(CartItem).where(CartItem.cart_id == cart.id))
        cart.updated_at = datetime.now(UTC)
    payment = Payment(
        user_id=user.id,
        order_id=order.id if order else None,
        idempotency_key=key,
        request_fingerprint=fingerprint,
        scenario=scenario,
        outcome=scenario,
        total_minor=total,
        currency="USD",
    )
    db.add(payment)
    db.flush()
    return payment, False


def order_response(db: Session, order: Order) -> OrderResponse:
    items = [
        OrderItemResponse(
            product_id=item.product_id,
            name=item.name,
            quantity=item.quantity,
            unit_price_minor=item.unit_price_minor,
            line_total_minor=item.quantity * item.unit_price_minor,
        )
        for item in db.scalars(
            select(OrderItem).where(OrderItem.order_id == order.id).order_by(OrderItem.product_id)
        )
    ]
    history = [
        StatusEventResponse(
            from_status=cast(Status | None, event.from_status),
            to_status=cast(Status, event.to_status),
            occurred_at=event.occurred_at,
        )
        for event in db.scalars(
            select(StatusEvent)
            .where(StatusEvent.order_id == order.id)
            .order_by(StatusEvent.occurred_at, StatusEvent.id)
        )
    ]
    return OrderResponse(
        id=order.id,
        status=cast(Status, order.status),
        total_minor=order.total_minor,
        currency=order.currency,
        created_at=order.created_at,
        updated_at=order.updated_at,
        items=items,
        history=history,
    )


def get_order(db: Session, order_id: UUID, user: User | None) -> OrderResponse:
    statement = select(Order).where(Order.id == order_id)
    if user is not None:
        statement = statement.where(Order.user_id == user.id)
    order = db.scalar(statement)
    if order is None:
        raise ApiError(404, "not_found", "Order not found")
    return order_response(db, order)


def adjust_inventory(
    db: Session, user: User, product_id: UUID, adjustment: InventoryInput
) -> ProductResponse:
    product = db.scalar(select(Product).where(Product.id == product_id).with_for_update())
    if product is None:
        raise ApiError(404, "not_found", "Product not found")
    product.stock_qty = adjustment.quantity
    db.add(
        InventoryAdjustment(
            product_id=product.id,
            actor_id=user.id,
            quantity=adjustment.quantity,
            reason=adjustment.reason,
        )
    )
    db.flush()
    return product_response(product)
