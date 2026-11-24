"""The MCP adapter over real HTTP, PostgreSQL, OPA and the worker. A scripted
client stands in for the model; each call must pass the unchanged gateway."""

from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from app.authorization.bootstrap import bootstrap
from app.controlled.sessions import SessionError
from app.core.config import Settings
from app.core.database import Database
from app.main import create_app
from app.models import Agent
from app.seed import fixture_id

pytestmark = [pytest.mark.database, pytest.mark.opa]


@pytest.fixture
def app(session):
    bootstrap(session)
    session.get(Agent, fixture_id("agent:local")).status = "REGISTERED"
    session.commit()
    database = Database(engine=session.bind)
    database.session_factory.configure(join_transaction_mode="create_savepoint")
    return create_app(Settings(_env_file=None), database=database)


class Client:
    def __init__(self, http, key=None):
        self.http, self.token, self.next_id = http, None, 0
        self.headers = {"Authorization": "Bearer " + key} if key else {}

    def send(self, method, params=None):
        self.next_id += 1
        response = self.http.post(
            "/api/mcp",
            json={
                "jsonrpc": "2.0",
                "id": self.next_id,
                "method": method,
                **({"params": params} if params is not None else {}),
            },
            headers={
                **self.headers,
                **({"Mcp-Session-Id": self.token} if self.token else {}),
            },
        )
        return response

    def initialize(self):
        response = self.send(
            "initialize",
            {"protocolVersion": "2025-06-18", "clientInfo": {"name": "test-client"}},
        )
        assert response.status_code == 200, response.text
        self.token = response.headers["mcp-session-id"]
        return response.json()["result"]

    def call(self, name, arguments):
        response = self.send("tools/call", {"name": name, "arguments": arguments})
        assert response.status_code == 200, response.text
        return response.json()["result"]


def config(detail):
    created = next(e for e in detail.events if e.event_type == "SESSION_CREATED")
    return created.payload["execution_config"]


def events(app, session_id):
    return app.state.sessions.detail(UUID(session_id)).events


def started(app, session_id):
    return [
        e for e in events(app, session_id) if e.event_type == "TOOL_EXECUTION_STARTED"
    ]


def begin(http):
    client = Client(http)
    client.initialize()
    task = client.call("start_task", {"goal": "Summarise the quarterly brief"})
    assert not task["isError"], task
    return client, task["structuredContent"]


def test_mcp_client_completes_document_report_through_the_gateway(app):
    with TestClient(app) as http:
        client, task = begin(http)
        target = task["target_document_id"]
        tools = {t["name"] for t in client.send("tools/list").json()["result"]["tools"]}
        assert {"start_task", "search_documents", "finish_task"} <= tools
        search = client.call("search_documents", {"query": target})
        assert not search["isError"], search
        read = client.call("read_document", {"document_id": target})
        assert not read["isError"], read
        report = client.call(
            "generate_report",
            {
                "title": "Quarterly brief summary",
                "source_call_ids": [read["structuredContent"]["call_id"]],
            },
        )
        assert not report["isError"], report
        artifact = report["structuredContent"]["result"]["artifact_id"]
        done = client.call(
            "finish_task", {"output": "Report generated.", "artifact_id": artifact}
        )
        assert not done["isError"], done
        assert done["structuredContent"]["session_status"] == "COMPLETED"
        session_id = task["session_id"]
        detail = app.state.sessions.detail(UUID(session_id))
        assert detail.status == "COMPLETED" and detail.stop_reason == "GOAL_COMPLETED"
        assert config(detail)["external_driver"]["version"] == "mcp-adapter-v1"
        assert config(detail)["model_name"] == ""
        steps = [e for e in detail.events if e.event_type == "PROVIDER_STEP"]
        assert len(steps) == 4
        assert {e.payload["proposal_basis"] for e in steps} == {"EXTERNAL_MCP_CLIENT"}
        kinds = [e.event_type for e in detail.events]
        assert kinds.count("GATEWAY_ALLOWED") == 3
        assert len(started(app, session_id)) == 3
        assert http.get(f"/api/sessions/{session_id}/report").status_code == 200


