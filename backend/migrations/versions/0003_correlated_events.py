"""Add nullable legacy-compatible trace columns and guarded version-2 evidence."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0003_correlated_events"
down_revision = "0002_controlled_agent"
branch_labels = depends_on = None


def upgrade():
    # No invented historical identifiers: all pre-upgrade rows stay NULL/v1.
    op.add_column("agent_sessions", sa.Column("trace_id", sa.String(32)))
    op.add_column("agent_sessions", sa.Column("root_span_id", sa.String(16)))
    for column in (
        sa.Column("trace_id", sa.String(32)),
        sa.Column("span_id", sa.String(16)),
        sa.Column("invocation_id", sa.Uuid()),
        sa.Column("action_stage", sa.String(16)),
        sa.Column("evidence", JSONB(none_as_null=True)),
        sa.Column("record_sha256", sa.String(64)),
    ):
        op.add_column("events", column)
    op.drop_constraint(op.f("ck_events_schema_version"), "events", type_="check")
    op.create_check_constraint(
        op.f("ck_agent_sessions_trace_context"),
        "agent_sessions",
        "COALESCE(((trace_id IS NULL AND root_span_id IS NULL) OR "
        "(trace_id ~ '^[0-9a-f]{32}$' AND trace_id <> repeat('0',32) AND "
        "root_span_id ~ '^[0-9a-f]{16}$' AND root_span_id <> "
        "repeat('0',16))),false)",
    )
    op.create_check_constraint(
        op.f("ck_events_schema_version"), "events", "schema_version IN (1,2)"
    )
    op.create_check_constraint(
        op.f("ck_events_versioned_evidence"),
        "events",
        "COALESCE(((schema_version = 1 AND evidence IS NULL AND trace_id "
        "IS NULL AND span_id IS NULL AND invocation_id IS NULL AND "
        "action_stage IS NULL AND record_sha256 IS NULL) OR "
        "(schema_version = 2 AND evidence IS NOT NULL AND "
        "jsonb_typeof(evidence) = 'object' AND trace_id IS NOT NULL AND "
        "trace_id ~ '^[0-9a-f]{32}$' AND trace_id <> repeat('0',32) AND "
        "span_id IS NOT NULL AND span_id ~ '^[0-9a-f]{16}$' AND span_id <> "
        "repeat('0',16) AND action_stage IS NOT NULL AND action_stage IN "
        "('LIFECYCLE','PLAN','DECISION','REQUEST','START','OUTCOME') AND "
        "record_sha256 IS NOT NULL AND record_sha256 ~ '^[0-9a-f]{64}$' "
        "AND evidence->>'event_id' IS NOT NULL AND evidence->>'event_id' = "
        "id::text AND evidence->>'session_id' = session_id::text AND "
        "evidence->>'agent_id' = agent_id::text AND "
        "evidence->>'event_type' = event_type AND "
        "evidence->'trace'->>'trace_id' = trace_id AND "
        "evidence->'trace'->>'span_id' = span_id)),false)",
    )
    op.create_index("ix_events_trace_id", "events", ["trace_id"])
    op.create_index(
        "uq_events_invocation_stage",
        "events",
        ["session_id", "invocation_id", "action_stage"],
        unique=True,
        postgresql_where=sa.text("schema_version = 2 AND invocation_id IS NOT NULL"),
    )


def downgrade():
    connection = op.get_bind()
    if connection.scalar(
        sa.text("SELECT EXISTS (SELECT 1 FROM events WHERE schema_version = 2)")
    ):
        raise RuntimeError(
            "Version-2 evidence exists. Preserve it; refuse lossy downgrade."
        )
    op.drop_index("uq_events_invocation_stage", table_name="events")
    op.drop_index("ix_events_trace_id", table_name="events")
    op.drop_constraint(op.f("ck_events_versioned_evidence"), "events", type_="check")
    op.drop_constraint(op.f("ck_events_schema_version"), "events", type_="check")
    op.create_check_constraint(
        op.f("ck_events_schema_version"), "events", "schema_version = 1"
    )
    op.drop_constraint(
        op.f("ck_agent_sessions_trace_context"), "agent_sessions", type_="check"
    )
    for name in (
        "record_sha256",
        "evidence",
        "action_stage",
        "invocation_id",
        "span_id",
        "trace_id",
    ):
        op.drop_column("events", name)
    op.drop_column("agent_sessions", "root_span_id")
    op.drop_column("agent_sessions", "trace_id")
