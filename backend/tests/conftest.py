from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import Session

from app.core.config import Settings


@pytest.fixture(autouse=True)
def isolated_local_accounts(monkeypatch, tmp_path):
    """All test credentials are disposable; production account files are never read."""
    import json

    from fastapi.testclient import TestClient

    from app.authentication.local import LocalAccounts
    from setup_operators import initialize

    root = tmp_path / "local-accounts"
    initialize(root)
    original_accounts = LocalAccounts.__init__

    def account_init(self, selected=None):
        original_accounts(self, root if selected is None else selected)

    monkeypatch.setattr(LocalAccounts, "__init__", account_init)
    keys = json.loads((root / "initial-access-keys.json").read_text(encoding="utf-8"))[
        "keys"
    ]
    accounts = LocalAccounts(root)
    principals = {
        name: accounts.authenticate("Bearer " + key) for name, key in keys.items()
    }
    original_client = TestClient.__init__

    def client_init(self, *args, **kwargs):
        kwargs.setdefault("base_url", "http://127.0.0.1:8000")
        kwargs["headers"] = {
            "Authorization": "Bearer " + keys["operator"],
            **kwargs.get("headers", {}),
        }
        original_client(self, *args, **kwargs)

    monkeypatch.setattr(TestClient, "__init__", client_init)
    return {"root": root, "keys": keys, "accounts": accounts, "principals": principals}


@pytest.fixture(autouse=True)
def legacy_normal_review_harness(request, monkeypatch, isolated_local_accounts):
    """Existing normal-flow regressions now include an actual independent review."""
    if request.module.__name__.startswith(
        (
            "test_response",
            "test_authentication",
            "test_simulation",
            "test_pilot",
            "test_experiment",
            "test_evaluation",
            "test_hardening",
        )
    ):
        return
    from app.controlled.sessions import SessionManager
    from app.response.models import ReviewCommand

    original = SessionManager.run
    users = isolated_local_accounts["principals"]

    def reviewed_run(self, identity):
        result = original(self, identity)
        for _ in range(20):
            if result.status != "WAITING_APPROVAL":
                return result
            pending = self.responses.approvals.detail(
                result.pending_approval_id, users["reviewer"]
            )
            self.responses.approvals.review(
                result.pending_approval_id,
                ReviewCommand(
                    decision="APPROVED",
                    reason="Independent synthetic regression review of exact action",
                    binding_sha256=pending["binding_sha256"],
                ),
                users["reviewer"],
            )
            result = self.resume(
                result.id, result.pending_approval_id, requester=users["operator"]
            )
        raise AssertionError("Regression review exceeded the bounded action count.")

    monkeypatch.setattr(SessionManager, "run", reviewed_run)


def pytest_addoption(parser):
    parser.addoption(
        "--neo4j",
        action="store_true",
        default=False,
        help="Use only the explicitly owned disposable graph test namespace on 7688.",
    )
    parser.addoption(
        "--opa",
        action="store_true",
        default=False,
        help="Run integration tests against this project's verified OPA on 8182.",
    )
    parser.addoption(
        "--lab-services",
        action="store_true",
        default=False,
        help="Enable actual loopback-service tests; start the Phase 5 services first.",
    )
    parser.addoption(
        "--database",
        action="store_true",
        default=False,
        help="Run PostgreSQL tests using only agentshieldx_test.",
    )


def pytest_collection_modifyitems(config, items):
    if not config.getoption("--neo4j"):
        for item in items:
            if "neo4j" in item.keywords:
                item.add_marker(
                    pytest.mark.skip(reason="Use --neo4j with the owned graph service.")
                )
    if not config.getoption("--opa"):
        for item in items:
            if "opa" in item.keywords:
                item.add_marker(pytest.mark.skip(reason="Use --opa with OPA running."))
    if not config.getoption("--lab-services"):
        for item in items:
            if "lab_services" in item.keywords:
                item.add_marker(
                    pytest.mark.skip(
                        reason="Use --lab-services with the local lab services running."
                    )
                )
    if not config.getoption("--database"):
        skip = pytest.mark.skip(
            reason="Use --database for the isolated PostgreSQL tests."
        )
        for item in items:
            if "database" in item.keywords:
                item.add_marker(skip)


@pytest.fixture(scope="module")
def engine():
    url = Settings().database_url_for("test")
    assert url.database == url.username == "agentshieldx_test"
    engine = create_engine(
        url, hide_parameters=True, connect_args={"connect_timeout": 3}
    )
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    try:
        with engine.connect() as connection:
            assert connection.execute(
                text("SELECT current_database(), current_user")
            ).one() == ("agentshieldx_test", "agentshieldx_test")
            allowed = {
                "attack_runs",
                "attack_outcomes",
                "session_controls",
                "response_decisions",
                "approvals",
                "approval_reviews",
                "capability_changes",
                "graph_control",
                "graph_jobs",
                "security_incidents",
                "alembic_version",
                "risk_assessments",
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
            # Exact test DB/role/table guards above authorize disposable test reset.
            for table in (
                "attack_outcomes",
                "attack_runs",
                "approval_reviews",
                "approvals",
                "capability_changes",
                "response_decisions",
                "session_controls",
            ):
                connection.execute(text(f"DELETE FROM {table}"))
            connection.execute(text("DELETE FROM security_incidents"))
            connection.execute(text("DELETE FROM graph_jobs"))
            connection.execute(
                text("DELETE FROM events WHERE schema_version IN (2,3,4)")
            )
            connection.execute(text("DELETE FROM risk_assessments"))
            connection.commit()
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
        connection.rollback()


@pytest.fixture(autouse=True)
def no_experiment_index_warmup(monkeypatch):
    """Tests never read the machine's real experiment records in the background."""
    monkeypatch.setenv("EXPERIMENT_INDEX_WARMUP", "false")


@pytest.fixture(autouse=True)
def isolated_span_export(monkeypatch, tmp_path):
    """Test exporters never write the running API's diagnostic files or leak threads."""
    from app.telemetry.runtime import LocalExporter, Telemetry

    instances = []
    original = Telemetry.__init__

    def initialize(self, settings, *, exporter=None):
        original(
            self,
            settings,
            exporter=exporter
            if exporter is not None
            else LocalExporter(tmp_path / "telemetry"),
        )
        instances.append(self)

    monkeypatch.setattr(Telemetry, "__init__", initialize)
    yield
    for instance in instances:
        instance.shutdown()
