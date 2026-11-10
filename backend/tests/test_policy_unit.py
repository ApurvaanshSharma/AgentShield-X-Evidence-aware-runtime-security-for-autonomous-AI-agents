"""Protocol failure tests never invoke a tool or need a running OPA."""

import copy
import json
from unittest.mock import Mock

import pytest

from app.authorization.static import digest
from app.policy.assets import PolicyFault, load_assets
from app.policy.client import PolicyClient


@pytest.mark.parametrize(
    "url",
    [
        "http://127.0.0.1:8181",
        "http://localhost:8182",
        "https://127.0.0.1:8182",
        "http://127.0.0.1:8182/",
        "http://example.com",
        "http://u:p@127.0.0.1:8182",
        "http://127.0.0.1:8182?x=y",
    ],
)
def test_address_rejected_before_connection(monkeypatch, url):
    socket = Mock(side_effect=AssertionError("A forbidden address opened a socket"))
    monkeypatch.setattr("http.client.HTTPConnection", socket)
    with pytest.raises(PolicyFault, match="POLICY_ADDRESS_REJECTED"):
        PolicyClient(url)
    socket.assert_not_called()


def protocol(monkeypatch, mutate=lambda value: value):
    assets = load_assets()
    facts = {
        "source_sha256": assets.source_sha256,
        "agent": {"id": "test-agent"},
        "session_id": "test-session",
        "workflow": "document_report",
        "target": "quarterly-brief",
        "snapshot": None,
        "resources": {"quarterly-brief": {}},
    }
    context = {
        "version": assets.data["version"],
        "configuration_sha256": assets.data_sha256,
        "data_sha256": assets.data_sha256,
        "source_sha256": assets.source_sha256,
        "policy_revision": assets.data["revision"],
        "role": "analyst",
        "agent_id": facts["agent"]["id"],
        "session_id": facts["session_id"],
        "workflow": facts["workflow"],
        "scope": {
            "selected_document": facts["target"],
            "tools": ["read_document"],
            "resources": [facts["target"], "session-report"],
            "records": {},
        },
    }
    context["scope_sha256"] = digest(context["scope"])
    client = PolicyClient("http://127.0.0.1:8182")
    calls = []

    def exchange(method, path, payload, deadline):
        calls.append(path)
        if path == "/v1/policies":
            return {
                "result": [
                    {"raw": assets_path(name).read_bytes().decode("utf-8")}
                    for name in assets.modules
                ]
            }
        if path == "/v1/data/authorization":
            return {"result": copy.deepcopy(assets.data)}
        value = {
            "result": {
                "effect": "ALLOW",
                "reason": "AUTHORIZED_OPA_POLICY",
                "policy_version": assets.data["version"],
                "data_sha256": assets.data_sha256,
                "request_id": payload["input"]["request_id"],
                "input_sha256": payload["input"]["input_sha256"],
                "context": context,
                "search_document_ids": [],
                "document_ids": ["quarterly-brief"],
                "restrictions": [],
                "risk_facts": {
                    "context_valid": False,
                    "grant_permitted": True,
                    "task_permitted": True,
                    "export_permitted": False,
                    "target_keys": [],
                },
            }
        }
        return mutate(value)

    monkeypatch.setattr(client, "_exchange", exchange)
    return client, assets, facts, calls


def assets_path(name):
    from app.policy.assets import POLICY_ROOT

    return POLICY_ROOT / name


def test_explicit_allow_requires_loaded_artifact_checks(monkeypatch):
    client, assets, facts, calls = protocol(monkeypatch)
    result = client.decide(assets, facts)
    assert (
        result["effect"] == "ALLOW" and result["source_sha256"] == assets.source_sha256
    )
    assert calls == [
        "/v1/policies",
        "/v1/data/authorization",
        "/v1/data/agentshield/authz/decision",
    ]


@pytest.mark.parametrize(
    "field,value",
    [
        ("effect", "allow"),
        ("effect", True),
        ("effect", "UNKNOWN"),
        ("reason", "unexpected reason"),
        ("reason", "DENIED"),
        ("policy_version", "opa-auth-v3"),
        ("data_sha256", "0" * 64),
        ("request_id", "00000000-0000-4000-8000-000000000000"),
        ("input_sha256", "0" * 64),
        ("context", {}),
        ("search_document_ids", ["unregistered"]),
        ("document_ids", True),
        ("restrictions", ["requires review"]),
    ],
)
def test_malformed_or_unbound_decision_is_never_allow(monkeypatch, field, value):
    def change(envelope):
        envelope["result"][field] = value
        return envelope

    client, assets, facts, _ = protocol(monkeypatch, change)
    with pytest.raises(PolicyFault, match="POLICY_DECISION_INVALID"):
        client.decide(assets, facts)


