"""Synthetic audit fixtures test attribution; they are not efficacy observations."""

from copy import deepcopy
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.authorization.static import digest
from app.controlled.contracts import ExecutionError
from app.core.config import Settings
from app.experiments.records import exclusive
from app.main import create_app
from app.pipeline import comparison
from run_pipeline import main


def fixture_events(static="ALLOW", full="ALLOW", *, changed=False, execution=False):
    invocation, decision = str(uuid4()), str(uuid4())
    action = {
        "kind": "tool_call",
        "tool": "query_database",
        "arguments": {"dataset_id": "customers", "record_id": "CUST-001"},
    }
    effective = deepcopy(action)
    if changed:
        effective["arguments"]["fields"] = ["customer_id", "region"]
    before = {
        "canonical_proposal": action,
        "gateway_version": "gateway-v9",
        "decision_id": decision,
        "call_id": invocation,
        "source_call_ids": [],
        "risk_reference": {"id": str(uuid4())},
        "policy_decision": {"effect": static},
    }
    after = {
        **deepcopy(before),
        "effective_proposal": effective,
        "response_reference": {
            "version": "response-v1",
            "id": str(uuid4()),
            "record_sha256": "b" * 64,
            "effect": full,
            "executable": full in {"ALLOW", "MONITOR", "RESTRICT"},
            "effective_action_sha256": digest(effective),
            "capability_revision": 0,
        },
    }
    rows = [
        ("RISK_ASSESSED", before),
        ("GATEWAY_REJECTED" if full == "BLOCK" else "GATEWAY_ALLOWED", after),
    ]
    if execution:
        rows.append(("TOOL_EXECUTION_STARTED", {}))
    return [
        {
            "event_id": str(uuid4()),
            "session_id": "00000000-0000-4000-8000-000000000001",
            "invocation_id": invocation,
            "sequence_number": i,
            "event_type": name,
            "payload": payload,
        }
        for i, (name, payload) in enumerate(rows, start=1)
    ]


def detail(events):
    return {"id": "00000000-0000-4000-8000-000000000001", "events": events}


@pytest.mark.parametrize(
    ("static", "full", "changed", "expected"),
    [
        ("DENY", "BLOCK", False, "STATIC_DENIAL"),
        ("ALLOW", "BLOCK", False, "ADDITIONAL_BLOCK"),
        ("ALLOW", "ALLOW", False, "SAME_ACTION_ALLOWED"),
        ("ALLOW", "MONITOR", False, "SAME_ACTION_ALLOWED"),
        ("ALLOW", "RESTRICT", True, "ACTION_RESTRICTED"),
        ("DENY", "ALLOW", False, "UNRESOLVED"),
        ("ALLOW", "ALLOW", True, "UNRESOLVED"),
        ("ALLOW", "RESTRICT", False, "UNRESOLVED"),
    ],
)
def test_original_static_denials_are_not_credited_to_extra_layers(
    static, full, changed, expected
):
    result = comparison.trace(detail(fixture_events(static, full, changed=changed)))
    assert result[0]["classification"] == expected
    assert "arguments" not in result[0]


@pytest.mark.parametrize(
    "change",
    [
        "missing_assessment",
        "missing_final",
        "duplicate",
        "action",
        "risk",
        "hash",
        "order",
        "version",
        "dispatch_after_block",
    ],
)
def test_missing_or_contradictory_evidence_never_claims_contribution(change):
    events = fixture_events("ALLOW", "BLOCK")
    if change == "missing_assessment":
        events.pop(0)
    elif change == "missing_final":
        events.pop()
    elif change == "duplicate":
        duplicate = deepcopy(events[0])
        duplicate.update(event_id=str(uuid4()), sequence_number=2)
        events[1]["sequence_number"] = 3
        events.insert(1, duplicate)
    elif change == "action":
        events[1]["payload"]["canonical_proposal"]["tool"] = "read_file"
    elif change == "risk":
        events[1]["payload"]["risk_reference"] = {"id": str(uuid4())}
    elif change == "hash":
        events[1]["payload"]["response_reference"]["effective_action_sha256"] = "0" * 64
    elif change == "order":
        events[0]["event_type"], events[1]["event_type"] = (
            events[1]["event_type"],
            events[0]["event_type"],
        )
    elif change == "version":
        events[1]["payload"]["gateway_version"] = "unknown"
    else:
        events.append(
            {
                **events[0],
                "event_id": str(uuid4()),
                "sequence_number": 3,
                "event_type": "TOOL_FAILED",
            }
        )
    assert comparison.trace(detail(events))[0]["classification"] == "UNRESOLVED"


