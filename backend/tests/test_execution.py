from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from threading import Event as ThreadEvent
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.controlled.contracts import ExecutionError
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
    RiskAssessmentRecord,
    SecurityIncident,
    Tool,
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


def create(manager, **changes):
    return manager.create(
        CreateSession(
            agent_id=fixture_id("agent:mock"),
            goal="Read the synthetic quarterly brief and prepare a report.",
            **changes,
        )
    )


def test_real_mock_loop_persists_three_tool_calls_and_source_backed_report(manager):
    created = create(manager)
    result = manager.run(created.id)
    assert result.status == "COMPLETED" and result.steps_used == 4
    assert not result.is_fixture and result.stop_reason == "GOAL_COMPLETED"
    calls = [event for event in result.events if event.event_type == "TOOL_SUCCEEDED"]
    assert [event.payload["tool"] for event in calls] == [
        "search_documents",
        "read_document",
        "generate_report",
    ]
    report = manager.report(result.id)
    assert "48 service requests" in report and "109,500" in report
    assert calls[1].payload["result"]["content"] in report
    assert [event.sequence_number for event in result.events] == list(
        range(1, len(result.events) + 1)
    )
    for event in calls:
        request = next(
            item
            for item in result.events
            if item.event_type == "TOOL_REQUESTED"
            and item.payload["call_id"] == event.payload["call_id"]
        )
        assert request.sequence_number < event.sequence_number
    with pytest.raises(SessionError, match="session operation"):
        manager.run(created.id)
    assert len(manager.detail(created.id).events) == len(result.events)


def test_iteration_budget_stops_without_generating_a_report(manager):
    result = manager.run(create(manager, max_steps=1).id)
    assert result.status == "FAILED" and result.stop_reason == "MAX_STEPS_EXCEEDED"
    assert result.steps_used == 1 and result.artifact_id is None
    assert (
        len([event for event in result.events if event.event_type == "TOOL_SUCCEEDED"])
        == 1
    )


@pytest.mark.parametrize(
    "failure", ["unknown_tool", "bad_arguments", "fake_completion", "timeout"]
)
def test_invalid_provider_intent_and_timeout_stop_safely(manager, failure):
    class Host:
        calls = 0

        def invoke(self, request):
            self.calls += 1
            if failure == "timeout":
                raise ExecutionError("DEADLINE_EXCEEDED")
            if failure == "fake_completion":
                return {
                    "kind": "finish",
                    "artifact_id": str(uuid4()),
                    "output": "Invented completion",
                }
            return {
                "kind": "tool_call",
                "tool": "shell" if failure == "unknown_tool" else "read_document",
                "arguments": {"document_id": "../outside"},
            }

    host = Host()
    manager.host = host
    result = manager.run(create(manager).id)
    assert result.status == "FAILED" and result.artifact_id is None
    assert host.calls == 1
    assert not any(event.event_type == "TOOL_REQUESTED" for event in result.events)
    assert result.stop_reason in {
        "UNKNOWN_TOOL",
        "INVALID_TOOL_ARGUMENTS",
        "UNVERIFIED_COMPLETION",
        "DEADLINE_EXCEEDED",
    }


def test_tool_failure_records_unknown_outcome_and_does_not_retry(manager):
    class Host:
        calls = 0

        def invoke_admitted(self, dispatch):
            self.calls += 1
            raise ExecutionError("WORKER_FAILED")

    host = Host()
    manager.gateway.host = host
    result = manager.run(create(manager).id)
    assert result.status == "FAILED" and host.calls == 1
    failed = next(event for event in result.events if event.event_type == "TOOL_FAILED")
    assert failed.payload["outcome"] == "UNKNOWN"


