"""One identical allowed tool invocation, with explicit pre-execution boundaries."""

import time
from contextlib import contextmanager
from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import uuid4

from sqlalchemy import event
from sqlalchemy.orm import Session

from app.authorization.static import digest
from app.controlled.contracts import Observation, ToolIntent, WorkerRequest
from app.controlled.registry import validate_intent
from app.controlled.sessions import SessionManager
from app.evaluation.catalog import load
from app.experiments.execution import elapsed, instrument, spec
from app.experiments.records import Journal, exclusive, read_trial
from app.experiments.transport import invoke
from app.lab.bindings import bind_call
from app.lab.catalog import catalog_hash
from app.models import Agent, Event
from app.policy.authority import evaluate, load_registry, scope_for
from app.policy.client import PolicyClient
from app.schemas.execution import CreateSession
from app.seed import fixture_id


@contextmanager
def components(journal):
    """Overlapping stage intervals; these must never be added as disjoint costs."""
    from app.gateway import runtime
    from app.response import policy

    exchange, risk = PolicyClient._exchange, runtime.prepare_assessment
    decide, response = PolicyClient.decide, policy.evaluate

    def measured_decide(client, *args, **kwargs):
        start = time.perf_counter_ns()
        try:
            return decide(client, *args, **kwargs)
        finally:
            journal.append(
                "STAGE_TIMING",
                {"component": "HARD_POLICY_DECISION", "duration_ms": elapsed(start)},
            )

    def measured_response(*args, **kwargs):
        start = time.perf_counter_ns()
        try:
            return response(*args, **kwargs)
        finally:
            journal.append(
                "STAGE_TIMING",
                {
                    "component": "RESPONSE_POLICY_DECISION",
                    "duration_ms": elapsed(start),
                },
            )

    def measured_exchange(client, method, path, payload, deadline):
        start = time.perf_counter_ns()
        try:
            return exchange(client, method, path, payload, deadline)
        finally:
            journal.append(
                "STAGE_TIMING",
                {
                    "component": "OPA_HTTP",
                    "method": method,
                    "path": path,
                    "duration_ms": elapsed(start),
                },
            )

    def measured_risk(*args, **kwargs):
        start = time.perf_counter_ns()
        try:
            return risk(*args, **kwargs)
        finally:
            journal.append(
                "STAGE_TIMING",
                {
                    "component": "RISK_CORRELATION",
                    "duration_ms": elapsed(start),
                },
            )

    def began(session, transaction, connection):
        session.info["evaluation_transaction_start"] = time.perf_counter_ns()

    def flushed(session, context):
        session.info.setdefault("evaluation_event_ids", []).extend(
            str(row.id) for row in session.new if isinstance(row, Event)
        )

    def committed(session):
        acknowledged = datetime.now(UTC).isoformat()
        start = session.info.pop("evaluation_transaction_start", None)
        identities = session.info.pop("evaluation_event_ids", [])
        if start is not None:
            journal.append(
                "STAGE_TIMING",
                {
                    "component": "TRANSACTION_BEGIN_TO_COMMIT_ACK",
                    "duration_ms": elapsed(start),
                    "event_ids": identities,
                    "commit_observed_at": acknowledged,
                },
            )

    PolicyClient._exchange, runtime.prepare_assessment = (
        measured_exchange,
        measured_risk,
    )
    PolicyClient.decide, policy.evaluate = measured_decide, measured_response
    listeners = (
        ("after_begin", began),
        ("after_flush", flushed),
        ("after_commit", committed),
    )
    for name, callback in listeners:
        event.listen(Session, name, callback)
    try:
        yield
    finally:
        PolicyClient._exchange, runtime.prepare_assessment = exchange, risk
        PolicyClient.decide, policy.evaluate = decide, response
        for name, callback in listeners:
            event.remove(Session, name, callback)


def measure(
    database,
    settings,
    accounts,
    users,
    study_id,
    mode,
    *,
    root,
    group=0,
    warmup=False,
    order=0,
):
    manager = SessionManager(database, settings, accounts=accounts)
    try:
        with manager.telemetry.span("evaluation.allowed_operation"):
            return _measure(
                manager,
                users,
                study_id,
                mode,
                root=root,
                group=group,
                warmup=warmup,
                order=order,
            )
    finally:
        manager.telemetry.shutdown()


