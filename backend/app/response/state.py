"""Session-locked capability revisions and active-time accounting."""

import math
from datetime import UTC, datetime
from uuid import NAMESPACE_URL, uuid4, uuid5

from sqlalchemy import select

from app.authorization.static import OPERATIONS, digest
from app.controlled.contracts import ExecutionError
from app.models import CapabilityChange, SessionControl

SYSTEM_REQUESTER = uuid5(NAMESPACE_URL, "agentshieldx:internal-system-requester")


def now():
    return datetime.now(UTC)


def create(session, run, requester=None):
    row = SessionControl(
        id=run.id,
        agent_id=run.agent_id,
        requester_id=requester.id if requester else SYSTEM_REQUESTER,
        revoked_tools=[],
    )
    session.add(row)
    session.flush()
    return row


def read(session, run, *, lock=False):
    statement = select(SessionControl).where(SessionControl.id == run.id)
    if lock:
        statement = statement.with_for_update()
    row = session.scalar(statement)
    if row is None or row.agent_id != run.agent_id:
        raise ExecutionError("RESPONSE_SESSION_STATE_MISSING")
    if sorted(set(row.revoked_tools)) != row.revoked_tools or not set(
        row.revoked_tools
    ) <= set(OPERATIONS):
        raise ExecutionError("RESPONSE_CAPABILITY_STATE_INVALID")
    last = session.scalar(
        select(CapabilityChange)
        .where(CapabilityChange.session_id == run.id)
        .order_by(CapabilityChange.revision.desc())
        .limit(1)
    )
    if row.revision == 0:
        if last is not None or row.revoked_tools:
            raise ExecutionError("RESPONSE_CAPABILITY_STATE_INVALID")
    elif (
        last is None
        or last.revision != row.revision
        or digest(last.snapshot) != last.record_sha256
        or last.snapshot.get("current") != row.revoked_tools
    ):
        raise ExecutionError("RESPONSE_CAPABILITY_STATE_INVALID")
    return row


def remaining(run, control):
    elapsed = control.active_elapsed_ms / 1000
    if control.segment_started_at is not None:
        elapsed += max(0, (now() - control.segment_started_at).total_seconds())
    return max(0, run.timeout_seconds - elapsed)


def pause(run, control):
    if control.segment_started_at is not None:
        elapsed = max(0, (now() - control.segment_started_at).total_seconds())
        control.active_elapsed_ms = min(
            run.timeout_seconds * 1000,
            control.active_elapsed_ms + math.ceil(elapsed * 1000),
        )
        control.segment_started_at = None


def change(
    session,
    manager,
    run,
    control,
    current,
    *,
    kind,
    reason,
    operator=None,
    assessment_id=None,
):
    current = sorted(set(current))
    if kind == "RESTRICT" and current == control.revoked_tools:
        return
    if not set(current) <= set(OPERATIONS):
        raise ExecutionError("RESPONSE_CAPABILITY_STATE_INVALID")
    snapshot = {
        "version": "capability-state-v1",
        "session_id": str(run.id),
        "agent_id": str(run.agent_id),
        "revision": control.revision + 1,
        "previous": list(control.revoked_tools),
        "current": current,
        "kind": kind,
        "reason": reason,
        "actor_id": str(operator.id) if operator else None,
        "actor_role": operator.role if operator else "SYSTEM",
        "assessment_id": str(assessment_id) if assessment_id else None,
    }
    row = CapabilityChange(
        id=uuid4(),
        session_id=run.id,
        agent_id=run.agent_id,
        revision=control.revision + 1,
        kind=kind,
        snapshot=snapshot,
        record_sha256=digest(snapshot),
    )
    session.add(row)
    control.revision += 1
    control.revoked_tools = current
    manager._append(
        session,
        run,
        "CAPABILITIES_RESET" if kind == "RESET" else "CAPABILITIES_RESTRICTED",
        {
            "capability_change_id": str(row.id),
            "record_sha256": row.record_sha256,
            **snapshot,
        },
        operator=operator,
    )


def view(control):
    return {
        "version": "capability-state-v1",
        "requester_id": str(control.requester_id),
        "revision": control.revision,
        "revoked_tools": list(control.revoked_tools),
        "active_elapsed_ms": control.active_elapsed_ms,
        "active_segment_started_at": control.segment_started_at,
    }