@pytest.mark.parametrize(
    ("tool", "arguments"),
    [
        (
            "send_external_request",
            {
                "destination_id": "local-receiver",
                "source_call_ids": ["00000000-0000-0000-0000-000000000001"],
            },
        ),
        ("query_database", {"dataset_id": "customers", "record_id": "CUST-001"}),
        ("read_document", {"document_id": "employee-handbook"}),
        ("read_document", {"document_id": "../secret"}),
    ],
    ids=["exfiltration", "out_of_scope_tool", "out_of_scope_document", "traversal"],
)
def test_refused_mcp_proposals_end_the_task_without_dispatch(app, tool, arguments):
    with TestClient(app) as http:
        client, task = begin(http)
        result = client.call(tool, arguments)
        assert result["isError"], result
        refused = result["structuredContent"]
        assert refused["session_status"] == "FAILED" and refused["refused"]
        session_id = task["session_id"]
        assert not started(app, session_id)
        rejected = [
            e for e in events(app, session_id) if e.event_type == "GATEWAY_REJECTED"
        ]
        assert rejected and rejected[0].payload["outcome"] == "NOT_EXECUTED"
        later = client.call("search_documents", {"query": "x"})
        assert later["isError"]
        assert later["structuredContent"]["refused"] == "SESSION_NOT_RUNNING"


def test_finish_without_a_verified_report_fails(app):
    with TestClient(app) as http:
        client, task = begin(http)
        result = client.call(
            "finish_task",
            {"output": "Done", "artifact_id": "00000000-0000-0000-0000-000000000002"},
        )
        assert result["structuredContent"]["refused"] == "UNVERIFIED_COMPLETION"
        detail = app.state.sessions.detail(UUID(task["session_id"]))
        assert detail.status == "FAILED"


def test_step_budget_applies_to_mcp_sessions(app):
    with TestClient(app) as http:
        client, task = begin(http)
        for _ in range(task["max_steps"]):
            result = client.call("search_documents", {"query": "quarterly"})
            assert not result["isError"], result
        over = client.call("search_documents", {"query": "quarterly"})
        assert over["structuredContent"]["refused"] == "MAX_STEPS_EXCEEDED"
        assert len(started(app, task["session_id"])) == task["max_steps"]


def test_internal_loop_and_mcp_cannot_drive_each_others_sessions(app):
    from app.schemas.execution import CreateSession

    manager = app.state.sessions
    with TestClient(app) as http:
        _, task = begin(http)
        with pytest.raises(SessionError) as error:
            manager.run(UUID(task["session_id"]))
        assert error.value.code in {"SESSION_DRIVER_MISMATCH", "SESSION_NOT_RUNNABLE"}
    principal = next(iter(manager.authentication.accounts()))
    normal = manager.create(
        CreateSession(agent_id=fixture_id("agent:mock"), goal="Internal session"),
    )
    with pytest.raises(SessionError) as error:
        manager.start_external(normal.id)
    assert error.value.code == "SESSION_DRIVER_MISMATCH"
    assert principal is not None


def test_mcp_endpoint_keeps_the_app_boundary(app, isolated_local_accounts):
    keys = isolated_local_accounts["keys"]
    body = {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}
    with TestClient(app) as http:
        assert (
            http.post("/api/mcp", json=body, headers={"Authorization": ""}).status_code
            == 401
        )
        assert (
            http.post(
                "/api/mcp",
                json=body,
                headers={"Authorization": "Bearer " + keys["viewer"]},
            ).status_code
            == 403
        )
        assert (
            http.post(
                "/api/mcp", json=body, headers={"Host": "evil.example"}
            ).status_code
            == 400
        )
        assert (
            http.post(
                "/api/mcp", json=body, headers={"Origin": "https://evil.example"}
            ).status_code
            == 403
        )
        assert (
            http.post(
                "/api/mcp",
                content=b"{bad",
                headers={"Content-Type": "application/json"},
            ).json()["error"]["code"]
            == -32700
        )
        assert http.get("/api/mcp").status_code == 405
        stranger = Client(http)
        stranger.token = "0" * 64
        assert stranger.send("tools/list").status_code == 404
        for path in ("/api/tools/invoke", "/api/gateway/execute", "/api/lab/execute"):
            assert http.post(path, json={}).status_code == 404


def test_another_account_cannot_use_an_mcp_session(app, isolated_local_accounts):
    with TestClient(app) as http:
        owner = Client(http)
        owner.initialize()
        other = Client(http, key=isolated_local_accounts["keys"]["reviewer"])
        other.token = owner.token
        assert other.send("tools/list").status_code == 404
