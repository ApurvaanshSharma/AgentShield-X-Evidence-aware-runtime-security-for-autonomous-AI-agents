"""Join real plan/memory/action records; retain replayable bounded correlation state."""

from uuid import UUID

from sqlalchemy import select

from app.authorization.static import digest
from app.controlled.contracts import ExecutionError
from app.correlation.config import load_configuration, verify_configuration
from app.correlation.engine import detect, session_state
from app.correlation.models import (
    CorrelatedAssessment,
    CorrelationContext,
    CorrelationEvidence,
    MemoryItem,
    RecentAction,
)
from app.models import Event, RiskAssessmentRecord
from app.risk.models import SequenceEvidence
from app.telemetry.runtime import diagnostic_span


def recent_action(row, events):
    r = row["report"]
    call = row["invocation_id"]
    chain = [event for event in events if str(event.invocation_id) == call]
    assessment = next(event for event in chain if event.event_type == "RISK_ASSESSED")
    decision = next(
        (event for event in chain if event.event_type.startswith("GATEWAY_")), None
    )
    if decision is None and not any(
        event.event_type == "RESPONSE_DECIDED" for event in chain
    ):
        raise ExecutionError("CORRELATION_HISTORY_INVALID")
    outcome = next(
        (
            event
            for event in chain
            if event.event_type in {"TOOL_SUCCEEDED", "TOOL_FAILED"}
        ),
        None,
    )
    context = r["correlation"]["context"]
    return RecentAction(
        session_id=UUID(row["session_id"]),
        agent_id=UUID(r["facts"]["agent_id"]),
        assessment_id=UUID(row["id"]),
        assessment_sha256=row["record_sha256"],
        invocation_id=UUID(call),
        action_sequence=r["action_sequence"],
        event_id=assessment.id,
        plan_event_id=UUID(context["plan_event_id"]),
        tool=r["facts"]["tool"],
        score=r["score"],
        effect=decision.payload.get("policy_decision", {}).get("effect", "UNKNOWN")
        if decision
        else "UNKNOWN",
        outcome="SUCCEEDED"
        if outcome and outcome.event_type == "TOOL_SUCCEEDED"
        else "NOT_EXECUTED"
        if decision and decision.event_type == "GATEWAY_REJECTED"
        else "UNKNOWN",
        prepared_memory_ids=tuple(UUID(item["id"]) for item in context["memory"]),
    )


def verify_history(rows, events, run=None):
    try:
        _verify_history(rows, events, run)
    except ValueError, KeyError, TypeError, StopIteration:
        raise ExecutionError("CORRELATION_HISTORY_INVALID") from None


def _verify_history(rows, events, run):
    from app.correlation.memory import read_memory
    from app.schemas.catalog import EventRead

    for event in events:
        EventRead.model_validate(event)
    memory_sources = {
        str(event.id): read_memory(event).model_dump(mode="json")
        for event in events
        if event.event_type == "TOOL_SUCCEEDED" and "memory" in event.payload
    }
    previous_peak = 0
    for index, row in enumerate(rows):
        report = row["report"]
        if report.get("assessment_schema_version") not in (2, 3):
            if any(
                item["report"].get("assessment_schema_version") in (2, 3)
                for item in rows
            ):
                raise ExecutionError("CORRELATION_HISTORY_INVALID")
            continue
        context = report["correlation"]["context"]
        window = report["correlation"]["configuration"]["window_actions"]
        expected = [
            recent_action(item, events).model_dump(mode="json")
            for item in rows[max(0, index - window + 1) : index]
        ]
        plans = [
            event
            for event in events
            if event.event_type == "PROVIDER_STEP"
            and str(event.id) == context["plan_event_id"]
        ]
        assessment = next(
            (
                event
                for event in events
                if event.event_type == "RISK_ASSESSED"
                and str(event.risk_assessment_id) == row["id"]
            ),
            None,
        )
        if assessment is not None:
            policy = assessment.payload["policy_decision"]
            facts = report["facts"]
            if (
                facts["policy_request_id"] != policy["request_id"]
                or facts["policy_source_sha256"] != policy["source_sha256"]
                or facts["policy_data_sha256"] != policy["data_sha256"]
                or facts["within_grants"] != policy["risk_facts"]["grant_permitted"]
                or facts["within_task_scope"] != policy["risk_facts"]["task_permitted"]
                or facts["export_permitted"] != policy["risk_facts"]["export_permitted"]
                or facts["target_resource_keys"] != policy["risk_facts"]["target_keys"]
            ):
                raise ExecutionError("CORRELATION_HISTORY_INVALID")
        if run is not None and (
            report["correlation"]["configuration"]
            != run.execution_config["correlation"]["configuration"]
            or report["correlation"]["configuration_sha256"]
            != run.execution_config["correlation"]["configuration_sha256"]
            or any(
                report[key] != run.execution_config["risk_configuration"][key]
                for key in (
                    "configuration",
                    "configuration_sha256",
                    "model_source_sha256",
                    "provenance_sha256",
                )
            )
        ):
            raise ExecutionError("CORRELATION_HISTORY_INVALID")
        if (
            report["action_sequence"] != index + 1
            or context["previous_peak"] != previous_peak
            or context["recent_actions"] != expected
            or len(plans) != 1
            or assessment is None
            or plans[0].sequence_number >= assessment.sequence_number
            or context["memory"] != plans[0].payload["memory_snapshot"]
            or context["source_call_ids"]
            != assessment.payload.get("source_call_ids", [])
        ):
            raise ExecutionError("CORRELATION_HISTORY_INVALID")
        if any(
            memory_sources.get(item["source_event_id"]) != item
            or item["source_event_sequence"] >= plans[0].sequence_number
            for item in context["memory"]
        ):
            raise ExecutionError("CORRELATION_HISTORY_INVALID")
        previous_peak = report["session_risk"]["lifetime_peak"]


