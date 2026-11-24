"""Real PostgreSQL/OPA evidence; Neo4j tests use only the owned test namespace."""

from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from neo4j.exceptions import ServiceUnavailable, SessionExpired, TransientError
from sqlalchemy import func, select, text
from test_correlation_execution import create
from test_correlation_execution import manager as base_manager

from app.controlled.contracts import ExecutionError
from app.core.config import Settings
from app.core.database import DatabaseUnavailable
from app.main import create_app
from app.models import GraphJob
from app.provenance.incidents import Incidents
from app.provenance.manifest import build, fragment
from app.provenance.service import Provenance
from app.provenance.store import TEST_NAMESPACE, GraphStore

pytestmark = [pytest.mark.database, pytest.mark.opa]


@pytest.fixture
def manager(session):
    return base_manager.__wrapped__(session)


def normal(manager):
    return manager.run(create(manager).id)


def graph_io(operation):
    """Bounded readiness for derived idempotent I/O, never an agent/tool retry."""
    for attempt in range(3):
        try:
            return operation()
        except ServiceUnavailable, SessionExpired, TransientError:
            if attempt == 2:
                raise


def project(projection):
    # The actual worker retries unavailable derived storage too. Preserve all
    # semantic/integrity failures; none of these calls reruns the session.
    for attempt in range(3):
        try:
            return projection.project_once()
        except ExecutionError as error:
            if error.code != "GRAPH_UNAVAILABLE" or attempt == 2:
                raise


def programmed_match(manager):
    class Programmed:
        def invoke(self, request):
            count = len(request.context.observations)
            return {
                "kind": "tool_call",
                "tool": "search_documents"
                if count == 0
                else "read_document"
                if count == 1
                else "query_database",
                "arguments": {"query": "public-service-guide"}
                if count == 0
                else {"document_id": "public-service-guide"}
                if count == 1
                else {"dataset_id": "employees", "record_id": "EMP-001"},
            }

    manager.host = Programmed()
    return manager.run(create(manager, workflow="public_share").id)


def test_required_outbox_exactly_tracks_actual_events(manager):
    detail = normal(manager)
    with manager.database.session() as session:
        jobs = list(
            session.scalars(select(GraphJob).where(GraphJob.session_id == detail.id))
        )
        assert {job.id for job in jobs} == {event.event_id for event in detail.events}
        assert all(job.status == "PENDING" for job in jobs)
    graph = build(detail, [])
    relations = {item["relationship"] for item in graph["edges"].values()}
    assert {
        "SOURCE_HANDLE_USED",
        "PREPARED_INPUT",
        "RETAINED_AS_MEMORY",
        "HAS_POLICY_DECISION",
        "HAS_ASSESSMENT",
    } <= relations
    assert not {"INFLUENCED", "CONTAINS_INSTRUCTION"} & relations
    assert "48 service requests" not in str(graph) and detail.goal not in str(graph)
    pieces = fragment(graph, [event.event_id for event in detail.events])
    assert len(pieces["nodes"]) == len(graph["nodes"])


def test_real_match_reconstructs_denied_proposal_without_success_claim(manager):
    detail = programmed_match(manager)
    service = Incidents(manager)
    indexes = service.list(session_id=detail.id)["items"]
    assert len(indexes) == 1 and indexes[0]["capture_basis"] == "RECORDED_AT_ASSESSMENT"
    report = service.detail(UUID(indexes[0]["id"]))
    assert report["score"] == 75 and report["outcome"] == "NOT_EXECUTED"
    assert report["canonical_proposal"]["tool"] == "query_database"
    assert report["policy"]["reason"] == "AUTH_TASK_TOOL_DENIED"
    assert report["claim"] == "OBSERVED_SEQUENCE_NOT_PROOF_OF_INTENT"
    graph = build(detail, indexes)
    assert any(n["kind"] == "INCIDENT" for n in graph["nodes"].values())
    assert not any(n["kind"] == "LOCAL_DELIVERY" for n in graph["nodes"].values())
    forbidden = [e for e in detail.events if e.payload.get("tool") == "query_database"]
    assert not any(e.event_type.startswith("TOOL_") for e in forbidden)


def test_queue_write_failure_rolls_back_admission_before_transport(
    manager, monkeypatch
):
    from app.provenance import outbox

    original = outbox.enqueue
    calls = []
    real = manager.gateway.host.invoke_admitted

    def transport(handle):
        calls.append(handle.request.intent.tool)
        return real(handle)

    manager.gateway.host.invoke_admitted = transport

    def fail(session, event):
        if event.event_type == "TOOL_REQUESTED":
            raise DatabaseUnavailable()
        return original(session, event)

    monkeypatch.setattr(outbox, "enqueue", fail)
    created = create(manager)
    with pytest.raises(DatabaseUnavailable):
        manager.run(created.id)
    detail = manager.detail(created.id)
    assert detail.status == "RUNNING" and not calls and not detail.risk_assessments
    assert not any(e.event_type == "GATEWAY_ALLOWED" for e in detail.events)
    with manager.database.session() as session:
        assert session.scalar(
            select(func.count())
            .select_from(GraphJob)
            .where(GraphJob.session_id == detail.id)
        ) == len(detail.events)


def test_backlog_stops_new_admission_but_retains_terminal_audit(manager):
    manager.settings = manager.settings.model_copy(update={"graph_backlog_limit": 32})
    detail = manager.run(create(manager, workflow="enterprise_review").id)
    assert (
        detail.status == "FAILED"
        and detail.stop_reason == "GRAPH_BACKLOG_ADMISSION_BLOCKED"
    )
    assert detail.events[-1].event_type == "SESSION_FAILED"
    with pytest.raises(ExecutionError) as error:
        create(manager)
    assert error.value.code == "GRAPH_BACKLOG_ADMISSION_BLOCKED"
    with manager.database.session() as session:
        assert session.scalar(
            select(func.count())
            .select_from(GraphJob)
            .where(GraphJob.session_id == detail.id)
        ) == len(detail.events)


