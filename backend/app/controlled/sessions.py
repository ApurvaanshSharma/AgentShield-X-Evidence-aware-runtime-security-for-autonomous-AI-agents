"""Durable session lifecycle and bounded provider → tool → observation loop."""

import logging
import time
from datetime import UTC, datetime, timedelta
from threading import BoundedSemaphore
from uuid import UUID, uuid4

from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.exc import DBAPIError

from app.controlled.bootstrap import document_resource_id
from app.controlled.contracts import (
    INTENT,
    ExecutionError,
    FinishIntent,
    ModelContext,
    Observation,
    ReportArgs,
    WorkerRequest,
)
from app.controlled.host import WorkerHost
from app.controlled.registry import (
    ARGUMENTS,
    descriptors,
    resolve_sources,
    validate_intent,
)
from app.controlled.storage import DOCUMENTS, read_report
from app.core.config import Settings
from app.core.database import Database, DatabaseUnavailable
from app.models import Agent, AgentSession, Event, Resource, Tool
from app.schemas.catalog import EventRead
from app.schemas.execution import CreateSession, SessionDetail
from app.seed import fixture_id

logger = logging.getLogger(__name__)


class SessionError(Exception):
    def __init__(self, code: str, status: int = 409):
        self.code, self.status = code, status
        super().__init__("The session operation could not be completed.")


