"""Synthetic protocol probe only; not an authenticated or deployable agent."""

import asyncio
import json
import os
import sys
from typing import Literal, TypedDict

from azure.ai.agentserver.responses import ResponsesAgentServerHost, TextResponse
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt
from pydantic import BaseModel, ConfigDict


class State(TypedDict, total=False):
    results: list[str]


class Decision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    decision: Literal["approved", "rejected"]


async def review(state: State) -> dict:
    decision = Decision.model_validate(interrupt({"kind": "review"}))
    return {"results": state.get("results", []) + [decision.decision]}


def build_graph(saver):
    builder = StateGraph(State)
    builder.add_node("first", review)
    builder.add_node("second", review)
    builder.add_edge(START, "first")
    builder.add_edge("first", "second")
    builder.add_edge("second", END)
    return builder.compile(checkpointer=saver)


app = ResponsesAgentServerHost()


@app.response_handler
async def handle(request, context, cancellation_signal):
    command = json.loads(await context.get_input_text())
    if command["case_id"] != "synthetic-case":
        raise ValueError("Unrecognized synthetic case")
    # Simulated app-owned mapping, not caller-supplied authorization.
    config = {"configurable": {"thread_id": os.environ["PROBE_THREAD_ID"]}}
    async with AsyncPostgresSaver.from_conn_string(os.environ["PROBE_DATABASE_URL"]) as saver:
        await saver.setup()
        workflow = build_graph(saver)
        if command["operation"] == "start":
            result = await workflow.ainvoke({"results": []}, config)
        elif command["operation"] == "review":
            decision = Decision.model_validate(command["decision"])
            result = await workflow.ainvoke(Command(resume=decision.model_dump()), config)
        else:
            raise ValueError("Unrecognized operation")
        payload = {
            "results": result.get("results", []),
            "paused": "__interrupt__" in result,
            "caller": context.platform_context.user_id_key,
        }
        return TextResponse(context, request, text=json.dumps(payload))


if __name__ == "__main__":
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    app.run(host="127.0.0.1", port=int(sys.argv[1]))