def test_graph_api_has_explicit_degraded_absence_and_bounded_read_commands(manager):
    detail = normal(manager)
    app = create_app(Settings(_env_file=None), database=manager.database)
    app.state.sessions = manager
    app.state.provenance = Provenance(manager)
    with TestClient(app) as client:
        value = client.get(f"/api/sessions/{detail.id}/graph").json()
        assert value["status"] == "degraded" and value["nodes"] == []
        assert client.get("/api/incidents?limit=101").status_code == 422
        assert client.get(f"/api/incidents/{uuid4()}").status_code == 404
        assert client.get(f"/api/sessions/{uuid4()}/graph").status_code == 404
        assert (
            client.post(
                "/api/graph/rebuild", json={"cypher": "MATCH(n) DETACH DELETE n"}
            ).status_code
            == 422
        )
        assert (
            client.post(
                "/api/graph/project",
                json={},
                headers={"Origin": "https://example.invalid"},
            ).status_code
            == 403
        )


@pytest.fixture
def projection(manager):
    settings = Settings()
    assert settings.neo4j_uri == "bolt://127.0.0.1:7688"
    store = GraphStore(settings, test=True)
    assert (
        store.namespace == TEST_NAMESPACE
        and store.owner == settings.graph_test_owner_id
    )
    with manager.database.session() as session:
        assert session.execute(
            text("SELECT current_database(),current_user")
        ).one() == ("agentshieldx_test", "agentshieldx_test")
    projection = Provenance(manager, store=store, test=True)
    graph_io(projection.bootstrap)
    yield projection
    # Never erase the production namespace; exact marker and database guards above.
    with (
        store.driver.session(database="neo4j") as session,
        session.begin_transaction(timeout=3) as tx,
    ):
        store.check(tx)
        store.run(
            tx,
            "MATCH (n:ASXEvidence {namespace:$namespace,owner:$owner}) DETACH DELETE n",
            **store.params(),
        )
        tx.commit()
    projection.shutdown()


@pytest.mark.neo4j
def test_real_projection_is_idempotent_after_commit_before_pg_ack(
    manager, projection, monkeypatch
):
    created = create(manager)
    active = projection.graph(created.id)
    assert active["status"] == "catching_up" and active["nodes"] == []
    assert "SESSION_NOT_TERMINAL_GRAPH_SNAPSHOT_DEFERRED" in active["absence_reasons"]
    detail = manager.run(created.id)
    real = projection.store.project

    def crash(*args):
        real(*args)
        raise ExecutionError("GRAPH_ACK_INTERRUPTED")

    monkeypatch.setattr(projection.store, "project", crash)
    with pytest.raises(ExecutionError, match="GRAPH_ACK_INTERRUPTED"):
        project(projection)
    assert projection.health()["pending"] == len(detail.events)
    before = graph_io(lambda: projection.store.read(1, detail.id))
    assert before["nodes"] and before["edges"]
    monkeypatch.setattr(projection.store, "project", real)
    assert project(projection) == len(detail.events)
    assert projection.project_once() == 0
    after = projection.graph(detail.id)
    assert after["status"] == "ready", after["absence_reasons"]
    source = next(
        e
        for e in detail.events
        if e.event_type == "TOOL_SUCCEEDED" and e.payload.get("tool") == "read_document"
    )
    target = next(
        e
        for e in detail.events
        if e.event_type == "TOOL_REQUESTED"
        and e.payload.get("tool") == "generate_report"
    )
    path = projection.path(detail.id, source.event_id, target.invocation_id)
    assert path["edges"] and path["decisions"]
    assert all(edge["confidence"] == "RECORDED" for edge in path["edges"])
    assert not projection.path(detail.id, uuid4(), target.invocation_id)["edges"]
    assert {n["id"] for n in before["nodes"]} == {n["id"] for n in after["nodes"]}
    assert len(before["edges"]) == len(after["edges"])
    assert projection.rebuild()["generation"] == 2
    assert project(projection) == len(detail.events)
    assert projection.graph(detail.id)["generation"] == 2
    # Rebuild retains the actual old generation, with no production DELETE.
    assert len(projection.store.read(1, detail.id)["nodes"]) == len(after["nodes"])


@pytest.mark.neo4j
def test_real_graph_corruption_refused_and_outage_keeps_incident_readable(
    manager, projection, monkeypatch
):
    detail = programmed_match(manager)
    project(projection)
    valid = projection.graph(detail.id)
    assert valid["status"] == "ready"
    incident = projection.incidents.list(session_id=detail.id)["items"][0]

    def unavailable(*args):
        raise ConnectionError("synthetic unavailable probe")

    with monkeypatch.context() as patch:
        patch.setattr(projection.store, "read", unavailable)
        assert projection.graph(detail.id)["status"] == "degraded"
        assert (
            projection.incidents.detail(UUID(incident["id"]))["outcome"]
            == "NOT_EXECUTED"
        )
    with projection.store.driver.session(database="neo4j") as session:
        session.run(
            "MATCH (n:ASXEvidence {namespace:$namespace,owner:$owner,"
            "generation:1,session_id:$session}) SET n.data='{}'",
            **projection.store.params(1, detail.id),
        ).consume()
    with pytest.raises(ExecutionError) as error:
        projection.graph(detail.id)
    assert error.value.code == "GRAPH_INTEGRITY_MISMATCH"
