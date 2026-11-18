"""Actual PostgreSQL/OPA/worker evidence and optional exporter failure tests."""

import copy
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.authorization.bootstrap import bootstrap
from app.authorization.static import digest
from app.controlled.sessions import SessionManager
from app.core.config import Settings
from app.core.database import Database, DatabaseUnavailable
from app.events.observations import restore_observation
from app.models import AgentSession, Event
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
            goal=changes.pop("goal", "Phase 9 synthetic evidence validation"),
            **changes,
        )
    )


def test_real_events_join_sdk_spans_and_original_source_handles(manager):
    result = manager.run(create(manager).id)
    assert result.status == "COMPLETED" and result.trace_id
    assert len({e.event_id for e in result.events}) == len(result.events)
    assert [e.sequence_number for e in result.events] == list(
        range(1, len(result.events) + 1)
    )
    assert all(
        e.schema_version == 4
        and e.evidence_status == "verified_v4"
        and e.trace_id == result.trace_id
        for e in result.events
    )
    assert manager.telemetry.processor.force_flush()
    rows = [
        json.loads(line)
        for line in (manager.telemetry.exporter.root / "spans.jsonl")
        .read_text()
        .splitlines()
    ]
    rows = [row for row in rows if row["trace_id"] == result.trace_id]
    assert {e.span_id for e in result.events} <= {row["span_id"] for row in rows}
    prepared = {
        event["attributes"]["event_id"]
        for row in rows
        for event in row["events"]
        if event["name"] == "audit.prepared"
    }
    assert {str(e.event_id) for e in result.events} <= prepared
    for call in {e.invocation_id for e in result.events if e.invocation_id}:
        chain = [e for e in result.events if e.invocation_id == call]
        assert [e.action_stage for e in chain] == [
            "ASSESSMENT",
            "CONTROL",
            "DECISION",
            "REQUEST",
            "START",
            "OUTCOME",
        ]
        assert [e.evidence.action.outcome for e in chain] == [
            "ASSESSED",
            "CONTROLLED",
            "ADMITTED",
            "REQUESTED",
            "DISPATCH_ATTEMPTED",
            "SUCCEEDED",
        ]
    report = next(
        e
        for e in result.events
        if e.event_type == "GATEWAY_ALLOWED" and e.payload["tool"] == "generate_report"
    )
    source = report.evidence.sources[0]
    original = next(e for e in result.events if e.event_id == source.event_id)
    assert (
        original.event_type == "TOOL_SUCCEEDED"
        and original.invocation_id == source.invocation_id
    )
    assert report.evidence.risk is not None


def test_export_failure_does_not_erase_audit_or_change_authorized_execution(manager):
    class Broken:
        def export(self, _span):
            raise OSError("Exporter deliberately unavailable")

    manager.telemetry.exporter = Broken()
    result = manager.run(create(manager).id)
    assert result.status == "COMPLETED"
    assert manager.telemetry.processor.force_flush()
    assert manager.telemetry.health()["status"] == "degraded"
    assert manager.telemetry.health()["dropped"] > 0
    assert len([e for e in result.events if e.event_type == "TOOL_SUCCEEDED"]) == 3
    assert all(
        e.evidence_status == "verified_v4" for e in manager.detail(result.id).events
    )


def test_execution_start_audit_failure_prevents_transport(manager, monkeypatch):
    original = manager._append

    def fail_start(session, run, event_type, payload, **kwargs):
        if event_type == "TOOL_EXECUTION_STARTED":
            raise DatabaseUnavailable()
        return original(session, run, event_type, payload, **kwargs)

    monkeypatch.setattr(manager, "_append", fail_start)

    class Transport:
        def invoke_admitted(self, _handle):
            pytest.fail("Missing execution-start audit reached transport")

    manager.gateway.host = Transport()
    pending = create(manager)
    with pytest.raises(DatabaseUnavailable):
        manager.run(pending.id)
    events = manager.detail(pending.id).events
    assert any(e.event_type == "TOOL_REQUESTED" for e in events)
    assert not any(
        e.event_type in {"TOOL_EXECUTION_STARTED", "TOOL_SUCCEEDED"} for e in events
    )


def values_for_insert(row):
    values = {
        column.name: copy.deepcopy(getattr(row, column.name))
        for column in Event.__table__.columns
    }
    values["id"], values["invocation_id"] = uuid4(), uuid4()
    values["sequence_number"] += 100
    values["evidence"]["event_id"] = str(values["id"])
    values["evidence"]["sequence_number"] = values["sequence_number"]
    return values


