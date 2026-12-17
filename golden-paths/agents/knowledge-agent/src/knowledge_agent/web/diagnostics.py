from __future__ import annotations

import json
import logging
import re
from uuid import uuid4

from django.conf import settings

logger = logging.getLogger(__name__)


def new_correlation() -> str:
    return uuid4().hex


def record_unverified(correlation: str) -> None:
    revision = settings.MCP_DIAGNOSTIC_REVISION
    if not isinstance(revision, str) or not re.fullmatch(r"[a-zA-Z0-9._-]{1,128}", revision):
        revision = "unknown"
    record = {
        "event": "mcp_diagnostic",
        "correlation": correlation,
        "revision": revision,
        "tool_type": "unknown",
        "tool_status": "unknown",
        "parse_valid": False,
        "result_count": None,
        "reference_count": None,
        "error_category": "not_inspected",
    }
    logger.info("%s", json.dumps(record, separators=(",", ":")))
