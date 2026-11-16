"""Read-only dashboard views over real isolated PG/OPA evidence, not fake totals."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from test_response_execution import response_manager  # noqa: F401

from app.main import create_app
from app.models import AgentSession, RiskAssessmentRecord
from app.schemas.execution import CreateSession
from app.seed import fixture_id
from app.simulation.service import Simulator

pytestmark = [pytest.mark.database, pytest.mark.opa]


def client_for(manager):
    return TestClient(
        create_app(
            manager.settings,
            database=manager.database,
            authentication=manager.authentication,
        )
    )


def created(manager, users, goal="Read the public service guide and create a report"):
    return manager.create(
        CreateSession(
            agent_id=fixture_id("agent:mock"),
            goal=goal,
            workflow="document_report",
            target_document_id="public-service-guide",
            timeout_seconds=30,
        ),
        requester=users["operator"],
    )


def test_authentication_viewer_read_and_no_dashboard_write_routes(
    manager, isolated_local_accounts
):
    client = client_for(manager)
    assert (
        client.get("/api/dashboard/overview", headers={"Authorization": ""}).status_code
        == 401
    )
    viewer = {"Authorization": "Bearer " + isolated_local_accounts["keys"]["viewer"]}
    result = client.get("/api/dashboard/overview?window=all", headers=viewer)
    assert result.status_code == 200
    assert result.json()["metrics"]["sessions"] == 0
    assert result.json()["metrics"]["average_decision_latency_ms"] is None
    assert (
        client.post("/api/dashboard/overview", headers=viewer, json={}).status_code
        == 403
    )
    assert client.post("/api/dashboard/overview", json={}).status_code == 405


@pytest.mark.parametrize(
    "query",
    ["window=forever", "limit=101", "offset=-1", "q=" + "x" * 101, "agent=not-a-uuid"],
)
def test_bounded_query_validation(manager, query):
    assert (
        client_for(manager).get("/api/dashboard/list/sessions?" + query).status_code
        == 422
    )


def test_overview_counts_join_actual_events_and_keep_missing_measurements(
    manager, isolated_local_accounts
):
    users = isolated_local_accounts["principals"]
    detail = manager.run(created(manager, users).id)
    value = client_for(manager).get("/api/dashboard/overview?window=all").json()
    assert value["metrics"]["sessions"] == 1
    assert value["metrics"]["events"] == len(detail.events)
    assert value["metrics"]["admitted_proposals"] == 3
    assert value["coverage"]["risk_total"] == 3
    assert value["coverage"]["risk_complete"] is True
    assert value["metrics"]["high_risk_sessions"] == 0
    assert (
        value["recent_sessions"][0]["risk_score"]
        == detail.session_risk["current_score"]
    )
    assert value["research"]["status"] == "NOT_MEASURED"
    assert value["metrics"]["average_decision_latency_ms"] is None


def test_literal_search_stable_pagination_agent_and_cohort_filters(
    manager, isolated_local_accounts
):
    users = isolated_local_accounts["principals"]
    first = created(manager, users, goal="Prepare a 100% source-backed report")
    created(manager, users, goal="A separate ordinary report")
    client = client_for(manager)
    result = client.get("/api/dashboard/list/sessions", params={"q": "%"}).json()
    assert result["total"] == 1 and result["items"][0]["id"] == str(first.id)
    one = client.get("/api/dashboard/list/sessions?limit=1").json()
    two = client.get("/api/dashboard/list/sessions?limit=1&offset=1").json()
    assert one["total"] == two["total"] == 2
    assert one["items"][0]["id"] != two["items"][0]["id"]
    assert (
        client.get(
            "/api/dashboard/list/sessions",
            params={"agent": str(fixture_id("agent:local"))},
        ).json()["total"]
        == 0
    )
    sim = Simulator(manager).create("ASX-A06-DEV-001", users["operator"])
    selected = client.get(
        "/api/dashboard/list/sessions?cohort=SCRIPTED_SCENARIO"
    ).json()
    assert selected["total"] == 1 and selected["items"][0]["id"] == sim["session_id"]
    assert (
        client.get("/api/dashboard/list/sessions?cohort=NORMAL_WORKFLOW").json()[
            "total"
        ]
        == 2
    )


def test_private_key_in_goal_is_redacted_and_unscored_stays_null(
    manager, isolated_local_accounts
):
    key = isolated_local_accounts["keys"]["operator"]
    item = created(
        manager,
        isolated_local_accounts["principals"],
        goal="A report accidentally includes " + key,
    )
    client = client_for(manager)
    for path in ("/api/dashboard/list/sessions", f"/api/dashboard/sessions/{item.id}"):
        reply = client.get(path)
        assert reply.status_code == 200 and key not in reply.text
    listing = client.get("/api/dashboard/list/sessions").json()
    assert listing["items"][0]["risk_score"] is None


def test_visible_risk_corruption_is_not_rendered_as_verified(
    manager, isolated_local_accounts
):
    item = manager.run(created(manager, isolated_local_accounts["principals"]).id)
    with manager.database.session() as session, session.begin():
        row = session.scalar(
            select(RiskAssessmentRecord)
            .where(RiskAssessmentRecord.session_id == item.id)
            .order_by(RiskAssessmentRecord.action_sequence.desc())
        )
        row.record_sha256 = "0" * 64
    reply = client_for(manager).get("/api/dashboard/list/sessions")
    assert (
        reply.status_code == 503
        and reply.json()["error"]["code"] == "RISK_RECORD_INVALID"
    )


def test_empty_json_configuration_is_historical_and_configuration_has_no_credentials(
    manager, isolated_local_accounts
):
    item = created(manager, isolated_local_accounts["principals"])
    with manager.database.session() as session, session.begin():
        session.get(AgentSession, item.id).execution_config = {}
    client = client_for(manager)
    rows = client.get("/api/dashboard/list/sessions?cohort=LEGACY").json()
    assert rows["total"] == 1 and rows["items"][0]["cohort"] == "LEGACY"
    configuration = client.get("/api/dashboard/configuration")
    assert configuration.status_code == 200
    assert not any(
        key in configuration.text for key in isolated_local_accounts["keys"].values()
    )
    assert configuration.json()["research"]["metrics"] is None
