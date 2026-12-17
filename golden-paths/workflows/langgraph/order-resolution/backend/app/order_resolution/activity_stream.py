from app.domain.policy import CaseAccessPolicy
from app.order_resolution.approval_policy import OrderResolutionAccessPolicy
from app.order_resolution.persistence import OrderResolutionStore
from app.order_resolution.service import OrderResolutionService
from app.order_resolution.studio_store import StudioStore


def supports_activity_stream(service: object) -> bool:
    """Use canonical async reads, never the sync acceptance fault-injection hook.

    Armed sync faults remain armed; a refresh signal is not a business-operation receipt.
    """
    return (
        type(service) is OrderResolutionService
        and type(service.store) is OrderResolutionStore
        and type(service.policy) in (CaseAccessPolicy, OrderResolutionAccessPolicy)
    )


def supports_replay_stream(service: object) -> bool:
    return (
        supports_activity_stream(service)
        and type(service.store).next_workflow_event_for_stream
        is StudioStore.next_workflow_event_for_stream
        and "next_workflow_event_for_stream" not in vars(service.store)
    )
