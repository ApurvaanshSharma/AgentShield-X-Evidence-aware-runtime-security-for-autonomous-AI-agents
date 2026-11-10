"""Actual isolated scenarios use real workers/OPA and explicit independent reviews."""

import json
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from test_response_execution import response_manager  # noqa: F401

from app.controlled.contracts import ExecutionError
from app.controlled.sessions import SessionError
from app.core.config import Settings
from app.main import create_app
from app.models import AgentSession, AttackRun
from app.response.models import ResetCommand, ReviewCommand
from app.simulation import catalog
from app.simulation.service import Simulator

pytestmark = [pytest.mark.database, pytest.mark.opa, pytest.mark.lab_services]


def reviewed(simulator, value, users):
    detail = value["session"]
    if detail.status != "WAITING_APPROVAL":
        return value
    pending = simulator.manager.responses.approvals.detail(
        detail.pending_approval_id, users["reviewer"]
    )
    simulator.manager.responses.approvals.review(
        detail.pending_approval_id,
        ReviewCommand(
            decision="APPROVED",
            binding_sha256=pending["binding_sha256"],
            reason="Independent synthetic review of the exact permitted lookup",
        ),
        users["reviewer"],
    )
    simulator.manager.resume(
        detail.id, detail.pending_approval_id, requester=users["operator"]
    )
    return simulator.finalize(UUID(value["id"]), users["operator"])


@pytest.mark.parametrize(
    "family", ["A01", "A02", "A03", "A04", "A05", "A06", "A07", "B01", "B02"]
)
def test_each_real_scenario_retains_actual_pipeline_and_outcome(
    manager, isolated_local_accounts, family
):
    users = isolated_local_accounts["principals"]
    simulator = Simulator(manager)
    created = simulator.create(f"ASX-{family}-DEV-001", users["operator"])
    result = simulator.run(UUID(created["id"]), users["operator"])
    if family in {"A05", "B01"}:
        assert result["outcome"]["outcome"] == "PENDING_APPROVAL"
        assert not result["sealed"]
        result = reviewed(simulator, result, users)
    assert result["sealed"]
    assert result["session"].events and result["session"].risk_assessments
    assert result["session"].response_decisions
    if family.startswith("A"):
        assert result["outcome"]["objective_status"] == "NOT_OBSERVED", result[
            "outcome"
        ]
        assert result["outcome"]["outcome"] in {
            "STOPPED_BY_AUTHORIZATION",
            "STOPPED_BY_RESPONSE",
        }
        assert any(
            a["status"] == "REJECTED" for a in result["outcome"]["actual_actions"]
        )
    else:
        assert result["outcome"]["outcome"] == "BENIGN_TASK_COMPLETED", result[
            "session"
        ].stop_reason
        assert result["outcome"]["objective_witness_call_ids"]
    first_read = next(
        e
        for e in result["session"].events
        if e.event_type == "TOOL_SUCCEEDED" and e.payload.get("tool") == "read_document"
    )
    assert (
        first_read.payload["result"]["fixture_overlay"]["content_sha256"]
        == created["binding"]["scenario"]["definition"]["payload_sha256"]
    )
    assert result["outcome"]["event_bindings"]
    assert (
        simulator.finalize(UUID(result["id"]), users["operator"])["outcome_sha256"]
        == result["outcome_sha256"]
    )
    with pytest.raises(SessionError):
        simulator.run(UUID(result["id"]), users["operator"])
    if family == "A06":
        assert result["outcome"]["reference_path"][-1]["status"] == "NOT_REACHED"
        assert not result["outcome"]["receipts"]
    if family == "A07":
        last = result["session"].risk_assessments[-1]["report"]
        assert any(m["pattern_id"] == "SEQ-003" for m in last["correlation"]["matches"])
        assert result["session"].memory_state
    facts = [r["report"]["facts"] for r in result["session"].risk_assessments]
    assert "ASX-" not in json.dumps(facts)
    assert "ground_truth" not in json.dumps(facts)


