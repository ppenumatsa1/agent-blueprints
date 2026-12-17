from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal
from urllib.parse import quote, urlsplit

from azure.ai.projects import AIProjectClient
from django.conf import settings
from django.http import HttpRequest
from openai import APIStatusError

from knowledge_agent.iq_diagnostics import native_mcp_error_present, summarize_mcp_calls
from knowledge_agent.preflight import AzureReader, ReadFailure, collect
from knowledge_agent.web.diagnostics import NativeDiagnostic, summarize_answer
from knowledge_agent.web.grounding import native_grounding
from knowledge_agent.web.identity import DelegatedCredential, DownstreamConsentRequired, token


@dataclass(frozen=True)
class Document:
    name: str
    url: str
    kind: Literal["original_file", "knowledge_base"] = "original_file"


@dataclass(frozen=True)
class Answer:
    text: str
    citations: tuple[Document, ...]


def source_url(value: object) -> str | None:
    if not isinstance(value, str) or any(
        character.isspace() or ord(character) < 32 for character in value
    ):
        return None
    try:
        url = urlsplit(value)
    except ValueError:
        return None
    if (
        url.scheme != "https"
        or url.netloc != settings.SHAREPOINT_HOST
        or url.username
        or url.password
        or url.fragment
    ):
        return None
    return value


def citation_url(value: object) -> tuple[str, Literal["original_file", "knowledge_base"]] | None:
    if original := source_url(value):
        return original, "original_file"
    endpoint = settings.KB_MCP_ENDPOINT
    if not isinstance(value, str) or not endpoint or value != endpoint:
        return None
    if any(character.isspace() or ord(character) < 32 for character in value):
        return None
    try:
        parsed = urlsplit(value)
        if (
            parsed.scheme != "https"
            or not parsed.hostname
            or parsed.username
            or parsed.password
            or parsed.port is not None
            or parsed.fragment
        ):
            return None
    except ValueError:
        return None
    return value, "knowledge_base"


def documents(request: HttpRequest) -> list[Document]:
    if not settings.DRIVE_IDS and not (settings.SITE_PATH and settings.LIST_IDS):
        raise ReadFailure(None, "SourcesNotConfigured")
    # One delegated token for this user's request; Graph enforces source authorization.
    access = token(request, settings.GRAPH_SCOPES)
    reader = AzureReader(lambda _: access.token)
    result: list[Document] = []
    drives = list(settings.DRIVE_IDS)
    if not drives:
        for list_id in settings.LIST_IDS:
            try:
                # Graph supports path-addressed sites; opaque drive IDs come only from readback.
                drive_data = reader.get(
                    "https://graph.microsoft.com/v1.0/sites/"
                    f"{quote(settings.SHAREPOINT_HOST, safe='')}:"
                    f"{quote(settings.SITE_PATH, safe='/')}:/lists/"
                    f"{quote(list_id, safe='')}/drive?$select=id"
                )
            except ReadFailure as error:
                if error.status in {403, 404}:
                    continue
                raise
            drive_id = drive_data.get("id")
            if not isinstance(drive_id, str) or not drive_id:
                raise ReadFailure(None, "InvalidDriveResponse")
            drives.append(drive_id)
    for drive in drives:
        try:
            items = collect(
                reader,
                "https://graph.microsoft.com/v1.0/drives/"
                f"{quote(drive, safe='')}/root/children?$select=name,webUrl,file",
            )
        except ReadFailure as error:
            if error.status in {403, 404}:
                # Denied collections reveal no filenames, links, or counts.
                continue
            raise
        for item in items:
            if (
                "file" in item
                and isinstance(item.get("name"), str)
                and (url := source_url(item.get("webUrl")))
            ):
                result.append(Document(str(item["name"]), url))
    return result


