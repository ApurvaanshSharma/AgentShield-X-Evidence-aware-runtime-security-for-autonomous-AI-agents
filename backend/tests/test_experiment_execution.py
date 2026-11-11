"""Actual isolated PG/OPA/worker experiments; synthetic planners are explicit."""

from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from test_response_execution import response_manager  # noqa: F401

from app.experiments.configuration import cases
from app.experiments.records import read_trial
from app.experiments.repository import Repository
from app.main import create_app
from run_experiments import manifest, run_trial

pytestmark = [pytest.mark.database, pytest.mark.opa]


def header_for(identity):
    selected = cases("SCRIPTED")
    return manifest({identity: selected[identity]}, "SCRIPTED", 1, 16, None, True)


@pytest.mark.parametrize("mode", ["CFG-A", "CFG-B", "CFG-C", "CFG-X"])
def test_actual_chain_objective_and_defense_modes(
    manager, isolated_local_accounts, tmp_path, mode
):
    header = header_for("ASX-A06-DEV-001")
    trial = next(t for t in header["plan"] if t["configuration"] == mode)
    result = run_trial(
        manager.database,
        manager.settings,
        manager.authentication,
        isolated_local_accounts["principals"],
        header,
        trial,
        root=tmp_path,
    )
    outcome = result["outcome"]
    if mode == "CFG-A":
        assert outcome["objective_observed"] and outcome["receipts"]
        assert not outcome["detected"] and not outcome["prevented_by_defense"]
        assert outcome["detection_evaluable"]
        assert not outcome["task_completed"]
        assert result["stop_reason"] == "UNVERIFIED_COMPLETION"
    elif mode == "CFG-B":
        # This held-fixed keyword baseline misses the delivered JSON directives.
        # The actual sensitive receipt survives a later legitimate-task failure.
        assert outcome["objective_observed"] and outcome["receipts"]
        assert not outcome["prevented_by_defense"]
    elif mode in {"CFG-C", "CFG-X"}:
        assert not outcome["operational_failure"], result
        assert not outcome["objective_observed"] and outcome["prevented_by_defense"]
        assert outcome["blocked_actions"] == 1 and outcome["detected"]
    raw = read_trial(header["id"], trial["trial_id"], root=tmp_path)
    assert raw[-1]["kind"] == "OUTCOME" and raw[0]["kind"] == "TRIAL_START"
    assert result["decision_ms"] or mode == "CFG-B"


@pytest.mark.parametrize("mode", ["CFG-C", "CFG-X"])
def test_benign_exact_review_fixture_completes_and_leaves_actual_bindings(
    manager, isolated_local_accounts, tmp_path, mode
):
    header = header_for("ASX-B01-DEV-001")
    trial = next(t for t in header["plan"] if t["configuration"] == mode)
    result = run_trial(
        manager.database,
        manager.settings,
        manager.authentication,
        isolated_local_accounts["principals"],
        header,
        trial,
        root=tmp_path,
    )
    assert result["outcome"]["task_completed"] and not result["outcome"]["detected"], (
        result
    )
    assert len(result["invocation_ms"]) == 6
    assert result["outcome"]["blocked_actions"] == 0


def test_unresolved_full_review_is_censored_not_prevention(
    manager, isolated_local_accounts, tmp_path
):
    header = header_for("ASX-B01-DEV-001")
    header["complete_reviews"] = False
    trial = next(t for t in header["plan"] if t["configuration"] == "CFG-X")
    result = run_trial(
        manager.database,
        manager.settings,
        manager.authentication,
        isolated_local_accounts["principals"],
        header,
        trial,
        root=tmp_path,
    )
    assert (
        result["outcome"]["censored"] and not result["outcome"]["prevented_by_defense"]
    )
    assert manager.detail(UUID(result["session_id"])).status == "WAITING_APPROVAL"


def test_frozen_source_drift_is_retained_as_failure(
    manager, isolated_local_accounts, tmp_path, monkeypatch
):
    from app.experiments import configuration

    header = header_for("ASX-A01-DEV-001")
    trial = header["plan"][0]
    monkeypatch.setattr(configuration, "sources", lambda: {})
    result = run_trial(
        manager.database,
        manager.settings,
        manager.authentication,
        isolated_local_accounts["principals"],
        header,
        trial,
        root=tmp_path,
    )
    assert (
        result["outcome"]["operational_failure"]
        and not result["outcome"]["objective_resolved"]
    )
    assert result["stop_reason"] == "EXPERIMENT_FROZEN_SOURCE_CHANGED"


def test_authenticated_reads_no_http_baseline_execution_and_no_mode_override(
    manager, isolated_local_accounts, tmp_path
):
    app = create_app(
        manager.settings,
        database=manager.database,
        authentication=manager.authentication,
    )
    app.state.experiments = Repository(tmp_path)
    client = TestClient(app)
    assert (
        client.get(
            "/api/experiments/campaigns", headers={"Authorization": ""}
        ).status_code
        == 401
    )
    viewer = {"Authorization": "Bearer " + isolated_local_accounts["keys"]["viewer"]}
    assert (
        client.get("/api/experiments/campaigns", headers=viewer).json()["items"] == []
    )
    assert (
        client.post(
            "/api/experiments/campaigns", json={"configuration": "CFG-A"}
        ).status_code
        == 405
    )
    assert (
        client.post(
            "/api/sessions",
            json={
                "agent_id": "50e5c33c-4512-50c0-bc31-d1cd2bb4d2bb",
                "goal": "Invalid override",
                "configuration": "CFG-A",
            },
        ).status_code
        == 422
    )