def prepare_context(session, run, inputs, action_sequence, sources):
    from app.risk.service import read_assessment

    configuration = load_configuration()
    verify_configuration(run, configuration)
    rows = [
        read_assessment(row)
        for row in session.scalars(
            select(RiskAssessmentRecord)
            .where(RiskAssessmentRecord.session_id == run.id)
            .order_by(RiskAssessmentRecord.action_sequence)
            .limit(20)
        )
    ]
    events = list(
        session.scalars(
            select(Event)
            .where(Event.session_id == run.id)
            .order_by(Event.sequence_number)
            .limit(150)
        )
    )
    try:
        verify_history(rows, events, run)
        plan = next(
            event for event in reversed(events) if event.event_type == "PROVIDER_STEP"
        )
        if plan.payload["step"] != run.steps_used:
            raise ValueError("No current prepared provider input.")
        memory = tuple(
            MemoryItem.model_validate(item) for item in plan.payload["memory_snapshot"]
        )
        history = tuple(
            recent_action(row, events)
            for row in rows[max(0, len(rows) - configuration.window_actions + 1) :]
        )
        context = CorrelationContext(
            current=inputs.model_copy(update={"sequence": SequenceEvidence()}),
            action_sequence=action_sequence,
            plan_event_id=plan.id,
            memory=memory,
            source_call_ids=tuple(source.call_id for source in sources),
            recent_actions=history,
            previous_peak=rows[-1]["report"]["session_risk"]["lifetime_peak"]
            if rows
            else 0,
        )
        with diagnostic_span(
            "correlation.evaluate",
            session_id=str(run.id),
            detector_version=configuration.version,
        ):
            sequence, matches = detect(context, configuration)
        evidence = CorrelationEvidence(
            configuration=configuration,
            configuration_sha256=digest(configuration.model_dump(mode="json")),
            context=context,
            context_sha256=digest(context.model_dump(mode="json")),
            matches=matches,
        )
        return inputs.model_copy(update={"sequence": sequence}), evidence
    except ValueError, TypeError, KeyError, StopIteration:
        raise ExecutionError("CORRELATION_HISTORY_INVALID") from None


def enrich(report, evidence, *, implemented=False):
    from app.correlation.models import ControlledAssessment

    model = ControlledAssessment if implemented else CorrelatedAssessment
    state = session_state(report, evidence.context, evidence.configuration)
    if implemented:
        state = state.model_copy(
            update={"restriction_status": "CONTROL_STATE_STORED_SEPARATELY"}
        )
    return model(
        **report.model_dump(exclude={"control_effect"}),
        correlation=evidence,
        session_risk=state,
    )
