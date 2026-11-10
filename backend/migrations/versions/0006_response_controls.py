"""Durable response/approval/capability state; preserve all prior evidence."""

import sqlalchemy as sa
from alembic import op

revision = "0006_response_controls"
down_revision = "0005_evidence_projection"
branch_labels = depends_on = None

TABLE_SQL = (
    """
CREATE TABLE session_controls (
    agent_id UUID NOT NULL,
    requester_id UUID NOT NULL,
    revision INTEGER DEFAULT '0' NOT NULL,
    revoked_tools JSONB DEFAULT '[]' NOT NULL,
    active_elapsed_ms INTEGER DEFAULT '0' NOT NULL,
    segment_started_at TIMESTAMP WITH TIME ZONE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    id UUID NOT NULL,
    CONSTRAINT pk_session_controls PRIMARY KEY (id),
    CONSTRAINT fk_session_controls_identity FOREIGN KEY(id, agent_id) REFERENCES
agent_sessions (id, agent_id) ON DELETE RESTRICT,
    CONSTRAINT ck_session_controls_bounds CHECK (revision >= 0 AND
active_elapsed_ms BETWEEN 0 AND 60000),
    CONSTRAINT ck_session_controls_revocations CHECK
(jsonb_typeof(revoked_tools) = 'array')
)
    """,
    """
CREATE TABLE response_decisions (
    session_id UUID NOT NULL,
    agent_id UUID NOT NULL,
    invocation_id UUID NOT NULL,
    assessment_id UUID NOT NULL,
    phase VARCHAR(16) NOT NULL,
    effect VARCHAR(32) NOT NULL,
    report JSONB NOT NULL,
    record_sha256 VARCHAR(64) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    id UUID NOT NULL,
    CONSTRAINT pk_response_decisions PRIMARY KEY (id),
    CONSTRAINT fk_response_session_identity FOREIGN KEY(session_id, agent_id)
REFERENCES agent_sessions (id, agent_id) ON DELETE RESTRICT,
    CONSTRAINT fk_response_assessment_identity FOREIGN KEY(assessment_id,
session_id, agent_id) REFERENCES risk_assessments (id, session_id, agent_id) ON
DELETE RESTRICT,
    CONSTRAINT uq_response_identity UNIQUE (id, session_id, agent_id),
    CONSTRAINT uq_response_invocation_phase UNIQUE (session_id, invocation_id,
phase),
    CONSTRAINT ck_response_decisions_phase CHECK (phase IN
('INITIAL','NARROWED','RESUME')),
    CONSTRAINT ck_response_decisions_effect CHECK (effect IN
('ALLOW','MONITOR','APPROVAL_REQUIRED','RESTRICT','BLOCK')),
    CONSTRAINT ck_response_decisions_report CHECK (jsonb_typeof(report) =
'object' AND record_sha256 ~ '^[0-9a-f]{64}$')
)
    """,
    """
CREATE INDEX ix_response_decisions_session_id ON response_decisions (session_id)
    """,
    """
CREATE TABLE approvals (
    session_id UUID NOT NULL,
    agent_id UUID NOT NULL,
    invocation_id UUID NOT NULL,
    response_id UUID NOT NULL,
    requester_id UUID NOT NULL,
    state VARCHAR(16) DEFAULT 'PENDING' NOT NULL,
    expires_at TIMESTAMP WITH TIME ZONE NOT NULL,
    consumed_at TIMESTAMP WITH TIME ZONE,
    binding JSONB NOT NULL,
    record_sha256 VARCHAR(64) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    id UUID NOT NULL,
    CONSTRAINT pk_approvals PRIMARY KEY (id),
    CONSTRAINT fk_approvals_response_identity FOREIGN KEY(response_id,
session_id, agent_id) REFERENCES response_decisions (id, session_id, agent_id)
ON DELETE RESTRICT,
    CONSTRAINT uq_approvals_requester_identity UNIQUE (id, session_id,
requester_id),
    CONSTRAINT uq_approvals_invocation UNIQUE (session_id, invocation_id),
    CONSTRAINT ck_approvals_state CHECK (state IN
('PENDING','APPROVED','DENIED','EXPIRED','CONSUMED','CANCELLED')),
    CONSTRAINT ck_approvals_binding CHECK (jsonb_typeof(binding) = 'object' AND
record_sha256 ~ '^[0-9a-f]{64}$'),
    CONSTRAINT ck_approvals_consumption CHECK ((state = 'CONSUMED') =
(consumed_at IS NOT NULL)),
    CONSTRAINT ck_approvals_expiry CHECK (expires_at > created_at AND expires_at
<= created_at + interval '10 minutes'),
    CONSTRAINT uq_approvals_response_id UNIQUE (response_id)
)
    """,
    """
CREATE INDEX ix_approvals_session_id ON approvals (session_id)
    """,
    """
CREATE TABLE approval_reviews (
    approval_id UUID NOT NULL,
    session_id UUID NOT NULL,
    requester_id UUID NOT NULL,
    reviewer_id UUID NOT NULL,
    reviewer_role VARCHAR(16) NOT NULL,
    credential_revision VARCHAR(64) NOT NULL,
    decision VARCHAR(16) NOT NULL,
    reason VARCHAR(1000) NOT NULL,
    approval_sha256 VARCHAR(64) NOT NULL,
    record_sha256 VARCHAR(64) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    id UUID NOT NULL,
    CONSTRAINT pk_approval_reviews PRIMARY KEY (id),
    CONSTRAINT fk_approval_reviews_requester FOREIGN KEY(approval_id,
session_id, requester_id) REFERENCES approvals (id, session_id, requester_id) ON
DELETE RESTRICT,
    CONSTRAINT ck_approval_reviews_independent_reviewer CHECK (reviewer_id <>
requester_id),
    CONSTRAINT ck_approval_reviews_decision CHECK (decision IN
('APPROVED','DENIED') AND reviewer_role IN ('ADMIN','ANALYST')),
    CONSTRAINT ck_approval_reviews_reason CHECK (length(trim(reason)) BETWEEN 8
AND 1000 AND record_sha256 ~ '^[0-9a-f]{64}$'),
    CONSTRAINT uq_approval_reviews_approval_id UNIQUE (approval_id)
)
    """,
    """
CREATE TABLE capability_changes (
    session_id UUID NOT NULL,
    agent_id UUID NOT NULL,
    revision INTEGER NOT NULL,
    kind VARCHAR(16) NOT NULL,
    snapshot JSONB NOT NULL,
    record_sha256 VARCHAR(64) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
    id UUID NOT NULL,
    CONSTRAINT pk_capability_changes PRIMARY KEY (id),
    CONSTRAINT fk_capability_changes_session FOREIGN KEY(session_id, agent_id)
REFERENCES agent_sessions (id, agent_id) ON DELETE RESTRICT,
    CONSTRAINT uq_capability_changes_revision UNIQUE (session_id, revision),
    CONSTRAINT ck_capability_changes_revision CHECK (revision > 0 AND kind IN
('RESTRICT','RESET')),
    CONSTRAINT ck_capability_changes_snapshot CHECK (jsonb_typeof(snapshot) =
'object' AND record_sha256 ~ '^[0-9a-f]{64}$')
)
    """,
    """
CREATE INDEX ix_capability_changes_session_id ON capability_changes (session_id)
    """,
)

