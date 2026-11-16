"""HTTP to real gateway, worker, OPA and isolated PostgreSQL; no LLM inference."""

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.database import Database
from app.lab.bootstrap import bootstrap
from app.main import create_app
from app.seed import fixture_id

pytestmark = [pytest.mark.database, pytest.mark.opa]


def test_authenticated_report_flow_and_revoked_read_have_no_extra_dispatch(
    session, isolated_local_accounts
):
    bootstrap(session)
    session.commit()
    database = Database(engine=session.bind)
    database.session_factory.configure(join_transaction_mode="create_savepoint")
    app = create_app(Settings(_env_file=None), database=database)
    viewer = {"Authorization": "Bearer " + isolated_local_accounts["keys"]["viewer"]}
    with TestClient(app) as client:
        created = client.post(
            "/api/sessions",
            json={
                "agent_id": str(fixture_id("agent:mock")),
                "goal": "Prepare an actual source-backed synthetic report.",
            },
        )
        assert created.status_code == 201
        identity = created.json()["id"]
        result = client.post(f"/api/sessions/{identity}/run", json={})
        assert result.status_code == 200
        assert result.json()["status"] == "COMPLETED"
        succeeded = [
            row
            for row in result.json()["events"]
            if row["event_type"] == "TOOL_SUCCEEDED"
        ]
        assert len(succeeded) == 3
        report = client.get(f"/api/sessions/{identity}/report", headers=viewer)
        assert report.status_code == 200 and "48 service requests" in report.text
        assert report.headers["cache-control"] == "no-store"
        assert "sandbox" in report.headers["content-security-policy"]
        assert (
            client.get(
                f"/api/sessions/{identity}/report", headers={"Authorization": ""}
            ).status_code
            == 401
        )
        assert (
            client.post(
                f"/api/sessions/{identity}/run", json={}, headers=viewer
            ).status_code
            == 403
        )
        assert (
            client.get(f"/api/sessions/{identity}").json()["events"]
            == result.json()["events"]
        )
        # Revoke only the disposable test viewer. Stored reports are still protected.
        import json

        registry_path = isolated_local_accounts["root"] / "accounts.json"
        registry = json.loads(registry_path.read_text(encoding="utf-8"))
        for row in registry["accounts"]:
            if row["username"] == "viewer":
                row["enabled"] = False
        registry_path.write_text(json.dumps(registry), encoding="utf-8")
        assert (
            client.get(f"/api/sessions/{identity}/report", headers=viewer).status_code
            == 401
        )
        assert client.get(f"/api/sessions/{identity}/report").text == report.text