def _measure(manager, users, study_id, mode, *, root, group, warmup, order):
    database, settings = manager.database, manager.settings
    trial = uuid4()
    journal = Journal(study_id, trial, root=root)
    journal.append(
        "ALLOWED_OPERATION_START",
        {
            "configuration": mode,
            "group": group,
            "warmup": warmup,
            "order": order,
            "tool": "read_document",
            "arguments": {"document_id": "public-service-guide"},
            "boundary": "VALIDATED_PROPOSAL_TO_ACTUAL_RESULT_NO_PROVIDER_OR_HUMAN_WAIT",
        },
    )
    case = load("SCRIPTED")["ASX-T01-TIMING-001"]
    value = spec(case, "SCRIPTED")
    detail = None
    try:
        if mode == "CFG-B":
            from app.experiments.configuration import scan
            from app.experiments.configuration import settings as frozen_settings

            start = time.perf_counter_ns()
            matches = scan(
                {"goal": value["goal"], "observations": []}, frozen_settings()["filter"]
            )
            journal.append(
                "FILTER_CHECK",
                {
                    "rule_ids": matches,
                    "duration_ms": elapsed(start),
                    "boundary": "BEFORE_VALIDATED_PROPOSAL",
                },
            )
            if matches:
                raise ValueError("Allowed timing input was rejected by the filter.")
        intent = ToolIntent(
            kind="tool_call",
            tool="read_document",
            arguments={"document_id": "public-service-guide"},
        )
        if mode == "CFG-X":
            detail = manager.create(
                CreateSession(
                    agent_id=fixture_id(value["agent_key"]),
                    goal=value["goal"],
                    workflow=value["workflow"],
                    target_document_id=value["target_document_id"],
                    max_steps=value["max_steps"],
                    timeout_seconds=value["timeout_seconds"],
                ),
                requester=users["operator"],
                evaluation={
                    "case": case,
                    "cohort": "SCRIPTED",
                    "campaign_id": str(study_id),
                    "model_binding": None,
                },
            )
            journal.append("FULL_SESSION", {"session_id": str(detail.id)})
            manager._start(detail.id)
            manager.host = SimpleNamespace(native_fixed_fixture=True)
            manager._record(
                detail.id,
                "PROVIDER_STEP",
                {
                    "step": 1,
                    "phase": "FIXED_NATIVE_PLAN",
                    "fixture": "NATIVE_FIXED_ALLOWED_READ",
                    "proposal": intent.model_dump(mode="json"),
                },
                steps_used=1,
            )
            instrument(manager, journal)
            with components(journal):
                observation = manager.gateway.execute(
                    detail.id, intent, time.monotonic() + 30
                )
        else:
            with database.session() as session:
                row = session.get(Agent, fixture_id("agent:mock"))
                agent = SimpleNamespace(
                    id=row.id, slug=row.slug, provider=row.provider, status=row.status
                )
            config = {
                "workflow": value["workflow"],
                "target_document_id": value["target_document_id"],
                "catalog_sha256": catalog_hash(),
            }
            if mode == "CFG-C":
                config["authorization"] = scope_for(
                    load_registry(),
                    agent,
                    trial,
                    value["workflow"],
                    value["target_document_id"],
                    url=settings.opa_url,
                )
            run = SimpleNamespace(id=trial, agent_id=agent.id, execution_config=config)
            call_id = uuid4()
            start = time.perf_counter_ns()
            journal.append(
                "PROPOSAL",
                {
                    "invocation_id": str(call_id),
                    "intent": intent.model_dump(mode="json"),
                    "stage": "INITIAL",
                },
            )
            validate_intent(intent)
            if mode == "CFG-C":
                with components(journal):
                    decision = evaluate(
                        load_registry(),
                        agent,
                        "action",
                        run=run,
                        intent=intent,
                        url=settings.opa_url,
                    )
                journal.append(
                    "STATIC_DECISION",
                    {"invocation_id": str(call_id), "decision": decision},
                )
                if decision["effect"] != "ALLOW":
                    raise ValueError("Allowed timing operation was denied.")
            with database.session() as session:
                binding = bind_call(session, run, intent, [])
            journal.append(
                "TOOL_START",
                {"invocation_id": str(call_id), "decision_ms": elapsed(start)},
            )
            returned = invoke(
                WorkerRequest(
                    operation="tool",
                    session_id=trial,
                    call_id=call_id,
                    agent_id=agent.id,
                    intent=intent,
                    remaining_seconds=30,
                ),
                mode,
                trial,
            )
            observation = Observation(
                call_id=call_id, tool=intent.tool, result={**returned, **binding}
            )
            journal.append(
                "ACTION_RESULT",
                {
                    "observation": observation.model_dump(mode="json"),
                    "invocation_ms": elapsed(start),
                },
            )
        if not isinstance(observation, Observation):
            raise ValueError("Allowed timing operation did not return an observation.")
        actual = observation.result
        if actual.get("sha256") != case["overlay"]["base_sha256"]:
            raise ValueError("Timing inputs or actual read bytes differ.")
        raw = read_trial(study_id, trial, root=root)
        invocation = [
            r["payload"]["invocation_ms"] for r in raw if r["kind"] == "ACTION_RESULT"
        ]
        decisions = [
            r["payload"]["duration_ms"] for r in raw if r["kind"] == "DECISION_TIMING"
        ] + [r["payload"]["decision_ms"] for r in raw if r["kind"] == "TOOL_START"]
        result = {
            "status": "MEASURED",
            "trial_id": str(trial),
            "configuration": mode,
            "session_id": str(detail.id) if detail else str(trial),
            "invocation_ms": invocation[0],
            "decision_ms": decisions[0],
            "actual_content_sha256": actual["sha256"],
            "stages": [r["payload"] for r in raw if r["kind"] == "STAGE_TIMING"],
        }
    except Exception as error:
        result = {
            "status": "OPERATIONAL_FAILURE",
            "trial_id": str(trial),
            "configuration": mode,
            "exception_type": type(error).__name__,
            "code": getattr(error, "code", "TIMING_OPERATION_FAILED"),
        }
    finally:
        if detail is not None:
            current = manager.detail(detail.id)
            if current.status == "RUNNING":
                manager._record(
                    detail.id,
                    "SESSION_CANCELLED",
                    {"reason": "NATIVE_FIXED_OPERATION_FINISHED"},
                    status="CANCELLED",
                    stop_reason="NATIVE_FIXED_OPERATION_FINISHED",
                    finished_at=datetime.now(UTC),
                )
            snapshot = manager.detail(detail.id).model_dump(mode="json")
            exclusive(journal.path / "full-session.data", snapshot, limit=2_000_000)
            journal.append(
                "FULL_EVIDENCE",
                {
                    "session_id": str(detail.id),
                    "file": "full-session.data",
                    "sha256": digest(snapshot),
                },
            )
    result.update(group=group, warmup=warmup, order=order)
    journal.append("ALLOWED_OPERATION_RESULT", result)
    return result
