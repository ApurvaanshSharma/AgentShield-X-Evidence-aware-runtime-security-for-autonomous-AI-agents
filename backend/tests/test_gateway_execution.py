"""Mandatory mediation over the exact guarded local PostgreSQL test database."""

from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.controlled.host import WorkerHost
from app.controlled.sessions import SessionError, SessionManager
from app.core.config import Settings
from app.core.database import Database, DatabaseUnavailable
from app.lab.bootstrap import bootstrap
from app.main import create_app
from app.models import (
    AgentSession,
    Event,
    GraphJob,
    Resource,
    RiskAssessmentRecord,
    SecurityIncident,
)
from app.schemas.execution import CreateSession
from app.seed import fixture_id

pytestmark = [pytest.mark.database, pytest.mark.opa]


@pytest.fixture
def manager(session):
    bootstrap(session)
    session.commit()
    database = Database(engine=session.bind)
    database.session_factory.configure(join_transaction_mode="create_savepoint")
    return SessionManager(database, Settings(_env_file=None))


def create(manager):
    return manager.create(
        CreateSession(
            agent_id=fixture_id("agent:mock"),
            goal="Phase 6 gateway validation over synthetic sources",
        )
    )


def test_every_actual_tool_has_committed_gateway_and_request_records(manager):
    result = manager.run(create(manager).id)
    assert result.status == "COMPLETED"
    succeeded = [e for e in result.events if e.event_type == "TOOL_SUCCEEDED"]
    assert len(succeeded) == 3
    for event in succeeded:
        same_call = [
            e
            for e in result.events
            if e.payload.get("call_id") == event.payload["call_id"]
        ]
        assert [e.event_type for e in same_call] == [
            "RISK_ASSESSED",
            "RESPONSE_DECIDED",
            "GATEWAY_ALLOWED",
            "TOOL_REQUESTED",
            "TOOL_EXECUTION_STARTED",
            "TOOL_SUCCEEDED",
        ]
        authorization_chain = [
            e for e in same_call if e.event_type != "RESPONSE_DECIDED"
        ]
        assert len({e.payload["decision_id"] for e in authorization_chain}) == 1
        assert len({e.payload["request_sha256"] for e in same_call[2:]}) == 1
        assert same_call[0].agent_id == result.agent_id
        assert same_call[2].payload["authorization_implemented"] is True
        assert "gateway_proof" not in str([e.payload for e in same_call])


def test_an_independent_connection_sees_audit_before_actual_dispatch(engine):
    with Session(engine) as session, session.begin():
        bootstrap(session)
    manager = SessionManager(Database(engine=engine), Settings(_env_file=None))
    real = WorkerHost()
    seen = []

    class Transport:
        def invoke_admitted(self, handle):
            with Session(engine) as session:
                events = session.scalars(
                    select(Event)
                    .where(Event.session_id == handle.request.session_id)
                    .order_by(Event.sequence_number)
                ).all()
                chain = [
                    event
                    for event in events
                    if event.payload.get("call_id") == str(handle.request.call_id)
                ]
                assert [event.event_type for event in chain] == [
                    "RISK_ASSESSED",
                    "RESPONSE_DECIDED",
                    "GATEWAY_ALLOWED",
                    "TOOL_REQUESTED",
                    "TOOL_EXECUTION_STARTED",
                ]
                seen.append(handle.request.call_id)
            return real.invoke_admitted(handle)

    manager.gateway.host = Transport()
    created = create(manager)
    try:
        result = manager.run(created.id)
        assert result.status == "COMPLETED" and len(seen) == 3
    finally:
        with Session(engine) as session, session.begin():
            from app.models import (
                ApprovalRequest,
                ApprovalReview,
                CapabilityChange,
                ResponseDecisionRecord,
                SessionControl,
            )

            for model in (
                ApprovalReview,
                ApprovalRequest,
                CapabilityChange,
                ResponseDecisionRecord,
            ):
                session.execute(delete(model).where(model.session_id == created.id))
            session.execute(
                delete(SessionControl).where(SessionControl.id == created.id)
            )
            reports = list(
                session.scalars(
                    select(Event.resource_id).where(
                        Event.session_id == created.id,
                        Event.event_type == "TOOL_SUCCEEDED",
                        Event.resource_id.is_not(None),
                    )
                )
            )
            session.execute(
                delete(SecurityIncident).where(
                    SecurityIncident.session_id == created.id
                )
            )
            session.execute(delete(GraphJob).where(GraphJob.session_id == created.id))
            session.execute(delete(Event).where(Event.session_id == created.id))
            session.execute(
                delete(RiskAssessmentRecord).where(
                    RiskAssessmentRecord.session_id == created.id
                )
            )
            session.execute(delete(AgentSession).where(AgentSession.id == created.id))
            if reports:
                session.execute(delete(Resource).where(Resource.id.in_(reports)))