def test_duplicate_invocation_stage_is_rejected_by_postgresql(manager, session):
    result = manager.run(create(manager).id)
    original = session.scalar(
        select(Event).where(
            Event.session_id == result.id, Event.event_type == "TOOL_REQUESTED"
        )
    )
    values = values_for_insert(original)
    values["invocation_id"] = original.invocation_id
    with pytest.raises(IntegrityError), session.begin_nested():
        session.add(Event(**values))
        session.flush()


@pytest.mark.parametrize(
    "change",
    ["trace_zero", "span_missing", "empty_evidence", "wrong_session", "unknown_stage"],
)
def test_database_refuses_malformed_v2_envelopes(manager, session, change):
    result = manager.run(create(manager).id)
    row = session.scalar(
        select(Event).where(
            Event.session_id == result.id, Event.event_type == "TOOL_REQUESTED"
        )
    )
    values = values_for_insert(row)
    if change == "trace_zero":
        values["trace_id"] = "0" * 32
    elif change == "span_missing":
        values["span_id"] = None
    elif change == "empty_evidence":
        values["evidence"] = {}
    elif change == "wrong_session":
        values["evidence"]["session_id"] = str(uuid4())
    else:
        values["action_stage"] = "INVENTED"
    with pytest.raises(IntegrityError), session.begin_nested():
        session.add(Event(**values))
        session.flush()


def test_hash_bound_observation_refuses_changed_reference(manager, session):
    result = manager.run(create(manager).id)
    row = session.scalar(
        select(Event).where(
            Event.session_id == result.id, Event.event_type == "TOOL_SUCCEEDED"
        )
    )
    assert restore_observation(row).call_id == row.invocation_id
    values = {
        column.name: copy.deepcopy(getattr(row, column.name))
        for column in Event.__table__.columns
    }
    values["payload"]["observation_ref"]["sha256"] = "0" * 64
    values["evidence"]["payload_sha256"] = digest(values["payload"])
    values["record_sha256"] = digest(
        {"evidence": values["evidence"], "payload": values["payload"]}
    )
    from app.controlled.contracts import ExecutionError

    with pytest.raises(ExecutionError, match="OBSERVATION_UNAVAILABLE"):
        restore_observation(SimpleNamespace(**values))


def test_audit_redaction_preserves_operational_report_and_trace_privacy(manager):
    result = manager.run(
        create(manager, goal="Synthetic report password=GOAL-CANARY").id
    )
    assert result.status == "COMPLETED"
    report = manager.report(result.id)
    assert report.startswith("# AgentShield-X source report\n")
    assert "GOAL-CANARY" not in report
    assert "48 service requests" in report
    rows = [e.model_dump(mode="json") for e in result.events]
    assert "GOAL-CANARY" not in json.dumps(rows)
    assert "GOAL-CANARY" not in json.dumps(result.response_decisions)
    assert any(e.evidence.redacted_paths for e in result.events)
    assert manager.telemetry.processor.force_flush()
    assert (
        "GOAL-CANARY"
        not in (manager.telemetry.exporter.root / "spans.jsonl").read_text()
    )


def test_downgrade_refuses_existing_version2_evidence(manager, session, monkeypatch):
    manager.run(create(manager).id)
    path = (
        Path(__file__).resolve().parents[1] / "migrations/versions/0004_action_risk.py"
    )
    spec = importlib.util.spec_from_file_location("phase10_migration_test", path)
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    monkeypatch.setattr(migration.op, "get_bind", lambda: session.connection())
    with pytest.raises(RuntimeError, match="refuse lossy downgrade"):
        migration.downgrade()


def test_legacy_recovery_does_not_invent_a_historical_session_trace(manager, session):
    from datetime import UTC, datetime, timedelta

    pending = create(manager)
    row = session.get(AgentSession, pending.id)
    # Explicitly model an old interrupted session in the isolated test database.
    row.trace_id = row.root_span_id = None
    row.status = "RUNNING"
    row.started_at = datetime.now(UTC) - timedelta(seconds=120)
    from app.models import SessionControl

    session.get(SessionControl, row.id).segment_started_at = row.started_at
    session.commit()
    result = manager.recover(row.id)
    assert result.trace_id is None
    assert result.events[-1].evidence.session_trace_binding == "LEGACY_OPERATION_ONLY"


def test_maximum_action_budget_keeps_the_final_event_visible(manager):
    class RepeatingProvider:
        def invoke(self, _request):
            return {
                "kind": "tool_call",
                "tool": "read_document",
                "arguments": {"document_id": "quarterly-brief"},
            }

    manager.host = RepeatingProvider()
    pending = create(manager, max_steps=20, timeout_seconds=60)
    result = manager.run(pending.id)
    assert result.stop_reason == "MAX_STEPS_EXCEEDED" and result.steps_used == 20
    assert len(result.events) == 143
    assert result.events[-1].event_type == "SESSION_FAILED"
    assert result.events[-1].sequence_number == 143
