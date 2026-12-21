"""One bounded tick, with transactional effect safety delegated to persistence."""

import json
import logging
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Protocol

LOGGER = logging.getLogger("mini_ecommerce.fulfillment")
NEXT_STATUS = {
    "Accepted": "Processing",
    "Processing": "Scheduled",
    "Scheduled": "Delivered",
}


class Candidate(Protocol):
    @property
    def order_id(self) -> str: ...

    @property
    def status(self) -> str: ...

    @property
    def payment_succeeded(self) -> bool: ...


class FulfillmentRepository(Protocol):
    """Backend-owned adapter; all three writes in advance MUST be atomic."""

    def list_candidates(self, *, before: datetime, limit: int) -> Sequence[Candidate]:
        """Return paid eligible orders last changed strictly before the cutoff."""
        ...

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
        """Recheck eligibility and commit status/event/notification, or no effect.

        Return False for stale status, failed/unpaid payment, cutoff conflict,
        or a previously committed event. Propagate storage failures. Resolve the
        recipient from the stored order, never from a caller-supplied user ID.
        """
        ...


@dataclass(frozen=True)
class Settings:
    tick_seconds: int = 60
    batch_size: int = 1000

    def __post_init__(self) -> None:
        for name, value in (
            ("tick_seconds", self.tick_seconds),
            ("batch_size", self.batch_size),
        ):
            if type(value) is not int or value <= 0:
                raise ValueError(f"{name} must be a positive integer")
        if self.batch_size > 1000:
            raise ValueError("batch_size must not exceed the backend limit of 1000")

    @classmethod
    def from_environ(cls, environ: Mapping[str, str]) -> "Settings":
        return cls(
            tick_seconds=int(environ.get("FULFILLMENT_INTERVAL_SECONDS", "60")),
            batch_size=int(environ.get("FULFILLMENT_BATCH_SIZE", "1000")),
        )


@dataclass(frozen=True)
class TickResult:
    tick_start: datetime
    examined: int
    advanced: int
    unchanged: int


def run_tick(
    repository: FulfillmentRepository,
    *,
    now: datetime | None = None,
    settings: Settings | None = None,
) -> TickResult:
    settings = settings or Settings()
    now = now if now is not None else datetime.now(UTC)
    if now.utcoffset() is None:
        raise ValueError("now must be timezone-aware")
    now = now.astimezone(UTC)
    epoch = datetime(1970, 1, 1, tzinfo=UTC)
    interval = timedelta(seconds=settings.tick_seconds)
    tick_start = epoch + ((now - epoch) // interval) * interval
    examined = 0
    advanced = 0
    seen: set[str] = set()
    while True:
        candidates = repository.list_candidates(
            before=tick_start, limit=settings.batch_size
        )
        if len(candidates) > settings.batch_size:
            raise ValueError("repository exceeded the candidate limit")
        if candidates and all(candidate.order_id in seen for candidate in candidates):
            raise RuntimeError("repository repeatedly returned ineligible candidates")
        examined += len(candidates)
        for candidate in candidates:
            if candidate.order_id in seen:
                continue
            seen.add(candidate.order_id)
            next_status = NEXT_STATUS.get(candidate.status)
            if next_status is None or not candidate.payment_succeeded:
                continue
            advanced += repository.advance(
                order_id=candidate.order_id,
                expected_status=candidate.status,
                next_status=next_status,
                before=tick_start,
                occurred_at=now,
                event_key=f"fulfillment:{candidate.order_id}:{next_status}",
                message=f"Your order is now {next_status}.",
            )
        if len(candidates) < settings.batch_size:
            break
    result = TickResult(
        tick_start=tick_start,
        examined=examined,
        advanced=advanced,
        unchanged=examined - advanced,
    )
    LOGGER.info(
        json.dumps(
            {
                "event": "fulfillment.tick",
                "tick_start": tick_start.isoformat(),
                "examined": result.examined,
                "advanced": result.advanced,
                "unchanged": result.unchanged,
            }
        )
    )
    return result
