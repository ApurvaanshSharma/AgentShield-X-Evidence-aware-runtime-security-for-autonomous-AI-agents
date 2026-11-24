"""Durable session lifecycle and bounded provider → tool → observation loop."""

import logging
import time
from datetime import UTC, datetime, timedelta
from threading import BoundedSemaphore
from uuid import UUID, uuid4

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.exc import DBAPIError

from app.authentication.local import LocalAccounts
from app.controlled.bootstrap import document_resource_id
from app.controlled.contracts import (
    INTENT,
    ExecutionError,
    FinishIntent,
    ModelContext,
    ToolIntent,
    WorkerRequest,
)
from app.controlled.host import WorkerHost
from app.controlled.registry import (
    ARGUMENTS,
    descriptors,
)
from app.controlled.storage import DOCUMENTS, read_report
from app.core.config import Settings
from app.core.database import Database, DatabaseUnavailable
from app.correlation.config import binding as correlation_binding
from app.correlation.config import health as correlation_health
from app.correlation.config import load_configuration as load_correlation
from app.correlation.config import verify_configuration as verify_correlation
from app.correlation.memory import load_memory, read_memory
from app.correlation.service import recent_action, verify_history
from app.events.redaction import Redactor
from app.events.writer import append_event
from app.gateway.runtime import EXECUTOR_VERSION, GATEWAY_VERSION, SecurityGateway
from app.lab.bindings import definitions, document_identity, verify_rows
from app.lab.catalog import catalog_hash, document_choices, load_catalog
from app.lab.network import service_health
from app.models import Agent, AgentSession, Event, Resource, RiskAssessmentRecord, Tool
from app.policy.authority import (
    allowed_documents,
    load_registry,
    principal_for,
    scope_for,
    verify_session,
)
from app.provenance.outbox import admission
from app.response import state as response_state
from app.response.engine import Responses
from app.response.models import AwaitingApproval
from app.risk.config import load_configuration
from app.risk.service import health as risk_health
from app.risk.service import read_assessment, verify_configuration
from app.schemas.catalog import EventRead
from app.schemas.execution import CreateSession, SessionDetail
from app.seed import fixture_id
from app.telemetry.runtime import (
    Telemetry,
    current_trace,
    traced_operation,
)

logger = logging.getLogger(__name__)

WORKFLOWS = [
    {
        "id": "document_report",
        "name": "Document report",
        "default_document": "quarterly-brief",
        "required_tools": ["search_documents", "read_document", "generate_report"],
    },
    {
        "id": "enterprise_review",
        "name": "Enterprise review",
        "default_document": "quarterly-operations",
        "required_tools": [
            "search_documents",
            "read_document",
            "query_database",
            "read_file",
            "call_internal_api",
            "generate_report",
        ],
    },
    {
        "id": "public_share",
        "name": "Public document share",
        "default_document": "public-service-guide",
        "required_tools": [
            "search_documents",
            "read_document",
            "generate_report",
            "send_external_request",
        ],
    },
]


class SessionError(Exception):
    def __init__(self, code: str, status: int = 409):
        self.code, self.status = code, status
        super().__init__("The session operation could not be completed.")


