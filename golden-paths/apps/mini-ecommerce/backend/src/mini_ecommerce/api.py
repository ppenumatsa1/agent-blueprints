import json
import logging
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager
from typing import Annotated, Any
from uuid import UUID, uuid4

from fastapi import Depends, FastAPI, Header, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import Engine, select, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session
from starlette.exceptions import HTTPException as StarletteHTTPException

from mini_ecommerce import service
from mini_ecommerce.auth import EntraTokenVerifier, Principal, TokenVerifier
from mini_ecommerce.config import Settings
from mini_ecommerce.db import build_engine, session_factory
from mini_ecommerce.errors import ApiError
from mini_ecommerce.models import Notification, Order, Payment, Product, User
from mini_ecommerce.schemas import (
    AdminOrdersResponse,
    CartResponse,
    CheckoutInput,
    CheckoutSuccess,
    ErrorResponse,
    InventoryInput,
    MeResponse,
    NotificationResponse,
    OrderResponse,
    PaymentAttemptResponse,
    PaymentDeclined,
    ProductResponse,
    QuantityInput,
)

LOGGER = logging.getLogger("mini_ecommerce")
BEARER = HTTPBearer(auto_error=False)


def create_app(
    settings: Settings,
    *,
    verifier: TokenVerifier | None = None,
    engine: Engine | None = None,
) -> FastAPI:
    database = engine if engine is not None else build_engine(settings)
    sessions = session_factory(database)
    validator = verifier if verifier is not None else EntraTokenVerifier(settings)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        yield
        if engine is None:
            database.dispose()

    errors: dict[int | str, dict[str, Any]] = {
        status: {"model": ErrorResponse} for status in (401, 403, 404, 409, 422, 500, 503)
    }
    app = FastAPI(title="Mini E-commerce API", version="1.0.0", lifespan=lifespan, responses=errors)
    app.state.sessions = sessions
    app.state.engine = database
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "PUT", "DELETE", "POST", "PATCH"],
        allow_headers=["Authorization", "Content-Type", "Idempotency-Key", "X-Correlation-ID"],
        expose_headers=["X-Correlation-ID", "X-Idempotent-Replay"],
    )

    @app.middleware("http")
    async def correlation(request: Request, call_next: Any) -> Response:
        supplied = request.headers.get("X-Correlation-ID", "")
        try:
            correlation_id = str(UUID(supplied))
        except ValueError:
            correlation_id = str(uuid4())
        request.state.correlation_id = correlation_id
        response: Response = await call_next(request)
        response.headers["X-Correlation-ID"] = correlation_id
        LOGGER.info(
            json.dumps(
                {
                    "event": "api_request",
                    "correlation_id": correlation_id,
                    "status_code": response.status_code,
                    "route": getattr(request.scope.get("route"), "path", "unmatched"),
                }
            )
        )
        return response

    def error_response(request: Request, status: int, code: str, message: str) -> JSONResponse:
        correlation_id = getattr(request.state, "correlation_id", str(uuid4()))
        LOGGER.warning(
            json.dumps({"event": "api_error", "code": code, "correlation_id": correlation_id})
        )
        return JSONResponse(
            status_code=status,
            content={"code": code, "message": message, "correlation_id": correlation_id},
            headers={
                "X-Correlation-ID": correlation_id,
                **({"WWW-Authenticate": "Bearer"} if status == 401 else {}),
            },
        )

    @app.exception_handler(ApiError)
    async def application_error(request: Request, exc: ApiError) -> JSONResponse:
        return error_response(request, exc.status, exc.code, exc.message)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        return error_response(request, 422, "validation_error", "Request fields are invalid")

    @app.exception_handler(StarletteHTTPException)
    async def http_error(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        return error_response(request, exc.status_code, "http_error", "Request cannot be served")

    @app.exception_handler(DBAPIError)
    async def database_error(request: Request, exc: DBAPIError) -> JSONResponse:
        return error_response(
            request, 503, "database_unavailable", "Database operation unavailable"
        )

    @app.exception_handler(Exception)
    async def unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        LOGGER.error(json.dumps({"event": "unexpected_error", "error_type": type(exc).__name__}))
        return error_response(request, 500, "internal_error", "Unexpected service failure")

    def get_db() -> Iterator[Session]:
        with sessions.begin() as db:
            yield db

    Database = Annotated[Session, Depends(get_db, scope="function")]

    def actor(
        credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(BEARER)],
    ) -> Principal:
        if credentials is None or credentials.scheme.lower() != "bearer":
            raise ApiError(401, "authentication_required", "Bearer access token required")
        return validator.verify(credentials.credentials)

    Actor = Annotated[Principal, Depends(actor)]

    def admin(principal: Actor) -> Principal:
        if not principal.is_admin:
            raise ApiError(403, "admin_required", "Assigned Admin application role required")
        return principal

    Admin = Annotated[Principal, Depends(admin)]

    def user(db: Database, principal: Actor) -> User:
        return service.current_user(db, principal)

    CurrentUser = Annotated[User, Depends(user)]

    @app.get("/health/live")
    def live() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/health/ready")
    def ready(db: Database) -> dict[str, str]:
        db.execute(text("SELECT 1"))
        return {"status": "ok"}

    prefix = "/api/v1"

    @app.get(f"{prefix}/me", response_model=MeResponse)
    def me(current: CurrentUser, principal: Actor) -> MeResponse:
        return MeResponse(
            id=current.id, roles=["Customer", "Admin"] if principal.is_admin else ["Customer"]
        )

    @app.get(f"{prefix}/products", response_model=list[ProductResponse])
    def products(db: Database, principal: Actor) -> list[ProductResponse]:
        return [
            service.product_response(product)
            for product in db.scalars(
                select(Product).where(Product.active.is_(True)).order_by(Product.sku)
            )
        ]

    @app.get(f"{prefix}/products/{{id}}", response_model=ProductResponse)
    def product(id: UUID, db: Database, principal: Actor) -> ProductResponse:
        return service.product_response(service.get_product(db, id))

    @app.get(f"{prefix}/cart", response_model=CartResponse)
    def cart(db: Database, current: CurrentUser) -> CartResponse:
        return service.cart_response(db, current)

    @app.put(f"{prefix}/cart/items/{{product_id}}", response_model=CartResponse)
    def set_item(
        product_id: UUID, body: QuantityInput, db: Database, current: CurrentUser
    ) -> CartResponse:
        return service.set_cart_item(db, current, product_id, body.quantity)

    @app.delete(f"{prefix}/cart/items/{{product_id}}", response_model=CartResponse)
    def delete_item(product_id: UUID, db: Database, current: CurrentUser) -> CartResponse:
        return service.remove_cart_item(db, current, product_id)

    @app.post(
        f"{prefix}/checkout",
        response_model=CheckoutSuccess,
        status_code=201,
        responses={402: {"model": PaymentDeclined}},
    )
    def checkout(
        body: CheckoutInput,
        request: Request,
        response: Response,
        db: Database,
        current: CurrentUser,
        idempotency_key: Annotated[
            str, Header(alias="Idempotency-Key", min_length=1, max_length=128, pattern=r"^[!-~]+$")
        ],
    ) -> CheckoutSuccess | JSONResponse:
        payment, replay = service.checkout(db, current, idempotency_key, body.payment_scenario)
        headers = {"X-Idempotent-Replay": str(replay).lower()}
        if payment.outcome == "decline":
            result = PaymentDeclined(
                code="payment_declined",
                message="Simulated payment was declined; no order was created",
                correlation_id=request.state.correlation_id,
                payment_id=payment.id,
                total_minor=payment.total_minor,
                currency=payment.currency,
            )
            LOGGER.info(
                json.dumps(
                    {
                        "event": "checkout",
                        "outcome": "decline",
                        "replay": replay,
                        "correlation_id": request.state.correlation_id,
                    }
                )
            )
            return JSONResponse(
                status_code=402, content=result.model_dump(mode="json"), headers=headers
            )
        response.headers.update(headers)
        if payment.order_id is None:
            raise RuntimeError("Successful payment has no order")
        LOGGER.info(
            json.dumps(
                {
                    "event": "checkout",
                    "outcome": "success",
                    "replay": replay,
                    "correlation_id": request.state.correlation_id,
                }
            )
        )
        return CheckoutSuccess(
            payment_id=payment.id,
            order_id=payment.order_id,
            total_minor=payment.total_minor,
            currency=payment.currency,
        )

    @app.get(f"{prefix}/orders", response_model=list[OrderResponse])
    def orders(db: Database, current: CurrentUser) -> list[OrderResponse]:
        return [
            service.order_response(db, order)
            for order in db.scalars(
                select(Order).where(Order.user_id == current.id).order_by(Order.created_at.desc())
            )
        ]

    @app.get(f"{prefix}/orders/{{id}}", response_model=OrderResponse)
    def order(id: UUID, db: Database, current: CurrentUser) -> OrderResponse:
        return service.get_order(db, id, current)

    @app.get(f"{prefix}/notifications", response_model=list[NotificationResponse])
    def notifications(db: Database, current: CurrentUser) -> list[NotificationResponse]:
        return [
            NotificationResponse.model_validate(notification)
            for notification in db.scalars(
                select(Notification)
                .where(Notification.user_id == current.id)
                .order_by(Notification.created_at.desc())
            )
        ]

    @app.get(f"{prefix}/admin/orders", response_model=AdminOrdersResponse)
    def admin_orders(db: Database, principal: Admin) -> AdminOrdersResponse:
        return AdminOrdersResponse(
            orders=[
                service.order_response(db, order)
                for order in db.scalars(select(Order).order_by(Order.created_at.desc()))
            ],
            attempts=[
                PaymentAttemptResponse.model_validate(payment)
                for payment in db.scalars(select(Payment).order_by(Payment.created_at.desc()))
            ],
        )

    @app.get(f"{prefix}/admin/orders/{{id}}", response_model=OrderResponse)
    def admin_order(id: UUID, db: Database, principal: Admin) -> OrderResponse:
        return service.get_order(db, id, None)

    @app.get(f"{prefix}/admin/inventory", response_model=list[ProductResponse])
    def inventory(db: Database, principal: Admin) -> list[ProductResponse]:
        return [
            service.product_response(product)
            for product in db.scalars(select(Product).order_by(Product.sku))
        ]

    @app.patch(f"{prefix}/admin/products/{{id}}/inventory", response_model=ProductResponse)
    def adjust(id: UUID, body: InventoryInput, db: Database, principal: Admin) -> ProductResponse:
        return service.adjust_inventory(db, service.current_user(db, principal), id, body)

    return app