V4_CHECK = (
    "COALESCE(((schema_version = 1 AND evidence IS NULL AND trace_id "
    "IS NULL AND span_id IS NULL AND invocation_id IS NULL AND "
    "action_stage IS NULL AND record_sha256 IS NULL AND "
    "risk_assessment_id IS NULL) OR (schema_version IN (2,3,4) AND "
    "evidence IS NOT NULL AND jsonb_typeof(evidence) = 'object' AND "
    "trace_id IS NOT NULL AND trace_id ~ '^[0-9a-f]{32}$' AND "
    "trace_id <> repeat('0',32) AND span_id IS NOT NULL AND span_id ~"
    " '^[0-9a-f]{16}$' AND span_id <> repeat('0',16) AND action_stage"
    " IS NOT NULL AND action_stage IN "
    "('LIFECYCLE','PLAN','ASSESSMENT','DECISION','REQ"
    "UEST','START','OUTCOME','CONTROL','REVIEW','NARR"
    "OW')"
    " AND (schema_version IN (3,4) OR (risk_assessment_id IS NULL AND"
    " action_stage <> 'ASSESSMENT')) AND evidence->>'schema_version' "
    "= schema_version::text AND (risk_assessment_id IS NULL OR "
    "evidence->'risk'->>'assessment_id' = risk_assessment_id::text) "
    "AND record_sha256 IS NOT NULL AND record_sha256 ~ "
    "'^[0-9a-f]{64}$' AND evidence->>'event_id' IS NOT NULL AND "
    "evidence->>'event_id' = id::text AND evidence->>'session_id' = "
    "session_id::text AND evidence->>'agent_id' = agent_id::text AND "
    "evidence->>'event_type' = event_type AND "
    "evidence->'trace'->>'trace_id' = trace_id AND "
    "evidence->'trace'->>'span_id' = span_id)),false)"
)
V3_CHECK = (
    "COALESCE(((schema_version = 1 AND evidence IS NULL AND trace_id "
    "IS NULL AND span_id IS NULL AND invocation_id IS NULL AND "
    "action_stage IS NULL AND record_sha256 IS NULL AND "
    "risk_assessment_id IS NULL) OR (schema_version IN (2,3) AND "
    "evidence IS NOT NULL AND jsonb_typeof(evidence) = 'object' AND "
    "trace_id IS NOT NULL AND trace_id ~ '^[0-9a-f]{32}$' AND "
    "trace_id <> repeat('0',32) AND span_id IS NOT NULL AND span_id ~"
    " '^[0-9a-f]{16}$' AND span_id <> repeat('0',16) AND action_stage"
    " IS NOT NULL AND action_stage IN "
    "('LIFECYCLE','PLAN','ASSESSMENT','DECISION','REQUEST','START','OUTCOME')"
    " AND (schema_version = 3 OR (risk_assessment_id IS NULL AND "
    "action_stage <> 'ASSESSMENT')) AND evidence->>'schema_version' ="
    " schema_version::text AND (risk_assessment_id IS NULL OR "
    "evidence->'risk'->>'assessment_id' = risk_assessment_id::text) "
    "AND record_sha256 IS NOT NULL AND record_sha256 ~ "
    "'^[0-9a-f]{64}$' AND evidence->>'event_id' IS NOT NULL AND "
    "evidence->>'event_id' = id::text AND evidence->>'session_id' = "
    "session_id::text AND evidence->>'agent_id' = agent_id::text AND "
    "evidence->>'event_type' = event_type AND "
    "evidence->'trace'->>'trace_id' = trace_id AND "
    "evidence->'trace'->>'span_id' = span_id)),false)"
)


