from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.config import Settings
from app.main import create_app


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
    assert info["phase"] == 11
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
