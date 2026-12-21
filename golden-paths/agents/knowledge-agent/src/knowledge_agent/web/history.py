from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Literal

from azure.ai.projects import AIProjectClient
from django.conf import settings
from django.http import HttpRequest

from knowledge_agent.iq_diagnostics import MAX_JSON_LENGTH, MAX_RECORDS
from knowledge_agent.preflight import ReadFailure
from knowledge_agent.web.grounding import native_grounding
from knowledge_agent.web.identity import DelegatedCredential, token
from knowledge_agent.web.services import Document, native_citations

MAX_HISTORY_ITEMS = 500
MAX_HISTORY_TEXT = 256 * 1024


@dataclass(frozen=True)
class HistoryMessage:
    role: Literal["user", "assistant"]
    text: str = field(repr=False)
    citations: tuple[Document, ...] = field(default=(), repr=False)


def history_messages(items: Sequence[Mapping[str, object]]) -> tuple[HistoryMessage, ...]:
    if len(items) > MAX_HISTORY_ITEMS:
        raise ReadFailure(None, "ConversationHistoryTooLarge")
    messages: list[HistoryMessage] = []
    turn: list[Mapping[str, object]] = []
    total = 0
    for item in items:
        if item.get("type") == "mcp_call":
            turn.append(item)
            native_grounding([item])
            continue
        if item.get("type") != "message" or item.get("role") not in ("user", "assistant"):
            continue
        role = item["role"]
        if item.get("status") not in (None, "completed"):
            raise ReadFailure(None, "IncompleteConversationHistory")
        if role == "assistant" and item.get("status") != "completed":
            raise ReadFailure(None, "IncompleteConversationHistory")
        content = item.get("content")
        if not isinstance(content, list) or not content or len(content) > MAX_RECORDS:
            raise ReadFailure(None, "InvalidConversationHistory")
        texts: list[str] = []
        for block in content:
            if not isinstance(block, Mapping):
                raise ReadFailure(None, "InvalidConversationHistory")
            expected_type = "input_text" if role == "user" else "output_text"
            if block.get("type") != expected_type:
                raise ReadFailure(None, "UnsupportedConversationHistory")
            text = block.get("text")
            if not isinstance(text, str) or len(text) > MAX_JSON_LENGTH:
                raise ReadFailure(None, "InvalidConversationHistory")
            texts.append(text)
        text = "\n".join(texts)
        total += len(text)
        if total > MAX_HISTORY_TEXT:
            raise ReadFailure(None, "ConversationHistoryTooLarge")
        if role == "user":
            turn = []
            if text:
                messages.append(HistoryMessage("user", text))
        else:
            grounding = native_grounding(turn)
            if grounding is not None and grounding.record_count == 0:
                messages.append(
                    HistoryMessage(
                        "assistant", "I couldn't find accessible information for that question."
                    )
                )
            elif text:
                messages.append(
                    HistoryMessage("assistant", text, native_citations([item], grounding))
                )
    return tuple(messages)


def conversation_history(request: HttpRequest) -> tuple[HistoryMessage, ...]:
    conversation = request.session.get("agent_conversation_id")
    if not conversation:
        return ()
    if not isinstance(conversation, str):
        raise ReadFailure(None, "InvalidConversationHistory")
    if not all((settings.PROJECT_ENDPOINT, settings.AGENT_NAME, settings.AGENT_VERSION)):
        raise ReadFailure(None, "AgentNotConfigured")
    token(request, settings.AI_SCOPES)
    token(request, settings.GRAPH_SCOPES)
    items: list[Mapping[str, object]] = []
    with (
        AIProjectClient(
            endpoint=settings.PROJECT_ENDPOINT,
            credential=DelegatedCredential(request),
            logging_enable=False,
            allow_preview=True,
        ) as project,
        project.get_openai_client(
            agent_name=settings.AGENT_NAME, timeout=30, max_retries=0
        ) as runtime,
    ):
        for item in runtime.conversations.items.list(
            conversation,
            order="asc",
            limit=100,
            extra_headers={"x-agent-version-override": settings.AGENT_VERSION},
        ):
            if len(items) >= MAX_HISTORY_ITEMS:
                raise ReadFailure(None, "ConversationHistoryTooLarge")
            items.append(item.model_dump())
    return history_messages(items)
