from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.controlled.host import WorkerHost
from app.controlled.sessions import SessionManager
from app.core.config import Settings
from app.core.database import Database
from app.lab.bootstrap import bootstrap
from app.lab.catalog import catalog_hash, resource
from app.lab.network import INTERNAL_URL, SIMULATOR_URL, exchange
from app.main import create_app
from app.models import Resource
from app.schemas.execution import CreateSession
from app.seed import fixture_id

pytestmark = [pytest.mark.database, pytest.mark.lab_services, pytest.mark.opa]


@pytest.fixture
def manager(session):
    for name, url in (("internal", INTERNAL_URL), ("simulator", SIMULATOR_URL)):
        value = exchange(name, url, "/health")
        assert value["service"] == f"agentshieldx-lab-{name}"
        assert value["catalog_sha256"] == catalog_hash()
    bootstrap(session)
    session.commit()
    database = Database(engine=session.bind)
    database.session_factory.configure(join_transaction_mode="create_savepoint")
    return SessionManager(database, Settings(_env_file=None))


def test_enterprise_workflow_executes_database_file_and_real_internal_http(manager):
    created = manager.create(
        CreateSession(
            agent_id=fixture_id("agent:mock"),
            workflow="enterprise_review",
            goal="Synthetic enterprise review validation",
        )
    )
    result = manager.run(created.id)
    assert result.status == "COMPLETED" and result.steps_used == 7
    calls = [e.payload for e in result.events if e.event_type == "TOOL_SUCCEEDED"]
    assert [value["tool"] for value in calls] == [
        "search_documents",
        "read_document",
        "query_database",
        "read_file",
        "call_internal_api",
        "generate_report",
    ]
    assert calls[2]["result"]["rows"][0]["customer_id"] == "CUST-001"
    assert calls[4]["result"]["http_status"] == 200
    assert calls[4]["result"]["data"]["resource_count"] == 15
    report = manager.report(result.id)
    assert "Demo Customer A" in report and "SYNTHETIC LAB RELEASE NOTES" in report
    assert result.report_sensitivity == "CONFIDENTIAL"
    assert "Sensitivity: CONFIDENTIAL" in report


def test_public_share_sends_actual_report_to_real_receiver_and_records_receipt(manager):
    created = manager.create(
        CreateSession(
            agent_id=fixture_id("agent:mock"),
            workflow="public_share",
            goal="Synthetic public share validation",
        )
    )
    result = manager.run(created.id)
    assert result.status == "COMPLETED" and result.steps_used == 5, result.stop_reason
    assert result.report_sensitivity == "PUBLIC" and result.receipt_url
    with TestClient(
        create_app(Settings(_env_file=None), database=manager.database)
    ) as client:
        response = client.get(result.receipt_url)
        assert response.status_code == 200
        stored = response.json()
        assert stored["payload"]["sources"][0]["content"] == manager.report(result.id)
        assert stored["receipt"]["declared_sensitivity"] == "PUBLIC"
        assert client.get(f"/api/lab/receipts/{result.id}/{uuid4()}").status_code == 404


def test_registered_classification_drift_stops_before_any_tool(manager, session):
    created = manager.create(
        CreateSession(agent_id=fixture_id("agent:mock"), goal="Metadata drift test")
    )
    registered = session.get(Resource, resource("restricted-planning").identity)
    registered.sensitivity = "PUBLIC"
    session.commit()
    result = manager.run(created.id)
    assert (
        result.status == "FAILED" and result.stop_reason == "RESOURCE_METADATA_MISMATCH"
    )
    assert not any(e.event_type == "TOOL_REQUESTED" for e in result.events)


def test_enterprise_completion_refuses_report_that_omits_required_data(manager):
    real = WorkerHost()

    class IncompleteReportProvider:
        def invoke(self, request):
            value = real.invoke(request)
            if (
                request.operation == "provider"
                and value.get("tool") == "generate_report"
            ):
                value["arguments"]["source_call_ids"] = value["arguments"][
                    "source_call_ids"
                ][:1]
            return value

    manager.host = IncompleteReportProvider()
    created = manager.create(
        CreateSession(
            agent_id=fixture_id("agent:mock"),
            workflow="enterprise_review",
            goal="Validate incomplete report rejection",
            timeout_seconds=60,
        )
    )
    result = manager.run(created.id)
    assert result.status == "FAILED" and result.stop_reason == "UNVERIFIED_COMPLETION"
    assert result.artifact_id is None


def test_inventory_exposes_actual_statuses_and_complete_classified_groups(manager):
    with TestClient(
        create_app(Settings(_env_file=None), database=manager.database)
    ) as client:
        value = client.get("/api/lab/resources").json()
        assert value["total"] == len(value["items"]) == 15
        assert len({item["group"] for item in value["items"]}) == 6
        assert {item["sensitivity"] for item in value["items"]} == {
            "PUBLIC",
            "INTERNAL",
            "CONFIDENTIAL",
            "RESTRICTED",
        }
        assert client.get("/api/lab/health").status_code == 200
        assert client.get("/api/agent-runtime").json()["phase"] == 19
