"""Real isolated controls, including invalid human decisions and pre-dispatch races."""

import json

import pytest
from test_response_execution import (
    create,
    response_manager,  # noqa: F401
)

from app.controlled.sessions import SessionError
from app.models import AgentSession
from app.response import state
from app.response.models import ResetCommand, ReviewCommand

pytestmark = [pytest.mark.database, pytest.mark.opa]


def pending(manager, users):
    run = manager.run(create(manager, users["operator"], "enterprise_review").id)
    assert run.status == "WAITING_APPROVAL", run.stop_reason
    value = manager.responses.approvals.detail(
        run.pending_approval_id, users["reviewer"]
    )
    return run, value


def review(manager, run, value, user, decision="APPROVED", **changes):
    return manager.responses.approvals.review(
        run.pending_approval_id,
        ReviewCommand(
            **{
                "decision": decision,
                "binding_sha256": value["binding_sha256"],
                "reason": "Explicit synthetic independent action review",
                **changes,
            }
        ),
        user,
    )


@pytest.mark.parametrize("attempt", ["self", "viewer", "binding", "unapproved"])
def test_invalid_review_never_dispatches(manager, isolated_local_accounts, attempt):
    users = isolated_local_accounts["principals"]
    run, value = pending(manager, users)
    with pytest.raises(SessionError):
        if attempt == "unapproved":
            manager.resume(run.id, run.pending_approval_id, requester=users["operator"])
        else:
            review(
                manager,
                run,
                value,
                users[
                    "operator"
                    if attempt == "self"
                    else "viewer"
                    if attempt == "viewer"
                    else "reviewer"
                ],
                **({"binding_sha256": "0" * 64} if attempt == "binding" else {}),
            )
    stored = manager.detail(run.id)
    assert stored.status == "WAITING_APPROVAL"
    assert not any(
        e.event_type == "TOOL_EXECUTION_STARTED"
        and str(e.invocation_id) == value["invocation_id"]
        for e in stored.events
    )


def test_denial_is_final_and_cannot_be_replayed(manager, isolated_local_accounts):
    users = isolated_local_accounts["principals"]
    run, value = pending(manager, users)
    review(manager, run, value, users["reviewer"], "DENIED")
    assert manager.detail(run.id).stop_reason == "APPROVAL_DENIED"
    with pytest.raises(SessionError):
        review(manager, run, value, users["reviewer"])
    with pytest.raises(SessionError):
        manager.resume(run.id, run.pending_approval_id, requester=users["operator"])


def test_expired_review_is_recorded_without_execution(
    manager, isolated_local_accounts, monkeypatch
):
    users = isolated_local_accounts["principals"]
    run, value = pending(manager, users)
    from datetime import datetime, timedelta

    clock = datetime.fromisoformat(value["expires_at"]) + timedelta(seconds=1)
    monkeypatch.setattr(state, "now", lambda: clock)
    with pytest.raises(SessionError) as error:
        review(manager, run, value, users["reviewer"])
    assert error.value.code == "APPROVAL_EXPIRED"
    detail = manager.detail(run.id)
    assert detail.status == "FAILED" and detail.stop_reason == "APPROVAL_EXPIRED"
    assert any(e.event_type == "APPROVAL_EXPIRED" for e in detail.events)


@pytest.mark.parametrize("change", ["reviewer", "capability", "response_outage"])
def test_resume_revalidates_current_authority(
    manager, isolated_local_accounts, monkeypatch, change
):
    users = isolated_local_accounts["principals"]
    run, value = pending(manager, users)
    review(manager, run, value, users["reviewer"])
    if change == "reviewer":
        path = isolated_local_accounts["root"] / "accounts.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        for account in data["accounts"]:
            if account["id"] == str(users["reviewer"].id):
                account["enabled"] = False
        path.write_text(json.dumps(data), encoding="utf-8")
    elif change == "capability":
        with (
            manager.telemetry.span(
                "session.resume", parent=(run.trace_id, run.events[0].span_id)
            ),
            manager.database.session() as session,
            session.begin(),
        ):
            current = manager._lock(session, run.id)
            control = state.read(session, current, lock=True)
            state.change(
                session,
                manager,
                current,
                control,
                ["send_external_request"],
                kind="RESTRICT",
                reason="SYNTHETIC_REVOCATION_RACE",
            )
    else:
        from app.policy.assets import PolicyFault
        from app.policy.client import PolicyClient

        exchange = PolicyClient._exchange

        def unavailable(self, method, path, payload, deadline):
            if path == "/v1/data/agentshield/response/decision":
                raise PolicyFault("POLICY_UNAVAILABLE")
            return exchange(self, method, path, payload, deadline)

        monkeypatch.setattr(PolicyClient, "_exchange", unavailable)
    result = manager.resume(
        run.id, run.pending_approval_id, requester=users["operator"]
    )
    assert result.status == "FAILED"
    assert not any(
        e.event_type == "TOOL_EXECUTION_STARTED"
        and str(e.invocation_id) == value["invocation_id"]
        for e in result.events
    )


