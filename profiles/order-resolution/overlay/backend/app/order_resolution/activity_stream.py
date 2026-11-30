from app.domain.policy import CaseAccessPolicy
from app.order_resolution.persistence import OrderResolutionStore
from app.order_resolution.service import OrderResolutionService


def supports_activity_stream(service: object) -> bool:
    """Use canonical async reads, never the sync acceptance fault-injection hook.

    Armed sync faults remain armed; a refresh signal is not a business-operation receipt.
    """
    return (
        type(service) is OrderResolutionService
        and type(service.store) is OrderResolutionStore
        and type(service.policy) is CaseAccessPolicy
    )
