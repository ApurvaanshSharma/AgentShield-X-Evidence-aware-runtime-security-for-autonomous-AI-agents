"""Adversarial checks of the execution boundary against real isolated
PostgreSQL, OPA and the worker: approval replay and transplant, state changed
between approval and execution, and interrupted dispatch.

The module name starts with ``test_response`` so the shared conftest does not
auto-approve pending actions; these tests need approvals to stay pending."""

import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from threading import Event as ThreadEvent
from uuid import uuid4

import pytest
from sqlalchemy import delete
from sqlalchemy.orm import Session
from test_response_execution import (
    create,
    response_manager,  # noqa: F401
)
from test_response_security import pending, review

from app.authorization.bootstrap import bootstrap
from app.controlled.contracts import ExecutionError, ToolIntent
from app.controlled.sessions import SessionError, SessionManager
from app.core.config import Settings
from app.core.database import Database, DatabaseUnavailable
from app.events.observations import observation_path
from app.gateway.dispatch import consume_dispatch
from app.models import AgentSession, ApprovalRequest, SessionControl
from app.response import state

pytestmark = [pytest.mark.database, pytest.mark.opa]


def started(detail, call_id=None):
    return [
        e
        for e in detail.events
        if e.event_type == "TOOL_EXECUTION_STARTED"
        and (call_id is None or str(e.invocation_id) == str(call_id))
    ]


def assert_never_dispatched(manager, run_id, value):
    detail = manager.detail(run_id)
    assert not started(detail, value["invocation_id"]), "approved action ran"
    return detail


def approved(manager, users):
    run, value = pending(manager, users)
    review(manager, run, value, users["reviewer"])
    return run, value


# --- A. Approval replay and transplant ---------------------------------------


def test_approval_from_one_session_cannot_resume_another(
    manager, isolated_local_accounts
):
    users = isolated_local_accounts["principals"]
    first, first_value = approved(manager, users)
    second, second_value = pending(manager, users)
    with pytest.raises(SessionError) as error:
        manager.resume(
            second.id, first.pending_approval_id, requester=users["operator"]
        )
    assert error.value.code == "APPROVAL_SESSION_MISMATCH"
    assert manager.detail(second.id).status == "WAITING_APPROVAL"
    assert_never_dispatched(manager, first.id, first_value)
    assert_never_dispatched(manager, second.id, second_value)


def running(manager, run_id):
    """Simulate a caller that reaches the gateway directly with RUNNING state."""
    with manager.database.session() as session, session.begin():
        current = session.get(AgentSession, run_id, with_for_update=True)
        current.status = "RUNNING"
        state.read(session, current, lock=True).segment_started_at = state.now()


@pytest.mark.parametrize("attack", ["other_call", "changed_action"])
def test_gateway_refuses_an_approval_bound_to_a_different_action(
    manager, isolated_local_accounts, attack
):
    users = isolated_local_accounts["principals"]
    run, value = approved(manager, users)
    running(manager, run.id)
    proposal = ToolIntent.model_validate(value["canonical_proposal"])
    call_id = value["invocation_id"]
    if attack == "other_call":
        call_id = uuid4()
    else:
        arguments = dict(proposal.arguments)
        arguments["record_id"] = (
            "CUST-0002" if arguments["record_id"] != "CUST-0002" else "CUST-0003"
        )
        proposal = proposal.model_copy(update={"arguments": arguments})
    trace = manager.detail(run.id)
    with (
        manager.telemetry.span(
            "session.resume", parent=(trace.trace_id, trace.events[0].span_id)
        ),
        pytest.raises(ExecutionError) as error,
    ):
        manager.gateway.resume(
            run.id,
            proposal,
            time.monotonic() + 20,
            call_id,
            run.pending_approval_id,
        )
    assert error.value.code == "APPROVAL_BINDING_CHANGED"
    detail = assert_never_dispatched(manager, run.id, value)
    assert not started(detail, call_id)
    # The refused attempt rolled back; it did not spend the approval.
    assert (
        manager.responses.approvals.detail(run.pending_approval_id, users["reviewer"])[
            "stored_state"
        ]
        == "APPROVED"
    )