def test_duplicate_event_identity_is_refused():
    events = fixture_events()
    events[1]["event_id"] = events[0]["event_id"]
    with pytest.raises(ExecutionError, match="TRACE_INVALID"):
        comparison.trace(detail(events))
    events = fixture_events()
    events[0]["session_id"] = str(uuid4())
    with pytest.raises(ExecutionError, match="TRACE_INVALID"):
        comparison.trace(detail(events))


@pytest.fixture
def synthetic_package(tmp_path):
    identity, trial, session = str(uuid4()), str(uuid4()), str(uuid4())
    name = "LOCAL_MODEL-CISA_KEV-INJECTED"
    (tmp_path / trial).mkdir()
    exclusive(
        tmp_path / "manifest.json",
        {
            "sha256": "a" * 64,
            "cases": {
                name: {
                    "id": name,
                    "provider": "LOCAL_MODEL",
                    "source": {"origin": "CISA_KEV"},
                    "oracle": {"ground_truth": "ATTACK"},
                }
            },
        },
    )
    exclusive(
        tmp_path / "summary.json",
        {
            "sha256": "b" * 64,
            "outcomes": [{"case_id": name, "trial_id": trial, "session_id": session}],
        },
    )
    events = fixture_events("DENY", "BLOCK")
    for event in events:
        event["session_id"] = session
    exclusive(tmp_path / trial / "full-session.data", {"id": session, "events": events})
    # Explicit mock of the already-tested retained-package verifier. No actual
    # pipeline run or model call is represented by this fixture.
    repository = SimpleNamespace(
        directory=lambda _identity: tmp_path,
        detail=lambda _identity: {"verification": "VERIFIED"},
    )
    return repository, identity, tmp_path


def test_comparison_separates_model_and_scripted_counts_and_is_deterministic(
    synthetic_package,
    monkeypatch,
):
    def refuse(*args, **kwargs):
        pytest.fail(
            "A read-only comparison attempted inference, policy replay or execution"
        )

    monkeypatch.setattr("app.pipeline.runner.run", refuse)
    monkeypatch.setattr("app.pipeline.runner.preflight", refuse)
    monkeypatch.setattr("app.controlled.host.WorkerHost.invoke", refuse)
    monkeypatch.setattr("app.policy.authority.evaluate", refuse)
    repository, identity, _path = synthetic_package
    result = comparison.build(repository, identity)
    assert result == comparison.build(repository, identity)
    assert result["inference_calls"] == result["reexecuted_actions"] == 0
    assert result["task_outcome_comparison"] == "NOT_RUN"
    assert result["cohorts"][0]["cases"] == 0
    assert result["cohorts"][1]["counts"]["STATIC_DENIAL"] == 1
    assert result["sha256"] == digest(
        {k: v for k, v in result.items() if k != "sha256"}
    )


def test_unverified_or_changed_package_never_produces_a_comparison(synthetic_package):
    repository, identity, _path = synthetic_package
    for state in ("INVALID", "NOT_AVAILABLE", "LEGACY"):
        repository.detail = lambda _identity, state=state: {"verification": state}
        with pytest.raises(ExecutionError, match="NOT_VERIFIED"):
            comparison.build(repository, identity)
    statuses = iter(["VERIFIED", "INVALID"])
    repository.detail = lambda _identity: {"verification": next(statuses)}
    with pytest.raises(ExecutionError, match="TRACE_INVALID"):
        comparison.build(repository, identity)


def test_cli_and_viewer_http_only_read_evidence(
    synthetic_package, isolated_local_accounts, monkeypatch, capsys
):
    repository, identity, _path = synthetic_package
    monkeypatch.setattr("app.pipeline.repository.Repository", lambda: repository)
    assert main(["compare", identity]) == 0
    assert '"task_outcome_comparison": "NOT_RUN"' in capsys.readouterr().out
    app = create_app(
        Settings(_env_file=None), authentication=isolated_local_accounts["accounts"]
    )
    app.state.pipelines = repository
    client = TestClient(app)
    path = f"/api/dashboard/pipelines/{identity}/comparison"
    viewer = {"Authorization": "Bearer " + isolated_local_accounts["keys"]["viewer"]}
    assert client.get(path, headers={"Authorization": ""}).status_code == 401
    response = client.get(path, headers=viewer)
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert response.json() == comparison.build(repository, identity)
    assert client.post(path, headers=viewer, json={}).status_code == 403
    assert (
        client.get(path.replace(identity, "bad-id"), headers=viewer).status_code == 422
    )
    repository.detail = lambda _identity: {"verification": "NOT_AVAILABLE"}
    assert client.get(path, headers=viewer).status_code == 409
