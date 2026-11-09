"""Append-only action assessment records, separate from repeated lifecycle events."""

from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    ForeignKeyConstraint,
    SmallInteger,
    String,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.foundation import Base, CreatedAt


class RiskAssessmentRecord(CreatedAt, Base):
    __tablename__ = "risk_assessments"
    __table_args__ = (
        ForeignKeyConstraint(
            ["session_id", "agent_id"],
            ["agent_sessions.id", "agent_sessions.agent_id"],
            ondelete="RESTRICT",
            name="fk_risk_assessments_session_agent",
        ),
        UniqueConstraint(
            "id", "session_id", "agent_id", name="uq_risk_assessments_identity"
        ),
        UniqueConstraint(
            "session_id", "invocation_id", name="uq_risk_assessments_invocation"
        ),
        UniqueConstraint(
            "session_id", "action_sequence", name="uq_risk_assessments_sequence"
        ),
        CheckConstraint("action_sequence BETWEEN 1 AND 20", name="action_sequence"),
        CheckConstraint("model_version = 'RISK-v0.1'", name="model_version"),
        CheckConstraint(
            "configuration_sha256 ~ '^[0-9a-f]{64}$' AND record_sha256 ~ "
            "'^[0-9a-f]{64}$'",
            name="hashes",
        ),
        CheckConstraint("jsonb_typeof(report) = 'object'", name="object_report"),
        CheckConstraint(
            "COALESCE((score_lower BETWEEN 0 AND 100 AND score_upper "
            "BETWEEN score_lower AND 100 "
            "AND provisional_score = score_lower AND ((completeness = "
            "'COMPLETE' AND score IS NOT NULL "
            "AND score = provisional_score AND score_lower = score_upper) OR "
            "(completeness = 'SEQUENCE_PENDING' AND score IS NULL))),false)",
            name="scores",
        ),
    )
    session_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    agent_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    invocation_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    action_sequence: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    model_version: Mapped[str] = mapped_column(String(32), nullable=False)
    configuration_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    completeness: Mapped[str] = mapped_column(String(32), nullable=False)
    score: Mapped[int | None] = mapped_column(SmallInteger)
    provisional_score: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    score_lower: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    score_upper: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    report: Mapped[dict] = mapped_column(JSONB, nullable=False)
    record_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
