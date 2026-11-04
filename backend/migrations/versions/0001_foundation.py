"""Create the five foundation entities and limited application grants."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0001_foundation"
down_revision = None
branch_labels = None
depends_on = None


def identity():
    return sa.Column("id", sa.Uuid(), nullable=False)


def created_at():
    return sa.Column(
        "created_at",
        sa.DateTime(timezone=True),
        server_default=sa.text("now()"),
        nullable=False,
    )


def upgrade() -> None:
    op.create_table(
        "agents",
        identity(),
        created_at(),
        sa.Column("slug", sa.String(64), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("provider", sa.String(32), server_default="mock", nullable=False),
        sa.Column("status", sa.String(10), server_default="REGISTERED", nullable=False),
        sa.CheckConstraint(
            "length(trim(slug)) > 0", name=op.f("ck_agents_nonblank_slug")
        ),
        sa.CheckConstraint(
            "status IN ('REGISTERED', 'DISABLED')", name=op.f("ck_agents_status")
        ),
        sa.CheckConstraint(
            "provider IN ('mock', 'local_llm')", name=op.f("ck_agents_provider")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_agents")),
        sa.UniqueConstraint("slug", name=op.f("uq_agents_slug")),
    )
    op.create_table(
        "tools",
        identity(),
        created_at(),
        sa.Column("slug", sa.String(64), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("status", sa.String(9), server_default="PLANNED", nullable=False),
        sa.CheckConstraint(
            "length(trim(slug)) > 0", name=op.f("ck_tools_nonblank_slug")
        ),
        sa.CheckConstraint(
            "status IN ('PLANNED', 'AVAILABLE', 'DISABLED')",
            name=op.f("ck_tools_status"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_tools")),
        sa.UniqueConstraint("slug", name=op.f("uq_tools_slug")),
    )
    op.create_table(
        "resources",
        identity(),
        created_at(),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("uri", sa.String(512), nullable=False),
        sa.Column("group_name", sa.String(64), nullable=False),
        sa.Column("resource_type", sa.String(32), nullable=False),
        sa.Column("sensitivity", sa.String(12), nullable=False),
        sa.Column("status", sa.String(10), server_default="REGISTERED", nullable=False),
        sa.CheckConstraint(
            "length(trim(uri)) > 0", name=op.f("ck_resources_nonblank_uri")
        ),
        sa.CheckConstraint(
            "sensitivity IN ('PUBLIC', 'INTERNAL', 'CONFIDENTIAL', 'RESTRICTED')",
            name=op.f("ck_resources_sensitivity"),
        ),
        sa.CheckConstraint(
            "status IN ('REGISTERED', 'AVAILABLE', 'DISABLED')",
            name=op.f("ck_resources_status"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_resources")),
        sa.UniqueConstraint("uri", name=op.f("uq_resources_uri")),
    )
    op.create_table(
        "agent_sessions",
        identity(),
        created_at(),
        sa.Column("agent_id", sa.Uuid(), nullable=False),
        sa.Column("goal", sa.Text(), nullable=False),
        sa.Column("status", sa.String(9), server_default="CREATED", nullable=False),
        sa.Column(
            "is_fixture", sa.Boolean(), server_default=sa.text("false"), nullable=False
        ),
        sa.CheckConstraint(
            "length(trim(goal)) > 0", name=op.f("ck_agent_sessions_nonblank_goal")
        ),
        sa.CheckConstraint(
            "status IN ('CREATED', 'RUNNING', 'COMPLETED', 'FAILED', 'CANCELLED')",
            name=op.f("ck_agent_sessions_status"),
        ),
        sa.ForeignKeyConstraint(
            ["agent_id"],
            ["agents.id"],
            ondelete="RESTRICT",
            name=op.f("fk_agent_sessions_agent_id_agents"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_agent_sessions")),
        sa.UniqueConstraint("id", "agent_id", name="uq_agent_sessions_identity"),
    )
    op.create_index("ix_agent_sessions_agent_id", "agent_sessions", ["agent_id"])
    op.create_table(
        "events",
        identity(),
        sa.Column("session_id", sa.Uuid(), nullable=False),
        sa.Column("agent_id", sa.Uuid(), nullable=False),
        sa.Column("sequence_number", sa.Integer(), nullable=False),
        sa.Column("event_type", sa.String(64), nullable=False),
        sa.Column(
            "schema_version", sa.SmallInteger(), server_default="1", nullable=False
        ),
        sa.Column(
            "timestamp",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("tool_id", sa.Uuid(), nullable=True),
        sa.Column("resource_id", sa.Uuid(), nullable=True),
        sa.Column(
            "payload",
            postgresql.JSONB(),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "sequence_number > 0", name=op.f("ck_events_positive_sequence")
        ),
        sa.CheckConstraint("schema_version = 1", name=op.f("ck_events_schema_version")),
        sa.CheckConstraint(
            "length(trim(event_type)) > 0", name=op.f("ck_events_nonblank_type")
        ),
        sa.CheckConstraint(
            "jsonb_typeof(payload) = 'object'", name=op.f("ck_events_object_payload")
        ),
        sa.ForeignKeyConstraint(
            ["session_id", "agent_id"],
            ["agent_sessions.id", "agent_sessions.agent_id"],
            ondelete="RESTRICT",
            name="fk_events_session_agent",
        ),
        sa.ForeignKeyConstraint(
            ["tool_id"],
            ["tools.id"],
            ondelete="RESTRICT",
            name=op.f("fk_events_tool_id_tools"),
        ),
        sa.ForeignKeyConstraint(
            ["resource_id"],
            ["resources.id"],
            ondelete="RESTRICT",
            name=op.f("fk_events_resource_id_resources"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_events")),
        sa.UniqueConstraint(
            "session_id", "sequence_number", name="uq_events_session_sequence"
        ),
    )
    op.execute(
        "GRANT SELECT, INSERT, UPDATE, DELETE ON "
        "agents, agent_sessions, tools, resources TO agentshieldx_app"
    )
    op.execute("GRANT SELECT, INSERT ON events TO agentshieldx_app")
    op.execute("GRANT SELECT ON alembic_version TO agentshieldx_app")


def downgrade() -> None:
    op.drop_table("events")
    op.drop_index("ix_agent_sessions_agent_id", table_name="agent_sessions")
    op.drop_table("agent_sessions")
    op.drop_table("resources")
    op.drop_table("tools")
    op.drop_table("agents")
