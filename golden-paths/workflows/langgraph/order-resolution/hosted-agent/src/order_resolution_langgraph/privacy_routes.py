"""Identifier-free labels for the hosted application's callback routes."""

import re
from typing import Any

_PATH = re.compile(
    r"^/api/internal/hosted/v1/cases/"
    r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}/"
    r"(?P<operation>bindings/start|workflow/thread|read|proposal/read|resolution/commit|"
    r"approvals/prepare|review/(?:claim|read|effect|finish)|effects/apply|finish|observations)$"
)


def _match_hosted_callback(request: Any) -> tuple[str, str] | None:
    if getattr(request, "method", None) != "POST":
        return None
    path = getattr(getattr(request, "url", None), "path", None)
    if not isinstance(path, str):
        return None
    match = _PATH.fullmatch(path)
    if match is None:
        return None
    operation = match.group("operation")
    return (
        f"/api/internal/hosted/v1/cases/{{case_id}}/{operation}",
        f"hosted.{operation.replace('/', '.')}",
    )
