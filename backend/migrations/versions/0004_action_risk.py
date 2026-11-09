"""Frozen additive risk DDL; refuse lossy downgrade with retained evidence."""

import sqlalchemy as sa
from alembic import op

revision = "0004_action_risk"
down_revision = "0003_correlated_events"
branch_labels = depends_on = None

RISK_TABLE_SQL = (
    "\nCREATE TABLE risk_assessments (\n        session_id UUID NOT"
    " NULL, \n        agent_id UUID NOT NULL, \n        "
    "invocation_id UUID NOT NULL, \n        action_sequence "
    "SMALLINT NOT NULL, \n        model_version VARCHAR(32) NOT "
    "NULL, \n        configuration_sha256 VARCHAR(64) NOT NULL,"
    " \n        completeness VARCHAR(32) NOT NULL, \n        score "
    "SMALLINT, \n        provisional_score SMALLINT NOT NULL,"
    " \n        score_lower SMALLINT NOT NULL, \n        "
    "score_upper SMALLINT NOT NULL, \n        report JSONB NOT "
    "NULL, \n        record_sha256 VARCHAR(64) NOT NULL, \n        "
    "created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,"
    " \n        id UUID NOT NULL, \n        CONSTRAINT "
    "pk_risk_assessments PRIMARY KEY (id), \n        CONSTRAINT "
    "fk_risk_assessments_session_agent FOREIGN KEY(session_id, "
    "agent_id) REFERENCES agent_sessions (id, agent_id) ON DELETE"
    " RESTRICT, \n        CONSTRAINT uq_risk_assessments_identity "
    "UNIQUE (id, session_id, agent_id), \n        CONSTRAINT "
    "uq_risk_assessments_invocation UNIQUE (session_id, "
    "invocation_id), \n        CONSTRAINT "
    "uq_risk_assessments_sequence UNIQUE (session_id, "
    "action_sequence), \n        CONSTRAINT "
    "ck_risk_assessments_action_sequence CHECK (action_sequence "
    "BETWEEN 1 AND 20), \n        CONSTRAINT "
    "ck_risk_assessments_model_version CHECK (model_version = "
    "'RISK-v0.1'), \n        CONSTRAINT ck_risk_assessments_hashes"
    " CHECK (configuration_sha256 ~ '^[0-9a-f]{64}$' AND "
    "record_sha256 ~ '^[0-9a-f]{64}$'), \n        CONSTRAINT "
    "ck_risk_assessments_object_report CHECK "
    "(jsonb_typeof(report) = 'object'), \n        CONSTRAINT "
    "ck_risk_assessments_scores CHECK (COALESCE((score_lower "
    "BETWEEN 0 AND 100 AND score_upper BETWEEN score_lower AND "
    "100 AND provisional_score = score_lower AND ((completeness ="
    " 'COMPLETE' AND score IS NOT NULL AND score = "
    "provisional_score AND score_lower = score_upper) OR "
    "(completeness = 'SEQUENCE_PENDING' AND score IS "
    "NULL))),false))\n)\n\n"
)
V3_CHECK = (
    "COALESCE(((schema_version = 1 AND evidence IS NULL AND "
    "trace_id IS NULL AND span_id IS NULL AND invocation_id IS "
    "NULL AND action_stage IS NULL AND record_sha256 IS NULL AND "
    "risk_assessment_id IS NULL) OR (schema_version IN (2,3) AND "
    "evidence IS NOT NULL AND jsonb_typeof(evidence) = 'object' "
    "AND trace_id IS NOT NULL AND trace_id ~ '^[0-9a-f]{32}$' AND"
    " trace_id <> repeat('0',32) AND span_id IS NOT NULL AND "
    "span_id ~ '^[0-9a-f]{16}$' AND span_id <> repeat('0',16) AND"
    " action_stage IS NOT NULL AND action_stage IN "
    "('LIFECYCLE','PLAN','ASSESSMENT','DECISION','REQUEST','START','OUTCOME')"
    " AND (schema_version = 3 OR (risk_assessment_id IS NULL AND "
    "action_stage <> 'ASSESSMENT')) AND "
    "evidence->>'schema_version' = schema_version::text AND "
    "(risk_assessment_id IS NULL OR "
    "evidence->'risk'->>'assessment_id' = "
    "risk_assessment_id::text) AND record_sha256 IS NOT NULL AND "
    "record_sha256 ~ '^[0-9a-f]{64}$' AND evidence->>'event_id' "
    "IS NOT NULL AND evidence->>'event_id' = id::text AND "
    "evidence->>'session_id' = session_id::text AND "
    "evidence->>'agent_id' = agent_id::text AND "
    "evidence->>'event_type' = event_type AND "
    "evidence->'trace'->>'trace_id' = trace_id AND "
    "evidence->'trace'->>'span_id' = span_id)),false)"
)
V2_CHECK = (
    "COALESCE(((schema_version = 1 AND evidence IS NULL AND "
    "trace_id IS NULL AND span_id IS NULL AND invocation_id IS "
    "NULL AND action_stage IS NULL AND record_sha256 IS NULL) OR "
    "(schema_version = 2 AND evidence IS NOT NULL AND "
    "jsonb_typeof(evidence) = 'object' AND trace_id IS NOT NULL "
    "AND trace_id ~ '^[0-9a-f]{32}$' AND trace_id <> "
    "repeat('0',32) AND span_id IS NOT NULL AND span_id ~ "
    "'^[0-9a-f]{16}$' AND span_id <> repeat('0',16) AND "
    "action_stage IS NOT NULL AND action_stage IN "
    "('LIFECYCLE','PLAN','DECISION','REQUEST','START','OUTCOME') "
    "AND record_sha256 IS NOT NULL AND record_sha256 ~ "
    "'^[0-9a-f]{64}$' AND evidence->>'event_id' IS NOT NULL AND "
    "evidence->>'event_id' = id::text AND evidence->>'session_id'"
    " = session_id::text AND evidence->>'agent_id' = "
    "agent_id::text AND evidence->>'event_type' = event_type AND "
    "evidence->'trace'->>'trace_id' = trace_id AND "
    "evidence->'trace'->>'span_id' = span_id)),false)"
)


