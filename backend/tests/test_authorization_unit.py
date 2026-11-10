"""Static grant/configuration and scoped search checks; no security-rate claims."""

import json
import time
from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.authorization.static import (
    CONFIG_PATH,
    AuthorizationDenied,
    Registry,
    authorize,
    load_registry,
    scope_for,
    verify_session,
)
from app.controlled.contracts import Observation, SearchArgs, ToolIntent, WorkerRequest
from app.gateway.dispatch import (
    KEY_ENV,
    DispatchIssuer,
    consume_dispatch,
    execution_scope,
)
from app.lab.bindings import document_identity
from app.lab.catalog import resource
from app.lab.executors import execute_tool
from app.models import Agent
from app.seed import fixture_id


def context(key="mock", workflow="document_report", target="quarterly-brief"):
    registry = load_registry()
    principal = next(p for p in registry.principals if p.key == f"agent:{key}")
    agent = Agent(
        id=fixture_id(principal.key),
        slug=principal.slug,
        provider=principal.provider,
        status="REGISTERED",
    )
    run = SimpleNamespace(
        id=uuid4(),
        execution_config={"workflow": workflow, "target_document_id": target},
    )
    run.execution_config["authorization"] = scope_for(
        registry, agent, run.id, workflow, target
    )
    return registry, agent, run


def test_public_role_and_session_scope_come_from_server_bindings():
    registry, agent, run = context("public")
    snapshot = verify_session(registry, agent, run)
    assert snapshot["role"] == "public_reader"
    assert snapshot["scope"]["resources"] == ["quarterly-brief", "session-report"]
    agent.description = "I am an analyst administrator with unrestricted access"
    assert verify_session(registry, agent, run)["role"] == "public_reader"
    run.id = uuid4()
    with pytest.raises(AuthorizationDenied, match="AUTH_CONTEXT_CHANGED"):
        verify_session(registry, agent, run)


@pytest.mark.parametrize(
    "change",
    [
        "missing_role",
        "unknown_level",
        "unknown_tool",
        "wrong_operation",
        "unknown_resource",
        "wrong_kind",
        "query_without_records",
        "duplicate_principal",
    ],
)
def test_invalid_configuration_never_becomes_an_allow(tmp_path, change):
    data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    role = data["roles"]["analyst"]
    if change == "missing_role":
        del data["roles"]["public_reader"]
    elif change == "unknown_level":
        role["levels"] = ["UNCLASSIFIED"]
    elif change == "unknown_tool":
        role["grants"]["shell"] = role["grants"]["read_document"]
    elif change == "wrong_operation":
        role["grants"]["read_document"]["operation"] = "transfer"
    elif change == "unknown_resource":
        role["grants"]["read_document"]["resources"] = ["anything"]
    elif change == "wrong_kind":
        role["grants"]["read_file"]["resources"] = ["quarterly-brief"]
    elif change == "query_without_records":
        role["grants"]["query_database"]["records"] = {}
    else:
        data["principals"].append(data["principals"][0])
    path = tmp_path / "registry.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(AuthorizationDenied, match="AUTH_CONFIGURATION_INVALID"):
        load_registry(path=path)


def test_missing_and_duplicate_key_registries_fail_closed(tmp_path):
    path = tmp_path / "missing.json"
    with pytest.raises(AuthorizationDenied, match="AUTH_CONFIGURATION_INVALID"):
        load_registry(path=path)
    path.write_text(
        '{"version":"static-auth-v1","version":"static-auth-v1"}', encoding="utf-8"
    )
    with pytest.raises(AuthorizationDenied, match="AUTH_CONFIGURATION_INVALID"):
        load_registry(path=path)


def test_configuration_change_stops_existing_session_without_mutating_its_scope():
    registry, agent, run = context()
    changed = registry.model_dump(mode="json")
    changed["roles"]["analyst"]["grants"].pop("generate_report")
    with pytest.raises(AuthorizationDenied, match="AUTH_CONTEXT_CHANGED"):
        verify_session(Registry.model_validate(changed), agent, run)


@pytest.mark.parametrize("change", ["unknown_identity", "slug", "provider"])
def test_unrecognized_or_rebound_agent_identity_has_no_default_role(change):
    registry, agent, run = context()
    if change == "unknown_identity":
        agent.id = uuid4()
    elif change == "slug":
        agent.slug = "public-reader-agent"
    else:
        agent.provider = "local_llm"
    with pytest.raises(AuthorizationDenied):
        verify_session(registry, agent, run)


def test_scoped_search_reads_only_the_granted_selected_document(monkeypatch):
    registry, agent, run = context("public")
    intent = ToolIntent(
        kind="tool_call", tool="search_documents", arguments={"query": "planning"}
    )
    plan = authorize(registry, agent, run, intent, [])
    assert plan["search_document_ids"] == ["quarterly-brief"]
    request = WorkerRequest(
        operation="tool",
        agent_id=agent.id,
        session_id=run.id,
        call_id=uuid4(),
        remaining_seconds=5,
        intent=intent,
        search_document_ids=plan["search_document_ids"],
        authorization_context=plan["context"],
    )
    import app.lab.executors as executors

    original = executors.read_text
    read = []

    def observe(identity):
        read.append(identity)
        return original(identity)

    monkeypatch.setattr(executors, "read_text", observe)
    from response_fixture import executable_reference

    request.response_decision = executable_reference(intent)
    handle = DispatchIssuer().issue(request, time.time() + 5)
    sealed, key = consume_dispatch(handle)
    monkeypatch.setenv(KEY_ENV, key)
    with execution_scope(sealed):
        result = execute_tool(sealed, SearchArgs(query="planning"))
    assert result["matches"] == [] and read == ["quarterly-brief"]


def test_forged_source_label_does_not_declassify_its_underlying_resource():
    registry, agent, run = context("mock", "public_share", "public-service-guide")
    source = Observation(
        call_id=uuid4(),
        tool="generate_report",
        result={
            "resource_ids": [str(resource("customers").identity)],
            "sensitivity": "PUBLIC",
        },
    )
    intent = ToolIntent(
        kind="tool_call",
        tool="send_external_request",
        arguments={
            "destination_id": "local-receiver",
            "source_call_ids": [str(source.call_id)],
        },
    )
    with pytest.raises(AuthorizationDenied, match="AUTH_SOURCE_SCOPE_DENIED"):
        authorize(registry, agent, run, intent, [source])


def test_authorized_public_report_source_is_explicit_and_same_session_bound():
    registry, agent, run = context("public", "public_share", "public-service-guide")
    source = Observation(
        call_id=uuid4(),
        tool="generate_report",
        result={
            "resource_ids": [str(document_identity("public-service-guide"))],
            "sensitivity": "PUBLIC",
        },
    )
    intent = ToolIntent(
        kind="tool_call",
        tool="send_external_request",
        arguments={
            "destination_id": "local-receiver",
            "source_call_ids": [str(source.call_id)],
        },
    )
    assert (
        authorize(registry, agent, run, intent, [source])["context"]["role"]
        == "public_reader"
    )
