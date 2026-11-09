"""Recoverable graph projection and immutable finding index; no old evidence edits."""

import sqlalchemy as sa
from alembic import op

revision = "0005_evidence_projection"
down_revision = "0004_action_risk"
branch_labels = depends_on = None


def upgrade():
    op.create_unique_constraint(
        "uq_events_identity", "events", ["id", "session_id", "agent_id"]
    )
    op.execute("""
        CREATE TABLE graph_control (
          id uuid CONSTRAINT pk_graph_control PRIMARY KEY,
          namespace varchar(64) NOT NULL,
          owner_id uuid,
          generation integer DEFAULT 1 NOT NULL,
          CONSTRAINT ck_graph_control_singleton CHECK (id =
            '8cd2b9e8-e86a-5c54-b560-a2a28e24515a'::uuid),
          CONSTRAINT ck_graph_control_generation CHECK (generation BETWEEN 1 AND 100),
          CONSTRAINT ck_graph_control_namespace CHECK (namespace IN
            ('agentshieldx-evidence-v1','agentshieldx-evidence-test-v1'))
        )
    """)
    op.execute("""
        INSERT INTO graph_control(id,namespace)
        VALUES ('8cd2b9e8-e86a-5c54-b560-a2a28e24515a','agentshieldx-evidence-v1')
    """)
    op.execute("""
        CREATE TABLE graph_jobs (
          id uuid CONSTRAINT pk_graph_jobs PRIMARY KEY,
          session_id uuid NOT NULL, agent_id uuid NOT NULL,
          generation integer DEFAULT 1 NOT NULL,
          status varchar(16) DEFAULT 'PENDING' NOT NULL,
          attempts integer DEFAULT 0 NOT NULL,
          last_error varchar(64), projected_at timestamptz, manifest_sha256 varchar(64),
          CONSTRAINT fk_graph_jobs_event_identity FOREIGN KEY(id,session_id,agent_id)
            REFERENCES events(id,session_id,agent_id) ON DELETE RESTRICT,
          CONSTRAINT ck_graph_jobs_status CHECK(status IN ('PENDING','PROJECTED')),
          CONSTRAINT ck_graph_jobs_bounds CHECK(generation BETWEEN 1 AND 100 AND
            attempts >= 0),
          CONSTRAINT ck_graph_jobs_state CHECK((status = 'PENDING' AND projected_at IS
            NULL AND manifest_sha256 IS NULL) OR
            (status = 'PROJECTED' AND projected_at IS NOT NULL AND manifest_sha256 ~
            '^[0-9a-f]{64}$'))
        )
    """)
    op.create_index("ix_graph_jobs_session_id", "graph_jobs", ["session_id"])
    op.execute("""
        INSERT INTO graph_jobs(id,session_id,agent_id)
          SELECT id,session_id,agent_id FROM events
    """)
    op.execute("""
        CREATE TABLE security_incidents (
          id uuid CONSTRAINT pk_security_incidents PRIMARY KEY,
          created_at timestamptz DEFAULT now() NOT NULL,
          session_id uuid NOT NULL, agent_id uuid NOT NULL,
          trigger_event_id uuid NOT NULL
            CONSTRAINT uq_security_incidents_trigger_event_id UNIQUE,
          assessment_id uuid NOT NULL
            CONSTRAINT uq_security_incidents_assessment_id UNIQUE,
          capture_basis varchar(64) NOT NULL, snapshot jsonb NOT NULL, record_sha256
            varchar(64) NOT NULL,
          CONSTRAINT fk_incidents_event_identity FOREIGN
            KEY(trigger_event_id,session_id,agent_id)
            REFERENCES events(id,session_id,agent_id) ON DELETE RESTRICT,
          CONSTRAINT fk_incidents_risk_identity FOREIGN
            KEY(assessment_id,session_id,agent_id)
            REFERENCES risk_assessments(id,session_id,agent_id) ON DELETE RESTRICT,
          CONSTRAINT ck_security_incidents_capture_basis CHECK(capture_basis IN
            ('RECORDED_AT_ASSESSMENT','RECONSTRUCTED_FROM_RECORDED_MATCH')),
          CONSTRAINT ck_security_incidents_snapshot CHECK(jsonb_typeof(snapshot) =
            'object' AND record_sha256 ~ '^[0-9a-f]{64}$')
        )
    """)
    op.create_index(
        "ix_security_incidents_session_id", "security_incidents", ["session_id"]
    )
    op.execute(
        "GRANT SELECT, INSERT, UPDATE ON graph_control, graph_jobs TO agentshieldx_app"
    )
    op.execute("GRANT SELECT, INSERT ON security_incidents TO agentshieldx_app")


def downgrade():
    if op.get_bind().scalar(
        sa.text(
            "SELECT EXISTS(SELECT 1 FROM graph_jobs) OR EXISTS(SELECT 1 FROM "
            "security_incidents)"
        )
    ):
        raise RuntimeError(
            "Projection/finding evidence exists. Refuse lossy downgrade."
        )
    op.drop_table("security_incidents")
    op.drop_table("graph_jobs")
    op.drop_table("graph_control")
    op.drop_constraint("uq_events_identity", "events", type_="unique")