def test_concurrent_resumes_of_one_approval_dispatch_exactly_once(
    engine, isolated_local_accounts
):
    with Session(engine) as session, session.begin():
        bootstrap(session)
    manager = SessionManager(
        Database(engine=engine),
        Settings(_env_file=None),
        accounts=isolated_local_accounts["accounts"],
    )
    users = isolated_local_accounts["principals"]
    run, value = approved(manager, users)
    entered, release = ThreadEvent(), ThreadEvent()
    real = manager.gateway.host

    class Host:
        def invoke_admitted(self, handle):
            if str(handle.request.call_id) == value["invocation_id"]:
                entered.set()
                assert release.wait(10)
            return real.invoke_admitted(handle)

        def __getattr__(self, name):
            return getattr(real, name)

    manager.gateway.host = Host()
    try:
        with ThreadPoolExecutor(max_workers=1) as pool:
            first = pool.submit(
                manager.resume,
                run.id,
                run.pending_approval_id,
                requester=users["operator"],
            )
            assert entered.wait(20)
            try:
                with pytest.raises(SessionError):
                    manager.resume(
                        run.id, run.pending_approval_id, requester=users["operator"]
                    )
            finally:
                release.set()
            result = first.result(timeout=60)
        assert len(started(result, value["invocation_id"])) == 1
        with pytest.raises(SessionError):
            manager.resume(run.id, run.pending_approval_id, requester=users["operator"])
        assert len(started(manager.detail(run.id), value["invocation_id"])) == 1
    finally:
        cleanup(engine, run.id)


def cleanup(engine, identity):
    from app.models import (
        ApprovalReview,
        CapabilityChange,
        Event,
        GraphJob,
        ResponseDecisionRecord,
        RiskAssessmentRecord,
        SecurityIncident,
    )

    with Session(engine) as session, session.begin():
        for model in (
            ApprovalReview,
            ApprovalRequest,
            CapabilityChange,
            ResponseDecisionRecord,
            SecurityIncident,
            GraphJob,
            Event,
            RiskAssessmentRecord,
        ):
            session.execute(delete(model).where(model.session_id == identity))
        session.execute(delete(SessionControl).where(SessionControl.id == identity))
        session.execute(delete(AgentSession).where(AgentSession.id == identity))


def test_approval_that_expires_after_review_is_not_executed(
    manager, isolated_local_accounts, monkeypatch
):
    users = isolated_local_accounts["principals"]
    run, value = approved(manager, users)
    clock = datetime.fromisoformat(value["expires_at"]) + timedelta(seconds=1)
    monkeypatch.setattr(state, "now", lambda: clock)
    with pytest.raises(SessionError) as error:
        manager.resume(run.id, run.pending_approval_id, requester=users["operator"])
    assert error.value.code == "APPROVAL_EXPIRED"
    detail = assert_never_dispatched(manager, run.id, value)
    assert detail.status == "FAILED" and detail.stop_reason == "APPROVAL_EXPIRED"


# --- B. State changed between approval and execution -------------------------


def policy_changed(monkeypatch):
    import app.gateway.runtime as runtime

    original = runtime.evaluate

    def changed(*args, **kwargs):
        decision = original(*args, **kwargs)
        return {**decision, "source_sha256": "0" * 64}

    monkeypatch.setattr(runtime, "evaluate", changed)


def response_policy_changed(monkeypatch):
    import app.response.approvals as approvals

    original = approvals.policy_binding
    monkeypatch.setattr(
        approvals, "policy_binding", lambda: {**original(), "changed": True}
    )


def risk_configuration_changed(monkeypatch):
    monkeypatch.setenv("SOURCE_RISK_WEIGHT", "0")
    monkeypatch.setenv("RESOURCE_RISK_WEIGHT", "100")


def catalog_changed(monkeypatch):
    monkeypatch.setattr("app.lab.bindings.catalog_hash", lambda: "0" * 64)


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        (policy_changed, "APPROVAL_BINDING_CHANGED"),
        (response_policy_changed, "APPROVAL_BINDING_CHANGED"),
        (risk_configuration_changed, "RISK_CONTEXT_CHANGED"),
        (catalog_changed, "RESOURCE_CATALOG_CHANGED"),
    ],
    ids=["hard_policy", "response_policy", "risk_configuration", "lab_catalog"],
)
def test_configuration_changed_after_approval_stops_the_action(
    manager, isolated_local_accounts, monkeypatch, change, reason
):
    users = isolated_local_accounts["principals"]
    run, value = approved(manager, users)
    change(monkeypatch)
    result = manager.resume(
        run.id, run.pending_approval_id, requester=users["operator"]
    )
    assert result.status == "FAILED"
    assert result.stop_reason == reason
    assert_never_dispatched(manager, run.id, value)
    with pytest.raises(SessionError):
        manager.resume(run.id, run.pending_approval_id, requester=users["operator"])


