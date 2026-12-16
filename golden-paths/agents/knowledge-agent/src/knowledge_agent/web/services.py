from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import quote, urlsplit

from azure.ai.projects import AIProjectClient
from django.conf import settings
from django.http import HttpRequest

from knowledge_agent.preflight import AzureReader, ReadFailure, collect
from knowledge_agent.web.identity import DelegatedCredential, token


@dataclass(frozen=True)
class Document:
    name: str
    url: str


def source_url(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    url = urlsplit(value)
    if (
        url.scheme != "https"
        or url.netloc != settings.SHAREPOINT_HOST
        or url.username
        or url.password
        or url.fragment
    ):
        return None
    return value


def documents(request: HttpRequest) -> list[Document]:
    # One delegated token for this user's request; Graph enforces source authorization.
    access = token(request, settings.GRAPH_SCOPES)
    reader = AzureReader(lambda _: access.token)
    result: list[Document] = []
    for drive in settings.DRIVE_IDS:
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


def answer(request: HttpRequest, question: str) -> str:
    # Require both resources' user consent before any conversation/tool call.
    token(request, settings.AI_SCOPES)
    token(request, settings.GRAPH_SCOPES)
    with (
        AIProjectClient(
            endpoint=settings.PROJECT_ENDPOINT,
            credential=DelegatedCredential(request),
            logging_enable=False,
        ) as project,
        project.get_openai_client(timeout=60, max_retries=0) as runtime,
    ):
        conversation = request.session.get("conversation_id")
        if not conversation:
            conversation = runtime.conversations.create().id
            request.session["conversation_id"] = conversation
        response = runtime.responses.create(
            conversation=conversation,
            input=question,
            max_output_tokens=1500,
            extra_body={
                "agent": {
                    "type": "agent_reference",
                    "name": settings.AGENT_NAME,
                    "version": settings.AGENT_VERSION,
                }
            },
        )
        if any(
            item.model_dump().get("type") == "oauth_consent_request" for item in response.output
        ):
            from knowledge_agent.web.identity import SignInRequired

            raise SignInRequired("Downstream source consent required; no answer accepted.")
        if response.status != "completed" or not response.output_text:
            raise ReadFailure(None, "IncompleteAgentResponse")
        return response.output_text
