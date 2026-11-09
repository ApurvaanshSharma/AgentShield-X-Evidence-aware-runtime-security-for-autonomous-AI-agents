import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


@pytest.mark.parametrize(
    "origin", ["http://untrusted.example", "null", "http://localhost:9999"]
)
def test_cross_site_mutations_are_rejected_before_database_access(origin):
    with TestClient(create_app(Settings(_env_file=None))) as client:
        response = client.post("/api/sessions", json={}, headers={"Origin": origin})
        assert response.status_code == 403
        assert response.json()["error"]["code"] == "FORBIDDEN_ORIGIN"


def test_simple_content_type_and_large_command_body_are_refused():
    with TestClient(create_app(Settings(_env_file=None))) as client:
        assert (
            client.post(
                "/api/sessions", content="{}", headers={"Content-Type": "text/plain"}
            ).status_code
            == 415
        )
        assert (
            client.post("/api/sessions", json={"goal": "x" * 17_000}).status_code == 413
        )


def test_allowed_browser_origin_can_preflight_json_session_commands():
    with TestClient(create_app(Settings(_env_file=None))) as client:
        response = client.options(
            "/api/sessions",
            headers={
                "Origin": "http://localhost:3000",
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "content-type",
            },
        )
        assert response.status_code == 200
        assert (
            response.headers["access-control-allow-origin"] == "http://localhost:3000"
        )
