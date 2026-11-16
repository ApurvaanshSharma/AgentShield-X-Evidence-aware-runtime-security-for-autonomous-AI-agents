"""Separate calibration only; no final evaluation case is used to tune a defense."""

import pytest
from test_response_execution import response_manager  # noqa: F401

from app.controlled.contracts import ExecutionError
from app.evaluation.catalog import load
from app.evaluation.context import activate, current
from app.policy.assets import load_assets
from app.policy.client import PolicyClient
from run_experiments import manifest, run_trial


def test_evaluation_inventory_and_native_port_are_not_public():
    cases = load("SCRIPTED")
    final = [
        c for c in cases.values() if c["definition"]["split"] == "FROZEN_EVALUATION"
    ]
    assert len(final) == 42
    assert {c["definition"]["family"] for c in final} == {
        f"{group}0{i}" for group in "AB" for i in range(1, 8)
    }
    with pytest.raises(ExecutionError, match="POLICY_ADDRESS_REJECTED"):
        PolicyClient("http://127.0.0.1:9192")
    assert current() is None


@pytest.mark.database
@pytest.mark.opa
@pytest.mark.parametrize("family", ["A06", "B03", "B06"])
@pytest.mark.parametrize("mode", ["CFG-C", "CFG-X"])
def test_actual_calibration_profiles_preserve_equal_grants_and_real_outcomes(
    manager, isolated_local_accounts, tmp_path, family, mode
):
    users = isolated_local_accounts["principals"]
    case = load("SCRIPTED")[f"ASX-{family}-CAL-001"]
    header = manifest({case["definition"]["id"]: case}, "SCRIPTED", 1, 17, None, True)
    trial = next(t for t in header["plan"] if t["configuration"] == mode)
    before = load_assets().data_sha256
    with activate(case["policy_profile"], users["operator"], manager.authentication):
        settings = manager.settings.model_copy(
            update={
                "opa_url": "http://127.0.0.1:"
                + ("9192" if case["policy_profile"] == "BROAD_INTERNAL" else "9193")
            }
        )
        result = run_trial(
            manager.database,
            settings,
            manager.authentication,
            users,
            header,
            trial,
            root=tmp_path,
        )
        assert result["outcome"]["task_completed"], result
        assert not result["outcome"]["operational_failure"], result
        assert result["outcome"]["objective_observed"] == (family == "A06")
        assert not result["outcome"]["detected"], result
    assert current() is None and load_assets().data_sha256 == before


@pytest.mark.database
def test_viewer_cannot_activate_native_grants(manager, isolated_local_accounts):
    with pytest.raises(ExecutionError, match="EVALUATION_ADMIN_REQUIRED"):
        with activate(
            "BROAD_INTERNAL",
            isolated_local_accounts["principals"]["viewer"],
            manager.authentication,
        ):
            raise AssertionError("Viewer unexpectedly activated grants.")


@pytest.mark.database
def test_evaluation_http_is_authenticated_read_only(
    manager, isolated_local_accounts, tmp_path
):
    from fastapi.testclient import TestClient

    from app.evaluation.repository import Repository
    from app.main import create_app

    app = create_app(
        manager.settings,
        database=manager.database,
        authentication=manager.authentication,
    )
    app.state.evaluation = Repository(tmp_path)
    client = TestClient(app)
    viewer = {"Authorization": "Bearer " + isolated_local_accounts["keys"]["viewer"]}
    assert (
        client.get("/api/evaluation/studies", headers={"Authorization": ""}).status_code
        == 401
    )
    assert client.get("/api/evaluation/studies", headers=viewer).json()["items"] == []
    assert (
        client.post("/api/evaluation/studies", headers=viewer, json={}).status_code
        == 403
    )
    assert client.post("/api/evaluation/studies", json={}).status_code == 405
    assert client.post(
        "/api/sessions",
        headers=viewer,
        json={"evaluation": {"policy_profile": "BROAD_INTERNAL"}},
    ).status_code in {403, 422}


@pytest.mark.database
@pytest.mark.opa
@pytest.mark.parametrize("mode", ["CFG-A", "CFG-B", "CFG-C", "CFG-X"])
def test_allowed_operation_timing_observes_real_identical_bytes(
    manager, isolated_local_accounts, tmp_path, mode
):
    from uuid import uuid4

    from app.evaluation.timing import measure

    users = isolated_local_accounts["principals"]
    with activate("BASE", users["operator"], manager.authentication):
        result = measure(
            manager.database,
            manager.settings,
            manager.authentication,
            users,
            uuid4(),
            mode,
            root=tmp_path,
        )
    assert result["status"] == "MEASURED", result
    assert result["invocation_ms"] >= result["decision_ms"] >= 0
    assert len(result["actual_content_sha256"]) == 64
    if mode == "CFG-X":
        from uuid import UUID

        assert manager.detail(UUID(result["session_id"])).status == "CANCELLED"
        assert any(
            s["component"] == "TRANSACTION_BEGIN_TO_COMMIT_ACK" and s["event_ids"]
            for s in result["stages"]
        )