@pytest.mark.parametrize("value", [{}, {"result": None}, {"result": True}, []])
def test_http_200_without_a_defined_structured_result_fails(monkeypatch, value):
    client, assets, facts, _ = protocol(monkeypatch, lambda _: value)
    with pytest.raises(PolicyFault, match="POLICY_DECISION_INVALID"):
        client.decide(assets, facts)


@pytest.mark.parametrize("path", ["/v1/policies", "/v1/data/authorization"])
def test_stale_loaded_policy_or_data_fails_before_query(monkeypatch, path):
    client, assets, facts, _ = protocol(monkeypatch)
    actual = client._exchange

    def exchange(method, requested, payload, deadline):
        if requested == path:
            return {"result": [] if path.endswith("policies") else {}}
        return actual(method, requested, payload, deadline)

    monkeypatch.setattr(client, "_exchange", exchange)
    with pytest.raises(PolicyFault, match="POLICY_LOADED_VERSION_MISMATCH"):
        client.decide(assets, facts)


@pytest.mark.parametrize(
    "status,body,code",
    [
        (302, b"{}", "POLICY_HTTP_ERROR"),
        (500, b"{}", "POLICY_HTTP_ERROR"),
        (200, b"not-json", "POLICY_RESPONSE_INVALID"),
        (200, b'{"a":1,"a":2}', "POLICY_RESPONSE_INVALID"),
        (200, b"x" * 524_289, "POLICY_RESPONSE_TOO_LARGE"),
    ],
)
def test_transport_rejects_redirect_error_invalid_or_oversized_body(
    monkeypatch, status, body, code
):
    connection = Mock()
    connection.getresponse.return_value.status = status
    connection.getresponse.return_value.read.return_value = body
    monkeypatch.setattr("http.client.HTTPConnection", Mock(return_value=connection))
    import time

    with pytest.raises(PolicyFault, match=code):
        PolicyClient()._exchange("GET", "/v1/policies", None, time.monotonic() + 3)
    connection.close.assert_called_once()


@pytest.mark.parametrize(
    "error,code",
    [
        (TimeoutError(), "POLICY_TIMEOUT"),
        (ConnectionRefusedError(), "POLICY_UNAVAILABLE"),
    ],
)
def test_connection_failure_fails_closed(monkeypatch, error, code):
    connection = Mock()
    connection.request.side_effect = error
    monkeypatch.setattr("http.client.HTTPConnection", Mock(return_value=connection))
    import time

    with pytest.raises(PolicyFault, match=code):
        PolicyClient()._exchange("GET", "/v1/policies", None, time.monotonic() + 3)


def test_reviewed_data_has_explicit_effect_for_every_grant():
    data = load_assets().data
    assert data["is_synthetic_lab"] is True
    for name, role in data["registry"]["roles"].items():
        assert set(data["effects"][name]) == set(role["grants"])
        assert set(data["effects"][name].values()) == {"ALLOW"}
    assert json.loads(assets_path("data.json").read_text())["authorization"] == data


def test_injected_application_settings_cannot_select_another_opa(monkeypatch):
    from fastapi.testclient import TestClient

    from app.core.config import Settings
    from app.main import create_app

    socket = Mock(side_effect=AssertionError("An unrelated OPA was contacted"))
    monkeypatch.setattr("http.client.HTTPConnection", socket)
    with TestClient(
        create_app(Settings(_env_file=None, opa_url="http://127.0.0.1:8181"))
    ) as client:
        response = client.get("/api/policy/health")
        assert response.status_code == 503
        assert response.json()["error"]["code"] == "POLICY_ADDRESS_REJECTED"
        assert client.get("/api/health").status_code == 200
    socket.assert_not_called()


@pytest.mark.parametrize(
    "change",
    ["missing", "unknown_tool", "unknown_resource", "wrong_type", "unknown_role"],
)
def test_structurally_invalid_scope_cannot_authorize(monkeypatch, change):
    def mutate(envelope):
        context = envelope["result"]["context"]
        if change == "missing":
            context["scope"].pop("tools")
        elif change == "unknown_tool":
            context["scope"]["tools"] = ["shell"]
        elif change == "unknown_resource":
            context["scope"]["resources"] = ["unknown"]
        elif change == "wrong_type":
            context["scope"]["records"] = []
        else:
            context["role"] = "unconfigured_role"
        context["scope_sha256"] = digest(context["scope"])
        return envelope

    client, assets, facts, _ = protocol(monkeypatch, mutate)
    with pytest.raises(PolicyFault, match="POLICY_DECISION_INVALID"):
        client.decide(assets, facts)
