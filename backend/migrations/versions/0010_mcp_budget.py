"""Allow the bounded 180-second budget for MCP-driven sessions too.

Ordinary sessions stay at 1-60 seconds. As with the native pipeline (0008), a
larger budget is accepted only for rows whose execution_config names the
reviewed external driver version; the client's model time counts toward it."""

import sqlalchemy as sa
from alembic import op

revision = "0010_mcp_budget"
down_revision = "0009_pipeline_active_time"
branch_labels = depends_on = None

PREVIOUS = (
    "(timeout_seconds BETWEEN 1 AND 60) OR "
    "(timeout_seconds BETWEEN 61 AND 180 AND "
    "COALESCE(execution_config #>> '{pipeline,version}','') = 'native-public-data-v1')"
)
CONDITION = (
    "(timeout_seconds BETWEEN 1 AND 60) OR "
    "(timeout_seconds BETWEEN 61 AND 180 AND ("
    "COALESCE(execution_config #>> '{pipeline,version}','') = 'native-public-data-v1'"
    " OR COALESCE(execution_config #>> '{external_driver,version}','')"
    " = 'mcp-adapter-v1'))"
)


def replace(condition):
    op.execute("SET LOCAL lock_timeout = '3s'")
    op.drop_constraint(
        op.f("ck_agent_sessions_timeout_seconds"), "agent_sessions", type_="check"
    )
    op.create_check_constraint(
        op.f("ck_agent_sessions_timeout_seconds"), "agent_sessions", condition
    )


def upgrade():
    replace(CONDITION)


def downgrade():
    # Retain history rather than truncating budgets or deleting MCP sessions.
    if op.get_bind().scalar(
        sa.text(
            "SELECT EXISTS (SELECT 1 FROM agent_sessions WHERE timeout_seconds > 60 "
            "AND COALESCE(execution_config #>> '{external_driver,version}','')"
            " = 'mcp-adapter-v1')"
        )
    ):
        raise RuntimeError(
            "MCP session history uses larger budgets; downgrade refused without "
            "a separate preservation plan."
        )
    replace(PREVIOUS)
