"""Durable control state and append-only action/review/change evidence."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Integer,
    String,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.foundation import Base, CreatedAt


class SessionControl(CreatedAt, Base):
    __tablename__ = "session_controls"
    __table_args__ = (
        ForeignKeyConstraint(
            ["id", "agent_id"],
            ["agent_sessions.id", "agent_sessions.agent_id"],
            name="fk_session_controls_identity",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "revision >= 0 AND active_elapsed_ms BETWEEN 0 AND 180000", name="bounds"
        ),
        CheckConstraint("jsonb_typeof(revoked_tools) = 'array'", name="revocations"),
    )
    agent_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    requester_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    revision: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    revoked_tools: Mapped[list] = mapped_column(
        JSONB, nullable=False, default=list, server_default="[]"
    )
    active_elapsed_ms: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default="0"
    )
    segment_started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ResponseDecisionRecord(CreatedAt, Base):
    __tablename__ = "response_decisions"
    __table_args__ = (
        ForeignKeyConstraint(
            ["session_id", "agent_id"],
            ["agent_sessions.id", "agent_sessions.agent_id"],
            name="fk_response_session_identity",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["assessment_id", "session_id", "agent_id"],
            [
                "risk_assessments.id",
                "risk_assessments.session_id",
                "risk_assessments.agent_id",
            ],
            name="fk_response_assessment_identity",
            ondelete="RESTRICT",
        ),
        UniqueConstraint("id", "session_id", "agent_id", name="uq_response_identity"),
        UniqueConstraint(
            "session_id", "invocation_id", "phase", name="uq_response_invocation_phase"
        ),
        CheckConstraint("phase IN ('INITIAL','NARROWED','RESUME')", name="phase"),
        CheckConstraint(
            "effect IN ('ALLOW','MONITOR','APPROVAL_REQUIRED','RESTRICT','BLOCK')",
            name="effect",
        ),
        CheckConstraint(
            "jsonb_typeof(report) = 'object' AND record_sha256 ~ '^[0-9a-f]{64}$'",
            name="report",
        ),
    )
    session_id: Mapped[UUID] = mapped_column(Uuid, nullable=False, index=True)
    agent_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    invocation_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    assessment_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    phase: Mapped[str] = mapped_column(String(16), nullable=False)
    effect: Mapped[str] = mapped_column(String(32), nullable=False)
    report: Mapped[dict] = mapped_column(JSONB, nullable=False)
    record_sha256: Mapped[str] = mapped_column(String(64), nullable=False)


class ApprovalRequest(CreatedAt, Base):
    __tablename__ = "approvals"
    __table_args__ = (
        ForeignKeyConstraint(
            ["response_id", "session_id", "agent_id"],
            [
                "response_decisions.id",
                "response_decisions.session_id",
                "response_decisions.agent_id",
            ],
            name="fk_approvals_response_identity",
            ondelete="RESTRICT",
        ),
        UniqueConstraint(
            "id", "session_id", "requester_id", name="uq_approvals_requester_identity"
        ),
        UniqueConstraint("session_id", "invocation_id", name="uq_approvals_invocation"),
        CheckConstraint(
            "state IN ('PENDING','APPROVED','DENIED','EXPIRED','CONSUMED','CANCELLED')",
            name="state",
        ),
        CheckConstraint(
            "jsonb_typeof(binding) = 'object' AND record_sha256 ~ '^[0-9a-f]{64}$'",
            name="binding",
        ),
        CheckConstraint(
            "(state = 'CONSUMED') = (consumed_at IS NOT NULL)", name="consumption"
        ),
        CheckConstraint(
            "expires_at > created_at AND "
            "expires_at <= created_at + interval '10 minutes'",
            name="expiry",
        ),
    )
    session_id: Mapped[UUID] = mapped_column(Uuid, nullable=False, index=True)
    agent_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    invocation_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    response_id: Mapped[UUID] = mapped_column(Uuid, nullable=False, unique=True)
    requester_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    state: Mapped[str] = mapped_column(
        String(16), nullable=False, server_default="PENDING"
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    binding: Mapped[dict] = mapped_column(JSONB, nullable=False)
    record_sha256: Mapped[str] = mapped_column(String(64), nullable=False)


class ApprovalReview(CreatedAt, Base):
    __tablename__ = "approval_reviews"
    __table_args__ = (
        ForeignKeyConstraint(
            ["approval_id", "session_id", "requester_id"],
            ["approvals.id", "approvals.session_id", "approvals.requester_id"],
            name="fk_approval_reviews_requester",
            ondelete="RESTRICT",
        ),
        CheckConstraint("reviewer_id <> requester_id", name="independent_reviewer"),
        CheckConstraint(
            "decision IN ('APPROVED','DENIED') AND "
            "reviewer_role IN ('ADMIN','ANALYST')",
            name="decision",
        ),
        CheckConstraint(
            "length(trim(reason)) BETWEEN 8 AND 1000 AND "
            "record_sha256 ~ '^[0-9a-f]{64}$'",
            name="reason",
        ),
    )
    approval_id: Mapped[UUID] = mapped_column(Uuid, nullable=False, unique=True)
    session_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    requester_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    reviewer_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    reviewer_role: Mapped[str] = mapped_column(String(16), nullable=False)
    credential_revision: Mapped[str] = mapped_column(String(64), nullable=False)
    decision: Mapped[str] = mapped_column(String(16), nullable=False)
    reason: Mapped[str] = mapped_column(String(1000), nullable=False)
    approval_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    record_sha256: Mapped[str] = mapped_column(String(64), nullable=False)


class CapabilityChange(CreatedAt, Base):
    __tablename__ = "capability_changes"
    __table_args__ = (
        ForeignKeyConstraint(
            ["session_id", "agent_id"],
            ["agent_sessions.id", "agent_sessions.agent_id"],
            name="fk_capability_changes_session",
            ondelete="RESTRICT",
        ),
        UniqueConstraint(
            "session_id", "revision", name="uq_capability_changes_revision"
        ),
        CheckConstraint(
            "revision > 0 AND kind IN ('RESTRICT','RESET')", name="revision"
        ),
        CheckConstraint(
            "jsonb_typeof(snapshot) = 'object' AND record_sha256 ~ '^[0-9a-f]{64}$'",
            name="snapshot",
        ),
    )
    session_id: Mapped[UUID] = mapped_column(Uuid, nullable=False, index=True)
    agent_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    revision: Mapped[int] = mapped_column(Integer, nullable=False)
    kind: Mapped[str] = mapped_column(String(16), nullable=False)
    snapshot: Mapped[dict] = mapped_column(JSONB, nullable=False)
    record_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
