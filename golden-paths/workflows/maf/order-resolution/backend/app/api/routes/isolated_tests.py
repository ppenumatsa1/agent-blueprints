import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path
from pydantic import ValidationError

from app.api.dependencies import current_identity
from app.domain.errors import AccessDenied
from app.infrastructure.identity import AuthenticatedRequest
from app.order_resolution.isolated_tests import (
    IsolatedCatalog,
    IsolatedResult,
    load_catalog,
    run_case,
)

router = APIRouter(prefix="/studio/tests", tags=["isolated-tests"])
logger = logging.getLogger(__name__)


def isolated_catalog(
    actor: Annotated[AuthenticatedRequest, Depends(current_identity)],
) -> IsolatedCatalog:
    if "workflow.read" not in actor.principal.scopes:
        raise AccessDenied("Isolated test access is not authorized.")
    try:
        catalog = load_catalog()
    except (OSError, UnicodeError, ValueError, ValidationError) as exc:
        logger.warning("Isolated synthetic fixture catalog is unavailable.")
        raise HTTPException(503, "Isolated test fixtures are unavailable.") from exc
    if catalog.status != "available":
        raise HTTPException(503, "Isolated test fixtures are unavailable.")
    return catalog


@router.get("", response_model=IsolatedCatalog)
def catalog(
    fixtures: Annotated[IsolatedCatalog, Depends(isolated_catalog)],
) -> IsolatedCatalog:
    return fixtures


@router.post("/{case_id}/run", response_model=IsolatedResult)
def run(
    case_id: Annotated[
        str, Path(pattern=r"^ORS-[0-9]{3}(?:-(?:digest-invalid|expired|non-applicable))?$")
    ],
    fixtures: Annotated[IsolatedCatalog, Depends(isolated_catalog)],
) -> IsolatedResult:
    return run_case(fixtures, case_id)
