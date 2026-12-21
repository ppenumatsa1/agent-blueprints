from __future__ import annotations

import logging
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Literal
from urllib.parse import SplitResult, quote, urlsplit

from azure.ai.projects import AIProjectClient
from django.conf import settings
from django.http import HttpRequest
from openai import APIStatusError

from knowledge_agent.iq_diagnostics import (
    native_mcp_error_present,
    native_query_matches,
    summarize_mcp_calls,
)
from knowledge_agent.preflight import AzureReader, ReadFailure, collect
from knowledge_agent.telemetry import question_trace
from knowledge_agent.web.diagnostics import (
    NativeDiagnostic,
    UrlHostClass,
    summarize_answer,
    summarize_native_annotations,
    summarize_native_source_references,
)
from knowledge_agent.web.grounding import (
    NativeGrounding,
    native_citation_sources,
    native_grounding,
)
from knowledge_agent.web.identity import DelegatedCredential, DownstreamConsentRequired, token

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Document:
    name: str
    url: str
    kind: Literal["original_file", "knowledge_base"] = "original_file"


@dataclass(frozen=True)
class Answer:
    text: str
    citations: tuple[Document, ...]


def _safe_https_parts(value: object) -> SplitResult | None:
    if not isinstance(value, str) or any(
        character.isspace() or ord(character) < 32 or ord(character) == 127 for character in value
    ):
        return None
    try:
        url = urlsplit(value)
        if (
            url.scheme != "https"
            or not url.hostname
            or url.username
            or url.password
            or url.port is not None
            or "#" in value
        ):
            return None
    except ValueError:
        return None
    return url


def source_url(value: object) -> str | None:
    parts = _safe_https_parts(value)
    return (
        value
        if isinstance(value, str) and parts and parts.netloc == settings.SHAREPOINT_HOST
        else None
    )


def citation_url(value: object) -> tuple[str, Literal["original_file", "knowledge_base"]] | None:
    if original := source_url(value):
        return original, "original_file"
    endpoint = settings.KB_MCP_ENDPOINT
    if (
        not isinstance(value, str)
        or not endpoint
        or value != endpoint
        or _safe_https_parts(value) is None
    ):
        return None
    return value, "knowledge_base"


def _url_like_citation_label(value: str) -> bool:
    return value.strip().casefold().startswith(("https://", "http://", "//", "www."))


def _native_source_label(source: Mapping[str, object]) -> str | None:
    names: set[str] = set()
    for key in ("metadata_spo_item_name", "title"):
        if key not in source:
            continue
        value = source[key]
        if not isinstance(value, str):
            return None
        name = value.strip()
        if (
            not name
            or len(name) > 512
            or any(ord(character) < 32 or ord(character) == 127 for character in name)
            or _url_like_citation_label(name)
        ):
            return None
        names.add(name)
    return next(iter(names)) if len(names) == 1 else None


def _native_original_source(
    grounding: NativeGrounding | None, annotation: Mapping[str, object], text: str
) -> tuple[str, str | None] | None:
    if grounding is None:
        return None
    url = annotation.get("url")
    start, end = annotation.get("start_index"), annotation.get("end_index")
    if (
        not isinstance(url, str)
        or _safe_https_parts(url) is None
        or type(start) is not int
        or type(end) is not int
        or not 0 <= start < end <= len(text)
    ):
        return None
    urls: set[str] = set()
    names: set[str | None] = set()
    for source in native_citation_sources(grounding, url):
        source_urls: set[str] = set()
        for key in ("metadata_spo_item_weburi", "item_url"):
            if key in source:
                original = source_url(source[key])
                if original is None:
                    return None
                source_urls.add(original)
        if len(source_urls) != 1:
            return None
        urls.update(source_urls)
        names.add(_native_source_label(source))
    if len(urls) > 1:
        logger.warning("Native citation rejected: conflicting document URL bindings.")
        return None
    if len(urls) != 1:
        return None
    return next(iter(urls)), next(iter(names)) if len(names) == 1 else None


