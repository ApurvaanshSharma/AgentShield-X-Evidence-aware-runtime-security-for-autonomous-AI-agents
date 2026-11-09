"""Durable source labels for original observations reused in fresh provider workers."""

from uuid import UUID

from sqlalchemy import select

from app.controlled.contracts import ExecutionError
from app.correlation.models import MemoryItem, MemoryResource
from app.events.observations import restore_observation
from app.models import Event, RiskAssessmentRecord
from app.schemas.catalog import EventRead


def attach_memory(session, run, identity, sequence, payload):
    try:
        row = session.get(
            RiskAssessmentRecord, UUID(payload["risk_reference"]["assessment_id"])
        )
        if (
            row is None
            or row.session_id != run.id
            or row.agent_id != run.agent_id
            or str(row.invocation_id) != payload["call_id"]
        ):
            raise ValueError("Memory requires the actual assessed invocation.")
        resources = tuple(
            MemoryResource.model_validate(item) for item in payload["memory_labels"]
        )
        if {str(item.id) for item in resources} != set(
            payload["result"]["resource_ids"]
        ):
            raise ValueError("Memory labels differ from actual returned resources.")
        memory = MemoryItem(
            id=row.invocation_id,
            session_id=run.id,
            agent_id=run.agent_id,
            source_event_id=identity,
            source_event_sequence=sequence,
            producing_action_sequence=row.action_sequence,
            assessment_id=row.id,
            tool=payload["tool"],
            observation_sha256=payload["observation_ref"]["sha256"],
            resources=resources,
        )
        return {
            key: value for key, value in payload.items() if key != "memory_labels"
        } | {"memory": memory.model_dump(mode="json")}
    except ValueError, KeyError, TypeError:
        raise ExecutionError("MEMORY_RECORD_INVALID") from None


def read_memory(event):
    try:
        value = EventRead.model_validate(event)
        memory = MemoryItem.model_validate(value.payload["memory"])
        if (
            value.event_type != "TOOL_SUCCEEDED"
            or memory.source_event_id != value.event_id
            or memory.session_id != value.session_id
            or memory.agent_id != value.agent_id
            or memory.id != value.invocation_id
            or memory.assessment_id != value.risk_assessment_id
            or memory.source_event_sequence != value.sequence_number
            or memory.tool != value.payload["tool"]
            or memory.observation_sha256 != value.payload["observation_ref"]["sha256"]
            or {str(item.id) for item in memory.resources}
            != set(value.payload["result"]["resource_ids"])
        ):
            raise ValueError("Memory/source binding differs.")
        return memory
    except ValueError, TypeError, KeyError:
        raise ExecutionError("MEMORY_RECORD_INVALID") from None


def load_memory(session, run, *, original_observations=True):
    events = list(
        session.scalars(
            select(Event)
            .where(Event.session_id == run.id, Event.event_type == "TOOL_SUCCEEDED")
            .order_by(Event.sequence_number)
            .limit(20)
        )
    )
    memories, observations = [], []
    for event in events:
        memory = read_memory(event)
        if memory.session_id != run.id or memory.agent_id != run.agent_id:
            raise ExecutionError("MEMORY_SESSION_MISMATCH")
        memories.append(memory)
        if original_observations:
            observations.append(restore_observation(event))
    return memories, observations
