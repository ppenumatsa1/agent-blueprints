from app.application import ApplicationComponents
from app.order_resolution.approval_policy import OrderResolutionAccessPolicy
from app.order_resolution.action import RecordOrderResolutionAction
from app.order_resolution.migrations import validate_connection
from app.order_resolution.rules import OrderResolutionRules


def initialize(store) -> None:
    with store.connect() as connection:
        validate_connection(connection)
        connection.execute(
            """
            SELECT case_id, conversation_id, thread_id, request_id, review_invocation_digest
            FROM order_resolution_hosted_threads LIMIT 0
            """
        )


def build_application() -> ApplicationComponents:
    return ApplicationComponents(
        rules=OrderResolutionRules(),
        policy=OrderResolutionAccessPolicy(),
        action=RecordOrderResolutionAction(),
        initialize=initialize,
    )
