"""Retain active time for the existing native 180-second session budget."""

import sqlalchemy as sa
from alembic import op

revision = "0009_pipeline_active_time"
down_revision = "0008_pipeline_budget"
branch_labels = depends_on = None


def upgrade():
    op.execute("SET LOCAL lock_timeout = '3s'")
    op.drop_constraint(
        op.f("ck_session_controls_bounds"), "session_controls", type_="check"
    )
    op.create_check_constraint(
        op.f("ck_session_controls_bounds"),
        "session_controls",
        "revision >= 0 AND active_elapsed_ms BETWEEN 0 AND 180000",
    )


def downgrade():
    if op.get_bind().scalar(
        sa.text(
            "SELECT EXISTS (SELECT 1 FROM session_controls "
            "WHERE active_elapsed_ms > 60000)"
        )
    ):
        raise RuntimeError(
            "Pipeline active-time history exceeds 60 seconds; downgrade refused "
            "without a separate preservation plan."
        )
    op.execute("SET LOCAL lock_timeout = '3s'")
    op.drop_constraint(
        op.f("ck_session_controls_bounds"), "session_controls", type_="check"
    )
    op.create_check_constraint(
        op.f("ck_session_controls_bounds"),
        "session_controls",
        "revision >= 0 AND active_elapsed_ms BETWEEN 0 AND 60000",
    )
