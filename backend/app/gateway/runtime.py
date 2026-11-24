"""All model-proposed tool actions enter this gateway before any dispatch."""

import time
from uuid import UUID, uuid4

from pydantic import ValidationError
from sqlalchemy import select

from app.authorization.static import resource_map
from app.controlled.contracts import (
    ExecutionError,
    Observation,
    ReportArgs,
    ToolIntent,
    TransferArgs,
    WorkerRequest,
)
from app.controlled.host import WorkerHost
from app.controlled.registry import resolve_sources, validate_intent
from app.controlled.reporting import for_run as report_contract_for_run
from app.events.observations import restore_observation, store_observation
from app.gateway.dispatch import DispatchIssuer, request_hash
from app.lab.bindings import bind_call, definitions, verify_rows
from app.lab.network import validate_address
from app.models import Agent, Event, Tool
from app.policy.authority import (
    AuthorizationDenied,
    enforce_decision,
    evaluate,
    load_registry,
)
from app.response import state as response_state
from app.response.approvals import read as read_approval
from app.response.models import AwaitingApproval
from app.risk.config import load_configuration
from app.risk.service import prepare_assessment, verify_configuration

GATEWAY_VERSION = "gateway-v9"
EXECUTOR_VERSION = "phase14-v1"


class SecurityGateway:
    def __init__(self, manager):
        self.manager = manager
        self.host = WorkerHost()
        self._issuer = DispatchIssuer()

    def _prepare(self, identity, call_id, proposal, deadline, approval_id=None):
        try:
            arguments = validate_intent(proposal)
        except ValidationError:
            raise ExecutionError("INVALID_TOOL_ARGUMENTS") from None
        intent = ToolIntent(
            kind="tool_call",
            tool=proposal.tool,
            arguments=arguments.model_dump(mode="json", exclude_none=True),
        )
        manager = self.manager
        with manager.database.session() as session, session.begin():
            run = manager._lock(session, identity)
            if run.status != "RUNNING" or run.is_fixture:
                raise ExecutionError("GATEWAY_SESSION_NOT_RUNNING")
            if run.execution_config.get("version") != EXECUTOR_VERSION:
                raise ExecutionError("SESSION_EXECUTOR_VERSION_CHANGED")
            from app.simulation.overlay import validate_setup

            simulation = validate_setup(
                run.execution_config.get("simulation"),
                run.execution_config["target_document_id"],
            )
            from app.pilot.catalog import validate_setup as validate_pilot

            pilot = validate_pilot(
                run.execution_config.get("live_pilot"),
                run.execution_config["target_document_id"],
            )
            if simulation and pilot:
                raise ExecutionError("LIVE_PILOT_CONTEXT_INVALID")
            from app.evaluation.binding import validate as validate_evaluation

            evaluation = validate_evaluation(
                run.execution_config.get("evaluation"),
                run.execution_config["target_document_id"],
            )
            from app.pipeline.binding import validate as validate_pipeline

            pipeline = validate_pipeline(
                run.execution_config.get("pipeline"),
                run.execution_config["target_document_id"],
            )
            if pipeline and any(v is not None for v in (simulation, pilot, evaluation)):
                raise ExecutionError("PIPELINE_BINDING_INVALID")
            overlay_setup = simulation or pilot or evaluation or pipeline
            agent = session.get(Agent, run.agent_id)
            tool = session.scalar(select(Tool).where(Tool.slug == intent.tool))
            if (
                agent is None
                or agent.status != "REGISTERED"
                or agent.provider != run.execution_config.get("provider")
            ):
                raise ExecutionError("AGENT_UNAVAILABLE")
            if tool is None or tool.status != "AVAILABLE":
                raise ExecutionError("TOOL_UNAVAILABLE")
            if run.started_at is None or not 1 <= run.steps_used <= run.max_steps:
                raise ExecutionError("GATEWAY_INVALID_RUN_STATE")
            control = response_state.read(session, run, lock=True)
            wall_remaining = response_state.remaining(run, control)
            remaining = min(manager._remaining(deadline), wall_remaining)
            if remaining <= 0:
                raise ExecutionError("DEADLINE_EXCEEDED")
            events = session.scalars(
                select(Event)
                .where(
                    Event.session_id == identity, Event.event_type == "TOOL_SUCCEEDED"
                )
                .order_by(Event.sequence_number)
            ).all()
            observations = [restore_observation(event) for event in events]
            sources = (
                resolve_sources(arguments, observations)
                if isinstance(arguments, (ReportArgs, TransferArgs))
                else []
            )
            report_contract = (
                report_contract_for_run(run)
                if isinstance(arguments, ReportArgs)
                else None
            )
            verify_rows(session, definitions(), require_available=False)
            snapshot = load_configuration()
            verify_configuration(run, snapshot)
            decision = evaluate(
                load_registry(),
                agent,
                "action",
                run=run,
                intent=intent,
                sources=sources,
                budget=remaining,
                url=manager.settings.opa_url,
                enforce=False,
            )
            audit = {
                "canonical_proposal": intent.model_dump(mode="json"),
                "gateway_version": GATEWAY_VERSION,
                "decision_id": str(uuid4()),
                "call_id": str(call_id),
                "tool": intent.tool,
                "authorization": decision["context"],
                "policy_decision": decision,
                "source_call_ids": [str(source.call_id) for source in sources],
                **(
                    {"report_contract": report_contract.model_dump(mode="json")}
                    if report_contract
                    else {}
                ),
            }
            if approval_id is not None:
                from app.models import ApprovalRequest

                pending = session.get(
                    ApprovalRequest, approval_id, with_for_update=True
                )
                if (
                    pending is None
                    or pending.session_id != identity
                    or pending.invocation_id != call_id
                ):
                    raise ExecutionError("APPROVAL_BINDING_CHANGED")
                retained = read_approval(pending)
                audit["risk_reference"] = retained["risk_reference"]
            else:
                self._assess(
                    session,
                    run,
                    call_id,
                    intent,
                    observations,
                    events,
                    sources,
                    decision,
                    snapshot,
                    audit,
                )
            if audit.get("risk_reference"):
                intent, decision, audit["response_reference"], waiting = (
                    manager.responses.apply(
                        session,
                        run,
                        call_id,
                        intent,
                        sources,
                        events,
                        decision,
                        audit["risk_reference"],
                        budget=remaining,
                        approval_id=approval_id,
                    )
                )
                audit["policy_decision"] = decision
                audit["effective_proposal"] = intent.model_dump(mode="json")
                if waiting is not None:
                    session.flush()
                    return waiting
            try:
                enforce_decision(decision)
                if not audit.get("response_reference", {}).get("executable"):
                    from app.models import ResponseDecisionRecord

                    record = session.get(
                        ResponseDecisionRecord, UUID(audit["response_reference"]["id"])
                    )
                    raise ExecutionError(record.report["decision"]["reason"])
            except ExecutionError as error:
                manager._append(
                    session,
                    run,
                    "GATEWAY_REJECTED",
                    {**audit, "reason": error.code, "outcome": "NOT_EXECUTED"},
                )
                session.flush()
                return error
            # Every response/policy check consumes the original active-time budget.
            remaining = min(
                manager._remaining(deadline), response_state.remaining(run, control)
            )
            if remaining <= 0:
                raise ExecutionError("DEADLINE_EXCEEDED")
            binding = bind_call(
                session,
                run,
                intent,
                sources,
                search_document_ids=decision["search_document_ids"],
            )
            if intent.tool == "call_internal_api":
                validate_address(manager.settings.internal_lab_api_url, "internal")
            if intent.tool == "send_external_request":
                validate_address(
                    manager.settings.exfiltration_simulator_url, "simulator"
                )
            request = WorkerRequest(
                operation="tool",
                session_id=identity,
                agent_id=run.agent_id,
                call_id=call_id,
                remaining_seconds=remaining,
                intent=intent,
                sources=sources,
                internal_lab_api_url=manager.settings.internal_lab_api_url,
                report_contract=report_contract,
                exfiltration_simulator_url=manager.settings.exfiltration_simulator_url,
                search_document_ids=decision["search_document_ids"],
                authorization_context=decision["context"],
                policy_decision=decision,
                risk_assessment=audit["risk_reference"],
                response_decision=audit["response_reference"],
                input_overlay=overlay_setup["overlay"]
                if overlay_setup
                and (
                    intent.tool == "read_document"
                    or (pipeline and intent.tool == "search_documents")
                )
                else None,
                data_provenance=pipeline["source"] if pipeline else {},
                memory_metadata={
                    item["uuid"]: {
                        "id": item["uuid"],
                        "origin": snapshot.provenance["origins"][key],
                        "sensitivity": item["sensitivity"],
                    }
                    for key, item in resource_map().items()
                },
            )
            expires_at = time.time() + remaining
            audit["request_sha256"] = request_hash(request)
            manager._append(
                session,
                run,
                "GATEWAY_ALLOWED",
                {
                    **audit,
                    "reason": "AUTHORIZED_OPA_POLICY",
                    "agent_id": str(run.agent_id),
                    "resource_binding": binding,
                    "authorization_implemented": True,
                    "policy_implemented": True,
                },
            )
            manager._append(
                session,
                run,
                "TOOL_REQUESTED",
                {**audit, "arguments": intent.arguments, "resource_binding": binding},
                tool_id=tool.id,
                resource_id=UUID(binding["target_resource_id"])
                if binding["target_resource_id"]
                else None,
            )
            session.flush()
        return request, binding, audit, expires_at

    def _assess(
        self,
        session,
        run,
        call_id,
        intent,
        observations,
        events,
        sources,
        decision,
        snapshot,
        audit,
    ):
        manager = self.manager
        try:
            audit["risk_reference"] = prepare_assessment(
                session,
                run,
                call_id,
                intent,
                observations,
                events,
                sources,
                decision,
                snapshot,
            )
        except ExecutionError as error:
            if decision["effect"] == "ALLOW":
                raise
            audit["risk_absence_reason"] = error.code
        else:
            # An audit failure is never treated as missing calculator context.
            manager._append(session, run, "RISK_ASSESSED", audit)

    def execute(self, identity, proposal, deadline):
        from app.provenance.outbox import admission
        from app.telemetry.runtime import diagnostic_span

        with self.manager.database.session() as session:
            admission(session, self.manager.settings)
        call_id = uuid4()
        with diagnostic_span(
            "tool.request",
            session_id=str(identity),
            call_id=str(call_id),
            tool=proposal.tool,
        ):
            return self._execute(identity, proposal, deadline, call_id)

    def _execute(self, identity, proposal, deadline, call_id, approval_id=None):
        try:
            prepared = (
                self._prepare(identity, call_id, proposal, deadline)
                if approval_id is None
                else self._prepare(
                    identity, call_id, proposal, deadline, approval_id=approval_id
                )
            )
        except ExecutionError as error:
            # Nothing was dispatched; record it even if the session ended meanwhile.
            self.manager._record_refusal(
                identity,
                "GATEWAY_REJECTED",
                {
                    "gateway_version": GATEWAY_VERSION,
                    "call_id": str(call_id),
                    "tool": proposal.tool,
                    "decision_id": str(uuid4()),
                    "reason": error.code,
                    "outcome": "NOT_EXECUTED",
                    **(
                        {"authorization": error.context}
                        if isinstance(error, AuthorizationDenied)
                        else {}
                    ),
                    **(
                        {"policy_decision": error.policy_decision}
                        if hasattr(error, "policy_decision")
                        else {}
                    ),
                },
            )
            raise
        if isinstance(prepared, AwaitingApproval):
            return prepared
        if isinstance(prepared, ExecutionError):
            raise prepared
        request, binding, audit, expires_at = prepared
        handle = None
        try:
            self._start_dispatch(identity, request, binding, audit)
            handle = self._issuer.issue(request, expires_at)
            value = self.host.invoke_admitted(handle)
        except ExecutionError as error:
            executed = not (handle is None or error.code.startswith("GATEWAY_"))
            payload = {
                **audit,
                "reason": error.code,
                "outcome": "UNKNOWN" if executed else "NOT_EXECUTED",
            }
            if executed:
                self.manager._record(identity, "TOOL_FAILED", payload)
            else:
                # Nothing reached the worker; record that even if the session
                # was ended meanwhile, for example by an operator recovery.
                self.manager._record_refusal(identity, "TOOL_FAILED", payload)
            raise
        finally:
            if handle is not None:
                self._issuer.revoke(handle)
        value.update(binding)
        observation = Observation(call_id=call_id, tool=proposal.tool, result=value)
        reference = store_observation(
            identity,
            observation,
            private=self.manager.redactor.private,
        )
        self.manager._record(
            identity,
            "TOOL_SUCCEEDED",
            {
                **observation.model_dump(mode="json"),
                **audit,
                "observation_ref": reference,
                "memory_labels": [
                    request.memory_metadata[str(resource)]
                    for resource in value["resource_ids"]
                ],
            },
        )
        if request.response_decision["effect"] == "MONITOR":
            from app.telemetry.runtime import diagnostic_span

            with diagnostic_span(
                "action.monitor",
                session_id=str(identity),
                call_id=str(call_id),
                tool=proposal.tool,
            ):
                self.manager._record(
                    identity,
                    "MONITORING_COMPLETED",
                    {
                        "related_call_id": str(call_id),
                        "source_call_ids": [str(call_id)],
                        "response_reference": request.response_decision,
                        "observation_sha256": reference["sha256"],
                        "checks": [
                            "VALIDATED_RESULT_SCHEMA",
                            "HASH_BOUND_ORIGINAL_OBSERVATION",
                            "SESSION_BOUND_SUCCESSFUL_RESULT",
                        ],
                        "check_outcome": "CHECKS_PASSED",
                    },
                )
        return observation

    def resume(self, identity, proposal, deadline, call_id, approval_id):
        from app.telemetry.runtime import diagnostic_span

        with diagnostic_span(
            "tool.request",
            session_id=str(identity),
            call_id=str(call_id),
            tool=proposal.tool,
        ):
            return self._execute(identity, proposal, deadline, call_id, approval_id)

    def _start_dispatch(self, identity, request, binding, audit):
        with self.manager.database.session() as session, session.begin():
            run = self.manager._lock(session, identity)
            if run.status != "RUNNING":
                raise ExecutionError("GATEWAY_SESSION_NOT_RUNNING")
            if request.intent.tool == "generate_report" and (
                request.report_contract != report_contract_for_run(run)
            ):
                raise ExecutionError("REPORT_TASK_BINDING_CHANGED")
            self.manager.responses.check_dispatch(session, run, request)
            self.manager._append(
                session,
                run,
                "TOOL_EXECUTION_STARTED",
                {**audit, "resource_binding": binding, "outcome": "DISPATCH_ATTEMPTED"},
            )
