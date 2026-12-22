"""Isolated adapter fixtures, not PostgreSQL or deployed acceptance evidence."""

import json
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta, timezone
from unittest.mock import patch

from fulfillment import Candidate, Settings, run_tick
from fulfillment.__main__ import main


@dataclass(frozen=True)
class Snapshot:
    order_id: str
    status: str
    payment_succeeded: bool


@dataclass
class Order:
    status: str
    updated_at: datetime
    paid: bool = True


class MemoryRepository:
    def __init__(self) -> None:
        self.orders = {"order-a": Order("Accepted", datetime(2026, 1, 1, tzinfo=UTC))}
        self.events: set[str] = set()
        self.notifications: dict[str, str] = {}
        self.lock = threading.Lock()

    def list_candidates(self, *, before: datetime, limit: int) -> list[Candidate]:
        with self.lock:
            return [
                Snapshot(order_id, order.status, order.paid)
                for order_id, order in self.orders.items()
                if order.updated_at < before
            ][:limit]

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
        with self.lock:
            order = self.orders[order_id]
            if (
                not order.paid
                or order.status != expected_status
                or order.updated_at >= before
                or event_key in self.events
            ):
                return False
            order.status = next_status
            order.updated_at = occurred_at
            self.events.add(event_key)
            self.notifications[event_key] = message
            return True


class WorkerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.repository = MemoryRepository()
        self.now = datetime(2026, 1, 2, 12, 0, 15, tzinfo=UTC)

    def test_advances_one_state_each_tick_and_stops_delivered(self) -> None:
        for index, expected in enumerate(("Processing", "Scheduled", "Delivered")):
            result = run_tick(self.repository, now=self.now + timedelta(minutes=index))
            self.assertEqual(result.advanced, 1)
            self.assertEqual(self.repository.orders["order-a"].status, expected)
            self.assertEqual(len(self.repository.events), index + 1)
            self.assertEqual(len(self.repository.notifications), index + 1)
        self.assertEqual(
            run_tick(self.repository, now=self.now + timedelta(minutes=3)).advanced,
            0,
        )

    def test_same_tick_replay_does_not_progress_again(self) -> None:
        run_tick(self.repository, now=self.now)
        replay = run_tick(self.repository, now=self.now + timedelta(seconds=40))
        self.assertEqual(replay.advanced, 0)
        self.assertEqual(self.repository.orders["order-a"].status, "Processing")
        self.assertEqual(len(self.repository.events), 1)
        self.assertEqual(len(self.repository.notifications), 1)

    def test_late_old_tick_cannot_regress_or_advance(self) -> None:
        run_tick(self.repository, now=self.now + timedelta(minutes=2))
        self.assertEqual(run_tick(self.repository, now=self.now).advanced, 0)

    def test_payment_and_terminal_statuses_never_advance(self) -> None:
        for status, paid in (
            ("Accepted", False),
            ("Processing", False),
            ("Scheduled", False),
            ("Failed", True),
            ("Unpaid", False),
            ("Delivered", True),
        ):
            with self.subTest(status=status, paid=paid):
                self.repository.orders["order-a"] = Order(
                    status, datetime(2026, 1, 1, tzinfo=UTC), paid
                )
                self.assertEqual(run_tick(self.repository, now=self.now).advanced, 0)
                self.assertFalse(self.repository.events)
                self.assertFalse(self.repository.notifications)

    def test_order_created_at_or_after_cutoff_waits(self) -> None:
        for seconds in (0, 1):
            with self.subTest(seconds=seconds):
                self.repository.orders["order-a"].updated_at = self.now.replace(
                    second=seconds
                )
                self.assertEqual(run_tick(self.repository, now=self.now).advanced, 0)

    def test_missed_intervals_do_not_catch_up_multiple_states(self) -> None:
        run_tick(self.repository, now=self.now + timedelta(days=2))
        self.assertEqual(self.repository.orders["order-a"].status, "Processing")

    def test_overlapping_workers_have_one_effect(self) -> None:
        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(
                pool.map(lambda _: run_tick(self.repository, now=self.now), range(32))
            )
        self.assertEqual(sum(result.advanced for result in results), 1)
        self.assertEqual(len(self.repository.events), 1)
        self.assertEqual(len(self.repository.notifications), 1)

    def test_stale_paid_candidate_is_rechecked_by_adapter(self) -> None:
        original = self.repository.list_candidates

        def unpaid_after_read(*, before: datetime, limit: int) -> list[Candidate]:
            candidates = original(before=before, limit=limit)
            self.repository.orders["order-a"].paid = False
            return candidates

        self.repository.list_candidates = unpaid_after_read  # type: ignore[method-assign]
        self.assertEqual(run_tick(self.repository, now=self.now).advanced, 0)
        self.assertFalse(self.repository.events)

    def test_duplicate_candidates_do_not_skip_a_state(self) -> None:
        original = self.repository.list_candidates

        def duplicates(*, before: datetime, limit: int) -> list[Candidate]:
            candidates = original(before=before, limit=limit)
            return candidates + candidates

        self.repository.list_candidates = duplicates  # type: ignore[method-assign]
        self.assertEqual(run_tick(self.repository, now=self.now).advanced, 1)

    def test_batches_advance_every_eligible_order_without_skipping(self) -> None:
        self.repository.orders["order-b"] = Order(
            "Accepted", datetime(2026, 1, 1, tzinfo=UTC)
        )
        result = run_tick(
            self.repository, now=self.now, settings=Settings(batch_size=1)
        )
        self.assertEqual(result.examined, 2)
        self.assertEqual(result.advanced, 2)
        self.assertEqual(len(self.repository.events), 2)
        self.assertEqual(len(self.repository.notifications), 2)

    def test_broken_adapter_cannot_spin_on_the_same_full_batch(self) -> None:
        def stuck(*, before: datetime, limit: int) -> list[Candidate]:
            return [Snapshot("order-a", "Failed", False)]

        self.repository.list_candidates = stuck  # type: ignore[method-assign]
        with self.assertRaisesRegex(RuntimeError, "repeatedly returned"):
            run_tick(self.repository, now=self.now, settings=Settings(batch_size=1))
        self.assertFalse(self.repository.events)

    def test_adapter_limit_violation_fails_before_writes(self) -> None:
        def oversized(*, before: datetime, limit: int) -> list[Candidate]:
            return [
                Snapshot(str(index), "Accepted", True) for index in range(limit + 1)
            ]

        self.repository.list_candidates = oversized  # type: ignore[method-assign]
        with self.assertRaisesRegex(ValueError, "candidate limit"):
            run_tick(self.repository, now=self.now, settings=Settings(batch_size=1))
        self.assertFalse(self.repository.events)

    def test_configurable_tick_and_timezone_normalization(self) -> None:
        result = run_tick(
            self.repository,
            now=self.now.astimezone(timezone(timedelta(hours=-6))),
            settings=Settings(tick_seconds=120),
        )
        self.assertEqual(result.tick_start, self.now.replace(second=0))
        self.assertEqual(
            run_tick(
                self.repository,
                now=self.now + timedelta(seconds=90),
                settings=Settings(tick_seconds=120),
            ).advanced,
            0,
        )

    def test_invalid_configuration_and_naive_time_fail(self) -> None:
        for kwargs in (
            {"tick_seconds": 0},
            {"tick_seconds": -1},
            {"batch_size": 0},
            {"batch_size": True},
            {"batch_size": 1001},
        ):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                Settings(**kwargs)
        with self.assertRaises(ValueError):
            Settings.from_environ({"FULFILLMENT_INTERVAL_SECONDS": "not-an-integer"})
        with self.assertRaisesRegex(ValueError, "timezone-aware"):
            run_tick(self.repository, now=datetime(2026, 1, 1))

    def test_storage_errors_propagate_without_job_retry(self) -> None:
        calls = 0

        def unavailable(*, before: datetime, limit: int) -> list[Candidate]:
            nonlocal calls
            calls += 1
            raise ConnectionError("isolated synthetic outage")

        self.repository.list_candidates = unavailable  # type: ignore[method-assign]
        with self.assertRaises(ConnectionError):
            run_tick(self.repository, now=self.now)
        self.assertEqual(calls, 1)

    def test_tick_logs_only_counts_and_cutoff(self) -> None:
        with self.assertLogs("mini_ecommerce.fulfillment", level="INFO") as logs:
            run_tick(self.repository, now=self.now)
        payload = json.loads(logs.records[0].getMessage())
        self.assertEqual(
            set(payload), {"event", "tick_start", "examined", "advanced", "unchanged"}
        )
        self.assertNotIn("order-a", logs.records[0].getMessage())

    def test_entrypoint_uses_one_repository_and_disposes_it(self) -> None:
        lifecycle = []

        @contextmanager
        def factory():
            lifecycle.append("open")
            try:
                yield self.repository
            finally:
                lifecycle.append("close")

        with (
            patch("fulfillment.__main__.logging.basicConfig"),
            patch.dict("os.environ", {}, clear=True),
            self.assertLogs("mini_ecommerce.fulfillment", level="INFO"),
        ):
            self.assertEqual(main(factory), 0)
        self.assertEqual(lifecycle, ["open", "close"])
        self.assertEqual(self.repository.orders["order-a"].status, "Processing")

    def test_entrypoint_storage_failure_is_nonzero_and_redacted(self) -> None:
        for error_type in (ConnectionError, ImportError, RuntimeError, ValueError):
            with self.subTest(error_type=error_type):

                @contextmanager
                def unavailable(error_type=error_type):
                    raise error_type("synthetic-private-diagnostic")
                    yield self.repository

                with (
                    patch("fulfillment.__main__.logging.basicConfig"),
                    patch.dict("os.environ", {}, clear=True),
                    self.assertLogs(
                        "mini_ecommerce.fulfillment", level="ERROR"
                    ) as logs,
                ):
                    self.assertEqual(main(unavailable), 1)
                payload = json.loads(logs.records[0].getMessage())
                self.assertEqual(payload["error_type"], error_type.__name__)
                self.assertNotIn(
                    "synthetic-private-diagnostic", logs.records[0].getMessage()
                )

    def test_entrypoint_does_not_hide_unexpected_programming_errors(self) -> None:
        @contextmanager
        def broken():
            raise TypeError("synthetic programming error")
            yield self.repository

        with (
            patch("fulfillment.__main__.logging.basicConfig"),
            patch.dict("os.environ", {}, clear=True),
            self.assertRaisesRegex(TypeError, "synthetic programming error"),
        ):
            main(broken)

    def test_entrypoint_invalid_settings_fail_before_opening_repository(self) -> None:
        opened = []

        @contextmanager
        def factory():
            opened.append(True)
            yield self.repository

        with (
            patch.dict("os.environ", {"FULFILLMENT_INTERVAL_SECONDS": "0"}),
            patch("fulfillment.__main__.logging.basicConfig"),
            self.assertLogs("mini_ecommerce.fulfillment", level="ERROR"),
        ):
            self.assertEqual(main(factory), 1)
        self.assertEqual(opened, [])


if __name__ == "__main__":
    unittest.main()