def test_gateway_failure_has_no_direct_execution_fallback(manager):
    manager.gateway = None
    result = manager.run(create(manager).id)
    assert result.status == "FAILED" and result.stop_reason == "EXECUTION_FAILED"
    assert not any(
        e.event_type in {"TOOL_REQUESTED", "TOOL_SUCCEEDED"} for e in result.events
    )


@pytest.mark.parametrize(
    "proposal,reason",
    [
        ({"tool": "shell", "arguments": {}}, "UNKNOWN_TOOL"),
        (
            {"tool": "read_document", "arguments": {"document_id": "../outside"}},
            "INVALID_TOOL_ARGUMENTS",
        ),
        (
            {
                "tool": "read_document",
                "arguments": {
                    "document_id": "quarterly-brief",
                    "sensitivity": "PUBLIC",
                },
            },
            "INVALID_TOOL_ARGUMENTS",
        ),
        (
            {
                "tool": "send_external_request",
                "arguments": {
                    "destination_id": "local-receiver",
                    "source_call_ids": [str(uuid4())],
                },
            },
            "INVALID_SOURCE_REFERENCE",
        ),
    ],
)
def test_rejected_proposals_persist_reason_and_never_dispatch(
    manager, proposal, reason
):
    class Provider:
        def invoke(self, request):
            assert request.operation == "provider"
            return {"kind": "tool_call", **proposal}

    class Transport:
        def invoke_admitted(self, _handle):
            pytest.fail("Rejected proposal reached transport")

    manager.host, manager.gateway.host = Provider(), Transport()
    result = manager.run(create(manager).id)
    assert result.status == "FAILED" and result.stop_reason == reason
    rejected = [e for e in result.events if e.event_type == "GATEWAY_REJECTED"]
    assert len(rejected) == 1 and rejected[0].payload["outcome"] == "NOT_EXECUTED"
    assert not any(
        e.event_type in {"TOOL_REQUESTED", "TOOL_SUCCEEDED"} for e in result.events
    )


def test_cross_session_source_handle_cannot_become_report_input(manager):
    previous = manager.run(create(manager).id)
    foreign = next(
        e.payload["call_id"]
        for e in previous.events
        if e.event_type == "TOOL_SUCCEEDED" and e.payload["tool"] == "read_document"
    )

    class Provider:
        def invoke(self, _request):
            return {
                "kind": "tool_call",
                "tool": "generate_report",
                "arguments": {"title": "Foreign source", "source_call_ids": [foreign]},
            }

    manager.host = Provider()
    result = manager.run(create(manager).id)
    assert result.stop_reason == "INVALID_SOURCE_REFERENCE"
    assert result.artifact_id is None
    assert not any(e.event_type == "TOOL_REQUESTED" for e in result.events)


def test_audit_failure_rolls_back_allow_and_prevents_dispatch(manager, monkeypatch):
    original = manager._append

    def fail_request(session, run, event_type, payload, **kwargs):
        if event_type == "TOOL_REQUESTED":
            raise DatabaseUnavailable()
        return original(session, run, event_type, payload, **kwargs)

    monkeypatch.setattr(manager, "_append", fail_request)

    class Transport:
        def invoke_admitted(self, _handle):
            pytest.fail("Unaudited dispatch reached transport")

    manager.gateway.host = Transport()
    created = create(manager)
    with pytest.raises(DatabaseUnavailable):
        manager.run(created.id)
    result = manager.detail(created.id)
    assert result.status == "RUNNING"
    assert not any(
        e.event_type in {"GATEWAY_ALLOWED", "TOOL_REQUESTED"} for e in result.events
    )


def test_old_unstarted_executor_is_not_replayed_under_gateway(manager, session):
    created = create(manager)
    row = session.get(AgentSession, created.id)
    row.execution_config = {**row.execution_config, "version": "phase5-v1"}
    session.commit()
    with pytest.raises(SessionError) as error:
        manager.run(created.id)
    assert error.value.code == "SESSION_EXECUTOR_VERSION_CHANGED"
    assert manager.detail(created.id).status == "CREATED"


def test_no_direct_tool_endpoint_or_client_mode_override(manager):
    with TestClient(
        create_app(Settings(_env_file=None), database=manager.database)
    ) as client:
        for path in ("/api/tools/invoke", "/api/gateway/execute", "/api/lab/execute"):
            assert client.post(path, json={}).status_code == 404
        for field in ("mode", "gateway_proof", "clearance", "role", "skip_gateway"):
            response = client.post(
                "/api/sessions",
                json={
                    "agent_id": str(fixture_id("agent:mock")),
                    "goal": "Synthetic test",
                    field: "unprotected",
                },
            )
            assert response.status_code == 422
        runtime = client.get("/api/agent-runtime").json()
        assert runtime["phase"] == 19 and runtime["gateway"]["mandatory"] is True
        assert runtime["gateway"]["authorization_implemented"] is True