def native_original_url(
    grounding: NativeGrounding | None, annotation: Mapping[str, object], text: str
) -> str | None:
    source = _native_original_source(grounding, annotation, text)
    return source[0] if source is not None else None


def annotation_url_observation(value: object) -> tuple[UrlHostClass, bool]:
    accepted = citation_url(value) is not None
    if not isinstance(value, str):
        return "invalid_or_non_https", accepted
    try:
        parts = urlsplit(value)
        hostname = parts.hostname
    except ValueError:
        return "invalid_or_non_https", accepted
    if parts.scheme != "https" or not hostname:
        return "invalid_or_non_https", accepted
    # Host classification is observation only, not URL-policy approval.
    if hostname == settings.SHAREPOINT_HOST.lower():
        return "sharepoint_allowlisted", accepted
    if settings.KB_MCP_ENDPOINT and value == settings.KB_MCP_ENDPOINT:
        return "kb_mcp_endpoint_exact", accepted
    if hostname.endswith(".search.windows.net"):
        return "search_service_https_other", accepted
    return "other_https", accepted


def native_citations(
    output: Sequence[Mapping[str, object]], grounding: NativeGrounding | None
) -> tuple[Document, ...]:
    if grounding is None or grounding.record_count == 0:
        return ()
    citations: list[Document] = []
    for data in output:
        if data.get("type") != "message" or data.get("status") != "completed":
            continue
        blocks = data.get("content")
        if not isinstance(blocks, list):
            continue
        for content in blocks:
            if not isinstance(content, Mapping) or content.get("type") != "output_text":
                continue
            annotations = content.get("annotations")
            if not isinstance(annotations, list):
                continue
            for annotation in annotations:
                if not isinstance(annotation, Mapping) or annotation.get("type") != "url_citation":
                    continue
                source = citation_url(annotation.get("url"))
                title = annotation.get("title")
                native_name = None
                if (
                    source is None
                    and isinstance(title, str)
                    and title.strip()
                    and isinstance(text := content.get("text"), str)
                    and (original := _native_original_source(grounding, annotation, text))
                ):
                    source = original[0], "original_file"
                    native_name = original[1]
                if source and isinstance(title, str) and title.strip():
                    url, kind = source
                    if _url_like_citation_label(title):
                        title = native_name or (
                            "Open source document"
                            if kind == "original_file"
                            else "Open knowledge base citation"
                        )
                    citation = Document(title, url, kind)
                    if citation not in citations:
                        citations.append(citation)
    return tuple(citations)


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
        question_trace(),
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
            if diagnostic:
                diagnostic.conversation_reused = bool(conversation)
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
            diagnostic.query_matches = native_query_matches(response.output, question)
            diagnostic.mcp_calls = summarize_mcp_calls(
                response.output, expected_titles=settings.MCP_DIAGNOSTIC_EXPECTATIONS
            )
            if response.status == "completed":
                diagnostic.annotations = summarize_native_annotations(
                    [item.model_dump() for item in response.output],
                    classify_url=annotation_url_observation,
                    kb_endpoint_configured=bool(settings.KB_MCP_ENDPOINT),
                )
                diagnostic.source_references = summarize_native_source_references(
                    [item.model_dump() for item in response.output],
                    original_url=source_url,
                    classify_url=annotation_url_observation,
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
        if diagnostic:
            diagnostic.native_answer_text_length = len(response.output_text)
        if grounding is not None and grounding.record_count == 0:
            result = Answer("I couldn't find accessible information for that question.", ())
            if diagnostic:
                diagnostic.zero_grounding_suppression_applied = True
                diagnostic.answer = summarize_answer(
                    result.text, 0, settings.MCP_DIAGNOSTIC_EXPECTATIONS
                )
            return result
        if diagnostic:
            diagnostic.zero_grounding_suppression_applied = False
        if not response.output_text:
            raise ReadFailure(None, "IncompleteAgentResponse")
        citations = native_citations([item.model_dump() for item in response.output], grounding)
        if diagnostic:
            diagnostic.answer = summarize_answer(
                response.output_text, len(citations), settings.MCP_DIAGNOSTIC_EXPECTATIONS
            )
        return Answer(response.output_text, citations)
