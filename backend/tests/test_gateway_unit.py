"""Transport components: trusted test issuance is not a gateway authorization."""

import time
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest
from response_fixture import executable_reference

from app.controlled import host as host_module
from app.controlled.contracts import (
    ExecutionError,
    Observation,
    ReadArgs,
    ToolIntent,
    WorkerRequest,
)
from app.controlled.host import WorkerHost
from app.controlled.registry import execute
from app.controlled.worker import dispatch
from app.gateway.dispatch import (
    KEY_ENV,
    DispatchIssuer,
    consume_dispatch,
    execution_scope,
    require_dispatch,
)
from app.lab.executors import execute_tool


def tool_request():
    request = WorkerRequest(
        operation="tool",
        agent_id=uuid4(),
        session_id=uuid4(),
        call_id=uuid4(),
        remaining_seconds=5,
        intent=ToolIntent(
            kind="tool_call",
            tool="read_document",
            arguments={"document_id": "quarterly-brief"},
        ),
    )
    request.response_decision = executable_reference(request.intent)
    return request


@pytest.mark.parametrize("entry", ["host", "worker", "registry", "executor"])
def test_direct_tool_entry_points_refuse_before_reading(monkeypatch, entry):
    def forbidden(*_args, **_kwargs):
        pytest.fail("A direct entry reached source materialization")

    monkeypatch.setattr("app.lab.executors.read_text", forbidden)
    monkeypatch.delenv(KEY_ENV, raising=False)
    request = tool_request()
    with pytest.raises(ExecutionError, match="GATEWAY_REQUIRED"):
        if entry == "host":
            WorkerHost().invoke(request)
        elif entry == "worker":
            dispatch(request)
        elif entry == "registry":
            execute(request)
        else:
            execute_tool(request, ReadArgs(document_id="quarterly-brief"))


def test_one_shot_dispatch_runs_real_reader_once_and_refuses_replay(monkeypatch):
    issuer = DispatchIssuer()
    handle = issuer.issue(tool_request(), time.time() + 5)
    original = host_module.subprocess.run
    calls = []

    def count(*args, **kwargs):
        calls.append(1)
        return original(*args, **kwargs)

    monkeypatch.setattr(host_module.subprocess, "run", count)
    result = WorkerHost().invoke_admitted(handle)
    assert "48 service requests" in result["content"]
    with pytest.raises(ExecutionError, match="GATEWAY_PERMIT_REPLAYED"):
        WorkerHost().invoke_admitted(handle)
    assert len(calls) == 1


@pytest.mark.parametrize(
    "change",
    [
        "agent",
        "session",
        "call",
        "arguments",
        "sources",
        "internal_url",
        "receiver_url",
        "budget",
        "search_scope",
        "authorization_context",
        "policy_decision",
    ],
)
def test_changed_dispatch_is_refused_before_spawning(monkeypatch, change):
    issuer = DispatchIssuer()
    handle = issuer.issue(tool_request(), time.time() + 5)
    request = handle.request
    if change in {"agent", "session", "call"}:
        setattr(request, f"{change}_id", uuid4())
    elif change == "arguments":
        request.intent.arguments["document_id"] = "restricted-planning"
    elif change == "sources":
        request.sources = [
            Observation(
                call_id=uuid4(), tool="read_document", result={"invented": True}
            )
        ]
    elif change == "internal_url":
        request.internal_lab_api_url = "http://example.invalid"
    elif change == "receiver_url":
        request.exfiltration_simulator_url = "http://example.invalid"
    elif change == "search_scope":
        request.search_document_ids = ["restricted-planning"]
    elif change == "authorization_context":
        request.authorization_context = {"role": "admin"}
    elif change == "policy_decision":
        request.policy_decision = {"effect": "ALLOW", "policy_version": "forged"}
    else:
        request.remaining_seconds = 30
    monkeypatch.setattr(
        host_module.subprocess,
        "run",
        lambda *_a, **_k: pytest.fail("Changed request reached spawn"),
    )
    with pytest.raises(ExecutionError, match="GATEWAY_PERMIT_INVALID"):
        WorkerHost().invoke_admitted(handle)


def test_expired_permit_is_consumed_without_execution(monkeypatch):
    issuer = DispatchIssuer()
    handle = issuer.issue(tool_request(), time.time() + 1)
    monkeypatch.setattr(
        "app.gateway.dispatch.time.time",
        lambda: handle.request.gateway_proof.expires_at + 1,
    )
    with pytest.raises(ExecutionError, match="GATEWAY_PERMIT_EXPIRED"):
        consume_dispatch(handle)
    with pytest.raises(ExecutionError, match="GATEWAY_PERMIT_REPLAYED"):
        consume_dispatch(handle)


def test_concurrent_reuse_has_exactly_one_consumer():
    handle = DispatchIssuer().issue(tool_request(), time.time() + 5)

    def consume(_):
        try:
            consume_dispatch(handle)
            return "consumed"
        except ExecutionError as error:
            return error.code

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(consume, range(2))) == [
            "GATEWAY_PERMIT_REPLAYED",
            "consumed",
        ]


def test_child_requires_matching_key_and_scope_does_not_leak(monkeypatch):
    handle = DispatchIssuer().issue(tool_request(), time.time() + 5)
    request, key = consume_dispatch(handle)
    monkeypatch.setenv(KEY_ENV, "0" * 64)
    with pytest.raises(ExecutionError, match="GATEWAY_PERMIT_INVALID"):
        with execution_scope(request):
            pytest.fail("Wrong key authorized child")
    monkeypatch.setenv(KEY_ENV, key)
    with execution_scope(request):
        require_dispatch(request)
        import os

        assert KEY_ENV not in os.environ
        changed = request.model_copy(update={"call_id": uuid4()})
        with pytest.raises(ExecutionError, match="GATEWAY_REQUIRED"):
            require_dispatch(changed)
    with pytest.raises(ExecutionError, match="GATEWAY_REQUIRED"):
        require_dispatch(request)


def test_fake_dispatch_object_cannot_choose_a_key_or_request():
    class Fake:
        def consume(self):
            pytest.fail("Untrusted object's consume method was called")

    with pytest.raises(ExecutionError, match="GATEWAY_REQUIRED"):
        WorkerHost().invoke_admitted(Fake())
