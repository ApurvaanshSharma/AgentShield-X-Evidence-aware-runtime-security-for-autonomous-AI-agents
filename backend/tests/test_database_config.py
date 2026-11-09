import importlib.util
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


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
