"""Create typed evidence in the same transaction as the actual session transition."""

import json
from datetime import UTC, datetime
from uuid import UUID, uuid4

from pydantic import ValidationError
from sqlalchemy import func, select

from app.authorization.static import OPERATIONS, digest
from app.controlled.contracts import ExecutionError
from app.events.schema import EvidenceV4
from app.models import Event, Tool
from app.telemetry.runtime import CURRENT, current_trace

STAGES = {
    "RESPONSE_DECIDED": ("CONTROL", "CONTROLLED"),
    "APPROVAL_REVALIDATED": ("REVIEW", "CONTROLLED"),
    "ACTION_NARROWED": ("NARROW", "CONTROLLED"),
    "RISK_ASSESSED": ("ASSESSMENT", "ASSESSED"),
    "GATEWAY_ALLOWED": ("DECISION", "ADMITTED"),
    "GATEWAY_REJECTED": ("DECISION", "NOT_EXECUTED"),
    "TOOL_REQUESTED": ("REQUEST", "REQUESTED"),
    "TOOL_EXECUTION_STARTED": ("START", "DISPATCH_ATTEMPTED"),
    "TOOL_SUCCEEDED": ("OUTCOME", "SUCCEEDED"),
    "TOOL_FAILED": ("OUTCOME", "UNKNOWN"),
    "PROVIDER_STEP": ("PLAN", "NOT_APPLICABLE"),
}