def checks(version, evidence, predicate, status):
    op.drop_constraint(op.f("ck_events_schema_version"), "events", type_="check")
    op.drop_constraint(op.f("ck_events_versioned_evidence"), "events", type_="check")
    op.create_check_constraint(op.f("ck_events_schema_version"), "events", version)
    op.create_check_constraint(op.f("ck_events_versioned_evidence"), "events", evidence)
    op.drop_index("uq_events_invocation_stage", table_name="events")
    op.create_index(
        "uq_events_invocation_stage",
        "events",
        ["session_id", "invocation_id", "action_stage"],
        unique=True,
        postgresql_where=sa.text(predicate),
    )
    op.drop_constraint(
        op.f("ck_agent_sessions_status"), "agent_sessions", type_="check"
    )
    op.create_check_constraint(
        op.f("ck_agent_sessions_status"), "agent_sessions", status
    )


def upgrade():
    op.alter_column(
        "agent_sessions", "status", existing_type=sa.String(9), type_=sa.String(16)
    )
    for statement in TABLE_SQL:
        op.execute(statement)
    op.execute(
        "GRANT SELECT, INSERT ON response_decisions, approval_reviews, "
        "capability_changes TO agentshieldx_app"
    )
    op.execute(
        "GRANT SELECT, INSERT ON session_controls, approvals TO agentshieldx_app"
    )
    op.execute(
        "GRANT UPDATE(revision,revoked_tools,active_elapsed_ms,"
        "segment_started_at) ON session_controls TO agentshieldx_app"
    )
    op.execute("GRANT UPDATE(state,consumed_at) ON approvals TO agentshieldx_app")
    checks(
        "schema_version IN (1,2,3,4)",
        V4_CHECK,
        "schema_version IN (2,3,4) AND invocation_id IS NOT NULL",
        "status IN ('CREATED','RUNNING','COMPLETED','FAILED',"
        "'CANCELLED','WAITING_APPROVAL')",
    )


def downgrade():
    if op.get_bind().scalar(
        sa.text(
            "SELECT EXISTS(SELECT 1 FROM session_controls) OR "
            "EXISTS(SELECT 1 FROM response_decisions) OR "
            "EXISTS(SELECT 1 FROM approvals) OR "
            "EXISTS(SELECT 1 FROM events WHERE schema_version=4)"
        )
    ):
        raise RuntimeError("Control/version-4 evidence exists; refuse lossy downgrade.")
    checks(
        "schema_version IN (1,2,3)",
        V3_CHECK,
        "schema_version IN (2,3) AND invocation_id IS NOT NULL",
        "status IN ('CREATED','RUNNING','COMPLETED','FAILED','CANCELLED')",
    )
    for name in (
        "capability_changes",
        "approval_reviews",
        "approvals",
        "response_decisions",
        "session_controls",
    ):
        op.drop_table(name)
    op.alter_column(
        "agent_sessions", "status", existing_type=sa.String(16), type_=sa.String(9)
    )
