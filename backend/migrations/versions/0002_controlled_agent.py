"""Add bounded execution state without changing any existing fixture identities."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0002_controlled_agent"
down_revision = "0001_foundation"
branch_labels = None
depends_on = None


def upgrade():
    for column in (
        sa.Column("max_steps", sa.SmallInteger(), nullable=False, server_default="8"),
        sa.Column(
            "timeout_seconds", sa.SmallInteger(), nullable=False, server_default="15"
        ),
        sa.Column("steps_used", sa.SmallInteger(), nullable=False, server_default="0"),
        sa.Column(
            "execution_config",
            JSONB(),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("stop_reason", sa.String(64), nullable=True),
        sa.Column("final_output", sa.Text(), nullable=True),
        sa.Column("artifact_id", sa.Uuid(), nullable=True),
    ):
        op.add_column("agent_sessions", column)
    for name, condition in (
        ("max_steps", "max_steps BETWEEN 1 AND 20"),
        ("timeout_seconds", "timeout_seconds BETWEEN 1 AND 60"),
        ("steps_used", "steps_used BETWEEN 0 AND max_steps"),
        ("execution_config", "jsonb_typeof(execution_config) = 'object'"),
    ):
        op.create_check_constraint(
            op.f(f"ck_agent_sessions_{name}"), "agent_sessions", condition
        )


def downgrade():
    for name in ("execution_config", "steps_used", "timeout_seconds", "max_steps"):
        op.drop_constraint(
            op.f(f"ck_agent_sessions_{name}"), "agent_sessions", type_="check"
        )
    for name in (
        "artifact_id",
        "final_output",
        "stop_reason",
        "finished_at",
        "started_at",
        "execution_config",
        "steps_used",
        "timeout_seconds",
        "max_steps",
    ):
        op.drop_column("agent_sessions", name)
