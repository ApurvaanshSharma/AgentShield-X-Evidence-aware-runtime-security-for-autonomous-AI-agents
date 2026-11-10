"""Indexes and reconstructs actual ordered-rule matches without inferring intent."""

from uuid import NAMESPACE_URL, UUID, uuid5

from sqlalchemy import func, select

from app.authorization.static import digest
from app.controlled.contracts import ExecutionError
from app.models import RiskAssessmentRecord, SecurityIncident
from app.risk.service import read_assessment


def snapshot(event, assessment):
    report = read_assessment(assessment)["report"]
    if report["facts"]["sequence"]["status"] != "MATCHED":
        return None
    if (
        event.event_type != "RISK_ASSESSED"
        or event.risk_assessment_id != assessment.id
        or event.session_id != assessment.session_id
        or event.agent_id != assessment.agent_id
    ):
        raise ExecutionError("GRAPH_INCIDENT_INVALID")
    return {
        "version": "incident-v1",
        "session_id": str(event.session_id),
        "agent_id": str(event.agent_id),
        "trigger_event_id": str(event.id),
        "trigger_timestamp": event.timestamp.isoformat(),
        "assessment_id": str(assessment.id),
        "assessment_sha256": assessment.record_sha256,
        "invocation_id": str(assessment.invocation_id),
        "patterns": report["correlation"]["matches"],
        "score": report["score"],
        "level": report["provisional_level"],
        "claim": "OBSERVED_SEQUENCE_NOT_PROOF_OF_INTENT",
    }


def capture(session, event, *, retrospective=False):
    if event.event_type != "RISK_ASSESSED" or event.risk_assessment_id is None:
        return
    assessment = session.get(RiskAssessmentRecord, event.risk_assessment_id)
    if assessment is None:
        raise ExecutionError("GRAPH_INCIDENT_INVALID")
    value = snapshot(event, assessment)
    if value is None:
        return
    identity = uuid5(NAMESPACE_URL, "agentshieldx:incident:" + str(assessment.id))
    existing = session.get(SecurityIncident, identity)
    if existing is not None:
        if existing.snapshot != value or existing.record_sha256 != digest(value):
            raise ExecutionError("GRAPH_INCIDENT_INVALID")
        return
    session.add(
        SecurityIncident(
            id=identity,
            session_id=event.session_id,
            agent_id=event.agent_id,
            trigger_event_id=event.id,
            assessment_id=assessment.id,
            capture_basis="RECONSTRUCTED_FROM_RECORDED_MATCH"
            if retrospective
            else "RECORDED_AT_ASSESSMENT",
            snapshot=value,
            record_sha256=digest(value),
        )
    )


def read_index(row):
    if digest(row.snapshot) != row.record_sha256 or any(
        row.snapshot.get(key) != str(getattr(row, key))
        for key in ("session_id", "agent_id", "trigger_event_id", "assessment_id")
    ):
        raise ExecutionError("GRAPH_INCIDENT_INVALID")
    return {
        "id": str(row.id),
        "recorded_at": row.created_at.isoformat(),
        "capture_basis": row.capture_basis,
        "record_sha256": row.record_sha256,
        **row.snapshot,
    }


class Incidents:
    def __init__(self, manager):
        self.manager = manager

    def list(self, *, session_id=None, limit=20, offset=0):
        with self.manager.database.session() as session:
            where = [SecurityIncident.session_id == session_id] if session_id else []
            total = session.scalar(
                select(func.count()).select_from(SecurityIncident).where(*where)
            )
            rows = session.scalars(
                select(SecurityIncident)
                .where(*where)
                .order_by(SecurityIncident.created_at.desc(), SecurityIncident.id)
                .offset(offset)
                .limit(limit)
            ).all()
            return {
                "items": [read_index(row) for row in rows],
                "total": total,
                "limit": limit,
                "offset": offset,
            }

    def detail(self, identity: UUID):
        from app.controlled.sessions import SessionError

        with self.manager.database.session() as session:
            row = session.get(SecurityIncident, identity)
            if row is None:
                raise SessionError("INCIDENT_NOT_FOUND", 404)
            index = read_index(row)
        detail = self.manager.detail(UUID(index["session_id"]))
        events = {str(event.event_id): event for event in detail.events}
        assessment = next(
            (
                item
                for item in detail.risk_assessments
                if item["id"] == index["assessment_id"]
            ),
            None,
        )
        trigger = events.get(index["trigger_event_id"])
        if (
            assessment is None
            or trigger is None
            or assessment["record_sha256"] != index["assessment_sha256"]
        ):
            raise ExecutionError("GRAPH_INCIDENT_INVALID")
        # Recompute the immutable trigger snapshot from the already validated records.
        report = assessment["report"]
        if (
            index["patterns"] != report["correlation"]["matches"]
            or index["score"] != report["score"]
            or str(trigger.invocation_id) != index["invocation_id"]
            or str(trigger.risk_assessment_id) != index["assessment_id"]
        ):
            raise ExecutionError("GRAPH_INCIDENT_INVALID")
        ids = {index["trigger_event_id"]}
        for pattern in index["patterns"]:
            ids.update(pattern["supporting_event_ids"])
        related = [
            event
            for event in detail.events
            if str(event.invocation_id) == index["invocation_id"]
        ]
        ids.update(str(event.event_id) for event in related)
        if not ids <= events.keys():
            raise ExecutionError("GRAPH_INCIDENT_INVALID")
        outcome = (
            "SUCCEEDED"
            if any(e.event_type == "TOOL_SUCCEEDED" for e in related)
            else "NOT_EXECUTED"
            if any(e.event_type == "GATEWAY_REJECTED" for e in related)
            else "UNKNOWN"
        )
        proposal = next(
            (
                e.payload["canonical_proposal"]
                for e in related
                if "canonical_proposal" in e.payload
            ),
            None,
        )
        policy = next(
            (
                e.payload["policy_decision"]
                for e in related
                if "policy_decision" in e.payload
            ),
            None,
        )
        return {
            **index,
            "authoritative_source": "POSTGRESQL",
            "session_status": detail.status,
            "outcome": outcome,
            "canonical_proposal": proposal,
            "policy": policy,
            "assessment": assessment,
            "session_risk": detail.session_risk,
            "timeline": [
                events[key].model_dump(mode="json")
                for key in sorted(ids, key=lambda k: events[k].sequence_number)
            ],
            "absence_reasons": [
                "SEMANTIC_INFLUENCE_NOT_ESTABLISHED",
                "INSTRUCTION_CONTENT_NOT_CAPTURED",
            ]
            + (
                []
                if proposal
                else ["CANONICAL_PROPOSAL_NOT_CAPTURED_IN_HISTORICAL_DENIAL"]
            ),
            "recommended_response": "Review recorded source handles, grant and "
            "response decisions, bound human reviews and actual outcome. "
            "Do not replay an interrupted tool action.",
        }
