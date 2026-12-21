"""The sole scheduled job entry point; all persistence is backend-owned."""

import json
import logging
import os
from collections.abc import Callable
from contextlib import AbstractContextManager

from .worker import LOGGER, FulfillmentRepository, Settings, run_tick


def main(
    repository_factory: (
        Callable[[], AbstractContextManager[FulfillmentRepository]] | None
    ) = None,
) -> int:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    handled_errors: tuple[type[Exception], ...] = (
        ImportError,
        OSError,
        RuntimeError,
        ValueError,
    )
    try:
        settings = Settings.from_environ(os.environ)
        if repository_factory is None:
            from azure.core.exceptions import AzureError
            from sqlalchemy.exc import SQLAlchemyError

            handled_errors += (AzureError, SQLAlchemyError)
            from mini_ecommerce.fulfillment import repository_from_environment

            repository_factory = repository_from_environment
        with repository_factory() as repository:
            run_tick(repository, settings=settings)
    except handled_errors as error:
        LOGGER.error(
            json.dumps(
                {
                    "event": "fulfillment.failed",
                    "error_type": type(error).__name__,
                    "action": "Inspect backend state before replay; no automatic retry.",
                }
            )
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
