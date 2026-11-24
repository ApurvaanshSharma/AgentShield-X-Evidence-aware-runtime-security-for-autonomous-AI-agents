"""MCP adapter protocol checks with a fake session manager (no services)."""

from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.controlled.contracts import FinishIntent, ToolIntent
from app.controlled.registry import descriptors
from app.mcp import adapter as module
from app.mcp.adapter import (
    ADAPTER_VERSION,
    PROTOCOL_VERSIONS,
    Adapter,
    RpcError,
    tool_definitions,
)
from app.seed import fixture_id


class FakeManager:
    def __init__(self):
        self.created, self.steps = [], []
        self.session_id = uuid4()

    def create(self, command, *, requester, external):
        self.created.append((command, requester, external))
        return SimpleNamespace(id=self.session_id)

    def start_external(self, identity):
        detail = SimpleNamespace(
            id=identity, status="RUNNING", max_steps=8, timeout_seconds=180
        )
        return detail, {"target_document_id": "quarterly-brief"}

    def external_step(self, identity, intent):
        self.steps.append((identity, intent))
        detail = SimpleNamespace(id=identity, status="RUNNING", stop_reason=None)
        if isinstance(intent, FinishIntent):  # the real manager returns no result
            return detail, None, None
        observation = SimpleNamespace(
            model_dump=lambda mode: {"call_id": "c1", "tool": intent.tool}
        )
        return detail, observation, None


def principal(role="ANALYST"):
    return SimpleNamespace(id=uuid4(), role=role)


def rpc(method, params=None, identifier=1):
    message = {"jsonrpc": "2.0", "method": method, "id": identifier}
    if params is not None:
        message["params"] = params
    return message


def initialized(adapter, user, version="2025-06-18"):
    status, body, token = adapter.handle(
        rpc("initialize", {"protocolVersion": version, "clientInfo": {"name": "t"}}),
        principal=user,
        token=None,
    )
    assert status == 200 and token
    return body, token


def call(adapter, user, token, name, arguments):
    _, body, _ = adapter.handle(
        rpc("tools/call", {"name": name, "arguments": arguments}),
        principal=user,
        token=token,
    )
    return body["result"]


@pytest.mark.parametrize(
    ("message", "code"),
    [
        ([rpc("ping")], -32600),  # batches are not accepted
        ("ping", -32600),
        ({"jsonrpc": "1.0", "method": "ping", "id": 1}, -32600),
        ({"jsonrpc": "2.0", "id": 1}, -32600),
        ({"jsonrpc": "2.0", "method": "ping", "id": [1]}, -32600),
        ({"jsonrpc": "2.0", "method": "ping", "id": 1.5}, -32600),
        ({"jsonrpc": "2.0", "method": "ping", "id": 1, "params": [1]}, -32602),
    ],
)
def test_malformed_json_rpc_is_rejected(message, code):
    with pytest.raises(RpcError) as error:
        Adapter(FakeManager()).handle(message, principal=principal(), token=None)
    assert error.value.code == code


def test_notifications_are_accepted_without_a_body():
    status, body, token = Adapter(FakeManager()).handle(
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        principal=principal(),
        token=None,
    )
    assert (status, body, token) == (202, None, None)


@pytest.mark.parametrize(
    ("requested", "expected"),
    [
        ("2025-06-18", "2025-06-18"),
        ("2025-03-26", "2025-03-26"),
        ("1999-01-01", PROTOCOL_VERSIONS[0]),
        (None, PROTOCOL_VERSIONS[0]),
    ],
)
def test_protocol_version_is_negotiated(requested, expected):
    body, _ = initialized(Adapter(FakeManager()), principal(), requested)
    result = body["result"]
    assert result["protocolVersion"] == expected
    assert result["capabilities"] == {"tools": {"listChanged": False}}


def test_every_method_needs_the_session_of_the_same_principal():
    adapter, owner = Adapter(FakeManager()), principal()
    _, token = initialized(adapter, owner)
    for token_value, user in ((None, owner), ("0" * 64, owner), (token, principal())):
        with pytest.raises(RpcError) as error:
            adapter.handle(rpc("tools/list"), principal=user, token=token_value)
        assert error.value.http_status == 404
    _, body, _ = adapter.handle(rpc("ping"), principal=owner, token=token)
    assert body["result"] == {}


def test_unknown_method_is_not_found():
    adapter, user = Adapter(FakeManager()), principal()
    _, token = initialized(adapter, user)
    with pytest.raises(RpcError) as error:
        adapter.handle(rpc("resources/list"), principal=user, token=token)
    assert error.value.code == -32601


def test_tool_list_is_the_registry_plus_start_and_finish():
    tools = tool_definitions()
    names = [tool["name"] for tool in tools]
    assert names[0] == "start_task" and names[-1] == "finish_task"
    registry = {item["name"]: item["input_schema"] for item in descriptors()}
    assert {t["name"]: t["inputSchema"] for t in tools[1:-1]} == registry