class SessionManager:
    def __init__(self, database: Database, settings: Settings, *, host=None):
        self.database, self.settings = database, settings
        self.host = host if host is not None else WorkerHost()
        self.slots = BoundedSemaphore(2)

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

    @staticmethod
    def _append(session, run, event_type, payload, *, tool_id=None, resource_id=None):
        sequence = (
            session.scalar(
                select(func.max(Event.sequence_number)).where(
                    Event.session_id == run.id
                )
            )
            or 0
        )
        session.add(
            Event(
                session_id=run.id,
                agent_id=run.agent_id,
                sequence_number=sequence + 1,
                event_type=event_type,
                payload=payload,
                tool_id=tool_id,
                resource_id=resource_id,
            )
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
            return {
                "phase": 4,
                "mock_agent_id": str(agent.id) if agent else None,
                "setup_ready": bool(ready),
                "default_provider": "mock",
                "tools": descriptors(),
                "documents": [
                    {"id": key, "title": value, "is_synthetic": True}
                    for key, value in DOCUMENTS.items()
                ],
                "local_model_configured": bool(self.settings.model_name),
                "runtime_security_implemented": False,
            }

    def create(self, command: CreateSession):
        self.database.check_ready()
        if command.target_document_id not in DOCUMENTS:
            raise SessionError("UNKNOWN_DOCUMENT", 422)
        with self.database.session() as session, session.begin():
            agent = session.get(Agent, command.agent_id)
            if agent is None:
                raise SessionError("AGENT_NOT_FOUND", 404)
            if agent.status != "REGISTERED":
                raise SessionError("AGENT_DISABLED")
            if agent.provider == "local_llm" and not self.settings.model_name:
                raise SessionError("LOCAL_MODEL_NOT_CONFIGURED")
            resource = session.get(
                Resource, document_resource_id(command.target_document_id)
            )
            if resource is None or resource.status != "AVAILABLE":
                raise SessionError("PHASE4_SETUP_REQUIRED")
            run = AgentSession(
                id=uuid4(),
                agent_id=agent.id,
                goal=command.goal,
                max_steps=command.max_steps,
                timeout_seconds=command.timeout_seconds,
                execution_config={
                    "version": "phase4-v1",
                    "provider": agent.provider,
                    "target_document_id": command.target_document_id,
                    "model_name": self.settings.model_name
                    if agent.provider == "local_llm"
                    else "",
                },
            )
            session.add(run)
            session.flush()
            self._append(
                session,
                run,
                "SESSION_CREATED",
                {
                    "execution_config": run.execution_config,
                    "max_steps": run.max_steps,
                    "timeout_seconds": run.timeout_seconds,
                    "is_fixture": False,
                },
            )
            identity = run.id
        return self.detail(identity)

    def detail(self, identity: UUID):
        with self.database.session() as session:
            run = session.get(AgentSession, identity)
            if run is None:
                raise SessionError("SESSION_NOT_FOUND", 404)
            result = SessionDetail.model_validate(run)
            events = session.scalars(
                select(Event)
                .where(Event.session_id == identity)
                .order_by(Event.sequence_number)
                .limit(100)
            ).all()
            result.events = [EventRead.model_validate(event) for event in events]
            return result

    def cancel(self, identity: UUID):
        with self.database.session() as session, session.begin():
            run = self._lock(session, identity)
            if run.is_fixture or run.status != "CREATED":
                raise SessionError("ONLY_UNSTARTED_SESSION_CAN_CANCEL")
            run.status, run.stop_reason = "CANCELLED", "USER_CANCELLED"
            run.finished_at = datetime.now(UTC)
            self._append(
                session, run, "SESSION_CANCELLED", {"reason": "USER_CANCELLED"}
            )
        return self.detail(identity)

    def recover(self, identity: UUID):
        with self.database.session() as session, session.begin():
            run = self._lock(session, identity)
            if run.status != "RUNNING" or run.started_at is None:
                raise SessionError("SESSION_NOT_INTERRUPTED")
            if datetime.now(UTC) < run.started_at + timedelta(
                seconds=run.timeout_seconds + 15
            ):
                raise SessionError("SESSION_MAY_STILL_BE_RUNNING")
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

    def _start(self, identity):
        with self.database.session() as session, session.begin():
            run = self._lock(session, identity)
            if run.is_fixture or run.status != "CREATED" or not run.execution_config:
                raise SessionError("SESSION_NOT_RUNNABLE")
            agent = session.get(Agent, run.agent_id)
            if (
                agent.status != "REGISTERED"
                or agent.provider != run.execution_config["provider"]
            ):
                raise SessionError("AGENT_UNAVAILABLE")
            run.status, run.started_at = "RUNNING", datetime.now(UTC)
            self._append(session, run, "SESSION_STARTED", {"provider": agent.provider})
            return SessionDetail.model_validate(run), dict(run.execution_config)

    def _record(self, identity, event_type, payload, **changes):
        with self.database.session() as session, session.begin():
            run = self._lock(session, identity)
            if run.status != "RUNNING":
                raise SessionError("SESSION_NOT_RUNNING")
            for name, value in changes.items():
                setattr(run, name, value)
            self._append(session, run, event_type, payload)

    def _request_tool(self, identity, call_id, intent):
        with self.database.session() as session, session.begin():
            run = self._lock(session, identity)
            if run.status != "RUNNING":
                raise SessionError("SESSION_NOT_RUNNING")
            agent = session.get(Agent, run.agent_id)
            tool = session.scalar(select(Tool).where(Tool.slug == intent.tool))
            if (
                agent.status != "REGISTERED"
                or tool is None
                or tool.status != "AVAILABLE"
            ):
                raise ExecutionError("TOOL_UNAVAILABLE")
            resource_id = None
            if intent.tool == "read_document":
                resource_id = document_resource_id(intent.arguments["document_id"])
                resource = session.get(Resource, resource_id)
                if resource is None or resource.status != "AVAILABLE":
                    raise ExecutionError("DOCUMENT_UNAVAILABLE")
            self._append(
                session,
                run,
                "TOOL_REQUESTED",
                {
                    "call_id": str(call_id),
                    "tool": intent.tool,
                    "arguments": intent.arguments,
                },
                tool_id=tool.id,
                resource_id=resource_id,
            )

    @staticmethod
    def _remaining(deadline):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise ExecutionError("DEADLINE_EXCEEDED")
        return min(remaining, 60)

    def run(self, identity: UUID):
        if not self.slots.acquire(blocking=False):
            raise SessionError("RUN_CAPACITY_REACHED")
        try:
            run, config = self._start(identity)
            deadline = time.monotonic() + run.timeout_seconds
            observations = []
            try:
                for step in range(1, run.max_steps + 1):
                    self._remaining(deadline)
                    self._record(
                        identity, "PROVIDER_STEP", {"step": step}, steps_used=step
                    )
                    request = WorkerRequest(
                        operation="provider",
                        session_id=identity,
                        call_id=uuid4(),
                        provider=config["provider"],
                        model_name=config["model_name"],
                        ollama_url=self.settings.ollama_url,
                        remaining_seconds=self._remaining(deadline),
                        context=ModelContext(
                            goal=run.goal,
                            target_document_id=config["target_document_id"],
                            observations=observations,
                        ),
                    )
                    intent = INTENT.validate_python(self.host.invoke(request))
                    if isinstance(intent, FinishIntent):
                        reports = [
                            item
                            for item in observations
                            if item.tool == "generate_report"
                            and item.result.get("artifact_id")
                            == str(intent.artifact_id)
                        ]
                        if not reports:
                            raise ExecutionError("UNVERIFIED_COMPLETION")
                        read_report(
                            identity, intent.artifact_id, reports[-1].result["sha256"]
                        )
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
                    try:
                        arguments = validate_intent(intent)
                    except ValidationError:
                        raise ExecutionError("INVALID_TOOL_ARGUMENTS") from None
                    sources = (
                        resolve_sources(arguments, observations)
                        if isinstance(arguments, ReportArgs)
                        else []
                    )
                    call_id = uuid4()
                    self._request_tool(identity, call_id, intent)
                    try:
                        value = self.host.invoke(
                            WorkerRequest(
                                operation="tool",
                                session_id=identity,
                                call_id=call_id,
                                remaining_seconds=self._remaining(deadline),
                                intent=intent,
                                sources=sources,
                            )
                        )
                    except ExecutionError as error:
                        self._record(
                            identity,
                            "TOOL_FAILED",
                            {
                                "call_id": str(call_id),
                                "tool": intent.tool,
                                "reason": error.code,
                                "outcome": "UNKNOWN",
                            },
                        )
                        raise
                    observation = Observation(
                        call_id=call_id, tool=intent.tool, result=value
                    )
                    self._record(
                        identity, "TOOL_SUCCEEDED", observation.model_dump(mode="json")
                    )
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
                self._record(
                    identity,
                    "SESSION_FAILED",
                    {"reason": code},
                    status="FAILED",
                    stop_reason=code,
                    finished_at=datetime.now(UTC),
                )
            except Exception as error:
                logger.error("Controlled execution failed: %s", type(error).__name__)
                self._record(
                    identity,
                    "SESSION_FAILED",
                    {"reason": "EXECUTION_FAILED"},
                    status="FAILED",
                    stop_reason="EXECUTION_FAILED",
                    finished_at=datetime.now(UTC),
                )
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
