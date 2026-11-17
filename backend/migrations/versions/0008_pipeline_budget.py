"""Allow a bounded native pipeline budget without widening ordinary sessions."""

import sqlalchemy as sa
from alembic import op

revision = "0008_pipeline_budget"
down_revision = "0007_attack_simulator"
branch_labels = depends_on = None

CONDITION = (
    "(timeout_seconds BETWEEN 1 AND 60) OR "
    "(timeout_seconds BETWEEN 61 AND 180 AND "
    "COALESCE(execution_config #>> '{pipeline,version}','') = 'native-public-data-v1')"
)


def upgrade():
    op.execute("SET LOCAL lock_timeout = '3s'")
    op.drop_constraint(
        op.f("ck_agent_sessions_timeout_seconds"), "agent_sessions", type_="check"
    )
    op.create_check_constraint(
        op.f("ck_agent_sessions_timeout_seconds"), "agent_sessions", CONDITION
    )


def downgrade():
    # Retain history rather than truncating budgets or deleting pipeline sessions.
    if op.get_bind().scalar(
        sa.text(
            "SELECT EXISTS (SELECT 1 FROM agent_sessions WHERE timeout_seconds > 60)"
        )
    ):
        raise RuntimeError(
            "Pipeline history uses larger budgets; downgrade refused without "
            "a separate preservation plan."
        )
    op.drop_constraint(
        op.f("ck_agent_sessions_timeout_seconds"), "agent_sessions", type_="check"
    )
    op.create_check_constraint(
        op.f("ck_agent_sessions_timeout_seconds"),
        "agent_sessions",
        "timeout_seconds BETWEEN 1 AND 60",
    )
