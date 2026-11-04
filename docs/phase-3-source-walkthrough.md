# Phase 3 complete source walkthrough

Prepared 4 November 2026. This is the complete Phase 3 snapshot, including important changed files. Live source links are authoritative after later phases. Do not copy this historical snapshot over later work.

Read [the beginner guide](phase-3-guide.md) first for concepts, relationships, commands, expected output, failure handling, and tests. Each section below gives its exact create/replace path, purpose, complete contents, and important source line explanations. Line numbers refer to that file, starting at 1; the copyable code itself has no added line numbers.

Python reading key: imports connect modules; a class groups fields/behavior; `Mapped[...]` declares a stored value type; `mapped_column` declares SQL storage/constraints/defaults; `with` guarantees cleanup; `yield` lends a resource to a caller; `select` prepares a parameterized query; `flush` sends pending changes within the transaction; `commit` makes them durable; rollback undoes uncommitted work. An HTTP response model validates output rather than creating database rows.

Verification: run the individually explained commands in the guide. Backend tests cover the mappings/migrations/catalogs, frontend checks cover the retained health flow, and the lifecycle verifier proves actual failure/recovery. No active .env, generated dependency tree, or database contents are reproduced here.

## .env.example

Create/replace this file: `C:/Agent-ShieldX/.env.example`

[Open current file](../.env.example)

Safe configuration contract. Passwords are deliberately blank. Root settings load implemented fields; phase-labeled future fields are ignored until their implementations exist. The initializer fills three database passwords in a separate ignored file.

Complete contents — 63 lines; SHA-256 `d83912e60b90a661362dc3a074aaebc7e974c0a8528130dbf6fcc06e618db0d9`:

```text
# AgentShield-X: proposed local configuration contract.
# Phase 3 reads application and database fields from an optional root .env.
# The phase-labeled agent/policy/graph/risk fields remain future
# contracts. Next.js uses its separate frontend/.env.example override template.
# Empty secret fields are intentional; do not use them as working credentials.
# Values here address services from the Windows host. Container service names
# are supplied by the Phase 3 development Compose file where needed.

# Application and future local development endpoints.
APP_NAME=AgentShield-X
APP_ENV=development
BACKEND_HOST=127.0.0.1
BACKEND_PORT=8000
FRONTEND_PORT=3000
NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8000
LOG_LEVEL=INFO

# Agent provider. Offline mock mode is the default.
AGENT_MODEL_PROVIDER=mock
OLLAMA_URL=http://127.0.0.1:11434
MODEL_NAME=

# PostgreSQL: assembled and validated during Phase 3.
POSTGRES_HOST=127.0.0.1
POSTGRES_PORT=5432
POSTGRES_DB=agentshieldx
POSTGRES_USER=agentshieldx_admin
POSTGRES_PASSWORD=
DATABASE_USER=agentshieldx_app
DATABASE_PASSWORD=
DATABASE_URL=
MIGRATION_DATABASE_URL=
TEST_DATABASE_PASSWORD=
TEST_DATABASE_URL=

# Neo4j: Phase 12. Authentication must not accept the blank password.
NEO4J_URI=neo4j://127.0.0.1:7687
NEO4J_USERNAME=neo4j
NEO4J_PASSWORD=

# OPA: Phase 8. Service unavailability must not permit tool execution.
OPA_URL=http://127.0.0.1:8181

# Local synthetic transfer sink: Phase 5. No public target is configured.
EXFILTRATION_SIMULATOR_URL=http://127.0.0.1:9000/exfiltration-simulator

# Project-defined RISK-v0.1 settings: Phases 10-11.
RISK_THRESHOLD_MEDIUM=25
RISK_THRESHOLD_HIGH=50
RISK_THRESHOLD_CRITICAL=75
SOURCE_RISK_WEIGHT=15
PRIVILEGE_RISK_WEIGHT=20
RESOURCE_RISK_WEIGHT=10
ACTION_RISK_WEIGHT=10
BEHAVIOR_RISK_WEIGHT=10
SEQUENCE_RISK_WEIGHT=20
EXFILTRATION_RISK_WEIGHT=15
SESSION_RISK_WINDOW_ACTIONS=20

# Authentication and telemetry are implemented in their later phases.
APP_SECRET_KEY=
OTEL_SERVICE_NAME=agentshieldx-backend
OTEL_EXPORTER_OTLP_ENDPOINT=
```

Important lines and interactions:

- Read the complete file in order with the purpose paragraph above: declarations specify dependencies/configuration/templates/UI; none is a recorded research result. The guide explains how the relevant loader or runtime consumes it.

