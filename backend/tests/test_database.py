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
