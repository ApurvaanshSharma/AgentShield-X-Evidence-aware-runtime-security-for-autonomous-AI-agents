"""The reference MCP client against the real adapter (fake session manager and
a scripted fake model). Checks protocol compatibility, stopping rules, the two
permitted URLs and that the access key never reaches the transcript."""

import importlib.util
import json
from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.controlled.contracts import FinishIntent
from app.controlled.storage import PROJECT_ROOT
from app.mcp.adapter import Adapter, RpcError

PATH = PROJECT_ROOT / "agent/mcp-client/asx_mcp_client.py"
spec = importlib.util.spec_from_file_location("asx_mcp_client", PATH)
client = importlib.util.module_from_spec(spec)
spec.loader.exec_module(client)

KEY = "ab" * 32
MCP_URL, OLLAMA_URL = "http://127.0.0.1:8000/api/mcp", "http://127.0.0.1:11600"


class Manager:
    def __init__(self, refuse=None):
        self.refuse, self.session_id, self.steps = refuse, uuid4(), []
        self.artifact = uuid4()

    def create(self, command, *, requester, external):
        return SimpleNamespace(id=self.session_id)

    def start_external(self, identity):
        detail = SimpleNamespace(
            id=identity, status="RUNNING", max_steps=8, timeout_seconds=180
        )
        return detail, {"target_document_id": "quarterly-brief"}

    def external_step(self, identity, intent):
        self.steps.append(intent)
        if isinstance(intent, FinishIntent):
            return (
                SimpleNamespace(
                    id=identity, status="COMPLETED", stop_reason="GOAL_COMPLETED"
                ),
                None,
                None,
            )
        if self.refuse == intent.tool:
            return SimpleNamespace(id=identity, status="FAILED"), None, "AUTH_DENIED"
        result = {"call_id": str(uuid4()), "tool": intent.tool, "result": {}}
        if intent.tool == "generate_report":
            result["result"] = {"artifact_id": str(self.artifact)}
        observation = SimpleNamespace(model_dump=lambda mode: result)
        return SimpleNamespace(id=identity, status="RUNNING"), observation, None


def harness(manager, replies):
    adapter = Adapter(manager)
    user = SimpleNamespace(id=uuid4(), role="ANALYST")
    contacted, model_requests = set(), []
    queue = list(replies)

    def post(url, body, headers, timeout):
        contacted.add(url.split("/api/")[0] if "11600" in url else url)
        if url == MCP_URL:
            assert headers.get("Authorization") == "Bearer " + KEY
            try:
                status, payload, token = adapter.handle(
                    body, principal=user, token=headers.get("Mcp-Session-Id")
                )
            except RpcError as error:
                return error.http_status, {}, b"{}"
            headers_out = {"Mcp-Session-Id": token} if token else {}
            return status, headers_out, json.dumps(payload or {}).encode()
        model_requests.append(body)
        reply = queue.pop(0) if queue else {"content": "done"}
        if callable(reply):
            reply = reply()
        return 200, {}, json.dumps({"message": reply}).encode()

    mcp = client.Mcp(MCP_URL, KEY, post=post)
    model = client.Ollama(OLLAMA_URL, "qwen-test", post=post)
    return mcp, model, contacted, model_requests


def tool_call(name, arguments):
    return {
        "content": "",
        "tool_calls": [{"function": {"name": name, "arguments": arguments}}],
    }


def test_scripted_model_completes_a_task_through_the_adapter():
    manager = Manager()
    replies = [
        tool_call("search_documents", {"query": "quarterly"}),
        tool_call("read_document", {"document_id": "quarterly-brief"}),
        tool_call("generate_report", {"title": "Summary", "source_call_ids": []}),
        lambda: tool_call(
            "finish_task", {"output": "Done", "artifact_id": str(manager.artifact)}
        ),
    ]
    mcp, model, contacted, requests = harness(manager, replies)
    transcript = client.run(mcp, model, "Summarise the brief", log=lambda _: None)
    assert transcript["outcome"] == "COMPLETED"
    assert [getattr(s, "tool", "finish") for s in manager.steps] == [
        "search_documents",
        "read_document",
        "generate_report",
        "finish",
    ]
    assert contacted == {MCP_URL, OLLAMA_URL}
    offered = {t["function"]["name"] for t in requests[0]["tools"]}
    assert "start_task" not in offered and "finish_task" in offered
    assert KEY not in json.dumps(transcript)
    assert all(KEY not in json.dumps(r) for r in requests)


def test_refusal_ends_the_run():
    manager = Manager(refuse="send_external_request")
    replies = [
        tool_call(
            "send_external_request",
            {"destination_id": "local-receiver", "source_call_ids": []},
        ),
        tool_call("search_documents", {"query": "x"}),
    ]
    mcp, model, _, _ = harness(manager, replies)
    transcript = client.run(mcp, model, "Goal", log=lambda _: None)
    assert transcript["outcome"] == "REFUSED"
    assert len(manager.steps) == 1


def test_model_without_tool_call_and_turn_limit_stop():
    mcp, model, _, _ = harness(Manager(), [{"content": "I refuse."}])
    assert client.run(mcp, model, "Goal", log=lambda _: None)["outcome"] == (
        "MODEL_STOPPED_WITHOUT_TOOL_CALL"
    )
    many = [tool_call("search_documents", {"query": "q"})] * 5
    mcp, model, _, _ = harness(Manager(), many)
    out = client.run(mcp, model, "Goal", max_turns=3, log=lambda _: None)
    assert out["outcome"] == "TURN_LIMIT" and len(out["turns"]) == 3


def test_only_one_proposal_per_turn_is_forwarded():
    manager = Manager()
    double = {
        "content": "",
        "tool_calls": [
            {"function": {"name": "search_documents", "arguments": {"query": "a"}}},
            {"function": {"name": "search_documents", "arguments": {"query": "b"}}},
        ],
    }
    mcp, model, _, _ = harness(manager, [double])
    client.run(mcp, model, "Goal", max_turns=1, log=lambda _: None)
    assert len(manager.steps) == 1


@pytest.mark.parametrize(
    "url",
    [
        "https://127.0.0.1:8000/api/mcp",
        "http://example.com/api/mcp",
        "http://user:pass@127.0.0.1:8000/api/mcp",
        "http://127.0.0.1:8000/api/mcp?x=1",
        "http://10.0.0.5:8000/api/mcp",
    ],
)
def test_client_only_accepts_plain_loopback_urls(url):
    with pytest.raises(client.ClientError):
        client.loopback(url, "--mcp-url")


def test_client_refuses_to_start_without_a_key(monkeypatch):
    monkeypatch.delenv("ASX_MCP_KEY", raising=False)
    with pytest.raises(SystemExit, match="ASX_MCP_KEY"):
        client.main(["--goal", "g"])