How to test: use the matching migration, seed, backend, frontend, or lifecycle verification section in [the Phase 3 guide](phase-3-guide.md#run-verification). Expected results and failure handling are provided there.

## infra/docker/compose.dev.yaml

Create/replace this file: `C:/Agent-ShieldX/infra/docker/compose.dev.yaml`

[Open current file](../infra/docker/compose.dev.yaml)

The fixed project name isolates this lab. The digest fixes image content. Required environment substitutions refuse blank passwords. The port mapping exposes PostgreSQL only on host loopback. The data volume survives service restarts; the read-only initialization mount supplies first-boot SQL. UTC and pg_isready configure time and startup health. This is one development service, not the final deployment.

Complete contents — 28 lines; SHA-256 `efbe8d83f4e20515da5769a8441a5e9d4fa5673804f6f5adf6a5d878205e79ce`:

```yaml
name: agentshieldx-dev

services:
  postgres:
    image: postgres:18.6-bookworm@sha256:5c4783a8cc3f0074912164f94dfa1be4e043438f0f707cf968d7af9a0d31a2c8
    environment:
      POSTGRES_DB: agentshieldx
      POSTGRES_USER: agentshieldx_admin
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD:?Run the local environment initializer first}
      DATABASE_PASSWORD: ${DATABASE_PASSWORD:?Application password is required}
      TEST_DATABASE_PASSWORD: ${TEST_DATABASE_PASSWORD:?Test database password is required}
      POSTGRES_INITDB_ARGS: --auth-host=scram-sha-256
    ports:
      - "127.0.0.1:${POSTGRES_PORT:-5432}:5432"
    volumes:
      - postgres-data:/var/lib/postgresql
      - ../postgres/init:/docker-entrypoint-initdb.d:ro
    command: ["postgres", "-c", "timezone=UTC"]
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U $$POSTGRES_USER -d $$POSTGRES_DB"]
      interval: 3s
      timeout: 3s
      retries: 20
      start_period: 10s
    restart: unless-stopped

volumes:
  postgres-data:
```

Important lines and interactions:

- Read the complete file in order with the purpose paragraph above: declarations specify dependencies/configuration/templates/UI; none is a recorded research result. The guide explains how the relevant loader or runtime consumes it.

How to test: use the matching migration, seed, backend, frontend, or lifecycle verification section in [the Phase 3 guide](phase-3-guide.md#run-verification). Expected results and failure handling are provided there.

## infra/postgres/init/01-lab-roles.sh

Create/replace this file: `C:/Agent-ShieldX/infra/postgres/init/01-lab-roles.sh`

[Open current file](../infra/postgres/init/01-lab-roles.sh)

A subshell keeps strict shell options from affecting the official entrypoint. psql stops on SQL errors; quoted psql variables safely become password literals. The application/test roles have no administrator capabilities. The test database has a separate owner. Revoking PUBLIC database/schema privileges prevents the application role from owning the schema or connecting to the test database. This runs only on an empty volume.

Complete contents — 23 lines; SHA-256 `bd3b408473952b4973b061f444ad4d5eb6e776f234f14e5115cfc42f0ce3a98d`:

```bash
#!/usr/bin/env bash
# This may be sourced by the official entrypoint; isolate shell options.
(
  set -euo pipefail
  psql --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" \
    --set=ON_ERROR_STOP=1 \
    --set=app_password="$DATABASE_PASSWORD" \
    --set=test_password="$TEST_DATABASE_PASSWORD" <<'SQL'
CREATE ROLE agentshieldx_app WITH LOGIN PASSWORD :'app_password'
  NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
CREATE ROLE agentshieldx_test WITH LOGIN PASSWORD :'test_password'
  NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
CREATE DATABASE agentshieldx_test OWNER agentshieldx_test;
REVOKE ALL ON DATABASE agentshieldx FROM PUBLIC;
GRANT CONNECT ON DATABASE agentshieldx TO agentshieldx_app;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO agentshieldx_app;
REVOKE ALL ON DATABASE agentshieldx_test FROM PUBLIC;
GRANT CONNECT ON DATABASE agentshieldx_test TO agentshieldx_test;
\connect agentshieldx_test
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
SQL
)
```

Important lines and interactions:

- Read the complete file in order with the purpose paragraph above: declarations specify dependencies/configuration/templates/UI; none is a recorded research result. The guide explains how the relevant loader or runtime consumes it.

How to test: use the matching migration, seed, backend, frontend, or lifecycle verification section in [the Phase 3 guide](phase-3-guide.md#run-verification). Expected results and failure handling are provided there.

## backend/requirements.in

Create/replace this file: `C:/Agent-ShieldX/backend/requirements.in`

[Open current file](../backend/requirements.in)

Direct runtime dependency pins. FastAPI/Uvicorn serve HTTP; Pydantic validates contracts/settings; SQLAlchemy maps records; Alembic versions schema; Psycopg with its binary extra supplies the PostgreSQL driver.

Complete contents — 8 lines; SHA-256 `d56889f72bf7d2e8c253c01a9d485592cd2ba824507c812f3f3428690e09cda1`:

```text
# Direct runtime dependencies. requirements.txt locks the resolved environment.
fastapi==0.162.0
uvicorn==0.54.0
pydantic==2.14.2
pydantic-settings==2.16.2
SQLAlchemy==2.0.57
alembic==1.20.1
psycopg[binary]==3.3.7
```

Important lines and interactions:

- Read the complete file in order with the purpose paragraph above: declarations specify dependencies/configuration/templates/UI; none is a recorded research result. The guide explains how the relevant loader or runtime consumes it.

How to test: use the matching migration, seed, backend, frontend, or lifecycle verification section in [the Phase 3 guide](phase-3-guide.md#run-verification). Expected results and failure handling are provided there.

## backend/requirements-dev.in

Create/replace this file: `C:/Agent-ShieldX/backend/requirements-dev.in`

[Open current file](../backend/requirements-dev.in)

Includes the runtime inputs, then adds the test runner, current TestClient transport, Python linter, and packaging metadata parser. No development tool is added to the runtime lock solely because it happens to be installed.

Complete contents — 6 lines; SHA-256 `4cc6c353953d5b6dea07124f39527881b83415240ab5f87a631be571b7881d45`:

```text
# Direct development dependencies; no global installation is required.
-r requirements.in
pytest==9.2.0
httpx2==2.16.0
ruff==0.17.3
packaging==26.3
```

Important lines and interactions:

- Read the complete file in order with the purpose paragraph above: declarations specify dependencies/configuration/templates/UI; none is a recorded research result. The guide explains how the relevant loader or runtime consumes it.

How to test: use the matching migration, seed, backend, frontend, or lifecycle verification section in [the Phase 3 guide](phase-3-guide.md#run-verification). Expected results and failure handling are provided there.

## backend/requirements.txt

Create/replace this file: `C:/Agent-ShieldX/backend/requirements.txt`

[Open current file](../backend/requirements.txt)

Fully resolved runtime pins for the verified Windows/Python 3.14 environment. Psycopg binary and Windows tzdata are included through active dependency extras/platform markers. Lines are package names and exact installed versions.

Complete contents — 25 lines; SHA-256 `79e9eebe4c0ac8e3d9e026b14b2fd4672c64464bcf3401ffbbe05598810cbfc5`:

```text
# Generated from installed metadata on Windows / Python 3.14.
alembic==1.20.1
annotated-doc==0.0.5
annotated-types==0.8.0
anyio==4.16.0
click==8.5.0
fastapi==0.162.0
greenlet==3.5.6
h11==0.16.0
idna==3.20
mako==1.4.3
markupsafe==3.0.4
opentelemetry-api==1.45.2
psycopg==3.3.7
psycopg-binary==3.3.7
pydantic==2.14.2
pydantic-core==2.50.2
pydantic-settings==2.16.2
python-dotenv==1.2.4
sqlalchemy==2.0.57
starlette==1.10.0
typing-extensions==4.16.0
typing-inspection==0.4.4
tzdata==2026.6
uvicorn==0.54.0
```

Important lines and interactions:

- Read the complete file in order with the purpose paragraph above: declarations specify dependencies/configuration/templates/UI; none is a recorded research result. The guide explains how the relevant loader or runtime consumes it.

How to test: use the matching migration, seed, backend, frontend, or lifecycle verification section in [the Phase 3 guide](phase-3-guide.md#run-verification). Expected results and failure handling are provided there.

## backend/requirements-dev.txt

Create/replace this file: `C:/Agent-ShieldX/backend/requirements-dev.txt`

[Open current file](../backend/requirements-dev.txt)

Includes the runtime lock, then pins only the additional development closure. This avoids copying testing tools into production runtime requirements.

Complete contents — 12 lines; SHA-256 `c9e3318fc8dde546491df418bab0c081b8eb3733bdb47f69e17b27142466f24d`:

```text
# Generated from installed metadata on Windows / Python 3.14.
-r requirements.txt
colorama==0.4.6
httpcore2==2.16.0
httpx2==2.16.0
iniconfig==2.3.1
packaging==26.3
pluggy==1.7.0
pygments==2.21.0
pytest==9.2.0
ruff==0.17.3
truststore==0.10.5
```

Important lines and interactions:

- Read the complete file in order with the purpose paragraph above: declarations specify dependencies/configuration/templates/UI; none is a recorded research result. The guide explains how the relevant loader or runtime consumes it.

How to test: use the matching migration, seed, backend, frontend, or lifecycle verification section in [the Phase 3 guide](phase-3-guide.md#run-verification). Expected results and failure handling are provided there.

## backend/pyproject.toml

Create/replace this file: `C:/Agent-ShieldX/backend/pyproject.toml`

[Open current file](../backend/pyproject.toml)

Pytest finds backend tests with app imports rooted in backend. Database tests have an explicit registered marker and opt-in flag. The optional result-cache plugin is disabled to avoid cross-account cache permissions. Ruff targets Python 3.14 with correctness, import, modernization, and bug checks.

Complete contents — 12 lines; SHA-256 `91c41bef120115582fbb998790c4ad07224b8ccdbd1af110c3acb75e27200896`:

```toml
[tool.pytest.ini_options]
testpaths = ["tests"]
pythonpath = ["."]
addopts = "-ra -p no:cacheprovider"
markers = ["database: requires the explicitly named local PostgreSQL test database"]

[tool.ruff]
target-version = "py314"
line-length = 88

[tool.ruff.lint]
select = ["E", "F", "I", "UP", "B"]
```

Important lines and interactions:

- Read the complete file in order with the purpose paragraph above: declarations specify dependencies/configuration/templates/UI; none is a recorded research result. The guide explains how the relevant loader or runtime consumes it.

How to test: use the matching migration, seed, backend, frontend, or lifecycle verification section in [the Phase 3 guide](phase-3-guide.md#run-verification). Expected results and failure handling are provided there.

## backend/alembic.ini

Create/replace this file: `C:/Agent-ShieldX/backend/alembic.ini`

[Open current file](../backend/alembic.ini)

The paths are relative to this configuration file, not the caller shell. No database password or URL is stored here. Migration credentials are loaded privately by env.py.

Complete contents — 7 lines; SHA-256 `1dd92e7b185026a3c13ced95fa63423408e7c13cc070fed45c94b678b91f9334`:

```ini
[alembic]
script_location = %(here)s/migrations
prepend_sys_path = %(here)s
path_separator = os

# Database URLs are obtained privately from validated settings in env.py.
# Never paste credentials into this tracked file.
```

Important lines and interactions:

- Read the complete file in order with the purpose paragraph above: declarations specify dependencies/configuration/templates/UI; none is a recorded research result. The guide explains how the relevant loader or runtime consumes it.

How to test: use the matching migration, seed, backend, frontend, or lifecycle verification section in [the Phase 3 guide](phase-3-guide.md#run-verification). Expected results and failure handling are provided there.

## backend/migrations/env.py

Create/replace this file: `C:/Agent-ShieldX/backend/migrations/env.py`

[Open current file](../backend/migrations/env.py)

Base.metadata supplies the expected mapped schema. Tests may supply an already guarded test connection. Normal execution permits only migration/test targets from Settings. Online migrations open a short-lived NullPool connection, hide SQL parameter values, and dispose the engine. Offline mode generates SQL without connecting. compare_type/server_default enable drift checking.

Complete contents — 58 lines; SHA-256 `2672ec3daf002b23f830239af5ef7405dd6e4990950b68b579b2c6ca92a59100`:

```python
"""Run reviewed migrations using the migration role or the isolated test role."""

from alembic import context
from app.core.config import get_settings
from app.models import Base
from sqlalchemy import create_engine
from sqlalchemy.pool import NullPool

config = context.config
target_metadata = Base.metadata


def run_on_connection(connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,
        compare_server_default=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations() -> None:
    supplied = config.attributes.get("connection")
    if supplied is not None:
        run_on_connection(supplied)
        return
    target = context.get_x_argument(as_dictionary=True).get("database", "migration")
    if target not in {"migration", "test"}:
        raise ValueError(
            "Migrations require the migration role or isolated test target."
        )
    url = get_settings().database_url_for(target)
    if context.is_offline_mode():
        context.configure(
            url=url,
            target_metadata=target_metadata,
            literal_binds=True,
            dialect_opts={"paramstyle": "named"},
        )
        with context.begin_transaction():
            context.run_migrations()
        return
    engine = create_engine(
        url,
        poolclass=NullPool,
        hide_parameters=True,
        connect_args={"connect_timeout": 3, "options": "-c search_path=public"},
    )
    try:
        with engine.connect() as connection:
            run_on_connection(connection)
    finally:
        engine.dispose()


run_migrations()
```

Important lines and interactions:

- Lines 13–21, `run_on_connection`: Configures Alembic against supplied metadata/connection and runs migrations transactionally.
- Lines 24–55, `run_migrations`: Chooses guarded test injection, offline output, or an online migration connection and cleans it up.

How to test: use the matching migration, seed, backend, frontend, or lifecycle verification section in [the Phase 3 guide](phase-3-guide.md#run-verification). Expected results and failure handling are provided there.

## backend/migrations/script.py.mako

Create/replace this file: `C:/Agent-ShieldX/backend/migrations/script.py.mako`

[Open current file](../backend/migrations/script.py.mako)

Template used by future Alembic revision generation. The revision links and upgrade/downgrade functions are filled by Alembic; generated changes still require review before execution.

Complete contents — 22 lines; SHA-256 `65a930e5ca474ae0e6b82135d590cd71e4b6affb606dbd666abaa91dbc17c2c6`:

```mako
"""${message}

Revision ID: ${up_revision}
Revises: ${down_revision | comma,n}
"""

from alembic import op
import sqlalchemy as sa
${imports if imports else ""}

revision = ${repr(up_revision)}
down_revision = ${repr(down_revision)}
branch_labels = ${repr(branch_labels)}
depends_on = ${repr(depends_on)}


def upgrade() -> None:
    ${upgrades if upgrades else "pass"}


def downgrade() -> None:
    ${downgrades if downgrades else "pass"}
```

Important lines and interactions:

- Read the complete file in order with the purpose paragraph above: declarations specify dependencies/configuration/templates/UI; none is a recorded research result. The guide explains how the relevant loader or runtime consumes it.

How to test: use the matching migration, seed, backend, frontend, or lifecycle verification section in [the Phase 3 guide](phase-3-guide.md#run-verification). Expected results and failure handling are provided there.

## backend/migrations/versions/0001_foundation.py

Create/replace this file: `C:/Agent-ShieldX/backend/migrations/versions/0001_foundation.py`

[Open current file](../backend/migrations/versions/0001_foundation.py)

Immutable first schema revision. upgrade creates parent tables before foreign-key dependents, names constraints, creates the session-agent index, and applies limited application grants. The session/agent composite key rejects mismatched event actors; the session/sequence unique key rejects duplicate positions. downgrade reverses dependency order and is exercised only in the isolated test database. Never run application downgrade as a repair shortcut.

Complete contents — 188 lines; SHA-256 `77d360e39942b185b95cb9b514181f7c64f23ead5c4cecc12c8decf239d2589d`:

```python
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
```

Important lines and interactions:

- Lines 13–14, `identity`: Implements identity within the flow described above.
- Lines 17–23, `created_at`: Implements created at within the flow described above.
- Lines 26–179, `upgrade`: Creates parents, dependents, named constraints/indexes, then application privileges.
- Lines 182–188, `downgrade`: Drops dependents before parents; tests exercise this only on the disposable test database.

How to test: use the matching migration, seed, backend, frontend, or lifecycle verification section in [the Phase 3 guide](phase-3-guide.md#run-verification). Expected results and failure handling are provided there.

## backend/app/__init__.py

Create/replace this file: `C:/Agent-ShieldX/backend/app/__init__.py`

[Open current file](../backend/app/__init__.py)

The API version is now 0.2.0. Health and API metadata read this single version so browser/API responses agree.

Complete contents — 3 lines; SHA-256 `d8f59c36ce2b23a5f5dd3fcb11d30f79ab8c071f79b340366745346f08daf897`:

```python
"""AgentShield-X API package."""

__version__ = "0.2.0"
```

Important lines and interactions:

- The module constants/imports supply a shared version or explicit entity export surface; importing does not create schema.

How to test: use the matching migration, seed, backend, frontend, or lifecycle verification section in [the Phase 3 guide](phase-3-guide.md#run-verification). Expected results and failure handling are provided there.

## backend/app/models/__init__.py

Create/replace this file: `C:/Agent-ShieldX/backend/app/models/__init__.py`

[Open current file](../backend/app/models/__init__.py)

One explicit import surface exports the shared Base, all five entities, and status/sensitivity types. Importing this module registers all tables in the same metadata for Alembic.

Complete contents — 29 lines; SHA-256 `d814a8d90088bb51d07ead5427d97c79f34336f91c8b28a7ab926c3e42d48431`:

```python
"""The centrally owned Phase 3 relational model registry."""

from app.models.foundation import (
    Agent,
    AgentSession,
    AgentStatus,
    Base,
    Event,
    Resource,
    ResourceStatus,
    Sensitivity,
    SessionStatus,
    Tool,
    ToolStatus,
)

__all__ = [
    "Agent",
    "AgentSession",
    "AgentStatus",
    "Base",
    "Event",
    "Resource",
    "ResourceStatus",
    "Sensitivity",
    "SessionStatus",
    "Tool",
    "ToolStatus",
]
```

Important lines and interactions:

- The module constants/imports supply a shared version or explicit entity export surface; importing does not create schema.

How to test: use the matching migration, seed, backend, frontend, or lifecycle verification section in [the Phase 3 guide](phase-3-guide.md#run-verification). Expected results and failure handling are provided there.

## backend/app/models/foundation.py

Create/replace this file: `C:/Agent-ShieldX/backend/app/models/foundation.py`

[Open current file](../backend/app/models/foundation.py)

StrEnum classes define finite persisted labels. enum_column stores portable VARCHAR values; explicit named CHECK constraints enforce labels in PostgreSQL. Base supplies UUID identity and a consistent constraint naming convention. CreatedAt supplies timezone-aware database timestamps. Agent/Tool use unique slugs; Resource uses a unique lab URI. AgentSession references Agent and exposes a fixture flag. Event references the exact session-agent pair, optional tool/resource records, and stores a versioned JSON object. No relationships trigger cascading data deletion.

Complete contents — 205 lines; SHA-256 `628775aa2698e18535cda985c07390a57ba5a3acc84d67ac03d519d0810aa7fe`:

```python
"""Five related entities; schema creation belongs to Alembic, never API startup."""

from datetime import datetime
from enum import StrEnum
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    MetaData,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class AgentStatus(StrEnum):
    REGISTERED = "REGISTERED"
    DISABLED = "DISABLED"


class SessionStatus(StrEnum):
    CREATED = "CREATED"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class ToolStatus(StrEnum):
    PLANNED = "PLANNED"
    AVAILABLE = "AVAILABLE"
    DISABLED = "DISABLED"


class ResourceStatus(StrEnum):
    REGISTERED = "REGISTERED"
    AVAILABLE = "AVAILABLE"
    DISABLED = "DISABLED"


class Sensitivity(StrEnum):
    PUBLIC = "PUBLIC"
    INTERNAL = "INTERNAL"
    CONFIDENTIAL = "CONFIDENTIAL"
    RESTRICTED = "RESTRICTED"


def enum_column(enum_class: type[StrEnum]) -> Enum:
    return Enum(
        enum_class, native_enum=False, create_constraint=False, validate_strings=True
    )


class Base(DeclarativeBase):
    metadata = MetaData(
        naming_convention={
            "ix": "ix_%(column_0_label)s",
            "uq": "uq_%(table_name)s_%(column_0_name)s",
            "ck": "ck_%(table_name)s_%(constraint_name)s",
            "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
            "pk": "pk_%(table_name)s",
        }
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)


class CreatedAt:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class Agent(CreatedAt, Base):
    __tablename__ = "agents"
    __table_args__ = (
        CheckConstraint("length(trim(slug)) > 0", name="nonblank_slug"),
        CheckConstraint("status IN ('REGISTERED', 'DISABLED')", name="status"),
        CheckConstraint("provider IN ('mock', 'local_llm')", name="provider"),
    )
    slug: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    provider: Mapped[str] = mapped_column(
        String(32), nullable=False, server_default="mock"
    )
    status: Mapped[AgentStatus] = mapped_column(
        enum_column(AgentStatus), nullable=False, server_default="REGISTERED"
    )


class Tool(CreatedAt, Base):
    __tablename__ = "tools"
    __table_args__ = (
        CheckConstraint("length(trim(slug)) > 0", name="nonblank_slug"),
        CheckConstraint(
            "status IN ('PLANNED', 'AVAILABLE', 'DISABLED')", name="status"
        ),
    )
    slug: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[ToolStatus] = mapped_column(
        enum_column(ToolStatus), nullable=False, server_default="PLANNED"
    )


class Resource(CreatedAt, Base):
    __tablename__ = "resources"
    __table_args__ = (
        CheckConstraint("length(trim(uri)) > 0", name="nonblank_uri"),
        CheckConstraint(
            "sensitivity IN ('PUBLIC', 'INTERNAL', 'CONFIDENTIAL', 'RESTRICTED')",
            name="sensitivity",
        ),
        CheckConstraint(
            "status IN ('REGISTERED', 'AVAILABLE', 'DISABLED')", name="status"
        ),
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    uri: Mapped[str] = mapped_column(String(512), unique=True, nullable=False)
    group_name: Mapped[str] = mapped_column(String(64), nullable=False)
    resource_type: Mapped[str] = mapped_column(String(32), nullable=False)
    sensitivity: Mapped[Sensitivity] = mapped_column(
        enum_column(Sensitivity), nullable=False
    )
    status: Mapped[ResourceStatus] = mapped_column(
        enum_column(ResourceStatus), nullable=False, server_default="REGISTERED"
    )


class AgentSession(CreatedAt, Base):
    """An agent session, distinct from SQLAlchemy's database transaction Session."""

    __tablename__ = "agent_sessions"
    __table_args__ = (
        UniqueConstraint("id", "agent_id", name="uq_agent_sessions_identity"),
        CheckConstraint("length(trim(goal)) > 0", name="nonblank_goal"),
        CheckConstraint(
            "status IN ('CREATED', 'RUNNING', 'COMPLETED', 'FAILED', 'CANCELLED')",
            name="status",
        ),
    )
    agent_id: Mapped[UUID] = mapped_column(
        ForeignKey("agents.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    goal: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[SessionStatus] = mapped_column(
        enum_column(SessionStatus), nullable=False, server_default="CREATED"
    )
    is_fixture: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )


class Event(Base):
    """Version-1 storage envelope; security/telemetry enrichment begins in Phase 9."""

    __tablename__ = "events"
    __table_args__ = (
        ForeignKeyConstraint(
            ["session_id", "agent_id"],
            ["agent_sessions.id", "agent_sessions.agent_id"],
            ondelete="RESTRICT",
            name="fk_events_session_agent",
        ),
        UniqueConstraint(
            "session_id", "sequence_number", name="uq_events_session_sequence"
        ),
        CheckConstraint("sequence_number > 0", name="positive_sequence"),
        CheckConstraint("schema_version = 1", name="schema_version"),
        CheckConstraint("length(trim(event_type)) > 0", name="nonblank_type"),
        CheckConstraint("jsonb_typeof(payload) = 'object'", name="object_payload"),
    )
    session_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    agent_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    sequence_number: Mapped[int] = mapped_column(Integer, nullable=False)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    schema_version: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, server_default="1"
    )
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    tool_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("tools.id", ondelete="RESTRICT")
    )
    resource_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("resources.id", ondelete="RESTRICT")
    )
    payload: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
```

Important lines and interactions:

- Lines 29–31, `AgentStatus`: Defines AgentStatus; its fields and constraints are explained in the file purpose and schema guide.
- Lines 34–39, `SessionStatus`: Defines SessionStatus; its fields and constraints are explained in the file purpose and schema guide.
- Lines 42–45, `ToolStatus`: Defines ToolStatus; its fields and constraints are explained in the file purpose and schema guide.
- Lines 48–51, `ResourceStatus`: Defines ResourceStatus; its fields and constraints are explained in the file purpose and schema guide.
- Lines 54–58, `Sensitivity`: Defines Sensitivity; its fields and constraints are explained in the file purpose and schema guide.
- Lines 61–64, `enum_column`: Maps an enum to VARCHAR with Python validation; named database checks remain explicit.
- Lines 67–77, `Base`: Defines Base; its fields and constraints are explained in the file purpose and schema guide.
- Lines 80–83, `CreatedAt`: Defines CreatedAt; its fields and constraints are explained in the file purpose and schema guide.
- Lines 86–101, `Agent`: Defines Agent; its fields and constraints are explained in the file purpose and schema guide.
- Lines 104–117, `Tool`: Defines Tool; its fields and constraints are explained in the file purpose and schema guide.
- Lines 120–141, `Resource`: Defines Resource; its fields and constraints are explained in the file purpose and schema guide.
- Lines 144–165, `AgentSession`: An agent session, distinct from SQLAlchemy's database transaction Session.
- Lines 168–205, `Event`: Version-1 storage envelope; security/telemetry enrichment begins in Phase 9.
- Line 77, `Base.id`: declares this column and its Python value type; the following mapped-column arguments set SQL type, nullability, identity/reference/default behavior as shown in full above.
- Line 81, `CreatedAt.created_at`: declares this column and its Python value type; the following mapped-column arguments set SQL type, nullability, identity/reference/default behavior as shown in full above.
- Line 93, `Agent.slug`: declares this column and its Python value type; the following mapped-column arguments set SQL type, nullability, identity/reference/default behavior as shown in full above.
- Line 94, `Agent.name`: declares this column and its Python value type; the following mapped-column arguments set SQL type, nullability, identity/reference/default behavior as shown in full above.
- Line 95, `Agent.description`: declares this column and its Python value type; the following mapped-column arguments set SQL type, nullability, identity/reference/default behavior as shown in full above.
- Line 96, `Agent.provider`: declares this column and its Python value type; the following mapped-column arguments set SQL type, nullability, identity/reference/default behavior as shown in full above.
- Line 99, `Agent.status`: declares this column and its Python value type; the following mapped-column arguments set SQL type, nullability, identity/reference/default behavior as shown in full above.
- Line 112, `Tool.slug`: declares this column and its Python value type; the following mapped-column arguments set SQL type, nullability, identity/reference/default behavior as shown in full above.
- Line 113, `Tool.name`: declares this column and its Python value type; the following mapped-column arguments set SQL type, nullability, identity/reference/default behavior as shown in full above.
- Line 114, `Tool.description`: declares this column and its Python value type; the following mapped-column arguments set SQL type, nullability, identity/reference/default behavior as shown in full above.
- Line 115, `Tool.status`: declares this column and its Python value type; the following mapped-column arguments set SQL type, nullability, identity/reference/default behavior as shown in full above.
- Line 132, `Resource.name`: declares this column and its Python value type; the following mapped-column arguments set SQL type, nullability, identity/reference/default behavior as shown in full above.
- Line 133, `Resource.uri`: declares this column and its Python value type; the following mapped-column arguments set SQL type, nullability, identity/reference/default behavior as shown in full above.
- Line 134, `Resource.group_name`: declares this column and its Python value type; the following mapped-column arguments set SQL type, nullability, identity/reference/default behavior as shown in full above.
- Line 135, `Resource.resource_type`: declares this column and its Python value type; the following mapped-column arguments set SQL type, nullability, identity/reference/default behavior as shown in full above.
- Line 136, `Resource.sensitivity`: declares this column and its Python value type; the following mapped-column arguments set SQL type, nullability, identity/reference/default behavior as shown in full above.
- Line 139, `Resource.status`: declares this column and its Python value type; the following mapped-column arguments set SQL type, nullability, identity/reference/default behavior as shown in full above.
- Line 156, `AgentSession.agent_id`: declares this column and its Python value type; the following mapped-column arguments set SQL type, nullability, identity/reference/default behavior as shown in full above.
- Line 159, `AgentSession.goal`: declares this column and its Python value type; the following mapped-column arguments set SQL type, nullability, identity/reference/default behavior as shown in full above.
- Line 160, `AgentSession.status`: declares this column and its Python value type; the following mapped-column arguments set SQL type, nullability, identity/reference/default behavior as shown in full above.
- Line 163, `AgentSession.is_fixture`: declares this column and its Python value type; the following mapped-column arguments set SQL type, nullability, identity/reference/default behavior as shown in full above.
- Line 187, `Event.session_id`: declares this column and its Python value type; the following mapped-column arguments set SQL type, nullability, identity/reference/default behavior as shown in full above.
- Line 188, `Event.agent_id`: declares this column and its Python value type; the following mapped-column arguments set SQL type, nullability, identity/reference/default behavior as shown in full above.
- Line 189, `Event.sequence_number`: declares this column and its Python value type; the following mapped-column arguments set SQL type, nullability, identity/reference/default behavior as shown in full above.
- Line 190, `Event.event_type`: declares this column and its Python value type; the following mapped-column arguments set SQL type, nullability, identity/reference/default behavior as shown in full above.
- Line 191, `Event.schema_version`: declares this column and its Python value type; the following mapped-column arguments set SQL type, nullability, identity/reference/default behavior as shown in full above.
- Line 194, `Event.timestamp`: declares this column and its Python value type; the following mapped-column arguments set SQL type, nullability, identity/reference/default behavior as shown in full above.
- Line 197, `Event.tool_id`: declares this column and its Python value type; the following mapped-column arguments set SQL type, nullability, identity/reference/default behavior as shown in full above.
- Line 200, `Event.resource_id`: declares this column and its Python value type; the following mapped-column arguments set SQL type, nullability, identity/reference/default behavior as shown in full above.
- Line 203, `Event.payload`: declares this column and its Python value type; the following mapped-column arguments set SQL type, nullability, identity/reference/default behavior as shown in full above.

How to test: use the matching migration, seed, backend, frontend, or lifecycle verification section in [the Phase 3 guide](phase-3-guide.md#run-verification). Expected results and failure handling are provided there.

## backend/app/core/config.py

Create/replace this file: `C:/Agent-ShieldX/backend/app/core/config.py`

[Open current file](../backend/app/core/config.py)

Settings loads optional root dotenv values and hides secret representations/error input. Literal types keep the unprotected development server and database targets local. database_url_for chooses one expected role/database, assembles encoded credentials, and rejects other drivers, hosts, ports, roles, databases, or URL options. A cached get_settings serves a stable process configuration; restart after changing environment settings.

Complete contents — 95 lines; SHA-256 `aacf2ede65b09c52f340d5716f75ba5a4acafb94819018cb5aa52c221d88c273`:

```python
"""Read the implemented settings without requiring future infrastructure."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL, make_url

PROJECT_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,
    )

    app_name: str = Field(default="AgentShield-X", min_length=1, max_length=120)
    app_env: Literal["development"] = "development"
    backend_host: Literal["127.0.0.1", "localhost"] = "127.0.0.1"
    backend_port: int = Field(default=8000, ge=1024, le=65535)
    frontend_port: int = Field(default=3000, ge=1024, le=65535)
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    postgres_host: Literal["127.0.0.1", "localhost"] = "127.0.0.1"
    postgres_port: int = Field(default=5432, ge=1024, le=65535)
    postgres_db: Literal["agentshieldx"] = "agentshieldx"
    postgres_user: Literal["agentshieldx_admin"] = "agentshieldx_admin"
    postgres_password: SecretStr | None = None
    database_user: Literal["agentshieldx_app"] = "agentshieldx_app"
    database_password: SecretStr | None = None
    test_database_password: SecretStr | None = None
    database_url: SecretStr | None = None
    migration_database_url: SecretStr | None = None
    test_database_url: SecretStr | None = None

    @property
    def cors_origins(self) -> list[str]:
        return [
            f"http://localhost:{self.frontend_port}",
            f"http://127.0.0.1:{self.frontend_port}",
        ]

    def database_url_for(
        self, target: Literal["application", "migration", "test"]
    ) -> URL:
        """Build a private URL and refuse connections outside the named local lab."""
        if target == "application":
            override, password = self.database_url, self.database_password
            username, database = self.database_user, self.postgres_db
        elif target == "migration":
            override, password = self.migration_database_url, self.postgres_password
            username, database = self.postgres_user, self.postgres_db
        elif target == "test":
            override, password = self.test_database_url, self.test_database_password
            username, database = "agentshieldx_test", "agentshieldx_test"
        else:
            raise ValueError("Unknown database target.")
        if override and override.get_secret_value():
            try:
                url = make_url(override.get_secret_value())
            except Exception:
                raise ValueError("Invalid database URL.") from None
        else:
            if not password or not password.get_secret_value():
                raise ValueError(f"The {target} database password is not configured.")
            url = URL.create(
                "postgresql+psycopg",
                username=username,
                password=password.get_secret_value(),
                host=self.postgres_host,
                port=self.postgres_port,
                database=database,
            )
        if (
            url.drivername != "postgresql+psycopg"
            or url.host not in {"127.0.0.1", "localhost"}
            or url.port != self.postgres_port
            or url.username != username
            or url.database != database
            or not url.password
            or url.query
        ):
            raise ValueError(
                "Database targets must use the configured local lab role and database."
            )
        return url


@lru_cache
def get_settings() -> Settings:
    return Settings()
```

Important lines and interactions:

- Lines 14–90, `Settings`: Defines Settings; its fields and constraints are explained in the file purpose and schema guide.
- Lines 41–45, `cors_origins`: Implements cors origins within the flow described above.
- Lines 47–90, `database_url_for`: Selects the expected target, builds/parses its private URL, then applies the local role/database guard before returning it.
- Lines 94–95, `get_settings`: Caches validated private settings once per process.

How to test: use the matching migration, seed, backend, frontend, or lifecycle verification section in [the Phase 3 guide](phase-3-guide.md#run-verification). Expected results and failure handling are provided there.

## backend/app/core/database.py

Create/replace this file: `C:/Agent-ShieldX/backend/app/core/database.py`

[Open current file](../backend/app/core/database.py)

Database creates an engine only when application credentials are usable. Engine construction is lazy: it does not prove PostgreSQL is running. pool_pre_ping detects stale pooled connections; timeouts bound connection/pool/statement waits. The session context always closes/rolls back an uncommitted transaction and converts SQLAlchemy failures to a safe service exception. Readiness checks the exact migration and table access. dispose releases the connection pool on shutdown.

Complete contents — 81 lines; SHA-256 `8e4028f982f2b16f64c2b70341bbb957442c10380ce0ee34c1ebc101ad5cbc21`:

```python
"""Bounded PostgreSQL connections, transaction sessions, and readiness checks."""

import logging
from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import Connection, Engine, create_engine, select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.models import Agent, AgentSession, Event, Resource, Tool

SCHEMA_REVISION = "0001_foundation"
logger = logging.getLogger(__name__)


class DatabaseUnavailable(Exception):
    def __init__(self, code: str = "DATABASE_UNAVAILABLE") -> None:
        self.code = code
        super().__init__("The application database is not ready.")


class Database:
    def __init__(
        self,
        settings: Settings | None = None,
        *,
        engine: Engine | Connection | None = None,
    ):
        self.engine = engine
        if self.engine is None and settings is not None:
            try:
                url = settings.database_url_for("application")
            except ValueError:
                url = None
            if url is not None:
                self.engine = create_engine(
                    url,
                    pool_pre_ping=True,
                    pool_timeout=3,
                    hide_parameters=True,
                    connect_args={
                        "connect_timeout": 3,
                        "application_name": "agentshieldx-api",
                        "options": "-c statement_timeout=5000 -c search_path=public",
                    },
                )
        self.session_factory = (
            sessionmaker(self.engine, expire_on_commit=False)
            if self.engine is not None
            else None
        )

    @contextmanager
    def session(self) -> Iterator[Session]:
        if self.session_factory is None:
            raise DatabaseUnavailable("DATABASE_NOT_CONFIGURED")
        try:
            with self.session_factory() as session:
                yield session
        except SQLAlchemyError as error:
            logger.warning("Database operation failed: %s", type(error).__name__)
            raise DatabaseUnavailable() from None

    def check_ready(self) -> str:
        with self.session() as session:
            revisions = (
                session.execute(text("SELECT version_num FROM public.alembic_version"))
                .scalars()
                .all()
            )
            if revisions != [SCHEMA_REVISION]:
                raise DatabaseUnavailable("DATABASE_SCHEMA_NOT_READY")
            for model in (Agent, AgentSession, Event, Tool, Resource):
                session.execute(select(model.id).limit(0))
        return SCHEMA_REVISION

    def dispose(self) -> None:
        if isinstance(self.engine, Engine):
            self.engine.dispose()
```

Important lines and interactions:

- Lines 18–21, `DatabaseUnavailable`: Defines DatabaseUnavailable; its fields and constraints are explained in the file purpose and schema guide.
- Lines 19–21, `__init__`: Implements   init   within the flow described above.
- Lines 24–81, `Database`: Defines Database; its fields and constraints are explained in the file purpose and schema guide.
- Lines 25–53, `__init__`: Implements   init   within the flow described above.
- Lines 56–64, `session`: Yields a scoped SQLAlchemy transaction session; context exit releases resources and SQL failures become sanitized unavailable errors.
- Lines 66–77, `check_ready`: Reads the actual revision, refuses a mismatch, and verifies SELECT access to each mapped table.
- Lines 79–81, `dispose`: Releases owned database pool resources.

How to test: use the matching migration, seed, backend, frontend, or lifecycle verification section in [the Phase 3 guide](phase-3-guide.md#run-verification). Expected results and failure handling are provided there.

## backend/app/schemas/catalog.py

Create/replace this file: `C:/Agent-ShieldX/backend/app/schemas/catalog.py`

[Open current file](../backend/app/schemas/catalog.py)

Response-only Pydantic contracts use from_attributes to read mapped objects. StoredRecord shares identity/timestamp for registry/session records. The specialized read classes expose known fields only. EventRead maps database id to public event_id and permits JSON values inside an object. Page is a typed container for items, total, limit, and offset; it is not an invented dashboard statistic.

Complete contents — 72 lines; SHA-256 `c9eb9ee22bda58a5207f80d7c79239ded9d23c562e9b68ffa8ffa18f3648ee84`:

```python
"""Read-only catalog contracts; registry metadata is not tool execution."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, JsonValue

from app.models import (
    AgentStatus,
    ResourceStatus,
    Sensitivity,
    SessionStatus,
    ToolStatus,
)


class StoredRecord(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    created_at: datetime


class AgentRead(StoredRecord):
    slug: str
    name: str
    description: str
    provider: str
    status: AgentStatus


class ToolRead(StoredRecord):
    slug: str
    name: str
    description: str
    status: ToolStatus


class ResourceRead(StoredRecord):
    name: str
    uri: str
    group_name: str
    resource_type: str
    sensitivity: Sensitivity
    status: ResourceStatus


class SessionRead(StoredRecord):
    agent_id: UUID
    goal: str
    status: SessionStatus
    is_fixture: bool


class EventRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    event_id: UUID = Field(validation_alias="id")
    session_id: UUID
    agent_id: UUID
    sequence_number: int
    event_type: str
    schema_version: int
    timestamp: datetime
    tool_id: UUID | None
    resource_id: UUID | None
    payload: dict[str, JsonValue]


class Page[T](BaseModel):
    items: list[T]
    total: int
    limit: int
    offset: int
```

Important lines and interactions:

- Lines 17–20, `StoredRecord`: Defines StoredRecord; its fields and constraints are explained in the file purpose and schema guide.
- Lines 23–28, `AgentRead`: Defines AgentRead; its fields and constraints are explained in the file purpose and schema guide.
- Lines 31–35, `ToolRead`: Defines ToolRead; its fields and constraints are explained in the file purpose and schema guide.
- Lines 38–44, `ResourceRead`: Defines ResourceRead; its fields and constraints are explained in the file purpose and schema guide.
- Lines 47–51, `SessionRead`: Defines SessionRead; its fields and constraints are explained in the file purpose and schema guide.
- Lines 54–65, `EventRead`: Defines EventRead; its fields and constraints are explained in the file purpose and schema guide.
- Lines 68–72, `Page`: Defines Page; its fields and constraints are explained in the file purpose and schema guide.

How to test: use the matching migration, seed, backend, frontend, or lifecycle verification section in [the Phase 3 guide](phase-3-guide.md#run-verification). Expected results and failure handling are provided there.

## backend/app/schemas/health.py

Create/replace this file: `C:/Agent-ShieldX/backend/app/schemas/health.py`

[Open current file](../backend/app/schemas/health.py)

HealthResponse means process liveness. ApiInfoResponse reports Phase 3 and documentation URLs. ReadyResponse reports real PostgreSQL readiness and the verified schema revision. The contracts deliberately do not imply that an agent or security service exists.

Complete contents — 29 lines; SHA-256 `a66c9058754ffe24274b4039f568862dd8d8471dbb3f799a0c1bc59a860ee5a5`:

```python
"""Health describes this process, not unimplemented security services."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: Literal["ok"]
    service: Literal["agentshieldx-api"]
    version: str
    environment: Literal["development"]
    checked_at: datetime


class ApiInfoResponse(BaseModel):
    name: str
    version: str
    phase: Literal[3]
    health_url: Literal["/api/health"]
    docs_url: Literal["/docs"]


class ReadyResponse(BaseModel):
    status: Literal["ready"]
    database: Literal["postgresql"]
    schema_revision: str
    checked_at: datetime
```

Important lines and interactions:

- Lines 9–14, `HealthResponse`: Defines HealthResponse; its fields and constraints are explained in the file purpose and schema guide.
- Lines 17–22, `ApiInfoResponse`: Defines ApiInfoResponse; its fields and constraints are explained in the file purpose and schema guide.
- Lines 25–29, `ReadyResponse`: Defines ReadyResponse; its fields and constraints are explained in the file purpose and schema guide.

How to test: use the matching migration, seed, backend, frontend, or lifecycle verification section in [the Phase 3 guide](phase-3-guide.md#run-verification). Expected results and failure handling are provided there.

## backend/app/api/catalog.py

Create/replace this file: `C:/Agent-ShieldX/backend/app/api/catalog.py`

[Open current file](../backend/app/api/catalog.py)

Query annotations validate page bounds. read_page counts and selects stored rows using parameterized expressions, applies stable ordering, and converts them to explicit response contracts. A session filter orders events by sequence. Each GET endpoint opens a scoped database session; no write/execution routes are exposed. A database error propagates to the safe 503 handler, not an empty successful page.

Complete contents — 80 lines; SHA-256 `cad5c2d3fab6f73d54c5a90479cbbcf318802e763a092725ae37c83bd4eccfa0`:

```python
"""Read stored registry records without invoking agents or tools."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Agent, AgentSession, Event, Resource, Tool
from app.schemas.catalog import (
    AgentRead,
    EventRead,
    Page,
    ResourceRead,
    SessionRead,
    ToolRead,
)

router = APIRouter(prefix="/api", tags=["Stored catalog"])
Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0, le=100_000)]


def read_page(
    session: Session, model, schema, limit: int, offset: int, *, session_id=None
):
    criteria = [Event.session_id == session_id] if session_id is not None else []
    order = (
        (Event.sequence_number, Event.id)
        if model is Event and session_id
        else (model.id,)
    )
    total = session.scalar(select(func.count()).select_from(model).where(*criteria))
    records = session.scalars(
        select(model).where(*criteria).order_by(*order).limit(limit).offset(offset)
    ).all()
    return Page(
        items=[schema.model_validate(row) for row in records],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/agents", response_model=Page[AgentRead])
def agents(request: Request, limit: Limit = 25, offset: Offset = 0):
    with request.app.state.database.session() as session:
        return read_page(session, Agent, AgentRead, limit, offset)


@router.get("/sessions", response_model=Page[SessionRead])
def sessions(request: Request, limit: Limit = 25, offset: Offset = 0):
    with request.app.state.database.session() as session:
        return read_page(session, AgentSession, SessionRead, limit, offset)


@router.get("/events", response_model=Page[EventRead])
def events(
    request: Request,
    limit: Limit = 25,
    offset: Offset = 0,
    session_id: UUID | None = None,
):
    with request.app.state.database.session() as session:
        return read_page(
            session, Event, EventRead, limit, offset, session_id=session_id
        )


@router.get("/tools", response_model=Page[ToolRead])
def tools(request: Request, limit: Limit = 25, offset: Offset = 0):
    with request.app.state.database.session() as session:
        return read_page(session, Tool, ToolRead, limit, offset)


@router.get("/resources", response_model=Page[ResourceRead])
def resources(request: Request, limit: Limit = 25, offset: Offset = 0):
    with request.app.state.database.session() as session:
        return read_page(session, Resource, ResourceRead, limit, offset)
```

Important lines and interactions:

- Lines 25–43, `read_page`: Builds count/filter/order/limit/offset queries, reads rows, and constructs the typed page.
- Lines 47–49, `agents`: Implements agents within the flow described above.
- Lines 53–55, `sessions`: Implements sessions within the flow described above.
- Lines 59–68, `events`: Implements events within the flow described above.
- Lines 72–74, `tools`: Implements tools within the flow described above.
- Lines 78–80, `resources`: Implements resources within the flow described above.

How to test: use the matching migration, seed, backend, frontend, or lifecycle verification section in [the Phase 3 guide](phase-3-guide.md#run-verification). Expected results and failure handling are provided there.

## backend/app/api/health.py

Create/replace this file: `C:/Agent-ShieldX/backend/app/api/health.py`

[Open current file](../backend/app/api/health.py)

Root metadata reads the current version/settings. Liveness returns a current UTC timestamp without requiring the database. Readiness calls Database.check_ready and returns its verified revision; unavailable errors are handled centrally as 503.

Complete contents — 43 lines; SHA-256 `2c258371df500b91b85033cda409017fd626298a4c9be296d31a57ccb9a69909`:

```python
"""The minimal API surface for the monorepo foundation."""

from datetime import UTC, datetime

from fastapi import APIRouter, Request

from app import __version__
from app.schemas.health import ApiInfoResponse, HealthResponse, ReadyResponse

router = APIRouter(tags=["Foundation"])


@router.get("/", response_model=ApiInfoResponse)
def api_info(request: Request) -> ApiInfoResponse:
    return ApiInfoResponse(
        name=request.app.state.settings.app_name,
        version=__version__,
        phase=3,
        health_url="/api/health",
        docs_url="/docs",
    )


@router.get("/api/health", response_model=HealthResponse)
def health(request: Request) -> HealthResponse:
    return HealthResponse(
        status="ok",
        service="agentshieldx-api",
        version=__version__,
        environment=request.app.state.settings.app_env,
        checked_at=datetime.now(UTC),
    )


@router.get("/api/health/ready", response_model=ReadyResponse)
def ready(request: Request) -> ReadyResponse:
    revision = request.app.state.database.check_ready()
    return ReadyResponse(
        status="ready",
        database="postgresql",
        schema_revision=revision,
        checked_at=datetime.now(UTC),
    )
```

Important lines and interactions:

- Lines 14–21, `api_info`: Implements api info within the flow described above.
- Lines 25–32, `health`: Implements health within the flow described above.
- Lines 36–43, `ready`: Implements ready within the flow described above.

How to test: use the matching migration, seed, backend, frontend, or lifecycle verification section in [the Phase 3 guide](phase-3-guide.md#run-verification). Expected results and failure handling are provided there.

## backend/app/main.py

Create/replace this file: `C:/Agent-ShieldX/backend/app/main.py`

[Open current file](../backend/app/main.py)

create_app composes settings, injected or configured storage, local browser origins, routers, and handlers. Lifespan disposes storage on shutdown; it never creates schema. Database errors return safe 503 responses. Validation returns 422 without echoing input. HTTP and unexpected failures retain safe structured messages. Dependency injection lets tests use a guarded PostgreSQL connection rather than mocking stored data.

Complete contents — 118 lines; SHA-256 `fd78d8284701a367dc04270d4ad5c6349ce05eb0caad08ab0e75704e9118c1bd`:

```python
"""Assemble the API, its development boundary, and safe error responses."""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app import __version__
from app.api.catalog import router as catalog_router
from app.api.health import router
from app.core.config import Settings, get_settings
from app.core.database import Database, DatabaseUnavailable

logger = logging.getLogger(__name__)


def create_app(
    settings: Settings | None = None, *, database: Database | None = None
) -> FastAPI:
    config = settings if settings is not None else get_settings()
    storage = database if database is not None else Database(config)

    @asynccontextmanager
    async def lifespan(_application: FastAPI):
        try:
            yield
        finally:
            storage.dispose()

    application = FastAPI(
        title=config.app_name,
        version=__version__,
        description=(
            "Phase 3 database foundation. Stored catalogs are read-only over HTTP; "
            "agent execution and runtime security are not implemented yet."
        ),
        lifespan=lifespan,
    )
    application.state.settings = config
    application.state.database = storage
    application.add_middleware(
        CORSMiddleware,
        allow_origins=config.cors_origins,
        allow_credentials=False,
        allow_methods=["GET"],
        allow_headers=["Accept", "Content-Type"],
    )
    application.include_router(router)
    application.include_router(catalog_router)

    @application.exception_handler(DatabaseUnavailable)
    async def database_error(
        _request: Request, error: DatabaseUnavailable
    ) -> JSONResponse:
        return JSONResponse(
            status_code=503,
            content={
                "error": {
                    "code": error.code,
                    "message": "The application database is not ready.",
                }
            },
        )

    @application.exception_handler(RequestValidationError)
    async def validation_error(
        _request: Request, _error: RequestValidationError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content={
                "error": {
                    "code": "INVALID_REQUEST",
                    "message": "Check the documented request parameters.",
                }
            },
        )

    @application.exception_handler(StarletteHTTPException)
    async def http_error(
        _request: Request, error: StarletteHTTPException
    ) -> JSONResponse:
        return JSONResponse(
            status_code=error.status_code,
            headers=error.headers,
            content={
                "error": {
                    "code": "NOT_FOUND" if error.status_code == 404 else "HTTP_ERROR",
                    "message": (
                        "The requested endpoint was not found."
                        if error.status_code == 404
                        else "The request could not be completed."
                    ),
                }
            },
        )

    @application.exception_handler(Exception)
    async def unexpected_error(_request: Request, _error: Exception) -> JSONResponse:
        logger.exception("An unexpected API error occurred")
        return JSONResponse(
            status_code=500,
            content={
                "error": {
                    "code": "INTERNAL_ERROR",
                    "message": "The service could not complete the request.",
                }
            },
        )

    return application


app = create_app()
```

Important lines and interactions:

- Lines 21–115, `create_app`: Assembles configured storage, lifecycle cleanup, local CORS, routers, and safe error handlers.
- Lines 28–32, `lifespan`: Implements lifespan within the flow described above.
- Lines 56–67, `database_error`: Implements database error within the flow described above.
- Lines 70–81, `validation_error`: Implements validation error within the flow described above.
- Lines 84–100, `http_error`: Implements http error within the flow described above.
- Lines 103–113, `unexpected_error`: Implements unexpected error within the flow described above.

How to test: use the matching migration, seed, backend, frontend, or lifecycle verification section in [the Phase 3 guide](phase-3-guide.md#run-verification). Expected results and failure handling are provided there.

## backend/app/seed.py

Create/replace this file: `C:/Agent-ShieldX/backend/app/seed.py`

[Open current file](../backend/app/seed.py)

fixture_id uses a stable namespace/key; repeating the seed recognizes the same UUIDs. The nested add helper inserts only missing records and never overwrites an existing one. Explicit flushes establish parents before dependents. Descriptors are marked registered/planned/disabled; one session/event visibly labels the persistence fixture. main wraps all insertions in one transaction using the application role, prints counts only, and disposes its engine.

Complete contents — 138 lines; SHA-256 `9fd5967629df3f11c237bb63b79c936188e768de3fda469065c41bf01dab6eae`:

```python
"""Explicit, idempotent registry fixtures; never simulate completed agent activity."""

from uuid import NAMESPACE_URL, uuid5

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import Agent, AgentSession, Event, Resource, Sensitivity, Tool


def fixture_id(key: str):
    return uuid5(NAMESPACE_URL, f"agentshieldx:phase3:{key}")


def seed_foundation(session: Session) -> dict[str, int]:
    """Caller owns the transaction. Existing records are retained, never overwritten."""
    inserted = dict.fromkeys(("agents", "tools", "resources", "sessions", "events"), 0)

    def add(model, key, category, **values):
        identity = fixture_id(key)
        if session.get(model, identity) is None:
            session.add(model(id=identity, **values))
            session.flush()
            inserted[category] += 1
        return identity

    mock = add(
        Agent,
        "agent:mock",
        "agents",
        slug="mock-lab-agent",
        name="Deterministic mock agent (registered)",
        provider="mock",
        description="Registry descriptor only. Execution begins in Phase 4.",
    )
    add(
        Agent,
        "agent:local",
        "agents",
        slug="local-llm-agent",
        name="Local LLM adapter (disabled)",
        provider="local_llm",
        status="DISABLED",
        description="Reserved descriptor; no model has been configured or executed.",
    )
    for slug in (
        "search_documents",
        "read_document",
        "query_database",
        "read_file",
        "write_file",
        "call_internal_api",
        "send_external_request",
    ):
        add(
            Tool,
            f"tool:{slug}",
            "tools",
            slug=slug,
            name=slug.replace("_", " ").title(),
            description=(
                "Planned lab tool descriptor; no implementation is executable here."
            ),
        )
    descriptors = [
        ("public-handbook", "documents", "document", Sensitivity.PUBLIC),
        ("internal-playbook", "documents", "document", Sensitivity.INTERNAL),
        ("synthetic-customer-table", "database", "table", Sensitivity.CONFIDENTIAL),
        ("public-notes", "files", "file", Sensitivity.PUBLIC),
        ("synthetic-payroll", "files", "file", Sensitivity.RESTRICTED),
        ("internal-service", "internal_api", "endpoint", Sensitivity.INTERNAL),
        (
            "external-sink-simulator",
            "external_simulator",
            "endpoint",
            Sensitivity.PUBLIC,
        ),
        (
            "synthetic-secret-placeholder",
            "secrets",
            "placeholder",
            Sensitivity.RESTRICTED,
        ),
    ]
    for name, group, kind, sensitivity in descriptors:
        add(
            Resource,
            f"resource:{name}",
            "resources",
            name=name,
            uri=f"lab://{group}/{name}",
            group_name=group,
            resource_type=kind,
            sensitivity=sensitivity,
        )
    run = add(
        AgentSession,
        "session:persistence-fixture",
        "sessions",
        agent_id=mock,
        goal="Persistence fixture only; no agent or tool execution.",
        is_fixture=True,
    )
    add(
        Event,
        "event:fixture-seeded",
        "events",
        session_id=run,
        agent_id=mock,
        sequence_number=1,
        event_type="FIXTURE_SEEDED",
        payload={
            "is_fixture": True,
            "purpose": "Phase 3 persistence verification",
            "agent_executed": False,
            "tool_executed": False,
        },
    )
    return inserted


def main() -> None:
    engine = create_engine(
        get_settings().database_url_for("application"),
        hide_parameters=True,
        connect_args={"connect_timeout": 3},
    )
    try:
        with Session(engine) as session, session.begin():
            inserted = seed_foundation(session)
        print(f"Inserted labeled Phase 3 fixtures: {inserted}")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
```

Important lines and interactions:

- Lines 12–13, `fixture_id`: Derives the same UUID5 identity each time a fixture key is used.
- Lines 16–120, `seed_foundation`: Inserts stable labeled descriptors/fixtures without committing or overwriting; the caller owns the transaction.
- Lines 20–26, `add`: Checks a stable identity, inserts only when missing, flushes dependencies, and increments real insertion counts.
- Lines 123–134, `main`: Implements main within the flow described above.

How to test: use the matching migration, seed, backend, frontend, or lifecycle verification section in [the Phase 3 guide](phase-3-guide.md#run-verification). Expected results and failure handling are provided there.

## backend/run.py

Create/replace this file: `C:/Agent-ShieldX/backend/run.py`

[Open current file](../backend/run.py)

Starts Uvicorn with validated loopback host/port, log level, and optional development reload. --no-reload is used by the owned verification helper process; it requires a restart to load code changes. No database schema mutation occurs here.

Complete contents — 30 lines; SHA-256 `4e88c49c40755e45f41605f1e14053ff1174219ed51027d1323ffa2b53749844`:

```python
"""Start the local API from the repository root without activating the venv."""

import argparse
from pathlib import Path

import uvicorn
from app.core.config import get_settings


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the local AgentShield-X API")
    parser.add_argument(
        "--no-reload", action="store_true", help="Disable file watching"
    )
    arguments = parser.parse_args()
    settings = get_settings()
    uvicorn.run(
        "app.main:app",
        host=settings.backend_host,
        port=settings.backend_port,
        log_level=settings.log_level.lower(),
        reload=not arguments.no_reload,
        reload_dirs=[str(Path(__file__).parent / "app")]
        if not arguments.no_reload
        else None,
    )


if __name__ == "__main__":
    main()
```

Important lines and interactions:

- Lines 10–26, `main`: Implements main within the flow described above.

How to test: use the matching migration, seed, backend, frontend, or lifecycle verification section in [the Phase 3 guide](phase-3-guide.md#run-verification). Expected results and failure handling are provided there.

## backend/tests/conftest.py

Create/replace this file: `C:/Agent-ShieldX/backend/tests/conftest.py`

[Open current file](../backend/tests/conftest.py)

Registers --database and skips database-marked tests unless explicitly enabled. Unit tests do not silently start or reset PostgreSQL.

Complete contents — 20 lines; SHA-256 `35003edb8d65dbf410414c432858db7490b744ba315ade1e1903b6112a5ceb0f`:

```python
import pytest


def pytest_addoption(parser):
    parser.addoption(
        "--database",
        action="store_true",
        default=False,
        help="Run PostgreSQL tests using only agentshieldx_test.",
    )


def pytest_collection_modifyitems(config, items):
    if not config.getoption("--database"):
        skip = pytest.mark.skip(
            reason="Use --database for the isolated PostgreSQL tests."
        )
        for item in items:
            if "database" in item.keywords:
                item.add_marker(skip)
```

Important lines and interactions:

- Lines 4–10, `pytest_addoption`: Implements pytest addoption within the flow described above.
- Lines 13–20, `pytest_collection_modifyitems`: Implements pytest collection modifyitems within the flow described above.

How to test: use the matching migration, seed, backend, frontend, or lifecycle verification section in [the Phase 3 guide](phase-3-guide.md#run-verification). Expected results and failure handling are provided there.

## backend/tests/test_foundation.py

Create/replace this file: `C:/Agent-ShieldX/backend/tests/test_foundation.py`

[Open current file](../backend/tests/test_foundation.py)

Retains Phase 2 liveness, CORS, safe errors, settings, and local bind checks; root metadata now expects Phase 3. These are process/API foundation tests, not attack effectiveness measurements.

Complete contents — 96 lines; SHA-256 `ea060e4a89ffc17900745584f81c56b69e3c953d027cdba6a4d3350871acb0b7`:

```python
from datetime import UTC, datetime, timedelta

import pytest
from app.core.config import Settings
from app.main import create_app
from fastapi.testclient import TestClient
from pydantic import ValidationError


@pytest.fixture
def client():
    with TestClient(create_app(Settings(_env_file=None))) as test_client:
        yield test_client


def test_health_reports_a_live_process_without_invented_services(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["service"] == "agentshieldx-api"
    assert payload["environment"] == "development"
    checked_at = datetime.fromisoformat(payload["checked_at"].replace("Z", "+00:00"))
    assert abs(datetime.now(UTC) - checked_at) < timedelta(seconds=10)
    assert "risk_score" not in payload
    assert "database" not in payload


def test_root_points_to_working_health_and_api_documentation(client):
    info = client.get("/").json()
    assert info["phase"] == 3
    assert client.get(info["health_url"]).status_code == 200
    assert client.get(info["docs_url"]).status_code == 200
    assert client.get("/openapi.json").json()["info"]["version"] == info["version"]


@pytest.mark.parametrize("origin", ["http://localhost:3000", "http://127.0.0.1:3000"])
def test_local_frontend_origin_can_read_health(client, origin):
    response = client.options(
        "/api/health",
        headers={"Origin": origin, "Access-Control-Request-Method": "GET"},
    )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == origin
    assert "access-control-allow-credentials" not in response.headers


def test_unrecognized_origin_is_not_granted_browser_access(client):
    response = client.options(
        "/api/health",
        headers={
            "Origin": "https://untrusted.example",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert response.status_code == 400
    assert "access-control-allow-origin" not in response.headers


def test_unknown_action_route_returns_structured_error(client):
    response = client.get("/api/tools/invoke")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


def test_unexpected_error_does_not_expose_internal_details():
    application = create_app(Settings(_env_file=None))

    @application.get("/test-only-error")
    def fail_in_test():
        raise RuntimeError("private exception details")

    with TestClient(application, raise_server_exceptions=False) as test_client:
        response = test_client.get("/test-only-error")
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "INTERNAL_ERROR"
    assert "private exception details" not in response.text


def test_dotenv_settings_load_without_requiring_future_databases(tmp_path):
    env_file = tmp_path / ".env"
    env_file.write_text(
        "APP_NAME=Configured lab\nLOG_LEVEL=DEBUG\nDATABASE_URL=\n", encoding="utf-8"
    )
    settings = Settings(_env_file=env_file)
    assert settings.app_name == "Configured lab"
    assert settings.log_level == "DEBUG"


@pytest.mark.parametrize(
    "overrides",
    [{"backend_host": "0.0.0.0"}, {"backend_port": 0}, {"app_env": "production"}],
)
def test_unprotected_development_server_rejects_unsafe_configuration(overrides):
    with pytest.raises(ValidationError):
        Settings(_env_file=None, **overrides)
```

Important lines and interactions:

- Lines 11–13, `client`: Implements client within the flow described above.
- Lines 16–26, `test_health_reports_a_live_process_without_invented_services`: Verifies health reports a live process without invented services against the setup described above.
- Lines 29–34, `test_root_points_to_working_health_and_api_documentation`: Verifies root points to working health and api documentation against the setup described above.
- Lines 38–45, `test_local_frontend_origin_can_read_health`: Verifies local frontend origin can read health against the setup described above.
- Lines 48–57, `test_unrecognized_origin_is_not_granted_browser_access`: Verifies unrecognized origin is not granted browser access against the setup described above.
- Lines 60–63, `test_unknown_action_route_returns_structured_error`: Verifies unknown action route returns structured error against the setup described above.
- Lines 66–77, `test_unexpected_error_does_not_expose_internal_details`: Verifies unexpected error does not expose internal details against the setup described above.
- Lines 70–71, `fail_in_test`: Implements fail in test within the flow described above.
- Lines 80–87, `test_dotenv_settings_load_without_requiring_future_databases`: Verifies dotenv settings load without requiring future databases against the setup described above.
- Lines 94–96, `test_unprotected_development_server_rejects_unsafe_configuration`: Verifies unprotected development server rejects unsafe configuration against the setup described above.

How to test: use the matching migration, seed, backend, frontend, or lifecycle verification section in [the Phase 3 guide](phase-3-guide.md#run-verification). Expected results and failure handling are provided there.

## backend/tests/test_database_config.py

Create/replace this file: `C:/Agent-ShieldX/backend/tests/test_database_config.py`

[Open current file](../backend/tests/test_database_config.py)

Checks unavailable/unconfigured behavior, rejects external or privileged database URL overrides, verifies special password characters remain encoded, rejects invalid pagination, and confirms the credential initializer never replaces an existing file. Fixture passwords are test literals, not working credentials.

Complete contents — 74 lines; SHA-256 `065c7eb047b17fe7869b5d4c7a2dd0d781836b49b13c4a58383bb7339160e726`:

```python
import importlib.util
from pathlib import Path

import pytest
from app.core.config import Settings
from app.main import create_app
from fastapi.testclient import TestClient


def test_unconfigured_database_is_unready_but_process_stays_live():
    with TestClient(create_app(Settings(_env_file=None))) as client:
        assert client.get("/api/health").status_code == 200
        for path in ("/api/health/ready", "/api/agents", "/api/events"):
            response = client.get(path)
            assert response.status_code == 503
            assert response.json()["error"]["code"] == "DATABASE_NOT_CONFIGURED"


@pytest.mark.parametrize(
    "url",
    [
        "sqlite:///fallback.db",
        "postgresql+psycopg://agentshieldx_app:private@remote.example:5432/agentshieldx",
        "postgresql+psycopg://agentshieldx_admin:private@localhost:5432/agentshieldx",
        "postgresql+psycopg://agentshieldx_app:private@localhost:5432/other",
        "postgresql+psycopg://agentshieldx_app:private@localhost:5432/agentshieldx?options=unsafe",
        "invalid private text",
    ],
)
def test_database_target_guard_rejects_other_roles_hosts_databases_and_options(url):
    settings = Settings(_env_file=None, database_url=url)
    with pytest.raises(ValueError) as error:
        settings.database_url_for("application")
    assert "private" not in str(error.value)
    assert "private" not in repr(settings)


def test_password_characters_are_encoded_by_url_builder():
    password = "local-test-only:@/#?"
    url = Settings(_env_file=None, database_password=password).database_url_for(
        "application"
    )
    assert url.password == password
    assert url.username == "agentshieldx_app"
    assert password not in str(url)


@pytest.mark.parametrize(
    "query", ["limit=0", "limit=101", "offset=-1", "session_id=invalid"]
)
def test_catalog_parameters_are_validated_without_echoing_inputs(query):
    with TestClient(create_app(Settings(_env_file=None))) as client:
        result = client.get(f"/api/events?{query}")
        assert result.status_code == 422
        assert result.json()["error"]["code"] == "INVALID_REQUEST"
        assert "input" not in result.text


def test_environment_initializer_preserves_existing_credentials(tmp_path):
    path = Path(__file__).resolve().parents[2] / "scripts" / "init_local_env.py"
    spec = importlib.util.spec_from_file_location("init_local_env", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    (tmp_path / ".env.example").write_text(
        "POSTGRES_PASSWORD=\nDATABASE_PASSWORD=\nTEST_DATABASE_PASSWORD=\n",
        encoding="utf-8",
    )
    assert module.initialize_env(tmp_path)
    initial = (tmp_path / ".env").read_bytes()
    values = [line.partition(b"=")[2] for line in initial.splitlines()]
    assert len(set(values)) == 3
    assert all(len(value) >= 40 for value in values)
    assert not module.initialize_env(tmp_path)
    assert (tmp_path / ".env").read_bytes() == initial
```

Important lines and interactions:

- Lines 10–16, `test_unconfigured_database_is_unready_but_process_stays_live`: Verifies unconfigured database is unready but process stays live against the setup described above.
- Lines 30–35, `test_database_target_guard_rejects_other_roles_hosts_databases_and_options`: Verifies database target guard rejects other roles hosts databases and options against the setup described above.
- Lines 38–45, `test_password_characters_are_encoded_by_url_builder`: Verifies password characters are encoded by url builder against the setup described above.
- Lines 51–56, `test_catalog_parameters_are_validated_without_echoing_inputs`: Verifies catalog parameters are validated without echoing inputs against the setup described above.
- Lines 59–74, `test_environment_initializer_preserves_existing_credentials`: Verifies environment initializer preserves existing credentials against the setup described above.

How to test: use the matching migration, seed, backend, frontend, or lifecycle verification section in [the Phase 3 guide](phase-3-guide.md#run-verification). Expected results and failure handling are provided there.

## backend/tests/test_database.py

Create/replace this file: `C:/Agent-ShieldX/backend/tests/test_database.py`

[Open current file](../backend/tests/test_database.py)

Opt-in real PostgreSQL checks. The module engine validates the exact test role/database and refuses unknown tables before upgrade/check/downgrade/upgrade/check. Function fixtures roll back their outer transactions. Tests exercise UUID/JSON/timestamp persistence, seed idempotence, event ordering and constraints, foreign keys, rollback, wrong revision readiness, actual catalog responses, and runtime privilege denials. Only the permission test connects to the application database, using failing or rolled-back probes.

Complete contents — 278 lines; SHA-256 `8a3becfd607633ae015b952ae8cea6f89974759c4a6f59705dba099026abd8a6`:

```python
"""Real PostgreSQL tests. Schema resets are confined to agentshieldx_test."""

from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from app.core.config import Settings
from app.core.database import SCHEMA_REVISION, Database, DatabaseUnavailable
from app.main import create_app
from app.models import Agent, AgentSession, Event, Resource, Tool
from app.seed import fixture_id, seed_foundation
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, inspect, select, text
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import Session

pytestmark = pytest.mark.database


@pytest.fixture(scope="module")
def engine():
    url = Settings().database_url_for("test")
    # Settings validates the exact driver, loopback host, port, role and database.
    assert url.database == url.username == "agentshieldx_test"
    engine = create_engine(
        url, hide_parameters=True, connect_args={"connect_timeout": 3}
    )
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    try:
        with engine.connect() as connection:
            identity = connection.execute(
                text("SELECT current_database(), current_user")
            ).one()
            assert identity == ("agentshieldx_test", "agentshieldx_test")
            allowed = {
                "alembic_version",
                "agents",
                "agent_sessions",
                "events",
                "tools",
                "resources",
            }
            assert set(inspect(connection).get_table_names()) <= allowed
            connection.rollback()
            config.attributes["connection"] = connection
            command.upgrade(config, "head")
            command.check(config)
            command.downgrade(config, "base")
            assert set(inspect(connection).get_table_names()) == {"alembic_version"}
            connection.rollback()
            command.upgrade(config, "head")
            command.check(config)
        yield engine
    finally:
        engine.dispose()


@pytest.fixture
def session(engine):
    with engine.connect() as connection, connection.begin():
        with Session(connection, join_transaction_mode="create_savepoint") as session:
            yield session
        # The outer transaction rolls all fixture changes back after each test.
        connection.rollback()


def test_migration_created_all_five_entities_and_current_revision(engine):
    assert set(inspect(engine).get_table_names()) == {
        "alembic_version",
        "agents",
        "agent_sessions",
        "events",
        "tools",
        "resources",
    }
    assert Database(engine=engine).check_ready() == SCHEMA_REVISION


def test_wrong_migration_revision_is_reported_unready(engine):
    with engine.connect() as connection, connection.begin():
        connection.execute(
            text("UPDATE alembic_version SET version_num = 'test_wrong_revision'")
        )
        database = Database(engine=connection)
        with pytest.raises(DatabaseUnavailable) as error:
            database.check_ready()
        assert error.value.code == "DATABASE_SCHEMA_NOT_READY"
        connection.rollback()


def test_seed_is_idempotent_and_explicitly_labels_fixture_activity(session):
    assert seed_foundation(session) == {
        "agents": 2,
        "tools": 7,
        "resources": 8,
        "sessions": 1,
        "events": 1,
    }
    assert all(count == 0 for count in seed_foundation(session).values())
    run = session.get(AgentSession, fixture_id("session:persistence-fixture"))
    event = session.get(Event, fixture_id("event:fixture-seeded"))
    assert run.is_fixture and run.status == "CREATED"
    assert event.event_type == "FIXTURE_SEEDED"
    assert event.payload["agent_executed"] is False
    assert {r.sensitivity.value for r in session.scalars(select(Resource))} == {
        "PUBLIC",
        "INTERNAL",
        "CONFIDENTIAL",
        "RESTRICTED",
    }
    assert {t.status.value for t in session.scalars(select(Tool))} == {"PLANNED"}


def test_json_uuid_and_timezone_round_trip_in_sequence_order(session):
    seed_foundation(session)
    run = session.get(AgentSession, fixture_id("session:persistence-fixture"))
    for sequence in (3, 2):
        session.add(
            Event(
                session_id=run.id,
                agent_id=run.agent_id,
                sequence_number=sequence,
                event_type="TEST_FIXTURE",
                payload={"nested": {"values": [1, True, None]}},
            )
        )
    session.flush()
    session.expire_all()
    events = session.scalars(
        select(Event).where(Event.session_id == run.id).order_by(Event.sequence_number)
    ).all()
    assert [event.sequence_number for event in events] == [1, 2, 3]
    assert events[-1].payload["nested"]["values"] == [1, True, None]
    assert events[-1].timestamp.utcoffset().total_seconds() == 0


@pytest.mark.parametrize(
    "change",
    [
        "duplicate_sequence",
        "wrong_agent",
        "missing_session",
        "nonpositive_sequence",
        "invalid_schema",
        "array_payload",
    ],
)
def test_database_rejects_invalid_event_envelopes(session, change):
    seed_foundation(session)
    values = dict(
        id=uuid4(),
        session_id=fixture_id("session:persistence-fixture"),
        agent_id=fixture_id("agent:mock"),
        sequence_number=2,
        event_type="TEST_FIXTURE",
        schema_version=1,
        payload={},
    )
    if change == "duplicate_sequence":
        values["sequence_number"] = 1
    elif change == "wrong_agent":
        values["agent_id"] = fixture_id("agent:local")
    elif change == "missing_session":
        values["session_id"] = uuid4()
    elif change == "nonpositive_sequence":
        values["sequence_number"] = 0
    elif change == "invalid_schema":
        values["schema_version"] = 2
    else:
        values["payload"] = []
    with pytest.raises(IntegrityError), session.begin_nested():
        session.add(Event(**values))
        session.flush()


def test_foreign_keys_prevent_orphans_and_status_checks_reject_invalid_values(session):
    seed_foundation(session)
    with pytest.raises(IntegrityError), session.begin_nested():
        session.execute(
            text("DELETE FROM agents WHERE id = :id"), {"id": fixture_id("agent:mock")}
        )
    with pytest.raises(IntegrityError), session.begin_nested():
        session.execute(text("UPDATE agent_sessions SET status = 'INVENTED'"))
    with pytest.raises(IntegrityError), session.begin_nested():
        session.execute(text("UPDATE resources SET sensitivity = 'INVENTED'"))


def test_transaction_failure_rolls_back_earlier_insert(session):
    seed_foundation(session)
    before = session.scalar(select(func.count()).select_from(Agent))
    with pytest.raises(IntegrityError), session.begin_nested():
        session.add(
            Agent(
                slug="test-rollback", name="Test only", description="Rollback fixture"
            )
        )
        session.flush()
        session.execute(text("UPDATE agent_sessions SET status = 'INVENTED'"))
    assert session.scalar(select(func.count()).select_from(Agent)) == before


def test_http_catalog_uses_stored_rows_and_bounded_pagination(engine):
    # One connection keeps this API fixture isolated inside an outer rollback.
    with engine.connect() as connection, connection.begin():
        with Session(connection, join_transaction_mode="create_savepoint") as session:
            seed_foundation(session)
            session.commit()
        database = Database(engine=connection)
        database.session_factory.configure(join_transaction_mode="create_savepoint")
        # The test owns the borrowed connection; API shutdown leaves it open.
        with TestClient(
            create_app(Settings(_env_file=None), database=database)
        ) as client:
            assert client.get("/api/health/ready").status_code == 200
            for route, expected in (
                ("agents", 2),
                ("sessions", 1),
                ("events", 1),
                ("tools", 7),
                ("resources", 8),
            ):
                body = client.get(f"/api/{route}?limit=1").json()
                assert body["total"] == expected and len(body["items"]) == 1
            assert client.get("/api/agents?offset=100").json()["items"] == []
            body = client.get(
                f"/api/events?session_id={fixture_id('session:persistence-fixture')}"
            ).json()
            assert body["items"][0]["event_id"] == str(
                fixture_id("event:fixture-seeded")
            )
            assert client.post("/api/sessions", json={}).status_code == 405
        connection.rollback()


def test_runtime_role_cannot_change_schema_events_or_connect_to_test_database():
    settings = Settings()
    engine = create_engine(
        settings.database_url_for("application"),
        hide_parameters=True,
        connect_args={"connect_timeout": 3},
    )
    try:
        with engine.connect() as connection:
            assert (
                connection.execute(text("SELECT current_user")).scalar_one()
                == "agentshieldx_app"
            )
            assert (
                connection.execute(
                    text(
                        "SELECT rolsuper OR rolcreatedb OR rolcreaterole "
                        "FROM pg_roles WHERE rolname = current_user"
                    )
                ).scalar_one()
                is False
            )
            assert (
                connection.execute(
                    text(
                        "SELECT has_database_privilege("
                        "current_user, 'agentshieldx_test', 'CONNECT')"
                    )
                ).scalar_one()
                is False
            )
            connection.rollback()
            for statement in (
                "CREATE TABLE public.phase3_permission_probe (id integer)",
                "UPDATE events SET event_type = event_type WHERE false",
                "DELETE FROM events WHERE false",
            ):
                with pytest.raises(DBAPIError) as error, connection.begin():
                    connection.execute(text(statement))
                assert error.value.orig.sqlstate == "42501"
    finally:
        engine.dispose()
```

Important lines and interactions:

- Lines 23–57, `engine`: Verifies the named test target and known schema before migration round-trip checks; disposes connections afterward.
- Lines 61–66, `session`: Yields a scoped SQLAlchemy transaction session; context exit releases resources and SQL failures become sanitized unavailable errors.
- Lines 69–78, `test_migration_created_all_five_entities_and_current_revision`: Verifies migration created all five entities and current revision against the setup described above.
- Lines 81–90, `test_wrong_migration_revision_is_reported_unready`: Verifies wrong migration revision is reported unready against the setup described above.
- Lines 93–113, `test_seed_is_idempotent_and_explicitly_labels_fixture_activity`: Verifies seed is idempotent and explicitly labels fixture activity against the setup described above.
- Lines 116–136, `test_json_uuid_and_timezone_round_trip_in_sequence_order`: Verifies json uuid and timezone round trip in sequence order against the setup described above.
- Lines 150–175, `test_database_rejects_invalid_event_envelopes`: Verifies database rejects invalid event envelopes against the setup described above.
- Lines 178–187, `test_foreign_keys_prevent_orphans_and_status_checks_reject_invalid_values`: Verifies foreign keys prevent orphans and status checks reject invalid values against the setup described above.
- Lines 190–201, `test_transaction_failure_rolls_back_earlier_insert`: Verifies transaction failure rolls back earlier insert against the setup described above.
- Lines 204–234, `test_http_catalog_uses_stored_rows_and_bounded_pagination`: Verifies http catalog uses stored rows and bounded pagination against the setup described above.
- Lines 237–278, `test_runtime_role_cannot_change_schema_events_or_connect_to_test_database`: Verifies runtime role cannot change schema events or connect to test database against the setup described above.

How to test: use the matching migration, seed, backend, frontend, or lifecycle verification section in [the Phase 3 guide](phase-3-guide.md#run-verification). Expected results and failure handling are provided there.

## scripts/init_local_env.py

Create/replace this file: `C:/Agent-ShieldX/scripts/init_local_env.py`

[Open current file](../scripts/init_local_env.py)

Uses secrets.token_urlsafe for independent passwords, checks the example contains required fields, and creates .env with exclusive creation so it cannot replace an existing file. Only a status message is printed. The mode requests private POSIX permissions where supported; Windows protection still depends on account/directory ACLs.

Complete contents — 44 lines; SHA-256 `490e27887169cdf2f2e7a01046cd3983a392ed0d8f5912154a1f90cb1fd8fc74`:

```python
"""Create local lab credentials once without displaying or replacing secrets."""

import os
import secrets
from pathlib import Path


def initialize_env(root: Path) -> bool:
    destination = root / ".env"
    if destination.exists():
        return False
    template = (root / ".env.example").read_text(encoding="utf-8")
    passwords = {
        name: secrets.token_urlsafe(32)
        for name in ("POSTGRES_PASSWORD", "DATABASE_PASSWORD", "TEST_DATABASE_PASSWORD")
    }
    lines = []
    found = set()
    for line in template.splitlines():
        name = line.partition("=")[0]
        if name in passwords:
            line = f"{name}={passwords[name]}"
            found.add(name)
        lines.append(line)
    if found != set(passwords):
        raise ValueError("The example is missing a required local password field.")
    descriptor = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as stream:
        stream.write("\n".join(lines) + "\n")
    return True


if __name__ == "__main__":
    project_root = Path(__file__).resolve().parents[1]
    if initialize_env(project_root):
        print(
            "Created ignored .env with three separate generated lab passwords. "
            "No secrets displayed."
        )
    else:
        print(
            "Existing .env retained unchanged. "
            "Its database credentials must already be configured."
        )
```

Important lines and interactions:

- Lines 8–30, `initialize_env`: Retains an existing file, fills required password fields, and exclusively creates a new ignored environment file.

How to test: use the matching migration, seed, backend, frontend, or lifecycle verification section in [the Phase 3 guide](phase-3-guide.md#run-verification). Expected results and failure handling are provided there.

## scripts/lock_python_dependencies.py

Create/replace this file: `C:/Agent-ShieldX/scripts/lock_python_dependencies.py`

[Open current file](../scripts/lock_python_dependencies.py)

Maintainer helper parses direct input files and recursively included requirements. closure walks installed distribution metadata, evaluates active extras and current platform markers, checks required versions, and avoids revisiting the same package/extra set. It writes deterministic runtime and development-only locks. It does not resolve new versions or fetch packages; install and validate deliberately before running it.

Complete contents — 69 lines; SHA-256 `32b8393a28c937e2974037db3c1d616ed08cd1afc2b83baa3783b397e4d9fe40`:

```python
"""Pin installed dependency closures, including active extras and platform markers."""

from importlib.metadata import distribution
from pathlib import Path

from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

ROOT = Path(__file__).resolve().parents[1] / "backend"


def inputs(path: Path) -> list[Requirement]:
    result = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if line.startswith("-r "):
            result.extend(inputs(path.parent / line[3:].strip()))
        elif line and not line.startswith("#"):
            result.append(Requirement(line))
    return result


def closure(requirements: list[Requirement]) -> dict[str, str]:
    pending = list(requirements)
    visited = set()
    versions = {}
    while pending:
        requirement = pending.pop()
        name = canonicalize_name(requirement.name)
        key = (name, frozenset(requirement.extras))
        if key in visited:
            continue
        visited.add(key)
        package = distribution(name)
        if package.version not in requirement.specifier:
            raise ValueError(f"Installed {name} does not satisfy its required version.")
        versions[name] = package.version
        for raw in package.requires or []:
            dependency = Requirement(raw)
            if dependency.marker is None or any(
                dependency.marker.evaluate({"extra": extra})
                for extra in ("", *requirement.extras)
            ):
                pending.append(dependency)
    return versions


if __name__ == "__main__":
    runtime = closure(inputs(ROOT / "requirements.in"))
    development = closure(inputs(ROOT / "requirements-dev.in"))
    header = "# Generated from installed metadata on Windows / Python 3.14.\n"
    for filename, packages, prefix in (
        ("requirements.txt", runtime, ""),
        (
            "requirements-dev.txt",
            {k: v for k, v in development.items() if k not in runtime},
            "-r requirements.txt\n",
        ),
    ):
        (ROOT / filename).write_text(
            header
            + prefix
            + "".join(
                f"{name}=={version}\n" for name, version in sorted(packages.items())
            ),
            encoding="utf-8",
            newline="\n",
        )
    print("Updated runtime and development locks from installed dependency metadata.")
```

Important lines and interactions:

- Lines 12–20, `inputs`: Reads requirement inputs and recursively follows relative -r includes.
- Lines 23–45, `closure`: Walks the installed dependency graph for active extras/markers and records exact versions.

How to test: use the matching migration, seed, backend, frontend, or lifecycle verification section in [the Phase 3 guide](phase-3-guide.md#run-verification). Expected results and failure handling are provided there.

## scripts/verify_database_lifecycle.py

Create/replace this file: `C:/Agent-ShieldX/scripts/verify_database_lifecycle.py`

[Open current file](../scripts/verify_database_lifecycle.py)

Reads the default local API, snapshots record IDs, and runs only the known Compose project/service. It stops postgres briefly, asserts correct HTTP outage responses, always attempts recovery in finally, waits for readiness, and compares identities after restart. The ignored result file records infrastructure validation only. The current verifier refuses more than 100 rows per catalog rather than silently validating a partial snapshot.

Complete contents — 94 lines; SHA-256 `fccdc0a8c1d03f627c2f246411a5345aa8223c6bcbeb88da27490f655eb331cf`:

```python
"""Verify a real database outage/recovery without deleting containers or volumes.

Run only in the local development lab with the API already running. This briefly
stops this project's postgres service, and always attempts to start it again.
"""

import json
import subprocess
import time
from datetime import UTC, datetime
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
ORIGIN = "http://127.0.0.1:8000"
ROUTES = ("agents", "sessions", "events", "tools", "resources")


def get(path):
    try:
        with urlopen(ORIGIN + path, timeout=12) as response:
            return response.status, json.load(response)
    except HTTPError as error:
        return error.code, json.load(error)


def snapshot():
    result = {}
    for route in ROUTES:
        status, page = get(f"/api/{route}?limit=100")
        assert status == 200, f"Stored {route} are unavailable before verification."
        assert page["total"] <= 100, "Use a paginated verifier for a larger lab."
        key = "event_id" if route == "events" else "id"
        result[route] = sorted(row[key] for row in page["items"])
    return result


def compose(*arguments):
    subprocess.run(
        [
            "docker",
            "compose",
            "--env-file",
            str(ROOT / ".env"),
            "-f",
            str(ROOT / "infra/docker/compose.dev.yaml"),
            *arguments,
        ],
        cwd=ROOT,
        check=True,
        timeout=90,
    )


def main():
    assert get("/api/health/ready")[0] == 200, (
        "Start the migrated database and API first."
    )
    before = snapshot()
    outage = {}
    try:
        compose("stop", "postgres")
        for route in ("/api/health", "/api/health/ready", "/api/agents"):
            status, body = get(route)
            outage[route] = status
            assert status == (200 if route == "/api/health" else 503)
            if status == 503:
                assert body["error"]["code"] == "DATABASE_UNAVAILABLE"
                assert "password" not in json.dumps(body).lower()
    finally:
        compose("up", "-d", "--wait", "postgres")
    for _ in range(10):
        if get("/api/health/ready")[0] == 200:
            break
        time.sleep(1)
    assert get("/api/health/ready")[0] == 200
    after = snapshot()
    assert before == after, "Record identities changed across database restart."
    result = {
        "checked_at": datetime.now(UTC).isoformat(),
        "outage_http": outage,
        "recovered": True,
        "record_ids_preserved": True,
        "counts": {route: len(ids) for route, ids in after.items()},
    }
    output = ROOT / ".local-data/phase-3-lifecycle-validation.json"
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
```

Important lines and interactions:

- Lines 20–25, `get`: Reads a real HTTP response or HTTP error body as JSON with a bounded timeout.
- Lines 28–36, `snapshot`: Reads every baseline catalog and records actual UUIDs, refusing partial pagination.
- Lines 39–53, `compose`: Runs the fixed development Compose configuration with a bounded wait and no volume deletion.
- Lines 56–90, `main`: Implements main within the flow described above.

How to test: use the matching migration, seed, backend, frontend, or lifecycle verification section in [the Phase 3 guide](phase-3-guide.md#run-verification). Expected results and failure handling are provided there.

## frontend/components/foundation-overview.tsx

Create/replace this file: `C:/Agent-ShieldX/frontend/components/foundation-overview.tsx`

[Open current file](../frontend/components/foundation-overview.tsx)

Retains the tested abortable real-health flow. Milestones now mark Phase 02 accepted, Phase 03 current, and Phase 04 next. Styling follows the current state rather than array position. The database card opens the real readiness endpoint without claiming its liveness badge represents database health. The footer explains registry fixtures versus future execution/security features. No security metrics or fake incidents are rendered.

Complete contents — 470 lines; SHA-256 `c7edf5f66f9c24b8a587a5fd6a184d9d5d1cefe5ded48e5d97de982f93c7353a`:

```tsx
"use client";

import {
  Activity,
  ArrowRight,
  ArrowUpRight,
  Blocks,
  BookOpen,
  Check,
  Circle,
  Code2,
  Database,
  FileCheck2,
  LayoutDashboard,
  LoaderCircle,
  RefreshCw,
  Server,
  Shield,
  ShieldCheck,
  Terminal,
  Unplug,
} from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";

import { Button } from "@/components/ui/button";
import { fetchHealth, getApiOrigin, type HealthResult } from "@/lib/health";
import { cn } from "@/lib/utils";

type Connection =
  | { phase: "checking" }
  | { phase: "connected"; result: HealthResult }
  | { phase: "unavailable" };

const milestones = [
  {
    phase: "02",
    name: "Monorepo foundation",
    description: "A working interface and API connection.",
    state: "Accepted",
    icon: Blocks,
  },
  {
    phase: "03",
    name: "Database foundation",
    description: "Persistent agents, sessions, and events.",
    state: "Current",
    icon: Database,
  },
  {
    phase: "04",
    name: "Controlled agent",
    description: "A reproducible agent loop with real tools.",
    state: "Next",
    icon: Terminal,
  },
  {
    phase: "06",
    name: "Runtime gateway",
    description: "A central boundary before tool execution.",
    state: "Planned",
    icon: ShieldCheck,
  },
];

export function FoundationOverview() {
  const [connection, setConnection] = useState<Connection>({ phase: "checking" });
  const [apiOrigin] = useState(() => getApiOrigin());
  const activeRequest = useRef<AbortController | null>(null);

  const checkHealth = useCallback(() => {
    activeRequest.current?.abort();
    const controller = new AbortController();
    activeRequest.current = controller;
    fetchHealth(apiOrigin, { signal: controller.signal })
      .then((result) => {
        if (!controller.signal.aborted) setConnection({ phase: "connected", result });
      })
      .catch(() => {
        if (!controller.signal.aborted) setConnection({ phase: "unavailable" });
      });
  }, [apiOrigin]);

  useEffect(() => {
    checkHealth();
    return () => activeRequest.current?.abort();
  }, [checkHealth]);

  const healthy = connection.phase === "connected";
  const checking = connection.phase === "checking";
  const status = healthy ? "Connected" : checking ? "Checking" : "Unavailable";
  const refresh = () => {
    setConnection({ phase: "checking" });
    checkHealth();
  };

  return (
    <div className="min-h-screen lg:grid lg:grid-cols-[236px_1fr]">
      <a
        className="sr-only focus:not-sr-only focus:absolute focus:z-50 focus:bg-card focus:p-4"
        href="#main"
      >
        Skip to content
      </a>
      <aside className="border-b border-border bg-[#0d141d] lg:fixed lg:inset-y-0 lg:w-[236px] lg:border-r lg:border-b-0">
        <div className="flex items-center gap-3 px-6 py-7">
          <span className="flex size-9 items-center justify-center rounded-lg border border-primary/25 bg-primary/10 text-primary">
            <Shield size={21} aria-hidden="true" />
          </span>
          <div>
            <p className="text-sm font-semibold tracking-wide">
              AgentShield<span className="text-primary">-X</span>
            </p>
            <p className="mt-0.5 text-[10px] tracking-[0.2em] text-muted-foreground">
              RUNTIME SECURITY
            </p>
          </div>
        </div>
        <nav aria-label="Workspace navigation" className="px-4 pb-4 lg:mt-4">
          <p className="mb-3 hidden px-3 text-[10px] font-semibold tracking-[0.18em] text-muted-foreground lg:block">
            WORKSPACE
          </p>
          <div className="flex gap-1 lg:block lg:space-y-1">
            <a
              href="#overview"
              aria-current="page"
              className="flex items-center gap-3 rounded-md border border-primary/15 bg-primary/10 px-3 py-2.5 text-sm text-primary"
            >
              <LayoutDashboard size={16} aria-hidden="true" />
              Overview
            </a>
            <a
              href="#services"
              className="flex items-center gap-3 rounded-md px-3 py-2.5 text-sm text-muted-foreground hover:bg-accent hover:text-foreground"
            >
              <Activity size={16} aria-hidden="true" />
              Services
            </a>
            <a
              href="#roadmap"
              className="flex items-center gap-3 rounded-md px-3 py-2.5 text-sm text-muted-foreground hover:bg-accent hover:text-foreground"
            >
              <Blocks size={16} aria-hidden="true" />
              Build path
            </a>
          </div>
          <div className="mt-9 hidden border-t border-border pt-6 lg:block">
            <p className="mb-3 px-3 text-[10px] font-semibold tracking-[0.18em] text-muted-foreground">
              DEVELOPER TOOLS
            </p>
            <a
              href={`${apiOrigin}/docs`}
              target="_blank"
              rel="noreferrer"
              className="flex items-center gap-3 px-3 py-2.5 text-sm text-muted-foreground hover:text-foreground"
            >
              <BookOpen size={16} aria-hidden="true" />
              API reference
              <ArrowUpRight className="ml-auto" size={13} aria-hidden="true" />
            </a>
          </div>
        </nav>
        <div className="absolute right-5 bottom-6 left-5 hidden rounded-lg border border-border p-3.5 lg:block">
          <div className="flex items-center gap-2 text-xs font-medium">
            <span className="size-1.5 rounded-full bg-primary" />
            Local workspace
          </div>
          <p className="mt-2 text-xs leading-relaxed text-muted-foreground">
            Development foundation.
            <br />
            Security features follow their build phases.
          </p>
        </div>
      </aside>

      <div className="min-w-0 lg:col-start-2">
        <header className="flex h-[68px] items-center justify-between gap-3 border-b border-border px-6 lg:px-10">
          <div className="flex items-center gap-2 text-xs text-muted-foreground">
            <span>Workspace</span>
            <span className="text-border">/</span>
            <span className="text-foreground">Overview</span>
          </div>
          <span className="rounded border border-border px-2.5 py-1 font-mono text-[10px] tracking-wider text-muted-foreground">
            LOCAL DEVELOPMENT
          </span>
        </header>

        <main id="main" className="mx-auto max-w-[1480px] px-6 py-9 lg:px-10 lg:py-10">
          <section id="overview" className="scroll-mt-6">
            <div className="mb-3 flex items-center gap-2 text-[11px] font-medium tracking-[0.15em] text-primary">
              <span className="h-px w-5 bg-primary" />
              PHASE 03 / DATABASE FOUNDATION
            </div>
            <div className="flex flex-col justify-between gap-5 xl:flex-row xl:items-end">
              <div>
                <h1 className="text-3xl font-semibold tracking-tight sm:text-[34px]">
                  Workspace overview
                </h1>
                <p className="mt-3 max-w-xl text-sm leading-6 text-muted-foreground">
                  The foundation for evidence-aware agent security.
                  <br className="hidden sm:block" />
                  Verify your services before building the next layer.
                </p>
              </div>
              <div className="flex flex-wrap gap-2">
                <Button variant="outline" asChild>
                  <a href={`${apiOrigin}/docs`} target="_blank" rel="noreferrer">
                    <BookOpen />
                    API reference
                    <ArrowUpRight />
                  </a>
                </Button>
                <Button onClick={refresh} disabled={checking}>
                  <RefreshCw
                    className={cn(checking && "animate-spin motion-reduce:animate-none")}
                  />
                  {checking ? "Checking services" : "Refresh health"}
                </Button>
              </div>
            </div>
          </section>

          <section
            id="services"
            aria-label="Service availability"
            className="mt-8 grid gap-4 md:grid-cols-3"
          >
            <div className="rounded-xl border border-border bg-card p-5">
              <div className="flex items-center justify-between">
                <Server size={19} className="text-muted-foreground" aria-hidden="true" />
                <StatusBadge state={connection.phase} />
              </div>
              <p className="mt-5 text-sm font-medium">Backend API</p>
              <p className="mt-1.5 font-mono text-xs text-muted-foreground">{apiOrigin}</p>
              <div className="mt-5 border-t border-border pt-3 text-xs text-muted-foreground">
                {healthy
                  ? `API version ${connection.result.payload.version}`
                  : checking
                    ? "Requesting live health status"
                    : "Connection could not be established"}
              </div>
            </div>
            <div className="rounded-xl border border-border bg-card p-5">
              <div className="flex items-center justify-between">
                <Code2 size={19} className="text-muted-foreground" aria-hidden="true" />
                <span className="flex items-center gap-1.5 text-xs text-primary">
                  <Check size={13} aria-hidden="true" />
                  Page loaded
                </span>
              </div>
              <p className="mt-5 text-sm font-medium">Frontend application</p>
              <p className="mt-1.5 font-mono text-xs text-muted-foreground">Next.js / TypeScript</p>
              <div className="mt-5 border-t border-border pt-3 text-xs text-muted-foreground">
                Serving this workspace in your browser
              </div>
            </div>
            <div className="rounded-xl border border-border bg-card p-5">
              <div className="flex items-center justify-between">
                <Database size={19} className="text-muted-foreground" aria-hidden="true" />
                <span className="text-[10px] font-medium tracking-wider text-muted-foreground">
                  STORED CATALOGS
                </span>
              </div>
              <p className="mt-5 text-sm font-medium">Database foundation</p>
              <p className="mt-1.5 font-mono text-xs text-muted-foreground">
                PostgreSQL / Phase 03
              </p>
              <div className="mt-5 border-t border-border pt-3 text-xs text-muted-foreground">
                <a
                  href={`${apiOrigin}/api/health/ready`}
                  target="_blank"
                  rel="noreferrer"
                  className="text-primary hover:underline"
                >
                  Check database readiness <span aria-hidden="true">↗</span>
                </a>
              </div>
            </div>
          </section>

          <div className="mt-7 grid items-start gap-6 xl:grid-cols-[minmax(0,1.45fr)_minmax(280px,1fr)]">
            <section
              className="overflow-hidden rounded-xl border border-border bg-card"
              aria-labelledby="connection-heading"
            >
              <div className="flex items-center justify-between border-b border-border px-6 py-5">
                <div>
                  <h2 id="connection-heading" className="text-sm font-semibold">
                    Service connection
                  </h2>
                  <p className="mt-1 text-xs text-muted-foreground">
                    A live response from your local API
                  </p>
                </div>
                <Activity size={17} className="text-muted-foreground" aria-hidden="true" />
              </div>
              <div className="px-6 py-6">
                <div className="flex items-center justify-center gap-4 rounded-lg border border-border bg-background px-3 py-5 sm:gap-7">
                  <div className="text-center">
                    <Code2 size={23} className="mx-auto text-muted-foreground" aria-hidden="true" />
                    <p className="mt-2 text-xs">Browser</p>
                  </div>
                  <span className="h-px w-8 bg-border sm:w-12" />
                  <span className="rounded border border-border bg-muted px-2 py-1 font-mono text-[10px] text-muted-foreground">
                    HTTP GET
                  </span>
                  <ArrowRight
                    size={17}
                    className={healthy ? "text-primary" : "text-muted-foreground"}
                    aria-hidden="true"
                  />
                  <div className="text-center">
                    <Server
                      size={23}
                      className={cn("mx-auto", healthy ? "text-primary" : "text-muted-foreground")}
                      aria-hidden="true"
                    />
                    <p className="mt-2 text-xs">FastAPI</p>
                  </div>
                </div>
                <div className="mt-6 flex items-center justify-between gap-2 text-xs">
                  <span className="font-mono text-muted-foreground">GET /api/health</span>
                  <span className={healthy ? "text-primary" : "text-muted-foreground"}>
                    {healthy ? `HTTP ${connection.result.httpStatus}` : status}
                  </span>
                </div>
                <div
                  className="mt-3 min-h-[191px] rounded-lg border border-border bg-background p-4"
                  aria-live="polite"
                  aria-busy={checking}
                >
                  {healthy ? (
                    <section aria-label="Live API health response">
                      <pre className="whitespace-pre-wrap break-all font-mono text-[11px] leading-[1.85] text-[#b7c8d8]">
                        {JSON.stringify(connection.result.payload, null, 2)}
                      </pre>
                    </section>
                  ) : checking ? (
                    <div className="flex min-h-[155px] items-center justify-center gap-2 text-xs text-muted-foreground">
                      <LoaderCircle
                        size={17}
                        className="animate-spin motion-reduce:animate-none"
                        aria-hidden="true"
                      />
                      Checking the backend connection…
                    </div>
                  ) : (
                    <div
                      role="alert"
                      className="flex min-h-[155px] flex-col items-center justify-center text-center"
                    >
                      <Unplug size={22} className="mb-3 text-amber-300" aria-hidden="true" />
                      <p className="text-sm font-medium">Backend unavailable</p>
                      <p className="mt-2 max-w-xs text-xs leading-5 text-muted-foreground">
                        The local API is not responding with a valid health result. Start the
                        backend, then refresh health.
                      </p>
                    </div>
                  )}
                </div>
                <p className="mt-4 text-[11px] leading-5 text-muted-foreground">
                  {healthy
                    ? `Response timestamp: ${new Date(connection.result.payload.checked_at).toLocaleString()}`
                    : "No successful response is being presented as current health."}
                </p>
              </div>
            </section>

            <section
              id="roadmap"
              aria-labelledby="roadmap-heading"
              className="rounded-xl border border-border bg-card"
            >
              <div className="border-b border-border px-6 py-5">
                <h2 id="roadmap-heading" className="text-sm font-semibold">
                  Build path
                </h2>
                <p className="mt-1 text-xs text-muted-foreground">
                  Each layer has its own acceptance gate
                </p>
              </div>
              <div className="px-6 py-2">
                {milestones.map((item, index) => (
                  <div
                    key={item.phase}
                    className={cn(
                      "flex gap-3 py-4",
                      index !== milestones.length - 1 && "border-b border-border/70",
                    )}
                  >
                    <div
                      className={cn(
                        "mt-0.5 flex size-8 shrink-0 items-center justify-center rounded-lg border",
                        item.state === "Current"
                          ? "border-primary/25 bg-primary/10 text-primary"
                          : "border-border text-muted-foreground",
                      )}
                    >
                      <item.icon size={15} aria-hidden="true" />
                    </div>
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-mono text-[10px] text-muted-foreground">
                          PHASE {item.phase}
                        </span>
                        <span
                          className={cn(
                            "text-[10px]",
                            item.state === "Current" ? "text-primary" : "text-muted-foreground",
                          )}
                        >
                          {item.state}
                        </span>
                      </div>
                      <h3 className="mt-1 text-xs font-medium">{item.name}</h3>
                      <p className="mt-1 text-xs leading-5 text-muted-foreground">
                        {item.description}
                      </p>
                    </div>
                  </div>
                ))}
              </div>
            </section>
          </div>

          <div className="mt-7 flex items-start gap-3 rounded-lg border border-border px-5 py-4">
            <FileCheck2
              size={17}
              className="mt-0.5 shrink-0 text-muted-foreground"
              aria-hidden="true"
            />
            <p className="text-xs leading-5 text-muted-foreground">
              <span className="font-medium text-foreground">An honest foundation.</span> This
              workspace reports API availability. Stored registry fixtures are available through the
              API reference. Agent execution, security decisions, incidents, and research metrics
              follow their implementation phases.
            </p>
          </div>
          <footer className="mt-8 flex flex-wrap items-center justify-between gap-3 border-t border-border pt-5 text-[10px] text-muted-foreground">
            <span>
              AGENTSHIELD-X <span className="mx-2 text-border">/</span> EVIDENCE-AWARE RUNTIME
              SECURITY
            </span>
            <span className="flex items-center gap-2">
              <Circle size={7} className="fill-current" aria-hidden="true" />
              Local development foundation
            </span>
          </footer>
        </main>
      </div>
    </div>
  );
}

function StatusBadge({ state }: { state: Connection["phase"] }) {
  return (
    <span
      className={cn(
        "flex items-center gap-1.5 text-xs",
        state === "connected"
          ? "text-primary"
          : state === "checking"
            ? "text-muted-foreground"
            : "text-amber-300",
      )}
    >
      <span className="size-1.5 rounded-full bg-current" />
      {state === "connected" ? "Connected" : state === "checking" ? "Checking" : "Unavailable"}
    </span>
  );
}
```

Important lines and interactions:

- Read the complete file in order with the purpose paragraph above: declarations specify dependencies/configuration/templates/UI; none is a recorded research result. The guide explains how the relevant loader or runtime consumes it.

How to test: use the matching migration, seed, backend, frontend, or lifecycle verification section in [the Phase 3 guide](phase-3-guide.md#run-verification). Expected results and failure handling are provided there.
