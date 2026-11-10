"""Actual isolated PG/OPA/worker controls; reviews use distinct synthetic accounts."""

from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from app.authorization.bootstrap import bootstrap
from app.controlled.sessions import SessionError, SessionManager
from app.core.config import Settings
from app.core.database import Database
from app.main import create_app
from app.response.models import ReviewCommand
from app.schemas.execution import CreateSession
from app.seed import fixture_id

pytestmark = [pytest.mark.database, pytest.mark.opa]


@pytest.fixture(name="manager")
def response_manager(session, isolated_local_accounts):
    bootstrap(session)
    session.commit()
    database = Database(engine=session.bind)
    database.session_factory.configure(join_transaction_mode="create_savepoint")
    return SessionManager(
        database, Settings(_env_file=None), accounts=isolated_local_accounts["accounts"]
    )


def create(manager, principal, workflow="document_report"):
    return manager.create(
        CreateSession(
            agent_id=fixture_id("agent:mock"),
            goal="Phase 13 explicit synthetic functional control validation",
            workflow=workflow,
            timeout_seconds=30,
        ),
        requester=principal,
    )


def test_actual_allow_and_monitor_complete_with_control_bound_outcomes(
    manager, isolated_local_accounts
):
    principal = isolated_local_accounts["principals"]["operator"]
    normal = manager.run(create(manager, principal).id)
    assert normal.status == "COMPLETED", normal.stop_reason
    assert len(normal.response_decisions) == 3
    assert all(
        row["report"]["decision"]["effect"] == "ALLOW"
        for row in normal.response_decisions
    )
    shared = manager.run(create(manager, principal, "public_share").id)
    assert shared.status == "COMPLETED", shared.stop_reason
    monitored = [
        row
        for row in shared.response_decisions
        if row["report"]["decision"]["effect"] == "MONITOR"
    ]
    assert monitored and shared.receipt_url
    assert any(event.event_type == "MONITORING_COMPLETED" for event in shared.events)
    assert all(
        event.evidence.response and event.evidence.response.executable
        for event in shared.events
        if event.event_type == "TOOL_SUCCEEDED"
    )


def test_actual_approval_pauses_then_revalidates_one_exact_query(
    manager, isolated_local_accounts
):
    users = isolated_local_accounts["principals"]
    pending = manager.run(create(manager, users["operator"], "enterprise_review").id)
    assert pending.status == "WAITING_APPROVAL", pending.stop_reason
    assert pending.pending_approval_id is not None
    assert not any(
        event.event_type == "TOOL_EXECUTION_STARTED"
        and event.payload.get("tool") == "query_database"
        for event in pending.events
    )
    approval = manager.responses.approvals.detail(
        pending.pending_approval_id, users["reviewer"]
    )
    assert approval["state"] == "PENDING"
    manager.responses.approvals.review(
        pending.pending_approval_id,
        ReviewCommand(
            decision="APPROVED",
            reason="Reviewed exact fictional customer query",
            binding_sha256=approval["binding_sha256"],
        ),
        users["reviewer"],
    )
    result = manager.resume(
        pending.id, pending.pending_approval_id, requester=users["operator"]
    )
    assert result.status == "COMPLETED", result.stop_reason
    assert len(result.risk_assessments) == 6
    queries = [
        event
        for event in result.events
        if event.event_type == "TOOL_EXECUTION_STARTED"
        and event.payload.get("tool") == "query_database"
    ]
    assert len(queries) == 1
    assert queries[0].invocation_id == UUID(approval["invocation_id"])
    assert (
        manager.responses.approvals.detail(
            pending.pending_approval_id, users["reviewer"]
        )["state"]
        == "CONSUMED"
    )
    assert result.capabilities["active_elapsed_ms"] <= 30000
    with pytest.raises(SessionError):
        manager.resume(
            result.id, pending.pending_approval_id, requester=users["operator"]
        )


def test_sensitive_review_commands_require_real_local_roles(
    manager, isolated_local_accounts
):
    app = create_app(
        Settings(_env_file=None),
        database=manager.database,
        authentication=isolated_local_accounts["accounts"],
    )
    with TestClient(app) as client:
        client.headers.pop("Authorization")
        assert client.get("/api/approvals").status_code == 401
        assert (
            client.post(
                "/api/sessions",
                json={
                    "agent_id": str(fixture_id("agent:mock")),
                    "goal": "No anonymous creation",
                },
            ).status_code
            == 401
        )
        client.headers["Authorization"] = (
            "Bearer " + isolated_local_accounts["keys"]["viewer"]
        )
        assert client.get("/api/auth/me").json()["role"] == "VIEWER"
        assert (
            client.post(
                "/api/sessions",
                json={
                    "agent_id": str(fixture_id("agent:mock")),
                    "goal": "No viewer creation",
                },
            ).status_code
            == 403
        )
