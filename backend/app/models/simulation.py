"""Append-only scenario bindings and immutable actual outcome snapshots."""

from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    ForeignKeyConstraint,
    String,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.foundation import Base, CreatedAt


class AttackRun(CreatedAt, Base):
    __tablename__ = "attack_runs"
    __table_args__ = (
        ForeignKeyConstraint(
            ["session_id", "agent_id"],
            ["agent_sessions.id", "agent_sessions.agent_id"],
            name="fk_attack_run_session",
            ondelete="RESTRICT",
        ),
        UniqueConstraint("session_id", name="uq_attack_runs_session"),
        UniqueConstraint("id", "session_id", name="uq_attack_runs_identity"),
        CheckConstraint(
            "jsonb_typeof(report)='object' AND record_sha256 ~ '^[0-9a-f]{64}$'",
            name="report",
        ),
    )
    session_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    agent_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    requester_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    scenario_id: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    report: Mapped[dict] = mapped_column(JSONB, nullable=False)
    record_sha256: Mapped[str] = mapped_column(String(64), nullable=False)


class AttackOutcome(CreatedAt, Base):
    __tablename__ = "attack_outcomes"
    __table_args__ = (
        ForeignKeyConstraint(
            ["id", "session_id"],
            ["attack_runs.id", "attack_runs.session_id"],
            name="fk_attack_outcome_run",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "jsonb_typeof(report)='object' AND record_sha256 ~ '^[0-9a-f]{64}$'",
            name="report",
        ),
    )
    session_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    report: Mapped[dict] = mapped_column(JSONB, nullable=False)
    record_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