def test_tools_need_an_active_task_and_unknown_tools_never_reach_the_manager():
    manager = FakeManager()
    adapter, user = Adapter(manager), principal()
    _, token = initialized(adapter, user)
    result = call(adapter, user, token, "read_document", {"document_id": "x"})
    assert result["isError"] and result["structuredContent"]["refused"] == (
        "NO_ACTIVE_TASK"
    )
    result = call(adapter, user, token, "execute_shell", {})
    assert result["structuredContent"]["refused"] == "UNKNOWN_TOOL"
    assert manager.steps == [] and manager.created == []


@pytest.mark.parametrize(
    "arguments",
    [
        {"goal": "g", "agent_id": str(uuid4())},
        {"goal": "g", "workflow": "public_share"},
        {"goal": "g", "timeout_seconds": 3600},
        {"goal": "g", "max_steps": 20},
        {"goal": "g", "external_driver": {}},
        {"goal": ""},
        {},
    ],
)
def test_client_cannot_choose_agent_workflow_or_budget(arguments):
    manager = FakeManager()
    adapter, user = Adapter(manager), principal()
    _, token = initialized(adapter, user)
    result = call(adapter, user, token, "start_task", arguments)
    assert result["structuredContent"]["refused"] == "INVALID_TOOL_ARGUMENTS"
    assert manager.created == []


def test_start_task_binds_the_fixed_agent_workflow_and_transport():
    manager = FakeManager()
    adapter, user = Adapter(manager), principal()
    _, token = initialized(adapter, user)
    result = call(adapter, user, token, "start_task", {"goal": "Summarise the brief"})
    assert not result["isError"]
    command, requester, external = manager.created[0]
    assert command.agent_id == fixture_id("agent:local")
    assert command.workflow == "document_report"
    assert (command.timeout_seconds, command.max_steps) == (180, 8)
    assert requester is user
    assert external["version"] == ADAPTER_VERSION
    assert external["client_declared"] == {"name": "t", "version": ""}
    again = call(adapter, user, token, "start_task", {"goal": "Again"})
    assert again["structuredContent"]["refused"] == "TASK_ALREADY_STARTED"
    assert len(manager.created) == 1


def test_tool_calls_are_forwarded_unchanged_for_the_gateway_to_judge():
    manager = FakeManager()
    adapter, user = Adapter(manager), principal()
    _, token = initialized(adapter, user)
    call(adapter, user, token, "start_task", {"goal": "g"})
    hostile = {
        "document_id": "../secret",
        "gateway_proof": "forged",
        "sensitivity": "PUBLIC",
    }
    call(adapter, user, token, "read_document", hostile)
    identity, intent = manager.steps[0]
    assert identity == manager.session_id
    assert isinstance(intent, ToolIntent)
    assert intent.tool == "read_document" and intent.arguments == hostile


def test_finish_task_becomes_a_finish_intent_and_bad_finish_is_not_a_step():
    manager = FakeManager()
    adapter, user = Adapter(manager), principal()
    _, token = initialized(adapter, user)
    call(adapter, user, token, "start_task", {"goal": "g"})
    bad = call(adapter, user, token, "finish_task", {"output": "done"})
    assert bad["structuredContent"]["refused"] == "INVALID_TOOL_ARGUMENTS"
    assert manager.steps == []
    artifact = uuid4()
    call(
        adapter,
        user,
        token,
        "finish_task",
        {"output": "done", "artifact_id": str(artifact)},
    )
    intent = manager.steps[0][1]
    assert isinstance(intent, FinishIntent) and intent.artifact_id == artifact


def test_hostile_client_info_is_not_recorded_verbatim():
    manager = FakeManager()
    adapter, user = Adapter(manager), principal()
    _, _, token = adapter.handle(
        rpc(
            "initialize",
            {"clientInfo": {"name": "<script>" * 20, "version": "1\n2"}},
        ),
        principal=user,
        token=None,
    )
    call(adapter, user, token, "start_task", {"goal": "g"})
    assert manager.created[0][2]["client_declared"] == {
        "name": "unknown",
        "version": "",
    }


def test_transport_sessions_are_bounded(monkeypatch):
    monkeypatch.setattr(module, "MAX_SESSIONS", 2)
    adapter, user = Adapter(FakeManager()), principal()
    initialized(adapter, user)
    initialized(adapter, user)
    with pytest.raises(RpcError) as error:
        initialized(adapter, user)
    assert error.value.http_status == 503


def test_mcp_budget_downgrade_refuses_to_truncate_history(monkeypatch):
    import importlib.util

    from app.controlled.storage import PROJECT_ROOT

    path = PROJECT_ROOT / "backend/migrations/versions/0010_mcp_budget.py"
    spec = importlib.util.spec_from_file_location("mcp_budget_migration", path)
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    monkeypatch.setattr(
        migration.op, "get_bind", lambda: SimpleNamespace(scalar=lambda _query: True)
    )
    monkeypatch.setattr(
        migration.op,
        "drop_constraint",
        lambda *_args, **_kwargs: pytest.fail("Retained budgets must be preserved"),
    )
    with pytest.raises(RuntimeError, match="downgrade refused"):
        migration.downgrade()
    assert "mcp-adapter-v1" in migration.CONDITION
    assert "native-public-data-v1" in migration.CONDITION