def upgrade():
    op.execute(RISK_TABLE_SQL)
    op.execute("GRANT SELECT, INSERT ON risk_assessments TO agentshieldx_app")
    op.add_column("events", sa.Column("risk_assessment_id", sa.Uuid()))
    op.create_foreign_key(
        "fk_events_risk_identity",
        "events",
        "risk_assessments",
        ["risk_assessment_id", "session_id", "agent_id"],
        ["id", "session_id", "agent_id"],
        ondelete="RESTRICT",
    )
    _checks("schema_version IN (1,2,3)", V3_CHECK)
    _index("schema_version IN (2,3) AND invocation_id IS NOT NULL")


def _checks(version, evidence):
    for name in ("ck_events_schema_version", "ck_events_versioned_evidence"):
        op.drop_constraint(op.f(name), "events", type_="check")
    op.create_check_constraint(op.f("ck_events_schema_version"), "events", version)
    op.create_check_constraint(op.f("ck_events_versioned_evidence"), "events", evidence)


def _index(predicate):
    op.drop_index("uq_events_invocation_stage", table_name="events")
    op.create_index(
        "uq_events_invocation_stage",
        "events",
        ["session_id", "invocation_id", "action_stage"],
        unique=True,
        postgresql_where=sa.text(predicate),
    )


def downgrade():
    if op.get_bind().scalar(
        sa.text(
            "SELECT EXISTS(SELECT 1 FROM risk_assessments) OR "
            "EXISTS(SELECT 1 FROM events WHERE schema_version = 3)"
        )
    ):
        raise RuntimeError(
            "Risk/version-3 evidence exists. Preserve it; refuse lossy downgrade."
        )
    _checks("schema_version IN (1,2)", V2_CHECK)
    _index("schema_version = 2 AND invocation_id IS NOT NULL")
    op.drop_constraint("fk_events_risk_identity", "events", type_="foreignkey")
    op.drop_column("events", "risk_assessment_id")
    op.drop_table("risk_assessments")
