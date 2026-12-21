"""Test-only process stopped after the API commits a review claim."""

import asyncio
import json
import os
import sys
from contextlib import asynccontextmanager
from types import SimpleNamespace

import httpx
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

from order_resolution_langgraph.business import BusinessClient, Caller
from order_resolution_langgraph.graph import ReviewDecision
from order_resolution_langgraph.runtime import OrderResolutionRuntime


async def main():
    setup = json.loads(sys.stdin.readline())

    async def send(request):
        print(json.dumps({
            "kind": "request", "method": request.method, "path": request.url.raw_path.decode(),
            "headers": dict(request.headers), "body": request.content.decode(),
        }), flush=True)
        result = json.loads(sys.stdin.readline())
        return httpx.Response(result["status"], text=result["body"], request=request)

    @asynccontextmanager
    async def saver():
        async with AsyncPostgresSaver.from_conn_string(os.environ["PROBE_DATABASE_URL"]) as store:
            yield store

    class PausingBusinessClient(BusinessClient):
        async def claim_review(self, decision):
            await super().claim_review(decision)
            print(json.dumps({"kind": "claim_committed"}), flush=True)
            await asyncio.Event().wait()

    class Credential:
        async def get_token(self, _scope):
            return SimpleNamespace(token=setup["token"])

    async def no_summary(*_args):
        raise AssertionError("Summary is not expected.")

    async def verified_review(_decision):
        pass

    async with httpx.AsyncClient(transport=httpx.MockTransport(send)) as client:
        services = PausingBusinessClient(
            "https://synthetic.example/api/internal/hosted/v1",
            "api://00000000-0000-0000-0000-000000000002/.default",
            Credential(), Caller("fresh-reviewer", "review-session", "review-call"),
            client, no_summary,
        )
        await OrderResolutionRuntime(services, saver, verified_review).review(
            ReviewDecision.model_validate(setup["decision"])
        )


if __name__ == "__main__":
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(main())