def append_event(
    session,
    run,
    event_type,
    payload,
    redactor,
    *,
    tool_id=None,
    resource_id=None,
    operator=None,
):
    try:
        identity, timestamp = uuid4(), datetime.now(UTC)
        sequence = (
            session.scalar(
                select(func.max(Event.sequence_number)).where(
                    Event.session_id == run.id
                )
            )
            or 0
        ) + 1
        if event_type == "TOOL_SUCCEEDED" and run.execution_config.get("version") in {
            "phase11-v1",
            "phase12-v1",
            "phase13-v1",
            "phase14-v1",
        }:
            from app.correlation.memory import attach_memory

            payload = attach_memory(session, run, identity, sequence, payload)
        safe_payload, redacted = redactor.clean(payload)
        if len(json.dumps(safe_payload).encode()) > 262_144:
            raise ValueError("Oversized audit payload.")
        trace = current_trace()
        if run.trace_id and run.trace_id != trace["trace_id"]:
            raise ValueError("Session trace differs.")
        call = UUID(payload["call_id"]) if payload.get("call_id") else None
        tool = payload.get("tool")
        recorded_tool = (
            tool if tool in OPERATIONS else "unregistered_tool" if tool else None
        )
        if tool and tool_id is None:
            row = session.scalar(select(Tool).where(Tool.slug == tool))
            tool_id = row.id if row else None
        stage, outcome = STAGES.get(event_type, ("LIFECYCLE", str(run.status)))
        if event_type == "TOOL_FAILED":
            outcome = payload["outcome"]
        prior = (
            list(
                session.scalars(
                    select(Event)
                    .where(
                        Event.session_id == run.id,
                        Event.invocation_id == call,
                    )
                    .order_by(Event.sequence_number)
                )
            )
            if call
            else []
        )
        if not prior:
            last = session.scalar(
                select(Event)
                .where(Event.session_id == run.id)
                .order_by(Event.sequence_number.desc())
                .limit(1)
            )
            prior = [last] if last else []
        source_calls = payload.get(
            "source_call_ids",
            payload.get("arguments", {}).get(
                "source_call_ids", payload.get("result", {}).get("source_call_ids", [])
            ),
        )
        sources = []
        for source_call in source_calls:
            source = session.scalar(
                select(Event).where(
                    Event.session_id == run.id,
                    Event.event_type == "TOOL_SUCCEEDED",
                    Event.invocation_id == UUID(source_call),
                )
            )
            if source is None:
                raise ValueError("Source is not a successful same-session call.")
            sources.append(
                {
                    "event_id": source.id,
                    "invocation_id": source.invocation_id,
                    "resource_ids": source.payload["result"].get("resource_ids", []),
                }
            )
        target = (
            resource_id
            or payload.get("resource_binding", {}).get("target_resource_id")
            or payload.get("result", {}).get("target_resource_id")
        )
        risk = payload.get("risk_reference")
        decision, absence = None, {}
        if payload.get("response_reference") is None:
            absence["response"] = payload.get(
                "response_absence_reason", "NO_PER_ACTION_RESPONSE_AT_THIS_STAGE"
            )
        if risk is None:
            absence["risk"] = payload.get(
                "risk_absence_reason", "NO_ASSESSABLE_ACTION_CONTEXT"
            )
        if policy := payload.get("policy_decision"):
            decision = {
                "gateway_decision_id": payload["decision_id"],
                "policy_request_id": policy["request_id"],
                **{
                    key: policy[key]
                    for key in (
                        "policy_version",
                        "source_sha256",
                        "data_sha256",
                        "effect",
                        "reason",
                    )
                },
            }
        else:
            absence["decision"] = "NO_PER_ACTION_POLICY_DECISION"
        if not sources:
            absence["sources"] = "NO_SOURCE_HANDLES_ON_THIS_EVENT"
        if not target:
            absence["target"] = "NO_MATERIALIZED_TARGET_AT_THIS_STAGE"
        if call is None:
            absence["invocation"] = "SESSION_LIFECYCLE_OR_PROVIDER_PLAN"
        component = (
            "risk"
            if event_type == "RISK_ASSESSED"
            else "gateway"
            if event_type.startswith("GATEWAY_")
            else (
                "tool"
                if event_type.startswith("TOOL_")
                else "provider"
                if event_type == "PROVIDER_STEP"
                else "runtime"
            )
        )
        actor_kind = (
            "AGENT"
            if component in {"provider", "tool"}
            else (
                "LOCAL_OPERATOR"
                if event_type in {"SESSION_CREATED", "SESSION_CANCELLED"}
                else "SYSTEM"
            )
        )
        actor_id = run.agent_id if actor_kind == "AGENT" else None
        if actor_id is None and operator is None:
            absence["actor"] = (
                "LOCAL_OPERATOR_NOT_AUTHENTICATED"
                if actor_kind == "LOCAL_OPERATOR"
                else "SYSTEM_COMPONENT"
            )
        evidence = EvidenceV4(
            event_id=identity,
            session_id=run.id,
            agent_id=run.agent_id,
            sequence_number=sequence,
            event_type=event_type,
            timestamp=timestamp,
            trace=trace,
            session_trace_binding="CREATION"
            if run.trace_id
            else "LEGACY_OPERATION_ONLY",
            actor={
                "kind": "APPLICATION_USER",
                "id": operator.id,
                "role": operator.role,
                "component": "review",
            }
            if operator is not None
            else {"kind": actor_kind, "id": actor_id, "component": component},
            action={
                "stage": stage,
                "invocation_id": call,
                "tool": recorded_tool,
                "outcome": outcome,
            },
            target_resource_ids=[target] if target else [],
            sources=sources,
            caused_by_event_ids=[prior[-1].id] if prior else [],
            decision=decision,
            risk=risk,
            response=payload.get("response_reference"),
            absence_reasons=absence,
            payload_sha256=digest(safe_payload),
            redacted_paths=redacted,
        ).model_dump(mode="json")
        row = Event(
            id=identity,
            session_id=run.id,
            agent_id=run.agent_id,
            sequence_number=sequence,
            event_type=event_type,
            timestamp=timestamp,
            schema_version=4,
            risk_assessment_id=UUID(risk["assessment_id"]) if risk else None,
            tool_id=tool_id,
            resource_id=resource_id,
            trace_id=trace["trace_id"],
            span_id=trace["span_id"],
            invocation_id=call,
            action_stage=stage,
            evidence=evidence,
            payload=safe_payload,
            record_sha256=digest({"evidence": evidence, "payload": safe_payload}),
        )
        session.add(row)
        from app.provenance.outbox import enqueue

        enqueue(session, row)
        CURRENT.get().set_attribute("session_id", str(run.id))
        CURRENT.get().set_attribute("agent_id", str(run.agent_id))
        # Diagnostic only: prepared is not a claim that the transaction committed.
        CURRENT.get().add_event(
            "audit.prepared",
            {
                "event_id": str(identity),
                "event_type": event_type,
                "sequence_number": sequence,
                "schema_version": 4,
            },
        )
        return identity
    except ValueError, TypeError, KeyError, ValidationError:
        raise ExecutionError("AUDIT_EVENT_INVALID") from None
