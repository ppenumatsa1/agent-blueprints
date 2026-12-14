class BlueprintError(Exception):
    """A safe, expected application error."""


class AccessDenied(BlueprintError):
    pass


class NotFound(BlueprintError):
    pass


class Conflict(BlueprintError):
    pass


class CheckpointError(BlueprintError):
    pass


class ActionError(BlueprintError):
    pass


class AuthenticationFailed(BlueprintError):
    pass


class AuthenticationUnavailable(BlueprintError):
    pass


class DelegationError(BlueprintError):
    pass


class HostedWorkflowError(BlueprintError):
    pass


class HostedAuthenticationFailed(HostedWorkflowError):
    pass


class HostedAccessDenied(HostedWorkflowError):
    pass


class HostedExecutionFailed(HostedWorkflowError):
    pass


class HostedOutcomeUnknown(HostedWorkflowError):
    pass


class HostedOperationPreviouslyRejected(HostedWorkflowError):
    pass


class ToolReadUnavailable(BlueprintError):
    pass


class InvalidInput(BlueprintError):
    pass


class HistoryScanLimitExceeded(BlueprintError):
    pass
