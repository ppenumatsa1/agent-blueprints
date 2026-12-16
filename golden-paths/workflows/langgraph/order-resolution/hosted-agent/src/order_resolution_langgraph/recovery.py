"""Recover a previously claimed review without recreating delegated authority."""

import asyncio
import logging
from typing import Any
from uuid import UUID, uuid4

import httpx
from opentelemetry.trace.propagation.tracecontext import TraceContextTextMapPropagator

from .business import AmbiguousWrite, BusinessClient, Caller, validate_business_settings
from .graph import ReviewDecision
from .review_lock import ReviewLockBusy, review_lock
from .runtime import OrderResolutionRuntime

logger = logging.getLogger(__name__)


def _decode_state(result, case_id):
    keys = {
        "platform_user_id", "platform_session_id", "platform_call_id",
        "conversation_id", "channel", "proposal_version", "action",
        "destination_id", "handle", "decision",
    }
    if not isinstance(result, dict) or set(result) != {
        "thread_id", "continuation_id", "attempt_id", "command",
    }:
        raise ValueError("Invalid recovery state.")
    command = result["command"]
    if not isinstance(command, dict) or set(command) != keys:
        raise ValueError("Invalid recovery command.")
    caller = Caller(
        command["platform_user_id"], command["platform_session_id"], command["platform_call_id"],
    )
    decision = ReviewDecision.model_validate({
        key: value for key, value in command.items() if not key.startswith("platform_")
    } | {"case_id": case_id})
    if not decision.handle.startswith("ordr-delegated-"):
        raise ValueError("Invalid review handle.")
    attempt = str(UUID(result["attempt_id"])) if result["attempt_id"] is not None else None
    return (
        str(UUID(result["thread_id"])), str(UUID(result["continuation_id"])),
        attempt, caller, decision,
    )


class RecoveryClient:
    def __init__(self, endpoint, scope, credential, client):
        validate_business_settings(endpoint, scope)
        self.endpoint = endpoint.rstrip("/")
        self.scope = scope
        self.credential = credential
        self.client = client

    async def _request(self, method: str, path: str, *, params=None, body=None) -> dict[str, Any]:
        token = await self.credential.get_token(self.scope)
        headers = {"Authorization": f"Bearer {token.token}", "Accept": "application/json"}
        TraceContextTextMapPropagator().inject(headers)
        headers.pop("tracestate", None)
        try:
            response = await self.client.request(
                method, self.endpoint + path, params=params, headers=headers,
                json=body, timeout=30, follow_redirects=False,
            )
        except (httpx.HTTPError, TimeoutError, OSError):
            if method == "POST":
                raise AmbiguousWrite("The recovery claim acknowledgment was lost.") from None
            raise RuntimeError("The recovery listing was unavailable.") from None
        if response.status_code >= 500 or response.status_code in (408, 425, 429):
            if method == "POST":
                raise AmbiguousWrite("The recovery claim outcome is unknown.")
            raise RuntimeError("The recovery listing was unavailable.")
        if not 200 <= response.status_code < 300:
            if method == "POST" and response.status_code < 400:
                raise AmbiguousWrite("The recovery claim redirected unexpectedly.")
            raise PermissionError(f"The recovery request was rejected (HTTP {response.status_code}).")
        try:
            if len(response.content) > 65536:
                raise ValueError("Response exceeds the size limit.")
            result = response.json()
            if not isinstance(result, dict):
                raise ValueError("Response must be an object.")
            return result
        except (ValueError, UnicodeError):
            if method == "POST":
                raise AmbiguousWrite("The recovery claim acknowledgment was invalid.") from None
            raise RuntimeError("The recovery listing was invalid.") from None

    async def list_cases(self, after: str | None) -> tuple[list[str], str | None]:
        params = {"limit": 100}
        if after is not None:
            params["after"] = after
        result = await self._request("GET", "/review/recovery", params=params)
        if set(result) != {"case_ids", "next_after"} or not isinstance(result["case_ids"], list):
            raise RuntimeError("The recovery listing was invalid.")
        try:
            cases = [str(UUID(item)) for item in result["case_ids"]]
            cursor = str(UUID(result["next_after"])) if result["next_after"] is not None else None
        except (TypeError, ValueError, AttributeError):
            raise RuntimeError("The recovery listing was invalid.") from None
        if (
            len(cases) > 100 or len(set(cases)) != len(cases)
            or cases != sorted(cases, key=UUID)
            or (after is not None and any(UUID(item) <= UUID(after) for item in cases))
            or (cursor is not None and (not cases or cursor != cases[-1]))
        ):
            raise RuntimeError("The recovery listing was invalid.")
        return cases, cursor

    async def recover(self, case_id: str) -> tuple[str, str, Caller, ReviewDecision]:
        case_id = str(UUID(case_id))
        path = f"/cases/{case_id}/review/recover"
        previous = await self._request("GET", path)
        try:
            old_thread, expected, _, old_caller, old_decision = _decode_state(previous, case_id)
        except (TypeError, ValueError, AttributeError, PermissionError):
            raise RuntimeError("The recovery state was invalid.") from None
        attempt = str(uuid4())
        try:
            result = await self._request(
                "POST", path,
                body={"expected_continuation_id": expected, "attempt_id": attempt},
            )
        except AmbiguousWrite as exc:
            try:
                result = await self._request("GET", path)
            except Exception:
                raise exc from None
            if result.get("attempt_id") != attempt:
                raise exc
        try:
            thread, continuation, recorded_attempt, caller, decision = _decode_state(result, case_id)
        except (TypeError, ValueError, AttributeError, PermissionError):
            raise AmbiguousWrite("The recovery claim acknowledgment was invalid.") from None
        if (
            recorded_attempt != attempt or thread != old_thread or continuation == expected
            or caller != old_caller or decision != old_decision
        ):
            raise AmbiguousWrite("The recovery claim acknowledgment was invalid.")
        return thread, continuation, caller, decision


class RecoveryWorker:
    def __init__(self, client: RecoveryClient, saver_factory):
        self.client = client
        self.saver_factory = saver_factory
        self.blocked: set[str] = set()

    async def recover_case(self, case_id: str) -> None:
        async with self.saver_factory() as saver:
            async with review_lock(saver, case_id):
                thread, continuation, caller, decision = await self.client.recover(case_id)

                async def no_summary(*_args):
                    raise PermissionError("Recovery cannot initiate delegated tool calls.")

                async def no_verification(_decision):
                    raise PermissionError("Recovery cannot recreate delegated authority.")

                services = BusinessClient(
                    self.client.endpoint, self.client.scope, self.client.credential,
                    caller, self.client.client, no_summary,
                )
                services.bind_continuation(continuation)
                runtime = OrderResolutionRuntime(services, self.saver_factory, no_verification, observe=True)
                await runtime._resume_claimed(saver, thread, decision)

    async def scan(self) -> None:
        after = None
        while True:
            cases, next_after = await self.client.list_cases(after)
            for case_id in cases:
                if case_id in self.blocked:
                    continue
                try:
                    await self.recover_case(case_id)
                except ReviewLockBusy:
                    continue
                except Exception as exc:
                    self.blocked.add(case_id)
                    logger.error("Review recovery requires reconciliation (%s).", type(exc).__name__)
            if next_after is None:
                return
            after = next_after

    async def run(self) -> None:
        while True:
            try:
                await self.scan()
            except Exception as exc:
                logger.error("Review recovery scan failed (%s).", type(exc).__name__)
            await asyncio.sleep(30)
