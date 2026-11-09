"""Commit required projection work with the event; never discard an outcome."""

from sqlalchemy import func, select, text

from app.controlled.contracts import ExecutionError
from app.models import GraphControl, GraphJob
from app.models.evidence import CONTROL_ID
from app.provenance.incidents import capture

LOCK_ID = 4181201


def admission(session, settings):
    # Admission high-water mark, not a cap that could drop terminal audit records.
    pending = session.scalar(
        select(func.count()).select_from(GraphJob).where(GraphJob.status == "PENDING")
    )
    if pending >= settings.graph_backlog_limit:
        raise ExecutionError("GRAPH_BACKLOG_ADMISSION_BLOCKED")


def enqueue(session, event):
    session.execute(text("SELECT pg_advisory_xact_lock_shared(:key)"), {"key": LOCK_ID})
    control = session.get(GraphControl, CONTROL_ID)
    if control is None:
        raise ExecutionError("GRAPH_CONTROL_MISSING")
    session.flush()  # The actual event and assessment must exist before their indexes.
    session.add(
        GraphJob(
            id=event.id,
            session_id=event.session_id,
            agent_id=event.agent_id,
            generation=control.generation,
        )
    )
    capture(session, event)