def test_tampered_source_observation_after_approval_stops_the_action(
    manager, isolated_local_accounts
):
    users = isolated_local_accounts["principals"]
    run, value = approved(manager, users)
    earlier = next(
        e for e in manager.detail(run.id).events if e.event_type == "TOOL_SUCCEEDED"
    )
    path = observation_path(run.id, earlier.invocation_id)
    original = path.read_bytes()
    tampered = original.replace(b'"', b"'", 1)
    assert tampered != original and len(tampered) == len(original)
    path.write_bytes(tampered)
    try:
        result = manager.resume(
            run.id, run.pending_approval_id, requester=users["operator"]
        )
    finally:
        path.write_bytes(original)
    assert result.status == "FAILED"
    assert result.stop_reason == "OBSERVATION_UNAVAILABLE"
    assert_never_dispatched(manager, run.id, value)


def test_cancelled_waiting_session_cannot_be_approved_or_resumed(
    manager, isolated_local_accounts
):
    users = isolated_local_accounts["principals"]
    run, value = pending(manager, users)
    assert manager.cancel(run.id).status == "CANCELLED"
    with pytest.raises(SessionError):
        review(manager, run, value, users["reviewer"])
    with pytest.raises(SessionError):
        manager.resume(run.id, run.pending_approval_id, requester=users["operator"])
    assert manager.responses.approvals.detail(
        run.pending_approval_id, users["reviewer"]
    )["stored_state"] not in {"PENDING", "APPROVED", "CONSUMED"}
    assert_never_dispatched(manager, run.id, value)


def test_the_requester_cannot_approve_their_own_request(
    manager, isolated_local_accounts
):
    # An insider who started the task may not approve its sensitive action;
    # the server refuses even though the dashboard already hides the button.
    users = isolated_local_accounts["principals"]
    run, value = pending(manager, users)
    with pytest.raises(SessionError) as error:
        review(manager, run, value, users["operator"])
    assert error.value.code == "APPROVAL_SELF_REVIEW_DENIED"
    assert error.value.status == 403
    assert (
        manager.responses.approvals.detail(run.pending_approval_id, users["reviewer"])[
            "stored_state"
        ]
        == "PENDING"
    )
    assert manager.detail(run.id).status == "WAITING_APPROVAL"
    assert_never_dispatched(manager, run.id, value)


# --- C. Interrupted dispatch -------------------------------------------------


def test_timed_out_worker_is_unknown_and_its_permit_cannot_be_reused(
    manager, isolated_local_accounts
):
    handles = []

    class Host:
        def invoke_admitted(self, handle):
            handles.append(handle)
            consume_dispatch(handle)  # the worker received the permit
            raise ExecutionError("DEADLINE_EXCEEDED")

    manager.gateway.host = Host()
    principal = isolated_local_accounts["principals"]["operator"]
    result = manager.run(create(manager, principal).id)
    assert result.status == "FAILED" and len(handles) == 1
    failed = next(e for e in result.events if e.event_type == "TOOL_FAILED")
    assert failed.payload["outcome"] == "UNKNOWN"
    assert len(started(result)) == 1
    with pytest.raises(ExecutionError, match="GATEWAY_PERMIT_REPLAYED"):
        consume_dispatch(handles[0])


