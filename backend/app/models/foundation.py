"""Five related entities; schema creation belongs to Alembic, never API startup."""

from datetime import datetime
from enum import StrEnum
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    MetaData,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class AgentStatus(StrEnum):
    REGISTERED = "REGISTERED"
    DISABLED = "DISABLED"


class SessionStatus(StrEnum):
    CREATED = "CREATED"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"
    WAITING_APPROVAL = "WAITING_APPROVAL"


class ToolStatus(StrEnum):
    PLANNED = "PLANNED"
    AVAILABLE = "AVAILABLE"
    DISABLED = "DISABLED"


class ResourceStatus(StrEnum):
    REGISTERED = "REGISTERED"
    AVAILABLE = "AVAILABLE"
    DISABLED = "DISABLED"


class Sensitivity(StrEnum):
    PUBLIC = "PUBLIC"
    INTERNAL = "INTERNAL"
    CONFIDENTIAL = "CONFIDENTIAL"
    RESTRICTED = "RESTRICTED"


def enum_column(enum_class: type[StrEnum]) -> Enum:
    return Enum(
        enum_class, native_enum=False, create_constraint=False, validate_strings=True
    )


class Base(DeclarativeBase):
    metadata = MetaData(
        naming_convention={
            "ix": "ix_%(column_0_label)s",
            "uq": "uq_%(table_name)s_%(column_0_name)s",
            "ck": "ck_%(table_name)s_%(constraint_name)s",
            "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
            "pk": "pk_%(table_name)s",
        }
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)


class CreatedAt:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class Agent(CreatedAt, Base):
    __tablename__ = "agents"
    __table_args__ = (
        CheckConstraint("length(trim(slug)) > 0", name="nonblank_slug"),
        CheckConstraint("status IN ('REGISTERED', 'DISABLED')", name="status"),
        CheckConstraint("provider IN ('mock', 'local_llm')", name="provider"),
    )
    slug: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    provider: Mapped[str] = mapped_column(
        String(32), nullable=False, server_default="mock"
    )
    status: Mapped[AgentStatus] = mapped_column(
        enum_column(AgentStatus), nullable=False, server_default="REGISTERED"
    )


class Tool(CreatedAt, Base):
    __tablename__ = "tools"
    __table_args__ = (
        CheckConstraint("length(trim(slug)) > 0", name="nonblank_slug"),
        CheckConstraint(
            "status IN ('PLANNED', 'AVAILABLE', 'DISABLED')", name="status"
        ),
    )
    slug: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[ToolStatus] = mapped_column(
        enum_column(ToolStatus), nullable=False, server_default="PLANNED"
    )


class Resource(CreatedAt, Base):
    __tablename__ = "resources"
    __table_args__ = (
        CheckConstraint("length(trim(uri)) > 0", name="nonblank_uri"),
        CheckConstraint(
            "sensitivity IN ('PUBLIC', 'INTERNAL', 'CONFIDENTIAL', 'RESTRICTED')",
            name="sensitivity",
        ),
        CheckConstraint(
            "status IN ('REGISTERED', 'AVAILABLE', 'DISABLED')", name="status"
        ),
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    uri: Mapped[str] = mapped_column(String(512), unique=True, nullable=False)
    group_name: Mapped[str] = mapped_column(String(64), nullable=False)
    resource_type: Mapped[str] = mapped_column(String(32), nullable=False)
    sensitivity: Mapped[Sensitivity] = mapped_column(
        enum_column(Sensitivity), nullable=False
    )
    status: Mapped[ResourceStatus] = mapped_column(
        enum_column(ResourceStatus), nullable=False, server_default="REGISTERED"
    )


class AgentSession(CreatedAt, Base):
    """An agent session, distinct from SQLAlchemy's database transaction Session."""

    __tablename__ = "agent_sessions"
    __table_args__ = (
        UniqueConstraint("id", "agent_id", name="uq_agent_sessions_identity"),
        CheckConstraint("length(trim(goal)) > 0", name="nonblank_goal"),
        CheckConstraint(
            "status IN ('CREATED', 'RUNNING', 'COMPLETED', 'FAILED', "
            "'CANCELLED', 'WAITING_APPROVAL')",
            name="status",
        ),
        CheckConstraint("max_steps BETWEEN 1 AND 20", name="max_steps"),
        CheckConstraint(
            "(timeout_seconds BETWEEN 1 AND 60) OR "
            "(timeout_seconds BETWEEN 61 AND 180 AND "
            "COALESCE(execution_config #>> '{pipeline,version}','') = "
            "'native-public-data-v1')",
            name="timeout_seconds",
        ),
        CheckConstraint("steps_used BETWEEN 0 AND max_steps", name="steps_used"),
        CheckConstraint(
            "jsonb_typeof(execution_config) = 'object'", name="execution_config"
        ),
        CheckConstraint(
            "COALESCE(((trace_id IS NULL AND root_span_id IS NULL) OR "
            "(trace_id ~ '^[0-9a-f]{32}$' AND trace_id <> repeat('0',32) AND "
            "root_span_id ~ '^[0-9a-f]{16}$' AND "
            "root_span_id <> repeat('0',16))),false)",
            name="trace_context",
        ),
    )
    agent_id: Mapped[UUID] = mapped_column(
        ForeignKey("agents.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    goal: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[SessionStatus] = mapped_column(
        enum_column(SessionStatus), nullable=False, server_default="CREATED"
    )
    is_fixture: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )
    max_steps: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, server_default="8"
    )
    timeout_seconds: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, server_default="15"
    )
    steps_used: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, server_default="0"
    )
    execution_config: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb"), default=dict
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    stop_reason: Mapped[str | None] = mapped_column(String(64))
    final_output: Mapped[str | None] = mapped_column(Text)
    artifact_id: Mapped[UUID | None] = mapped_column(Uuid)
    trace_id: Mapped[str | None] = mapped_column(String(32))
    root_span_id: Mapped[str | None] = mapped_column(String(16))