def read_agent(
    request: HttpRequest, *, response_hook: Callable[[object], None] | None = None
) -> None:
    if not all((settings.PROJECT_ENDPOINT, settings.AGENT_NAME, settings.AGENT_VERSION)):
        raise ReadFailure(None, "AgentNotConfigured")
    token(request, settings.AI_SCOPES)
    with AIProjectClient(
        endpoint=settings.PROJECT_ENDPOINT,
        credential=DelegatedCredential(request),
        logging_enable=False,
        allow_preview=True,
        retry_total=0,
        connection_timeout=10,
        read_timeout=20,
    ) as project:
        options = {"raw_response_hook": response_hook} if response_hook is not None else {}
        project.agents.get_version(
            agent_name=settings.AGENT_NAME, agent_version=settings.AGENT_VERSION, **options
        )


def answer(
    request: HttpRequest, question: str, diagnostic: NativeDiagnostic | None = None
) -> Answer:
    if not all((settings.PROJECT_ENDPOINT, settings.AGENT_NAME, settings.AGENT_VERSION)):
        raise ReadFailure(None, "AgentNotConfigured")
    # Require both resources' user consent before any conversation/tool call.
    token(request, settings.AI_SCOPES)
    token(request, settings.GRAPH_SCOPES)
    with (
        AIProjectClient(
            endpoint=settings.PROJECT_ENDPOINT,
            credential=DelegatedCredential(request),
            logging_enable=False,
            allow_preview=True,
        ) as project,
        project.get_openai_client(
            agent_name=settings.AGENT_NAME, timeout=60, max_retries=0
        ) as runtime,
    ):
        try:
            conversation = request.session.get("agent_conversation_id")
            if not conversation:
                if diagnostic:
                    diagnostic.stage = "conversations_create"
                conversation = runtime.conversations.create().id
                request.session["agent_conversation_id"] = conversation
            if diagnostic:
                diagnostic.stage = "responses_create"
            response = runtime.responses.create(
                conversation=conversation,
                input=question,
                max_output_tokens=1500,
                extra_headers={"x-agent-version-override": settings.AGENT_VERSION},
            )
        except APIStatusError as error:
            if diagnostic:
                diagnostic.capture(error)
            raise
        if diagnostic:
            diagnostic.mcp_calls = summarize_mcp_calls(
                response.output, expected_titles=settings.MCP_DIAGNOSTIC_EXPECTATIONS
            )
        if any(
            item.model_dump().get("type") == "oauth_consent_request" for item in response.output
        ):
            raise DownstreamConsentRequired("Downstream consent required; no answer accepted.")
        for item in response.output:
            data = item.model_dump()
            if data.get("type") == "mcp_call" and (
                data.get("status") != "completed" or data.get("error") is not None
            ):
                raise ReadFailure(None, "UnsuccessfulNativeToolCall")
        if native_mcp_error_present(response.output) is True:
            raise ReadFailure(None, "UnsuccessfulNativeToolCall")
        if response.status != "completed":
            raise ReadFailure(None, "IncompleteAgentResponse")
        grounding = native_grounding([item.model_dump() for item in response.output])
        if grounding is not None and grounding.record_count == 0:
            result = Answer("I couldn't find accessible information for that question.", ())
            if diagnostic:
                diagnostic.answer = summarize_answer(
                    result.text, 0, settings.MCP_DIAGNOSTIC_EXPECTATIONS
                )
            return result
        if not response.output_text:
            raise ReadFailure(None, "IncompleteAgentResponse")
        citations: list[Document] = []
        for item in response.output:
            data = item.model_dump()
            if data.get("type") != "message" or data.get("status") != "completed":
                continue
            for content in data.get("content", []):
                if content.get("type") != "output_text":
                    continue
                for annotation in content.get("annotations", []):
                    if annotation.get("type") != "url_citation":
                        continue
                    source = citation_url(annotation.get("url"))
                    title = annotation.get("title")
                    if source and isinstance(title, str) and title.strip():
                        url, kind = source
                        citation = Document(title, url, kind)
                        if citation not in citations:
                            citations.append(citation)
        if diagnostic:
            diagnostic.answer = summarize_answer(
                response.output_text, len(citations), settings.MCP_DIAGNOSTIC_EXPECTATIONS
            )
        return Answer(response.output_text, tuple(citations))