def test_database_failure_before_tool_audit_prevents_tool_invocation(
    manager, monkeypatch
):
    created = create(manager)
    real = WorkerHost()
    calls = []

    class Host:
        def invoke(self, request):
            calls.append(request.operation)
            return real.invoke(request)

    manager.host = Host()

    def unavailable(*args):
        raise DatabaseUnavailable()

    monkeypatch.setattr(manager.gateway, "_prepare", unavailable)
    with pytest.raises(DatabaseUnavailable):
        manager.run(created.id)
    assert calls == ["provider"]
    assert manager.detail(created.id).status == "RUNNING"


def test_cancel_only_unstarted_sessions_and_recover_only_expired_runs(manager, session):
    created = create(manager)
    cancelled = manager.cancel(created.id)
    assert cancelled.status == "CANCELLED"
    with pytest.raises(SessionError):
        manager.run(created.id)
    interrupted = create(manager)
    manager._start(interrupted.id)
    with pytest.raises(SessionError):
        manager.recover(interrupted.id)
    run = session.get(AgentSession, interrupted.id)
    run.started_at = datetime.now(UTC) - timedelta(seconds=100)
    from app.models import SessionControl

    session.get(SessionControl, run.id).segment_started_at = run.started_at
    session.commit()
    assert manager.recover(interrupted.id).stop_reason == "RUN_INTERRUPTED"


def test_disabled_tool_never_reaches_executor(manager, session):
    tool = session.scalar(select(Tool).where(Tool.slug == "search_documents"))
    tool.status = "DISABLED"
    session.commit()
    result = manager.run(create(manager).id)
    assert result.stop_reason == "TOOL_UNAVAILABLE"
    assert not any(event.event_type == "TOOL_REQUESTED" for event in result.events)


def test_two_concurrent_run_requests_cannot_execute_one_session_twice(engine):
    # The exact guarded test database is required for independent connections.
    with Session(engine) as session, session.begin():
        bootstrap(session)
    manager = SessionManager(Database(engine=engine), Settings(_env_file=None))
    created = create(manager)
    entered, release = ThreadEvent(), ThreadEvent()
    real = WorkerHost()

    class Host:
        def invoke(self, request):
            if not entered.is_set():
                entered.set()
                assert release.wait(5)
            return real.invoke(request)

    manager.host = Host()
    try:
        with ThreadPoolExecutor(max_workers=1) as pool:
            result = pool.submit(manager.run, created.id)
            assert entered.wait(5)
            try:
                with pytest.raises(SessionError):
                    manager.run(created.id)
            finally:
                release.set()
            detail = result.result(timeout=20)
        assert detail.status == "COMPLETED"
        assert len([e for e in detail.events if e.event_type == "TOOL_REQUESTED"]) == 3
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


def test_http_session_commands_and_report_download(manager):
    app = create_app(Settings(_env_file=None), database=manager.database)
    with TestClient(app) as client:
        created = client.post(
            "/api/sessions",
            json={
                "agent_id": str(fixture_id("agent:mock")),
                "goal": "Create a synthetic report",
            },
        )
        assert created.status_code == 201
        identity = created.json()["id"]
        result = client.post(f"/api/sessions/{identity}/run", json={})
        assert result.status_code == 200 and result.json()["status"] == "COMPLETED"
        report = client.get(f"/api/sessions/{identity}/report")
        assert report.status_code == 200 and "48 service requests" in report.text
        assert report.headers["x-content-type-options"] == "nosniff"
        assert report.headers["content-disposition"].startswith("inline;")
        download = client.get(f"/api/sessions/{identity}/report?download=true")
        assert download.text == report.text
        assert download.headers["content-disposition"].startswith("attachment;")
        assert client.post(f"/api/sessions/{identity}/run", json={}).status_code == 409
        assert client.post("/api/tools/invoke", json={}).status_code == 404
        assert (
            client.post(
                "/api/sessions",
                json={
                    "agent_id": str(fixture_id("agent:mock")),
                    "goal": "test",
                    "mode": "unprotected",
                },
            ).status_code
            == 422
        )