def test_database_loss_after_the_tool_ran_is_never_retried(
    manager, isolated_local_accounts, monkeypatch, session
):
    principal = isolated_local_accounts["principals"]["operator"]
    created = create(manager, principal)
    real, calls = manager.gateway.host, []

    class Host:
        def invoke_admitted(self, handle):
            calls.append(handle.request.call_id)
            return real.invoke_admitted(handle)

    manager.gateway.host = Host()
    record, lost = manager._record, []

    def outage(identity, event_type, payload, **changes):
        if event_type == "TOOL_SUCCEEDED" and not lost:
            lost.append(payload["call_id"])
            raise DatabaseUnavailable()
        return record(identity, event_type, payload, **changes)

    monkeypatch.setattr(manager, "_record", outage)
    with pytest.raises(DatabaseUnavailable):
        manager.run(created.id)
    assert len(calls) == 1 and str(calls[0]) == lost[0]
    detail = manager.detail(created.id)
    assert detail.status == "RUNNING"
    assert len(started(detail, lost[0])) == 1
    assert not any(
        e.event_type in {"TOOL_SUCCEEDED", "TOOL_FAILED"}
        and str(e.invocation_id) == lost[0]
        for e in detail.events
    )
    with pytest.raises(SessionError):
        manager.run(created.id)
    run = session.get(AgentSession, created.id)
    run.started_at = datetime.now(UTC) - timedelta(seconds=100)
    session.get(SessionControl, run.id).segment_started_at = run.started_at
    session.commit()
    recovered = manager.recover(created.id)
    assert recovered.status == "FAILED" and recovered.stop_reason == "RUN_INTERRUPTED"
    failure = next(e for e in recovered.events if e.event_type == "SESSION_FAILED")
    assert failure.payload["pending_tool_outcome"] == "UNKNOWN"
    assert failure.payload["automatically_retried"] is False
    assert len(calls) == 1
    assert len(started(recovered, lost[0])) == 1


def recovered_before(manager, monkeypatch, identity, stage):
    """An operator recovers the session (it looks stuck) while the gateway is
    handling a call: before admission (``_prepare``) or after admission but
    before the dispatch start is recorded (``_start_dispatch``)."""
    original, calls = getattr(manager.gateway, stage), []

    class Host:
        def invoke_admitted(self, handle):
            calls.append(handle)
            raise AssertionError("worker must not be reached")

    def recover_then_continue(*args, **kwargs):
        with manager.database.session() as session, session.begin():
            current = session.get(AgentSession, identity, with_for_update=True)
            current.started_at = datetime.now(UTC) - timedelta(seconds=100)
            session.get(
                SessionControl, identity
            ).segment_started_at = current.started_at
        manager.recover(identity)
        return original(*args, **kwargs)

    manager.gateway.host = Host()
    monkeypatch.setattr(manager.gateway, stage, recover_then_continue)
    return calls


@pytest.mark.parametrize(
    ("stage", "event_type"),
    [("_start_dispatch", "TOOL_FAILED"), ("_prepare", "GATEWAY_REJECTED")],
    ids=["before_dispatch_start", "before_admission"],
)
def test_refusal_after_concurrent_recovery_is_recorded_as_not_executed(
    manager, isolated_local_accounts, monkeypatch, stage, event_type
):
    """BND-1 regression: the refusal is recorded precisely, after recovery's own
    conservative UNKNOWN record, and run() returns the ended session cleanly."""
    principal = isolated_local_accounts["principals"]["operator"]
    identity = create(manager, principal).id
    calls = recovered_before(manager, monkeypatch, identity, stage)
    detail = manager.run(identity)
    assert not calls and not started(detail)
    assert detail.status == "FAILED" and detail.stop_reason == "RUN_INTERRUPTED"
    events = [e.event_type for e in detail.events]
    failure = events.index("SESSION_FAILED")
    refusal = next(e for e in detail.events[failure:] if e.event_type == event_type)
    assert refusal.payload["outcome"] == "NOT_EXECUTED"
    assert refusal.payload["reason"] == "GATEWAY_SESSION_NOT_RUNNING"
    # Recovery's own record is kept, not rewritten.
    assert detail.events[failure].payload["pending_tool_outcome"] == "UNKNOWN"
    assert events.count("SESSION_FAILED") == 1


@pytest.mark.parametrize(
    ("event_type", "payload"),
    [
        ("TOOL_FAILED", {"outcome": "UNKNOWN"}),
        ("TOOL_SUCCEEDED", {"outcome": "NOT_EXECUTED"}),
        ("SESSION_FAILED", {"outcome": "NOT_EXECUTED"}),
        ("GATEWAY_REJECTED", {}),
    ],
)
def test_only_pre_dispatch_refusals_bypass_the_running_check(
    manager, event_type, payload
):
    with pytest.raises(ValueError):
        manager._record_refusal(uuid4(), event_type, payload)
