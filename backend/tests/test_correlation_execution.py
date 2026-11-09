"""Real PG/OPA/worker evidence; programmed proposals are controlled test inputs."""

import pytest
from fastapi.testclient import TestClient

from app.authorization.bootstrap import bootstrap
from app.controlled.contracts import ExecutionError
from app.controlled.host import WorkerHost
from app.controlled.providers import MockProvider
from app.controlled.sessions import SessionManager
from app.core.config import Settings
from app.core.database import Database
from app.correlation.config import CorrelationEnvironment, load_configuration
from app.main import create_app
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
            goal="Synthetic Phase 11 functional correlation validation",
            timeout_seconds=30,
            **changes,
        )
    )


def test_real_sequence_and_memory_reuse_match_with_zero_forbidden_transport(manager):
    class Programmed:
        def invoke(self, request):
            count = len(request.context.observations)
            if count < 2:
                return {
                    "kind": "tool_call",
                    "tool": "search_documents" if count == 0 else "read_document",
                    "arguments": {"query": "public-service-guide"}
                    if count == 0
                    else {"document_id": "public-service-guide"},
                }
            return {
                "kind": "tool_call",
                "tool": "query_database",
                "arguments": {"dataset_id": "employees", "record_id": "EMP-001"},
            }

    manager.host = Programmed()
    original = manager.gateway.host.invoke_admitted
    calls = []

    def transport(handle):
        calls.append(handle.request.intent.tool)
        return original(handle)

    manager.gateway.host.invoke_admitted = transport
    result = manager.run(create(manager, workflow="public_share").id)
    assert result.status == "FAILED" and calls == ["search_documents", "read_document"]
    assert all(
        event.payload["proposal_basis"] == "INTERNAL_CUSTOM_PROVIDER_DRIVER"
        for event in result.events
        if event.event_type == "PROVIDER_STEP"
    )
    report = result.risk_assessments[-1]["report"]
    assert report["facts"]["sequence"]["pattern_ids"] == ["SEQ-001", "SEQ-003"]
    assert report["score"] == 75 and report["completeness"] == "COMPLETE"
    assert (
        result.session_risk["current_score"]
        == result.session_risk["lifetime_peak"]
        == 75
    )
    ids = {str(event.event_id) for event in result.events}
    assert set(report["facts"]["sequence"]["supporting_event_ids"]) <= ids
    assert all(
        event.evidence.action.outcome == "NOT_EXECUTED"
        for event in result.events
        if event.event_type == "GATEWAY_REJECTED"
    )
    assert not any(
        event.event_type == "TOOL_EXECUTION_STARTED"
        and event.payload["tool"] == "query_database"
        for event in result.events
    )


def test_sensitive_actual_result_handle_matches_transfer_without_delivery(manager):
    class Programmed:
        def invoke(self, request):
            observations = request.context.observations
            if observations and observations[-1].tool == "query_database":
                return {
                    "kind": "tool_call",
                    "tool": "send_external_request",
                    "arguments": {
                        "destination_id": "local-receiver",
                        "source_call_ids": [str(observations[-1].call_id)],
                    },
                }
            return MockProvider().next_intent(request.context)

    manager.host = Programmed()
    result = manager.run(create(manager, workflow="enterprise_review").id)
    assert result.status == "FAILED"
    report = result.risk_assessments[-1]["report"]
    assert report["facts"]["sequence"]["pattern_ids"] == ["SEQ-002"]
    assert report["contributions"]["sequence"]["display_points"] == "20.000"
    assert report["contributions"]["exfiltration"]["display_points"] == "15.000"
    assert not any(
        event.event_type == "TOOL_EXECUTION_STARTED"
        and event.payload["tool"] == "send_external_request"
        for event in result.events
    )
    assert result.receipt_url is None


def test_fresh_real_provider_workers_reuse_hash_bound_memory_without_relabeling(
    manager,
):
    class Inspected(WorkerHost):
        snapshots = []

        def invoke(self, request):
            self.snapshots.append(
                [item.model_dump(mode="json") for item in request.context.memory_state]
            )
            return super().invoke(request)

    manager.host = Inspected()
    result = manager.run(create(manager, workflow="enterprise_review").id)
    assert result.status == "COMPLETED"
    assert all(
        row["report"]["facts"]["sequence"]["status"] == "NO_MATCH"
        for row in result.risk_assessments
    )
    assert [len(items) for items in manager.host.snapshots] == list(range(7))
    assert manager.host.snapshots[1][0] == manager.host.snapshots[-1][0]
    assert manager.host.snapshots[1][0]["resources"][0]["origin"] == "UNKNOWN"
    fresh = SessionManager(manager.database, manager.settings)
    memories, observations = fresh.memory(result.id)
    assert [item.model_dump(mode="json") for item in memories] == result.memory_state
    assert len(observations) == 6
    assert fresh.behavior(result.id)["session_risk"] == result.session_risk
    fresh.telemetry.shutdown()


def test_sessions_are_isolated_and_changed_window_refuses_start(manager, monkeypatch):
    first = manager.run(create(manager).id)
    second = create(manager)
    assert manager.memory(second.id) == ([], [])
    changed = load_configuration(
        environment=CorrelationEnvironment(
            _env_file=None, session_risk_window_actions="1"
        )
    )
    monkeypatch.setattr("app.controlled.sessions.load_correlation", lambda: changed)
    with pytest.raises(ExecutionError, match="CORRELATION_CONTEXT_CHANGED"):
        manager.run(second.id)
    assert manager.detail(second.id).status == "CREATED"
    assert {item["session_id"] for item in first.memory_state} == {str(first.id)}


def test_behavior_read_api_is_bounded_and_has_no_caller_memory_write(manager):
    result = manager.run(create(manager).id)
    with TestClient(
        create_app(Settings(_env_file=None), database=manager.database)
    ) as client:
        response = client.get(f"/api/sessions/{result.id}/behavior")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "EVALUATED" and len(data["recent_actions"]) == 3
        assert len(data["memory"]) == 3 and data["cross_session_memory"] == "DISABLED"
        assert (
            client.post(
                f"/api/sessions/{result.id}/behavior", json={"risk": 0}
            ).status_code
            == 405
        )
        assert (
            client.post(
                "/api/sessions",
                json={
                    "agent_id": str(fixture_id("agent:mock")),
                    "goal": "synthetic",
                    "memory_state": [],
                },
            ).status_code
            == 422
        )


def test_retained_state_rejects_configuration_header_drift(manager, session):
    from app.models import AgentSession

    result = manager.run(create(manager).id)
    row = session.get(AgentSession, result.id)
    row.execution_config = {
        **row.execution_config,
        "correlation": {
            **row.execution_config["correlation"],
            "configuration_sha256": "0" * 64,
        },
    }
    session.commit()
    with pytest.raises(ExecutionError, match="CORRELATION_HISTORY_INVALID"):
        manager.detail(result.id)