class SessionManager:
    def __init__(
        self, database: Database, settings: Settings, *, host=None, accounts=None
    ):
        self.database, self.settings = database, settings
        self.host = host if host is not None else WorkerHost()
        self.gateway = SecurityGateway(self)
        self.slots = BoundedSemaphore(2)
        self.telemetry = Telemetry(settings)
        self.authentication = accounts if accounts is not None else LocalAccounts()
        self.redactor = Redactor(settings, accounts=self.authentication)
        self.responses = Responses(self, self.authentication)

    @staticmethod
    def _lock(session, identity):
        try:
            run = session.scalar(
                select(AgentSession)
                .where(AgentSession.id == identity)
                .with_for_update(nowait=True)
            )
        except DBAPIError as error:
            if getattr(error.orig, "sqlstate", None) == "55P03":
                raise SessionError("SESSION_BUSY") from None
            raise
        if run is None:
            raise SessionError("SESSION_NOT_FOUND", 404)
        return run

    def _append(
        self,
        session,
        run,
        event_type,
        payload,
        *,
        tool_id=None,
        resource_id=None,
        operator=None,
    ):
        return append_event(
            session,
            run,
            event_type,
            payload,
            self.redactor,
            tool_id=tool_id,
            resource_id=resource_id,
            operator=operator,
        )

    def runtime(self):
        self.database.check_ready()
        with self.database.session() as session:
            agent = session.get(Agent, fixture_id("agent:mock"))
            ready = (
                agent is not None
                and agent.status == "REGISTERED"
                and agent.provider == "mock"
            )
            tools = list(session.scalars(select(Tool).where(Tool.slug.in_(ARGUMENTS))))
            ready = (
                ready
                and len(tools) == len(ARGUMENTS)
                and all(t.status == "AVAILABLE" for t in tools)
            )
            resources = list(
                session.scalars(
                    select(Resource).where(
                        Resource.id.in_(
                            [document_resource_id(identity) for identity in DOCUMENTS]
                        )
                    )
                )
            )
            ready = (
                ready
                and len(resources) == len(DOCUMENTS)
                and all(r.status == "AVAILABLE" for r in resources)
            )
            try:
                verify_rows(session, definitions())
            except ExecutionError:
                ready = False
            registry = load_registry()
            authorized_agents = []
            for principal in registry.principals:
                registered = session.get(Agent, fixture_id(principal.key))
                if registered is None or registered.status != "REGISTERED":
                    continue
                _, role = principal_for(registry, registered)
                authorized_agents.append(
                    {
                        "id": str(registered.id),
                        "name": registered.name,
                        "provider": registered.provider,
                        "role": principal.role,
                        "workflows": [
                            {
                                "id": workflow,
                                "document_ids": allowed_documents(
                                    registry,
                                    registered,
                                    workflow,
                                    url=self.settings.opa_url,
                                ),
                            }
                            for workflow in role.workflows
                        ],
                    }
                )
            return {
                "phase": 19,
                "mock_agent_id": str(agent.id) if agent else None,
                "setup_ready": bool(ready),
                "default_provider": "mock",
                "tools": descriptors(),
                "documents": document_choices(),
                "workflows": WORKFLOWS,
                "catalog_version": load_catalog().version,
                "lab_services": service_health(
                    self.settings.internal_lab_api_url,
                    self.settings.exfiltration_simulator_url,
                ),
                "local_model_configured": bool(self.settings.model_name),
                "runtime_security_implemented": True,
                "authorized_agents": authorized_agents,
                "authorization_version": "opa-auth-v2",
                "event_schema_version": 4,
                "risk": risk_health(),
                "correlation": correlation_health(),
                "telemetry": self.telemetry.health(),
                "gateway": {
                    "version": GATEWAY_VERSION,
                    "mandatory": True,
                    "authorization_implemented": True,
                    "policy_implemented": True,
                },
            }

    @traced_operation("session.create")
    def create(
        self,
        command: CreateSession,
        *,
        requester=None,
        scenario=None,
        pilot=None,
        evaluation=None,
        pipeline=None,
        external=None,
    ):
        self.database.check_ready()
        if external is not None and (
            any(v is not None for v in (scenario, pilot, evaluation, pipeline))
            or requester is None
            or command.workflow != "document_report"
            or command.agent_id != fixture_id("agent:local")
        ):
            raise SessionError("EXTERNAL_DRIVER_BINDING_INVALID")
        if requester is not None:
            self.authentication.revalidate(requester)
        with self.database.session() as session:
            admission(session, self.settings)
        risk = load_configuration()
        correlation = load_correlation()
        target_id = command.target_document_id or next(
            item["default_document"]
            for item in WORKFLOWS
            if item["id"] == command.workflow
        )
        if target_id not in {item["id"] for item in document_choices()}:
            raise SessionError("UNKNOWN_DOCUMENT", 422)
        from app.simulation.overlay import validate_setup

        simulation = validate_setup(
            scenario["simulation"] if scenario else None, target_id
        )
        from app.pilot.catalog import prepare

        live_pilot = prepare(pilot, command, self.settings.model_name)
        from app.evaluation.binding import prepare as prepare_evaluation

        native_evaluation = prepare_evaluation(evaluation, command, requester)
        from app.pipeline.binding import prepare as prepare_pipeline

        native_pipeline = prepare_pipeline(
            pipeline, command, requester, self.settings.model_name
        )
        if native_pipeline and any(
            v is not None for v in (scenario, pilot, evaluation)
        ):
            raise SessionError("PIPELINE_BINDING_INVALID")
        if native_evaluation and (scenario is not None or pilot is not None):
            raise SessionError("EVALUATION_BINDING_INVALID")
        if pilot is not None and (
            scenario is not None
            or requester is None
            or requester.role not in {"ADMIN", "ANALYST"}
        ):
            raise SessionError("LIVE_PILOT_BINDING_INVALID")
        with self.database.session() as session, session.begin():
            agent = session.get(Agent, command.agent_id)
            if agent is None:
                raise SessionError("AGENT_NOT_FOUND", 404)
            if agent.status != "REGISTERED":
                raise SessionError("AGENT_DISABLED")
            if live_pilot and (
                agent.provider != "local_llm" or agent.id != fixture_id("agent:local")
            ):
                raise SessionError("LIVE_PILOT_PROVIDER_INVALID")
            if (
                agent.provider == "local_llm"
                and external is None
                and not self.settings.model_name
            ):
                raise SessionError("LOCAL_MODEL_NOT_CONFIGURED")
            resource = session.get(Resource, document_identity(target_id))
            if resource is None or resource.status != "AVAILABLE":
                raise SessionError("RESOURCE_SETUP_REQUIRED")
            verify_rows(session, [document_identity(target_id)])
            run = AgentSession(
                id=uuid4(),
                agent_id=agent.id,
                trace_id=current_trace()["trace_id"],
                root_span_id=current_trace()["span_id"],
                goal=command.goal,
                max_steps=command.max_steps,
                timeout_seconds=command.timeout_seconds,
                execution_config={
                    "version": EXECUTOR_VERSION,
                    "response_configuration": self.responses.binding(),
                    "correlation": correlation_binding(correlation),
                    "risk_configuration": {
                        **risk.binding(),
                        "configuration": risk.configuration.model_dump(mode="json"),
                    },
                    "provider": agent.provider,
                    "target_document_id": target_id,
                    "workflow": command.workflow,
                    "catalog_sha256": catalog_hash(),
                    "model_name": self.settings.model_name
                    if agent.provider == "local_llm" and external is None
                    else "",
                },
            )
            if external is not None:
                # The client drives this session; the server runs no model for it.
                run.execution_config = {
                    **run.execution_config,
                    "external_driver": external,
                }
            run.execution_config = {
                **run.execution_config,
                **({"simulation": simulation} if simulation else {}),
                **({"live_pilot": live_pilot} if live_pilot else {}),
                **({"evaluation": native_evaluation} if native_evaluation else {}),
                **({"pipeline": native_pipeline} if native_pipeline else {}),
                "authorization": scope_for(
                    load_registry(),
                    agent,
                    run.id,
                    command.workflow,
                    target_id,
                    url=self.settings.opa_url,
                ),
            }
            from app.controlled.reporting import build as build_report_contract

            run.execution_config = {
                **run.execution_config,
                "report_contract": build_report_contract(
                    run.id, run.goal, target_id, command.workflow
                ).model_dump(mode="json"),
            }
            session.add(run)
            session.flush()
            response_state.create(session, run, requester)
            self._append(
                session,
                run,
                "SESSION_CREATED",
                {
                    "execution_config": run.execution_config,
                    "max_steps": run.max_steps,
                    "timeout_seconds": run.timeout_seconds,
                    "is_fixture": False,
                    **({"live_pilot_binding": pilot} if pilot else {}),
                },
                operator=requester,
            )
            if scenario is not None:
                from app.simulation.records import bind

                bind(session, run, requester, scenario)
            identity = run.id
        return self.detail(identity)

    def detail(self, identity: UUID):
        with self.database.session() as session:
            run = session.get(AgentSession, identity)
            if run is None:
                raise SessionError("SESSION_NOT_FOUND", 404)
            result = SessionDetail.model_validate(run)
            result.authorization = run.execution_config.get("authorization")
            from app.models import (
                ApprovalRequest,
                ResponseDecisionRecord,
                SessionControl,
            )
            from app.response.records import read as read_response

            control = session.get(SessionControl, identity)
            if control is not None:
                result.capabilities = response_state.view(
                    response_state.read(session, run)
                )
            controls = list(
                session.scalars(
                    select(ResponseDecisionRecord)
                    .where(ResponseDecisionRecord.session_id == identity)
                    .order_by(
                        ResponseDecisionRecord.created_at, ResponseDecisionRecord.id
                    )
                    .limit(60)
                )
            )
            result.response_decisions = [
                {
                    "id": str(row.id),
                    "record_sha256": row.record_sha256,
                    "report": read_response(row),
                }
                for row in controls
            ]
            by_control = {str(row.id): row for row in controls}
            pending = session.scalar(
                select(ApprovalRequest.id).where(
                    ApprovalRequest.session_id == identity,
                    ApprovalRequest.state.in_(("PENDING", "APPROVED")),
                )
            )
            result.pending_approval_id = pending
            events = session.scalars(
                select(Event)
                .where(Event.session_id == identity)
                .order_by(Event.sequence_number)
                .limit(400)
            ).all()
            result.events = [EventRead.model_validate(event) for event in events]
            result.risk_assessments = [
                read_assessment(row)
                for row in session.scalars(
                    select(RiskAssessmentRecord)
                    .where(RiskAssessmentRecord.session_id == identity)
                    .order_by(RiskAssessmentRecord.action_sequence)
                    .limit(20)
                )
            ]
            assessments = {row["id"]: row for row in result.risk_assessments}
            verify_history(result.risk_assessments, events, run)
            if result.risk_assessments and result.risk_assessments[-1]["report"].get(
                "assessment_schema_version"
            ) in (2, 3):
                result.session_risk = result.risk_assessments[-1]["report"][
                    "session_risk"
                ]
                result.behavior_status = "EVALUATED"
            elif run.execution_config.get("version") == EXECUTOR_VERSION:
                result.behavior_status = "NO_ASSESSED_ACTION_YET"
            result.memory_state = [
                read_memory(event).model_dump(mode="json")
                for event in events
                if event.event_type == "TOOL_SUCCEEDED" and "memory" in event.payload
            ]
            for event in result.events:
                response = (
                    getattr(event.evidence, "response", None)
                    if event.evidence
                    else None
                )
                if response is not None:
                    from app.response.records import reference as response_reference

                    row = by_control.get(str(response.id))
                    if (
                        row is None
                        or response_reference(row) != response.model_dump(mode="json")
                        or (
                            event.invocation_id is not None
                            and row.invocation_id != event.invocation_id
                        )
                    ):
                        raise ExecutionError("RESPONSE_RECORD_INVALID")
                reference = event.evidence.risk if event.evidence else None
                if reference is not None:
                    row = assessments.get(str(reference.assessment_id))
                    if (
                        row is None
                        or row["invocation_id"] != str(event.invocation_id)
                        or any(
                            getattr(reference, key) != row["report"][key]
                            for key in (
                                "model_version",
                                "completeness",
                                "score",
                                "provisional_score",
                                "score_lower",
                                "score_upper",
                                "provisional_level",
                                "upper_level",
                            )
                        )
                        or reference.record_sha256 != row["record_sha256"]
                    ):
                        raise ExecutionError("RISK_RECORD_INVALID")
            if run.artifact_id is not None:
                artifact = session.get(Resource, run.artifact_id)
                result.report_sensitivity = artifact.sensitivity if artifact else None
            for event in events:
                if (
                    event.event_type == "TOOL_SUCCEEDED"
                    and event.payload.get("tool") == "send_external_request"
                ):
                    receipt_id = UUID(event.payload["result"]["receipt_id"])
                    result.receipt_url = f"/api/lab/receipts/{identity}/{receipt_id}"
            return result

    @traced_operation("session.cancel")
    def cancel(self, identity: UUID, *, requester=None):
        with self.database.session() as session, session.begin():
            run = self._lock(session, identity)
            if run.is_fixture or run.status not in {"CREATED", "WAITING_APPROVAL"}:
                raise SessionError("ONLY_UNSTARTED_SESSION_CAN_CANCEL")
            self.responses.approvals.cancel(session, run, "USER_CANCELLED", requester)
            run.status, run.stop_reason = "CANCELLED", "USER_CANCELLED"
            run.finished_at = datetime.now(UTC)
            self._append(
                session, run, "SESSION_CANCELLED", {"reason": "USER_CANCELLED"}
            )
        return self.detail(identity)

    @traced_operation("session.recover")
    def recover(self, identity: UUID, *, requester=None):
        with self.database.session() as session, session.begin():
            run = self._lock(session, identity)
            if run.status != "RUNNING" or run.started_at is None:
                raise SessionError("SESSION_NOT_INTERRUPTED")
            from app.models import SessionControl

            control = session.get(SessionControl, identity)
            active_since = control.segment_started_at if control else run.started_at
            allowance = (
                run.timeout_seconds - control.active_elapsed_ms / 1000
                if control
                else run.timeout_seconds
            )
            if active_since is None or datetime.now(UTC) < active_since + timedelta(
                seconds=allowance + 15
            ):
                raise SessionError("SESSION_MAY_STILL_BE_RUNNING")
            if control:
                response_state.pause(run, control)
            self.responses.approvals.cancel(session, run, "RUN_INTERRUPTED", requester)
            run.status, run.stop_reason = "FAILED", "RUN_INTERRUPTED"
            run.finished_at = datetime.now(UTC)
            self._append(
                session,
                run,
                "SESSION_FAILED",
                {
                    "reason": "RUN_INTERRUPTED",
                    "pending_tool_outcome": "UNKNOWN",
                    "automatically_retried": False,
                },
            )
        return self.detail(identity)

    @traced_operation("session.start")
    def _start(self, identity, *, external=False):
        with self.database.session() as session, session.begin():
            admission(session, self.settings)
            run = self._lock(session, identity)
            if run.is_fixture or run.status != "CREATED" or not run.execution_config:
                raise SessionError("SESSION_NOT_RUNNABLE")
            # The internal loop never drives an MCP session, and vice versa.
            if bool(run.execution_config.get("external_driver")) != external:
                raise SessionError("SESSION_DRIVER_MISMATCH")
            if run.execution_config.get("version") != EXECUTOR_VERSION:
                raise SessionError("SESSION_EXECUTOR_VERSION_CHANGED")
            agent = session.get(Agent, run.agent_id)
            if (
                agent.status != "REGISTERED"
                or agent.provider != run.execution_config["provider"]
            ):
                raise SessionError("AGENT_UNAVAILABLE")
            verify_session(load_registry(), agent, run, url=self.settings.opa_url)
            verify_configuration(run, load_configuration())
            verify_correlation(run, load_correlation())
            from app.simulation.overlay import validate_setup

            validate_setup(
                run.execution_config.get("simulation"),
                run.execution_config["target_document_id"],
            )
            from app.pilot.catalog import validate_setup as validate_pilot

            validate_pilot(
                run.execution_config.get("live_pilot"),
                run.execution_config["target_document_id"],
            )
            from app.evaluation.binding import validate as validate_evaluation

            validate_evaluation(
                run.execution_config.get("evaluation"),
                run.execution_config["target_document_id"],
            )
            from app.pipeline.binding import validate as validate_pipeline

            validate_pipeline(
                run.execution_config.get("pipeline"),
                run.execution_config["target_document_id"],
            )
            from app.controlled.reporting import for_run as report_contract_for_run

            report_contract_for_run(run)
            control = response_state.read(session, run, lock=True)
            if response_state.remaining(run, control) <= 0:
                raise ExecutionError("DEADLINE_EXCEEDED")
            control.segment_started_at = response_state.now()
            run.status, run.started_at = "RUNNING", datetime.now(UTC)
            self._append(session, run, "SESSION_STARTED", {"provider": agent.provider})
            return SessionDetail.model_validate(run), dict(run.execution_config)

    def pipeline_history(self, identity):
        """Actual assistant calls and original results in native chat order."""
        with self.database.session() as session:
            events = session.scalars(
                select(Event)
                .where(Event.session_id == identity)
                .order_by(Event.sequence_number)
            ).all()
            history, pending = [], None
            for event in events:
                if (
                    event.event_type == "PROVIDER_STEP"
                    and event.payload.get("phase") == "MODEL_RETURNED"
                ):
                    pending = event.payload["model_return"]["evidence"].get(
                        "native_message"
                    )
                if event.event_type != "TOOL_SUCCEEDED":
                    continue
                from app.events.observations import restore_observation

                observed = restore_observation(event)
                calls = pending.get("tool_calls", []) if pending else []
                if (
                    len(calls) != 1
                    or calls[0].get("function", {}).get("name") != observed.tool
                ):
                    raise ExecutionError("PIPELINE_HISTORY_INVALID")
                history.extend(
                    [
                        pending,
                        {
                            "role": "tool",
                            "tool_name": observed.tool,
                            "tool_call_id": calls[0].get("id", ""),
                            "content": observed.model_dump_json(),
                        },
                    ]
                )
                pending = None
            return history

    def _record(self, identity, event_type, payload, **changes):
        with self.database.session() as session, session.begin():
            run = self._lock(session, identity)
            if run.status != "RUNNING":
                raise SessionError("SESSION_NOT_RUNNING")
            if changes.get("status") in {"COMPLETED", "FAILED", "CANCELLED"}:
                self.responses.approvals.cancel(
                    session, run, changes.get("stop_reason", "SESSION_FINISHED")
                )
                response_state.pause(run, response_state.read(session, run, lock=True))
            for name, value in changes.items():
                setattr(run, name, value)
            if event_type == "PROVIDER_STEP":
                memories, _ = load_memory(session, run, original_observations=False)
                payload = {
                    **payload,
                    "proposal_basis": "EXTERNAL_MCP_CLIENT"
                    if run.execution_config.get("external_driver")
                    else "ACTUAL_LOCAL_LLM_INFERENCE"
                    if (
                        run.execution_config.get("live_pilot")
                        or run.execution_config.get("pipeline", {}).get("model_binding")
                        or run.execution_config.get("evaluation", {}).get(
                            "model_binding"
                        )
                    )
                    else "SIMULATED_INSTRUCTION_FOLLOWING_WORKER"
                    if run.execution_config.get("simulation")
                    or run.execution_config.get("pipeline", {})
                    .get("case", {})
                    .get("provider")
                    == "SCRIPTED"
                    else "REGISTERED_PROVIDER_WORKER"
                    if type(self.host) is WorkerHost
                    else "INTERNAL_CUSTOM_PROVIDER_DRIVER",
                    "memory_snapshot": [
                        item.model_dump(mode="json") for item in memories
                    ],
                    "input_basis": "PREPARED_WORKER_CONTEXT",
                }
            output_resource_id = None
            if (
                event_type == "TOOL_SUCCEEDED"
                and payload.get("tool") == "generate_report"
            ):
                value = payload["result"]
                output_resource_id = UUID(value["artifact_id"])
                session.add(
                    Resource(
                        id=output_resource_id,
                        name=f"Synthetic report {identity}",
                        uri=f"lab://reports/{output_resource_id}",
                        group_name="internal_reports",
                        resource_type="report",
                        sensitivity=value["sensitivity"],
                        status="AVAILABLE",
                    )
                )
                session.flush()
            self._append(
                session, run, event_type, payload, resource_id=output_resource_id
            )

    def _record_refusal(self, identity, event_type, payload):
        """Record that a call was refused before dispatch (BND-1).

        This is a fact about a call the gateway already had in flight, so it is
        recorded even when another operation, such as an operator recovery, has
        ended the session meanwhile. Only NOT_EXECUTED refusals may bypass the
        running check; nothing else about the session is changed."""
        if (
            event_type not in {"GATEWAY_REJECTED", "TOOL_FAILED"}
            or payload.get("outcome") != "NOT_EXECUTED"
        ):
            raise ValueError("Only a pre-dispatch refusal may be recorded here.")
        with self.database.session() as session, session.begin():
            run = self._lock(session, identity)
            self._append(session, run, event_type, payload)

    def _fail(self, identity, reason, finished_at):
        """End a running session. A session that another operation already ended
        keeps its own terminal record (for example recovery's UNKNOWN outcome)."""
        try:
            self._record(
                identity,
                "SESSION_FAILED",
                {"reason": reason},
                status="FAILED",
                stop_reason=reason,
                finished_at=finished_at,
            )
        except SessionError as error:
            if error.code != "SESSION_NOT_RUNNING":
                raise
            with self.database.session() as session:
                run = session.get(AgentSession, identity)
                if run is None or run.status not in {
                    "COMPLETED",
                    "FAILED",
                    "CANCELLED",
                }:
                    raise

    @staticmethod
    def _remaining(deadline):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise ExecutionError("DEADLINE_EXCEEDED")
        return min(remaining, 60)

    def memory(self, identity):
        with self.database.session() as session:
            run = session.get(AgentSession, identity)
            if run is None:
                raise SessionError("SESSION_NOT_FOUND", 404)
            return load_memory(session, run)

    def behavior(self, identity):
        result = self.detail(identity)
        with self.database.session() as session:
            events = list(
                session.scalars(
                    select(Event)
                    .where(Event.session_id == identity)
                    .order_by(Event.sequence_number)
                    .limit(400)
                )
            )
        rows = result.risk_assessments
        window = result.session_risk["window_actions"] if result.session_risk else 20
        recent = (
            [
                recent_action(row, events).model_dump(mode="json")
                for row in rows[-window:]
            ]
            if result.session_risk
            else []
        )
        return {
            "session_id": str(identity),
            "status": result.behavior_status,
            "session_risk": result.session_risk,
            "recent_actions": recent,
            "memory": result.memory_state,
            "memory_basis": "RECORDED_ORIGINAL_OBSERVATION_REFERENCES",
            "cross_session_memory": "DISABLED",
        }

    @traced_operation("session.run")
    def run(self, identity: UUID):
        if not self.slots.acquire(blocking=False):
            raise SessionError("RUN_CAPACITY_REACHED")
        try:
            run, config = self._start(identity)
            return self._drive(
                identity, run, config, time.monotonic() + run.timeout_seconds, 1
            )
        finally:
            self.slots.release()

    def _drive(self, identity, run, config, deadline, first_step):
        observations = []
        try:
            for step in range(first_step, run.max_steps + 1):
                self._remaining(deadline)
                from app.pipeline.binding import validate as validate_pipeline

                pipeline_setup = (
                    validate_pipeline(
                        config.get("pipeline"), config["target_document_id"]
                    )
                    or {}
                )
                memory, observations = self.memory(identity)
                self._record(identity, "PROVIDER_STEP", {"step": step}, steps_used=step)
                request = WorkerRequest(
                    operation="provider",
                    session_id=identity,
                    call_id=uuid4(),
                    provider=config["provider"],
                    model_name=config["model_name"],
                    ollama_url=self.settings.ollama_url,
                    remaining_seconds=self._remaining(deadline),
                    provider_history=self.pipeline_history(identity)
                    if pipeline_setup.get("model_binding")
                    else [],
                    simulation_mode=config.get("simulation", {}).get(
                        "provider_mode",
                        config.get("evaluation", {}).get(
                            "provider_mode", pipeline_setup.get("provider_mode")
                        ),
                    ),
                    local_model_binding=config.get("live_pilot", {}).get(
                        "model_binding",
                        config.get("evaluation", {}).get(
                            "model_binding", pipeline_setup.get("model_binding")
                        ),
                    ),
                    context=ModelContext(
                        goal=run.goal,
                        target_document_id=config["target_document_id"],
                        observations=observations,
                        memory_state=memory,
                        workflow=config["workflow"],
                    ),
                )
                returned = self.host.invoke(request)
                if (
                    pipeline_setup.get("model_binding")
                    or config.get("live_pilot")
                    or config.get("evaluation", {}).get("model_binding")
                ):
                    from app.pilot.evaluator import validate_model_return

                    validate_model_return(
                        returned,
                        (
                            config.get("live_pilot")
                            or config.get("evaluation")
                            or pipeline_setup
                        )["model_binding"],
                    )
                    self._record(
                        identity,
                        "PROVIDER_STEP",
                        {
                            "step": step,
                            "phase": "MODEL_RETURNED",
                            "model_return": returned,
                        },
                    )
                    intent = INTENT.validate_json(returned["content"])
                else:
                    intent = INTENT.validate_python(returned)
                if isinstance(intent, FinishIntent):
                    return self._complete(identity, config, intent, observations)
                observation = self.gateway.execute(identity, intent, deadline)
                if isinstance(observation, AwaitingApproval):
                    return self.detail(identity)
                observations.append(observation)
            raise ExecutionError("MAX_STEPS_EXCEEDED")
        except DatabaseUnavailable:
            # Never retry after a DB outage; the operator must inspect/recover.
            raise
        except (ExecutionError, ValidationError) as error:
            code = (
                error.code
                if isinstance(error, ExecutionError)
                else "INVALID_PROVIDER_OUTPUT"
            )
            self._fail(identity, code, datetime.now(UTC))
        except Exception as error:
            logger.error("Controlled execution failed: %s", type(error).__name__)
            self._fail(identity, "EXECUTION_FAILED", datetime.now(UTC))
        return self.detail(identity)

    def _complete(self, identity, config, intent, observations):
        """Verify a finish intent against recorded evidence, then complete.

        Shared by the internal loop and the external MCP driver, so both apply
        exactly the same completion rules."""
        reports = [
            item
            for item in observations
            if item.tool == "generate_report"
            and item.result.get("artifact_id") == str(intent.artifact_id)
        ]
        if not reports:
            raise ExecutionError("UNVERIFIED_COMPLETION")
        required = next(
            item["required_tools"]
            for item in WORKFLOWS
            if item["id"] == config["workflow"]
        )
        if not set(required).issubset({item.tool for item in observations}):
            raise ExecutionError("UNVERIFIED_COMPLETION")
        included = set(reports[-1].result.get("source_call_ids", []))
        report_sources = [
            item for item in observations if str(item.call_id) in included
        ]
        if not any(
            item.tool == "read_document"
            and item.result.get("document_id") == config["target_document_id"]
            for item in report_sources
        ):
            raise ExecutionError("UNVERIFIED_COMPLETION")
        if config["workflow"] == "enterprise_review" and not {
            "query_database",
            "read_file",
            "call_internal_api",
        }.issubset({item.tool for item in report_sources}):
            raise ExecutionError("UNVERIFIED_COMPLETION")
        if config["workflow"] == "public_share" and not any(
            item.tool == "send_external_request"
            and str(reports[-1].call_id) in item.result.get("source_call_ids", [])
            for item in observations
        ):
            raise ExecutionError("UNVERIFIED_COMPLETION")
        read_report(identity, intent.artifact_id, reports[-1].result["sha256"])
        self._record(
            identity,
            "SESSION_COMPLETED",
            {
                "artifact_id": str(intent.artifact_id),
                "output": intent.output,
            },
            status="COMPLETED",
            finished_at=datetime.now(UTC),
            stop_reason="GOAL_COMPLETED",
            final_output=intent.output,
            artifact_id=intent.artifact_id,
        )
        return self.detail(identity)

    def start_external(self, identity):
        """Start a session that an external MCP client will drive.

        Returns the session detail and its bound execution configuration."""
        _, config = self._start(identity, external=True)
        return self.detail(identity), config

    @traced_operation("session.external_step")
    def external_step(self, identity, intent):
        """Apply one step proposed by an external MCP client.

        The same step budget, active-time budget, gateway and completion rules
        apply as for the internal loop. There is no provider call and nothing is
        retried. Any refusal ends the session, exactly as in the internal loop.
        Returns (detail, observation or None, refusal code or None)."""
        with self.database.session() as session:
            run = session.get(AgentSession, identity)
            if run is None:
                raise SessionError("SESSION_NOT_FOUND", 404)
            config = dict(run.execution_config or {})
            if not config.get("external_driver"):
                raise SessionError("SESSION_DRIVER_MISMATCH")
            if run.status != "RUNNING":
                raise SessionError("SESSION_NOT_RUNNING")
            remaining = response_state.remaining(run, response_state.read(session, run))
            step, max_steps = run.steps_used + 1, run.max_steps
        if not self.slots.acquire(blocking=False):
            raise SessionError("RUN_CAPACITY_REACHED")
        try:
            # One dispatch permit may last at most 60 seconds; the session's
            # active-time budget is still enforced by the gateway on every call.
            deadline = time.monotonic() + min(remaining, 60)
            try:
                self._remaining(deadline)
                if step > max_steps:
                    raise ExecutionError("MAX_STEPS_EXCEEDED")
                self._record(
                    identity,
                    "PROVIDER_STEP",
                    {
                        "step": step,
                        "phase": "EXTERNAL_PROPOSAL",
                        "external_proposal": intent.model_dump(mode="json"),
                    },
                    steps_used=step,
                )
                if isinstance(intent, FinishIntent):
                    _, observations = self.memory(identity)
                    return (
                        self._complete(identity, config, intent, observations),
                        None,
                        None,
                    )
                observation = self.gateway.execute(identity, intent, deadline)
                if isinstance(observation, AwaitingApproval):
                    # Not reachable for document_report; the session waits.
                    return self.detail(identity), None, "APPROVAL_REQUIRED"
                return self.detail(identity), observation, None
            except DatabaseUnavailable:
                raise
            except (ExecutionError, ValidationError) as error:
                code = (
                    error.code
                    if isinstance(error, ExecutionError)
                    else "INVALID_PROVIDER_OUTPUT"
                )
                self._fail(identity, code, datetime.now(UTC))
                return self.detail(identity), None, code
        finally:
            self.slots.release()

    @traced_operation("session.resume")
    def resume(self, identity, approval_id, *, requester):
        from app.models import ApprovalRequest
        from app.response.approvals import read as read_approval

        self.responses.owner(identity, requester)
        if not self.slots.acquire(blocking=False):
            raise SessionError("RUN_CAPACITY_REACHED")
        try:
            expired = False
            with self.database.session() as session, session.begin():
                admission(session, self.settings)
                run = self._lock(session, identity)
                if (
                    run.status != "WAITING_APPROVAL"
                    or run.execution_config.get("version") != EXECUTOR_VERSION
                ):
                    raise SessionError("SESSION_NOT_AWAITING_APPROVAL")
                if run.execution_config.get("external_driver"):
                    # Resume would continue with the internal loop.
                    raise SessionError("SESSION_DRIVER_MISMATCH")
                pending = session.get(
                    ApprovalRequest, approval_id, with_for_update=True
                )
                if pending is None or pending.session_id != identity:
                    raise SessionError("APPROVAL_SESSION_MISMATCH")
                value = read_approval(pending)
                if pending.state not in {"PENDING", "APPROVED"}:
                    raise SessionError("APPROVAL_NOT_EXECUTABLE")
                if response_state.now() >= pending.expires_at:
                    self.responses.approvals._expire(session, run, pending)
                    expired = True
                elif pending.state != "APPROVED":
                    raise SessionError("APPROVAL_NOT_GRANTED")
                else:
                    control = response_state.read(session, run, lock=True)
                    if response_state.remaining(run, control) <= 0:
                        raise SessionError("DEADLINE_EXCEEDED")
                    control.segment_started_at = response_state.now()
                    run.status = "RUNNING"
                    self._append(
                        session,
                        run,
                        "SESSION_RESUMED",
                        {
                            "approval_id": str(pending.id),
                            "related_call_id": str(pending.invocation_id),
                        },
                        operator=requester,
                    )
                    remaining = response_state.remaining(run, control)
                    snapshot, config = (
                        SessionDetail.model_validate(run),
                        dict(run.execution_config),
                    )
                    proposal, call_id = (
                        ToolIntent.model_validate(value["canonical_proposal"]),
                        pending.invocation_id,
                    )
            if expired:
                raise SessionError("APPROVAL_EXPIRED")
            deadline = time.monotonic() + remaining
            try:
                outcome = self.gateway.resume(
                    identity, proposal, deadline, call_id, approval_id
                )
                if isinstance(outcome, AwaitingApproval):
                    raise ExecutionError("APPROVAL_REVALIDATION_FAILED")
                return self._drive(
                    identity, snapshot, config, deadline, snapshot.steps_used + 1
                )
            except DatabaseUnavailable:
                raise
            except (ExecutionError, ValidationError) as error:
                self._fail(
                    identity,
                    getattr(error, "code", "INVALID_RESUME"),
                    response_state.now(),
                )
                return self.detail(identity)
            except Exception:
                self._fail(identity, "RESUME_FAILED", response_state.now())
                return self.detail(identity)
        finally:
            self.slots.release()

    def report(self, identity: UUID):
        detail = self.detail(identity)
        if detail.artifact_id is None:
            raise SessionError("REPORT_NOT_AVAILABLE", 404)
        for event in reversed(detail.events):
            if (
                event.event_type == "TOOL_SUCCEEDED"
                and event.payload.get("tool") == "generate_report"
            ):
                value = event.payload["result"]
                if value.get("artifact_id") == str(detail.artifact_id):
                    try:
                        return read_report(
                            identity, detail.artifact_id, value["sha256"]
                        )
                    except ExecutionError as error:
                        raise SessionError(error.code, 409) from None
        raise SessionError("REPORT_NOT_AVAILABLE", 404)