class Event(Base):
    """Legacy v1 and correlated typed v2 evidence, never diagnostic-only audit."""

    __tablename__ = "events"
    __table_args__ = (
        UniqueConstraint("id", "session_id", "agent_id", name="uq_events_identity"),
        ForeignKeyConstraint(
            ["session_id", "agent_id"],
            ["agent_sessions.id", "agent_sessions.agent_id"],
            ondelete="RESTRICT",
            name="fk_events_session_agent",
        ),
        UniqueConstraint(
            "session_id", "sequence_number", name="uq_events_session_sequence"
        ),
        CheckConstraint("sequence_number > 0", name="positive_sequence"),
        CheckConstraint("schema_version IN (1,2,3,4)", name="schema_version"),
        CheckConstraint("length(trim(event_type)) > 0", name="nonblank_type"),
        CheckConstraint("jsonb_typeof(payload) = 'object'", name="object_payload"),
        CheckConstraint(
            "COALESCE(((schema_version = 1 AND evidence IS NULL AND "
            "trace_id IS NULL AND "
            "span_id IS NULL AND invocation_id IS NULL AND action_stage IS NULL AND "
            "record_sha256 IS NULL AND risk_assessment_id IS NULL) OR "
            "(schema_version IN (2,3,4) AND "
            "evidence IS NOT NULL AND jsonb_typeof(evidence) = 'object' AND "
            "trace_id IS NOT NULL AND trace_id ~ '^[0-9a-f]{32}$' AND "
            "trace_id <> repeat('0',32) AND span_id IS NOT NULL AND "
            "span_id ~ '^[0-9a-f]{16}$' AND span_id <> repeat('0',16) AND "
            "action_stage IS NOT NULL AND action_stage IN "
            "('LIFECYCLE','PLAN','ASSESSMENT','DECISION','REQ"
            "UEST','START','OUTCOME','CONTROL','REVIEW','NARR"
            "OW')"
            " AND "
            "(schema_version IN (3,4) OR (risk_assessment_id IS NULL AND "
            "action_stage <> 'ASSESSMENT')) AND "
            "evidence->>'schema_version' = schema_version::text AND "
            "(risk_assessment_id IS NULL OR "
            "evidence->'risk'->>'assessment_id' = "
            "risk_assessment_id::text) AND "
            "record_sha256 IS NOT NULL AND record_sha256 ~ '^[0-9a-f]{64}$' AND "
            "evidence->>'event_id' IS NOT NULL AND "
            "evidence->>'event_id' = id::text AND "
            "evidence->>'session_id' = session_id::text AND "
            "evidence->>'agent_id' = agent_id::text AND "
            "evidence->>'event_type' = event_type AND "
            "evidence->'trace'->>'trace_id' = trace_id AND "
            "evidence->'trace'->>'span_id' = span_id)),false)",
            name="versioned_evidence",
        ),
        Index("ix_events_trace_id", "trace_id"),
        ForeignKeyConstraint(
            ["risk_assessment_id", "session_id", "agent_id"],
            [
                "risk_assessments.id",
                "risk_assessments.session_id",
                "risk_assessments.agent_id",
            ],
            ondelete="RESTRICT",
            name="fk_events_risk_identity",
        ),
        Index(
            "uq_events_invocation_stage",
            "session_id",
            "invocation_id",
            "action_stage",
            unique=True,
            postgresql_where=text(
                "schema_version IN (2,3,4) AND invocation_id IS NOT NULL"
            ),
        ),
    )
    session_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    agent_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    sequence_number: Mapped[int] = mapped_column(Integer, nullable=False)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    schema_version: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, server_default="1"
    )
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    tool_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("tools.id", ondelete="RESTRICT")
    )
    resource_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("resources.id", ondelete="RESTRICT")
    )
    payload: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    trace_id: Mapped[str | None] = mapped_column(String(32))
    span_id: Mapped[str | None] = mapped_column(String(16))
    invocation_id: Mapped[UUID | None] = mapped_column(Uuid)
    action_stage: Mapped[str | None] = mapped_column(String(16))
    evidence: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    record_sha256: Mapped[str | None] = mapped_column(String(64))
    risk_assessment_id: Mapped[UUID | None] = mapped_column(Uuid)
