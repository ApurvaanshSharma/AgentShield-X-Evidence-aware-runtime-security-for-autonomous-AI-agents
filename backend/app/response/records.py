"""Immutable action controls and reproducible dispatch references."""

import re
from uuid import uuid4

from app.authorization.static import digest
from app.controlled.contracts import ExecutionError
from app.models import ResponseDecisionRecord
from app.response.models import ResponseReference, ResponseResult


def reference(row):
    data = read(row)
    return ResponseReference(
        id=row.id,
        record_sha256=row.record_sha256,
        effect=row.effect,
        executable=data["decision"]["executable"],
        effective_action_sha256=data["effective_action_sha256"],
        capability_revision=data["capability_revision"],
        approval_id=data["approval_id"],
    ).model_dump(mode="json")


def append(
    session,
    run,
    call_id,
    assessment,
    original,
    effective,
    decision,
    control,
    hard_policy,
    *,
    phase="INITIAL",
    approval_id=None,
    source_bindings=(),
    redactor,
):
    identity = uuid4()
    data = {
        "version": "action-control-v1",
        "id": str(identity),
        "session_id": str(run.id),
        "agent_id": str(run.agent_id),
        "invocation_id": str(call_id),
        "assessment_id": str(assessment.id),
        "assessment_sha256": assessment.record_sha256,
        "action_sequence": assessment.action_sequence,
        "phase": phase,
        "original_action": redactor.clean(original.model_dump(mode="json"))[0],
        "effective_action": redactor.clean(effective.model_dump(mode="json"))[0],
        "original_action_sha256": digest(original.model_dump(mode="json")),
        "effective_action_sha256": digest(effective.model_dump(mode="json")),
        "capability_revision": control.revision,
        "revoked_tools": list(control.revoked_tools),
        "requester_id": str(control.requester_id),
        "approval_id": str(approval_id) if approval_id else None,
        "sources": list(source_bindings),
        "hard_policy": hard_policy,
        "decision": decision,
    }
    row = ResponseDecisionRecord(
        id=identity,
        session_id=run.id,
        agent_id=run.agent_id,
        invocation_id=call_id,
        assessment_id=assessment.id,
        phase=phase,
        effect=decision["effect"],
        report=data,
        record_sha256=digest(data),
    )
    session.add(row)
    session.flush()
    return row


def read(row):
    try:
        value = row.report
        if (
            digest(value) != row.record_sha256
            or any(
                value[key] != str(getattr(row, key))
                for key in (
                    "id",
                    "session_id",
                    "agent_id",
                    "invocation_id",
                    "assessment_id",
                )
            )
            or value["phase"] != row.phase
            or value["decision"]["effect"] != row.effect
            or not all(
                re.fullmatch(r"[0-9a-f]{64}", value[key])
                for key in ("original_action_sha256", "effective_action_sha256")
            )
        ):
            raise ValueError("Response identity/integrity mismatch.")
        ResponseResult.model_validate(
            {k: v for k, v in value["decision"].items() if k != "source_sha256"}
        )
        if value["version"] != "action-control-v1":
            raise ValueError("Unknown control record version.")
        return value
    except ValueError, TypeError, KeyError:
        raise ExecutionError("RESPONSE_RECORD_INVALID") from None