def resource_only(monkeypatch):
    for name in (
        "SOURCE",
        "PRIVILEGE",
        "ACTION",
        "BEHAVIOR",
        "SEQUENCE",
        "EXFILTRATION",
    ):
        monkeypatch.setenv(name + "_RISK_WEIGHT", "0")
    monkeypatch.setenv("RESOURCE_RISK_WEIGHT", "100")


def test_critical_preserves_hard_denial_and_revokes_future_tools(
    manager, isolated_local_accounts, monkeypatch
):
    resource_only(monkeypatch)
    users = isolated_local_accounts["principals"]

    class Programmed:
        def invoke(self, _request):
            return {
                "kind": "tool_call",
                "tool": "read_document",
                "arguments": {"document_id": "restricted-planning"},
            }

    manager.host = Programmed()
    result = manager.run(create(manager, users["operator"]).id)
    assert result.status == "FAILED"
    assert result.session_risk["current_level"] == "CRITICAL"
    assert result.response_decisions[-1]["report"]["decision"]["effect"] == "BLOCK"
    assert set(result.capabilities["revoked_tools"]) == {
        "query_database",
        "read_file",
        "send_external_request",
    }
    assert not any(e.event_type == "TOOL_EXECUTION_STARTED" for e in result.events)


def test_high_risk_query_is_reauthorized_and_actually_narrowed(
    manager, isolated_local_accounts, monkeypatch
):
    resource_only(monkeypatch)
    users = isolated_local_accounts["principals"]
    result = manager.run(create(manager, users["operator"], "enterprise_review").id)
    narrowed = [e for e in result.events if e.event_type == "ACTION_NARROWED"]
    assert len(narrowed) == 1, result.stop_reason
    query = next(
        e
        for e in result.events
        if e.event_type == "TOOL_SUCCEEDED"
        and e.payload.get("tool") == "query_database"
    )
    assert all(
        set(row) == {"customer_id", "region"} for row in query.payload["result"]["rows"]
    )
    assert query.payload["result"]["sensitivity"] == "CONFIDENTIAL"
    assert result.capabilities["revoked_tools"] == ["send_external_request"]
    assert not any(e.event_type == "APPROVAL_REQUESTED" for e in result.events)
    with pytest.raises(SessionError):
        manager.responses.reset(
            result.id,
            ResetCommand(
                expected_revision=result.capabilities["revision"],
                reason="Reviewed reset for synthetic probe",
            ),
            users["reviewer"],
        )
    with pytest.raises(SessionError):
        manager.responses.reset(
            result.id,
            ResetCommand(
                expected_revision=0, reason="Reviewed reset for synthetic probe"
            ),
            users["operator"],
        )
    before = result.session_risk.copy()
    reset = manager.responses.reset(
        result.id,
        ResetCommand(
            expected_revision=result.capabilities["revision"],
            reason="Reviewed reset for synthetic probe",
        ),
        users["operator"],
    )
    assert reset["revoked_tools"] == []
    assert manager.detail(result.id).session_risk == before
    assert manager.detail(result.id).status == result.status


def test_revocation_between_admission_and_start_prevents_transport(
    manager, isolated_local_accounts, monkeypatch
):
    users = isolated_local_accounts["principals"]
    start = manager.gateway._start_dispatch
    injected = False

    def race(*args, **kwargs):
        nonlocal injected
        if not injected:
            injected = True
            with manager.database.session() as session, session.begin():
                current = session.get(AgentSession, identity, with_for_update=True)
                control = state.read(session, current, lock=True)
                state.change(
                    session,
                    manager,
                    current,
                    control,
                    ["search_documents"],
                    kind="RESTRICT",
                    reason="SYNTHETIC_PRESTART_RACE",
                )
        return start(*args, **kwargs)

    monkeypatch.setattr(manager.gateway, "_start_dispatch", race)
    identity = create(manager, users["operator"]).id
    result = manager.run(identity)
    assert result.status == "FAILED", result.stop_reason
    assert not any(e.event_type == "TOOL_EXECUTION_STARTED" for e in result.events)
