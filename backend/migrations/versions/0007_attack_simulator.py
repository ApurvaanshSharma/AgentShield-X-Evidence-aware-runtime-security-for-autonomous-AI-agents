"""Append-only controlled scenario and actual outcome records; preserve history."""

import sqlalchemy as sa
from alembic import op

revision = "0007_attack_simulator"
down_revision = "0006_response_controls"
branch_labels = depends_on = None

TABLE_SQL = (
    """

CREATE TABLE attack_runs (
    session_id UUID NOT NULL,
    agent_id UUID NOT NULL,
    requester_id UUID NOT NULL,
    scenario_id VARCHAR(32) NOT NULL,
    report JSONB NOT NULL,
    record_sha256 VARCHAR(64) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    id UUID NOT NULL,
    CONSTRAINT pk_attack_runs PRIMARY KEY (id),
    CONSTRAINT fk_attack_run_session FOREIGN KEY(session_id, agent_id)
REFERENCES agent_sessions (id, agent_id) ON DELETE RESTRICT,
    CONSTRAINT uq_attack_runs_session UNIQUE (session_id),
    CONSTRAINT uq_attack_runs_identity UNIQUE (id, session_id),
    CONSTRAINT ck_attack_runs_report CHECK (jsonb_typeof(report)='object' AND
record_sha256 ~ '^[0-9a-f]{64}$')
)

    """,
    """
CREATE INDEX ix_attack_runs_scenario_id ON attack_runs (scenario_id)
    """,
    """

CREATE TABLE attack_outcomes (
    session_id UUID NOT NULL,
    report JSONB NOT NULL,
    record_sha256 VARCHAR(64) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    id UUID NOT NULL,
    CONSTRAINT pk_attack_outcomes PRIMARY KEY (id),
    CONSTRAINT fk_attack_outcome_run FOREIGN KEY(id, session_id) REFERENCES
attack_runs (id, session_id) ON DELETE RESTRICT,
    CONSTRAINT ck_attack_outcomes_report CHECK (jsonb_typeof(report)='object'
AND record_sha256 ~ '^[0-9a-f]{64}$')
)

    """,
)


def upgrade():
    for statement in TABLE_SQL:
        op.execute(statement)
    op.execute(
        "GRANT SELECT, INSERT ON attack_runs, attack_outcomes TO agentshieldx_app"
    )


def downgrade():
    if op.get_bind().scalar(
        sa.text(
            "SELECT EXISTS(SELECT 1 FROM attack_runs) OR "
            "EXISTS(SELECT 1 FROM attack_outcomes)"
        )
    ):
        raise RuntimeError("Scenario evidence exists; refuse lossy downgrade.")
    op.drop_table("attack_outcomes")
    op.drop_table("attack_runs")
