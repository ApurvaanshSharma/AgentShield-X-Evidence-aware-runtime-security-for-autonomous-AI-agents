"""Durable projection outbox and immutable indexes of recorded pattern findings."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Integer,
    String,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.foundation import Base, CreatedAt

CONTROL_ID = UUID("8cd2b9e8-e86a-5c54-b560-a2a28e24515a")


class GraphControl(Base):
    __tablename__ = "graph_control"
    __table_args__ = (
        CheckConstraint(
            "id = '8cd2b9e8-e86a-5c54-b560-a2a28e24515a'::uuid", name="singleton"
        ),
        CheckConstraint("generation BETWEEN 1 AND 100", name="generation"),
        CheckConstraint(
            "namespace IN ('agentshieldx-evidence-v1','agentshieldx-evidence-test-v1')",
            name="namespace",
        ),
    )
    namespace: Mapped[str] = mapped_column(String(64), nullable=False)
    owner_id: Mapped[UUID | None] = mapped_column(Uuid)
    generation: Mapped[int] = mapped_column(Integer, nullable=False, server_default="1")


class GraphJob(Base):
    """id is the actual event UUID; one recoverable job per authoritative event."""

    __tablename__ = "graph_jobs"
    __table_args__ = (
        ForeignKeyConstraint(
            ["id", "session_id", "agent_id"],
            ["events.id", "events.session_id", "events.agent_id"],
            name="fk_graph_jobs_event_identity",
            ondelete="RESTRICT",
        ),
        CheckConstraint("status IN ('PENDING','PROJECTED')", name="status"),
        CheckConstraint(
            "generation BETWEEN 1 AND 100 AND attempts >= 0", name="bounds"
        ),
        CheckConstraint(
            "(status = 'PENDING' AND projected_at IS NULL AND "
            "manifest_sha256 IS NULL) OR (status = 'PROJECTED' AND "
            "projected_at IS NOT NULL AND manifest_sha256 ~ '^[0-9a-f]{64}$')",
            name="state",
        ),
    )
    session_id: Mapped[UUID] = mapped_column(Uuid, nullable=False, index=True)
    agent_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    generation: Mapped[int] = mapped_column(Integer, nullable=False, server_default="1")
    status: Mapped[str] = mapped_column(
        String(16), nullable=False, server_default="PENDING"
    )
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    last_error: Mapped[str | None] = mapped_column(String(64))
    projected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    manifest_sha256: Mapped[str | None] = mapped_column(String(64))


class SecurityIncident(CreatedAt, Base):
    """One index per real MATCHED assessment; no statement of proven intent."""

    __tablename__ = "security_incidents"
    __table_args__ = (
        ForeignKeyConstraint(
            ["trigger_event_id", "session_id", "agent_id"],
            ["events.id", "events.session_id", "events.agent_id"],
            name="fk_incidents_event_identity",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["assessment_id", "session_id", "agent_id"],
            [
                "risk_assessments.id",
                "risk_assessments.session_id",
                "risk_assessments.agent_id",
            ],
            name="fk_incidents_risk_identity",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "capture_basis IN "
            "('RECORDED_AT_ASSESSMENT','RECONSTRUCTED_FROM_RECORDED_MATCH')",
            name="capture_basis",
        ),
        CheckConstraint(
            "jsonb_typeof(snapshot) = 'object' AND record_sha256 ~ '^[0-9a-f]{64}$'",
            name="snapshot",
        ),
    )
    session_id: Mapped[UUID] = mapped_column(Uuid, nullable=False, index=True)
    agent_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    trigger_event_id: Mapped[UUID] = mapped_column(Uuid, nullable=False, unique=True)
    assessment_id: Mapped[UUID] = mapped_column(Uuid, nullable=False, unique=True)
    capture_basis: Mapped[str] = mapped_column(String(64), nullable=False)
    snapshot: Mapped[dict] = mapped_column(JSONB, nullable=False)
    record_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
