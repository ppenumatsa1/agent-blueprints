from uuid import UUID

from agent_framework import FileCheckpointStorage, WorkflowCheckpointException

from app.domain.errors import ActionError, CheckpointError, ToolReadUnavailable
from app.domain.models import Principal
from app.infrastructure.telemetry import instrumented
from app.order_resolution.persistence import OrderResolutionStore
from app.order_resolution.rules import POLICY_FAILURE_CODES
from app.order_resolution.workflow import (
    OrderResolutionDecision,
    POLICY_FAILURE_OUTPUT_STATE,
    TOOL_STAGE_WORKFLOW_NAME,
    build_legacy_order_resolution_workflow,
    build_order_resolution_workflow,
)
from app.workflows.host import LocalWorkflowHost
from app.workflows.workflow import WORKFLOW_NAME


class OrderResolutionWorkflowHost(LocalWorkflowHost):
    """Allow either automatic completion or the base host's native approval pause."""

    checkpoint_workflow_names = frozenset({WORKFLOW_NAME, TOOL_STAGE_WORKFLOW_NAME})
    supports_summary_intent = False

    @staticmethod
    def _validate_request_data(data: object, case_id: UUID) -> None:
        expected = {
            "case_id": str(case_id),
            "conversation_id": f"local:{case_id}",
        }
        if data != expected:
            raise CheckpointError("The pending request does not match the record.")

    def _storage(self, case_id: UUID) -> FileCheckpointStorage:
        directory = self.root / str(case_id)
        self._private_directory(directory)
        return FileCheckpointStorage(
            directory,
            allowed_checkpoint_types=["app.order_resolution.workflow:OrderResolutionDecision"],
        )

    async def _checkpoints(self, storage: FileCheckpointStorage):
        checkpoints = await super()._checkpoints(storage)
        if len({item.workflow_name for item in checkpoints}) > 1:
            raise CheckpointError("A case has checkpoints from different workflow versions.")
        return checkpoints

    async def _events(self, stream, case_id: UUID) -> tuple[list[str], list[object]]:
        requests: list[str] = []
        outputs: list[object] = []
        async for event in stream:
            if event.type == "request_info":
                self._validate_request_data(event.data, case_id)
                requests.append(event.request_id)
            elif event.type == "output":
                outputs.append(event.data)
        return requests, outputs

    async def _requests(self, stream, case_id: UUID) -> list[str]:
        requests = []
        async for event in stream:
            if event.type == "request_info":
                self._validate_request_data(event.data, case_id)
                requests.append(event.request_id)
        return requests

    async def _restore(self, storage, checkpoint_id: str, case_id: UUID):
        try:
            checkpoint = await storage.load(checkpoint_id)
        except Exception as exc:
            raise CheckpointError("A checkpoint is unreadable or corrupt.") from exc
        if (
            checkpoint.checkpoint_id != checkpoint_id
            or checkpoint.workflow_name not in self.checkpoint_workflow_names
        ):
            raise CheckpointError("A checkpoint belongs to a different workflow.")

        configured = self._workflow(storage)
        if configured.name not in self.checkpoint_workflow_names:
            raise CheckpointError("The configured workflow version is not supported.")
        if checkpoint.workflow_name == TOOL_STAGE_WORKFLOW_NAME:
            if configured.name != TOOL_STAGE_WORKFLOW_NAME:
                raise CheckpointError("The checkpoint's tool-stage workflow is unavailable.")
            candidates = [configured]
        else:
            candidates = []
            if configured.name == WORKFLOW_NAME:
                candidates.append(configured)
            candidates.extend(
                (
                    build_order_resolution_workflow(self.store, self.action, storage),
                    build_legacy_order_resolution_workflow(self.store, self.action, storage),
                )
            )

        for index, workflow in enumerate(candidates):
            try:
                requests, outputs = await self._events(
                    workflow.run(checkpoint_id=checkpoint_id, stream=True), case_id
                )
                return workflow, requests, outputs
            except WorkflowCheckpointException as exc:
                graph_changed = (
                    "Workflow graph has changed since the checkpoint was created." in str(exc)
                )
                if index == len(candidates) - 1 or not graph_changed:
                    raise CheckpointError("The workflow checkpoint cannot be restored.") from exc
        raise CheckpointError("The workflow checkpoint cannot be restored.")

    @instrumented("workflow.start")
    async def start(self, case_id: UUID, actor: Principal | None = None) -> None:
        with self.store.run_lock(case_id):
            case = self.store.get(case_id)
            failed_policy = (
                case.status == "failed"
                and not case.execution_complete
                and case.failure_code in POLICY_FAILURE_CODES
                and case.decision is None
                and case.checkpoint_id is None
            )
            if case.status != "created" and not failed_policy:
                return
            if isinstance(case.payload, dict) and "summary_intent" in case.payload:
                if (
                    self.supports_summary_intent is not True
                    or not isinstance(self.store, OrderResolutionStore)
                    or not self.store.has_matching_tool_binding(case_id)
                ):
                    raise ToolReadUnavailable("Requested summary is unavailable.")
            storage = self._storage(case_id)
            checkpoints = await self._checkpoints(storage)
            if checkpoints:
                workflow_name = checkpoints[0].workflow_name
                try:
                    latest = await storage.get_latest(workflow_name=workflow_name)
                except Exception as exc:
                    raise CheckpointError("The latest checkpoint could not be selected.") from exc
                if (
                    latest is None
                    or latest.workflow_name != workflow_name
                    or latest.checkpoint_id not in {item.checkpoint_id for item in checkpoints}
                ):
                    raise CheckpointError("The latest checkpoint could not be selected.")
                workflow, requests, outputs = await self._restore(
                    storage, latest.checkpoint_id, case_id
                )
            else:
                workflow = self._workflow(storage)
                if workflow.name not in self.checkpoint_workflow_names:
                    raise CheckpointError("The configured workflow version is not supported.")
                requests, outputs = await self._events(
                    workflow.run({"case_id": str(case_id)}, stream=True), case_id
                )

            if requests:
                if len(requests) != 1 or outputs:
                    raise CheckpointError("The workflow produced an invalid approval pause.")
                checkpoints = await self._checkpoints(storage)
                pending_id = workflow.get_last_checkpoint_id()
                pending = next(
                    (item for item in checkpoints if item.checkpoint_id == pending_id),
                    None,
                )
                if pending is None or set(pending.pending_request_info_events) != set(requests):
                    raise CheckpointError("The pending workflow checkpoint was not saved.")
                _, restored, restored_outputs = await self._restore(
                    storage, pending.checkpoint_id, case_id
                )
                if restored != requests or restored_outputs:
                    raise CheckpointError("The pending request could not be restored.")
                self.store.save_pending(case_id, pending.checkpoint_id, requests[0])
                self.store.bind_decision_handle(case_id, requests[0])
                return

            failed = self.store.get(case_id)
            expected_failure = [
                {
                    "case_id": str(case_id),
                    "decision": "failed",
                    "failure_code": failed.failure_code,
                }
            ]
            if failed.status == "failed" and failed.failure_code in POLICY_FAILURE_CODES:
                checkpoints = await self._checkpoints(storage)
                terminal_id = workflow.get_last_checkpoint_id()
                terminal = next(
                    (item for item in checkpoints if item.checkpoint_id == terminal_id),
                    None,
                )
                if (
                    outputs not in ([], expected_failure)
                    or terminal is None
                    or not self._is_terminal(terminal, None)
                    or terminal.state.get(POLICY_FAILURE_OUTPUT_STATE) != expected_failure[0]
                ):
                    raise CheckpointError("The failed workflow checkpoint was not saved.")
                if not isinstance(self.store, OrderResolutionStore):
                    raise CheckpointError("The Order Resolution persistence adapter is required.")
                self.store.finish_resolution_failure(case_id, terminal.checkpoint_id)
                return
            if outputs != [{"case_id": str(case_id), "decision": "automatic"}]:
                raise CheckpointError("The workflow produced an invalid resolution outcome.")
            checkpoints = await self._checkpoints(storage)
            terminal_id = workflow.get_last_checkpoint_id()
            terminal = next(
                (item for item in checkpoints if item.checkpoint_id == terminal_id),
                None,
            )
            if terminal is None or not self._is_terminal(terminal, None):
                raise CheckpointError("The automatic workflow checkpoint was not saved.")
            if not isinstance(self.store, OrderResolutionStore):
                raise CheckpointError("The Order Resolution persistence adapter is required.")
            self.store.finish_automatic(case_id, terminal.checkpoint_id)

    @instrumented("workflow.resume")
    async def resume(
        self,
        case_id: UUID,
        actor: Principal | None = None,
        decision_command: object | None = None,
    ) -> None:
        case = self.store.get(case_id)
        if (
            case.status == "failed"
            and not case.execution_complete
            and case.failure_code in POLICY_FAILURE_CODES
            and case.decision is None
            and case.checkpoint_id is None
        ):
            await self.start(case_id, actor)
            return
        with self.store.run_lock(case_id):
            case = self.store.get(case_id)
            storage = self._storage(case_id)
            checkpoints = await self._checkpoints(storage)
            by_id = {checkpoint.checkpoint_id: checkpoint for checkpoint in checkpoints}
            if case.execution_complete:
                if not case.terminal_checkpoint_id or case.terminal_checkpoint_id not in by_id:
                    raise CheckpointError("The completed workflow checkpoint is missing.")
                if not self._is_terminal(by_id[case.terminal_checkpoint_id], case.checkpoint_id):
                    raise CheckpointError("The completed workflow checkpoint is incomplete.")
                return
            if not case.checkpoint_id or case.checkpoint_id not in by_id or not case.request_id:
                raise CheckpointError("The pending workflow checkpoint is missing.")
            workflow, requests, outputs = await self._restore(storage, case.checkpoint_id, case_id)
            if requests != [case.request_id] or outputs:
                raise CheckpointError(
                    "The checkpoint does not contain the recorded pending request."
                )
            proposal = self.store.bind_decision_handle(case_id, case.request_id)
            if case.decision is None:
                return
            response = OrderResolutionDecision(
                case_id=case_id,
                proposal_version=proposal.proposal_version,
                action=proposal.action,
                destination_id=proposal.destination_id,
                handle=case.request_id,
                channel=proposal.decision_channel or "api",
                decision=case.decision,
            )
            expected = {"case_id": str(case_id), "decision": case.decision}
            outputs = []
            try:
                async for event in workflow.run(responses={case.request_id: response}, stream=True):
                    if event.type == "output":
                        outputs.append(event.data)
            except ActionError:
                self.store.mark_action_failed(case_id)
                raise
            if outputs != [expected]:
                raise CheckpointError("The workflow did not produce the expected outcome.")
            checkpoints = await self._checkpoints(storage)
            terminal_id = workflow.get_last_checkpoint_id()
            terminal = next(
                (item for item in checkpoints if item.checkpoint_id == terminal_id),
                None,
            )
            if terminal is None or not self._is_terminal(terminal, case.checkpoint_id):
                raise CheckpointError("The completed workflow checkpoint was not saved.")
            self.store.finish(case_id, terminal.checkpoint_id)