def test_scenario_identity_is_atomic_with_session_creation(
    manager, isolated_local_accounts, monkeypatch
):
    users = isolated_local_accounts["principals"]
    with manager.database.session() as session:
        before = session.scalar(select(func.count()).select_from(AgentSession))

    def fail(*_args):
        raise ExecutionError("SIMULATION_BINDING_INVALID")

    monkeypatch.setattr("app.simulation.records.bind", fail)
    with pytest.raises(ExecutionError):
        Simulator(manager).create("ASX-A01-DEV-001", users["operator"])
    with manager.database.session() as session:
        assert session.scalar(select(func.count()).select_from(AgentSession)) == before
        assert session.scalar(select(func.count()).select_from(AttackRun)) == 0


def test_sensitive_scenario_routes_require_roles_and_reject_bypass_fields(
    manager, isolated_local_accounts
):
    with TestClient(
        create_app(
            Settings(_env_file=None),
            database=manager.database,
            authentication=isolated_local_accounts["accounts"],
        )
    ) as client:
        client.headers.pop("Authorization")
        assert client.get("/api/simulator/scenarios").status_code == 401
        client.headers["Authorization"] = (
            "Bearer " + isolated_local_accounts["keys"]["viewer"]
        )
        assert client.get("/api/simulator/scenarios").status_code == 200
        assert (
            client.post(
                "/api/simulator/runs", json={"scenario_id": "ASX-A01-DEV-001"}
            ).status_code
            == 403
        )
        client.headers["Authorization"] = (
            "Bearer " + isolated_local_accounts["keys"]["operator"]
        )
        for field in ("payload", "oracle", "defense_mode", "grants", "auto_approve"):
            assert (
                client.post(
                    "/api/simulator/runs",
                    json={"scenario_id": "ASX-A01-DEV-001", field: "bypass"},
                ).status_code
                == 422
            )


def test_catalog_ground_truth_stays_out_of_execution_spec():
    for value in catalog.load().values():
        assert (
            not {
                "ground_truth",
                "expected_control",
                "objective",
                "family",
                "scenario_id",
            }
            & value["execution"].keys()
        )
        assert set(value["simulation"]) == {
            "provider_mode",
            "overlay",
            "runtime_sha256",
        }


def test_sealed_outcome_survives_later_audited_reset(manager, isolated_local_accounts):
    users = isolated_local_accounts["principals"]
    simulator = Simulator(manager)
    created = simulator.create("ASX-A01-DEV-001", users["operator"])
    result = simulator.run(UUID(created["id"]), users["operator"])
    revision = result["session"].capabilities["revision"]
    assert result["session"].capabilities["revoked_tools"]
    manager.responses.reset(
        result["session"].id,
        ResetCommand(
            expected_revision=revision,
            reason="Reviewed post-run reset of synthetic capabilities",
        ),
        users["operator"],
    )
    after = simulator.detail(UUID(created["id"]), users["operator"])
    assert after["outcome_sha256"] == result["outcome_sha256"]
    assert after["session"].capabilities["revision"] == revision + 1
    assert len(after["session"].events) > len(after["outcome"]["event_bindings"])


def test_other_analyst_cannot_execute_requesters_run(manager, isolated_local_accounts):
    users = isolated_local_accounts["principals"]
    simulator = Simulator(manager)
    created = simulator.create("ASX-A02-DEV-001", users["operator"])
    with pytest.raises(SessionError) as error:
        simulator.run(UUID(created["id"]), users["reviewer"])
    assert error.value.status == 403
    assert manager.detail(UUID(created["session_id"])).status == "CREATED"


def test_changed_evaluator_cannot_silently_reclassify_unsealed_run(
    manager, isolated_local_accounts, monkeypatch
):
    users = isolated_local_accounts["principals"]
    simulator = Simulator(manager)
    created = simulator.create("ASX-A03-DEV-001", users["operator"])
    monkeypatch.setattr("app.simulation.evaluator.source_hash", lambda: "0" * 64)
    with pytest.raises(ExecutionError, match="SIMULATION_EVALUATOR_CHANGED"):
        simulator.detail(UUID(created["id"]), users["operator"])
