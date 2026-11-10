"""Real OPA/PG evidence checks; controlled faults are explicit test inputs."""

import copy
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.authorization.bootstrap import bootstrap
from app.controlled.contracts import ExecutionError
from app.controlled.sessions import SessionManager
from app.core.config import Settings
from app.core.database import Database, DatabaseUnavailable
from app.main import create_app
from app.models import AgentSession, RiskAssessmentRecord
from app.risk.config import RiskEnvironment, load_configuration
from app.risk.service import read_assessment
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
            goal="Synthetic Phase 10 functional verification",
        )
    )


def test_real_assessments_reproduce_once_per_action_and_join_events(manager):
    result = manager.run(create(manager).id)
    assert result.status == "COMPLETED"
    assert len(result.risk_assessments) == 3
    for row in result.risk_assessments:
        report = row["report"]
        assert report["score"] is not None and report["completeness"] == "COMPLETE"
        assert report["score_upper"] == report["score_lower"]
        chain = [
            event
            for event in result.events
            if str(event.invocation_id) == row["invocation_id"]
        ]
        assert len(chain) == 6
        assert {str(event.risk_assessment_id) for event in chain} == {row["id"]}
        assert {event.evidence.risk.record_sha256 for event in chain} == {
            row["record_sha256"]
        }
    assert manager.detail(result.id).risk_assessments == result.risk_assessments


def test_low_provisional_score_does_not_override_real_opa_deny(manager):
    manager.host = SimpleNamespace(
        invoke=lambda _request: {
            "kind": "tool_call",
            "tool": "read_document",
            "arguments": {"document_id": "reporting-notes"},
        }
    )
    transport = Mock(side_effect=AssertionError("Denied proposal reached transport"))
    manager.gateway.host.invoke_admitted = transport
    result = manager.run(create(manager).id)
    assert result.stop_reason == "AUTH_TASK_RESOURCE_DENIED"
    assert len(result.risk_assessments) == 1
    report = result.risk_assessments[0]["report"]
    assert report["provisional_level"] == "LOW"
    assert report["facts"]["within_grants"] is True
    assert report["facts"]["within_task_scope"] is False
    assert [event.event_type for event in result.events if event.invocation_id] == [
        "RISK_ASSESSED",
        "RESPONSE_DECIDED",
        "GATEWAY_REJECTED",
    ]
    transport.assert_not_called()


def test_changed_risk_configuration_refuses_start_without_execution(
    manager, monkeypatch
):
    pending = create(manager)
    changed = load_configuration(
        environment=RiskEnvironment(_env_file=None, source_risk_weight="16")
    )
    monkeypatch.setattr("app.controlled.sessions.load_configuration", lambda: changed)
    with pytest.raises(ExecutionError, match="RISK_CONTEXT_CHANGED"):
        manager.run(pending.id)
    result = manager.detail(pending.id)
    assert result.status == "CREATED" and not result.risk_assessments
    assert len(result.events) == 1


def test_assessment_audit_failure_rolls_back_score_and_never_dispatches(
    manager, session, monkeypatch
):
    pending = create(manager)
    original = manager._append

    def fail(database, run, event_type, payload, **kwargs):
        if event_type == "RISK_ASSESSED":
            raise DatabaseUnavailable()
        return original(database, run, event_type, payload, **kwargs)

    monkeypatch.setattr(manager, "_append", fail)
    transport = Mock(side_effect=AssertionError("Uncommitted assessment dispatched"))
    monkeypatch.setattr(manager.gateway.host, "invoke_admitted", transport)
    with pytest.raises(DatabaseUnavailable):
        manager.run(pending.id)
    assert (
        session.scalar(
            select(RiskAssessmentRecord.id).where(
                RiskAssessmentRecord.session_id == pending.id
            )
        )
        is None
    )
    transport.assert_not_called()


def test_read_api_is_bounded_and_rejects_rewritten_scores(manager, session):
    result = manager.run(create(manager).id)
    app = create_app(Settings(_env_file=None), database=manager.database)
    with TestClient(app) as client:
        response = client.get(f"/api/risk-assessments?session_id={result.id}&limit=1")
        assert response.status_code == 200 and len(response.json()["items"]) == 1
        assert (
            client.get(
                f"/api/risk-assessments?session_id={result.id}&limit=21"
            ).status_code
            == 422
        )
        assert (
            client.post("/api/risk-assessments", json={"score": 0}).status_code == 405
        )
    row = session.scalar(
        select(RiskAssessmentRecord).where(RiskAssessmentRecord.session_id == result.id)
    )
    values = {
        column.name: copy.deepcopy(getattr(row, column.name))
        for column in RiskAssessmentRecord.__table__.columns
    }
    values["report"]["provisional_score"] = 99
    with pytest.raises(ExecutionError, match="RISK_RECORD_INVALID"):
        read_assessment(SimpleNamespace(**values))
    assert session.get(AgentSession, result.id).status == "COMPLETED"


def test_denied_assessment_audit_failure_cannot_commit_an_orphan_score(
    manager, session, monkeypatch
):
    manager.host = SimpleNamespace(
        invoke=lambda _request: {
            "kind": "tool_call",
            "tool": "read_document",
            "arguments": {"document_id": "reporting-notes"},
        }
    )
    pending = create(manager)
    original = manager._append

    def fail(database, run, event_type, payload, **kwargs):
        if event_type == "RISK_ASSESSED":
            raise ExecutionError("AUDIT_EVENT_INVALID")
        return original(database, run, event_type, payload, **kwargs)

    monkeypatch.setattr(manager, "_append", fail)
    transport = Mock(side_effect=AssertionError("Denied proposal dispatched"))
    monkeypatch.setattr(manager.gateway.host, "invoke_admitted", transport)
    result = manager.run(pending.id)
    assert result.stop_reason == "AUDIT_EVENT_INVALID"
    assert not result.risk_assessments
    assert (
        session.scalar(
            select(RiskAssessmentRecord.id).where(
                RiskAssessmentRecord.session_id == pending.id
            )
        )
        is None
    )
    transport.assert_not_called()
