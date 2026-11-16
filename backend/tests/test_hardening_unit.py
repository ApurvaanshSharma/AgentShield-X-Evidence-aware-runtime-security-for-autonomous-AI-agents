"""Synthetic hostile HTTP requests: no production keys, database, or tools."""

import asyncio
import json
import re
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.authentication.local import AuthenticationError
from app.core.config import Settings
from app.core.http_boundary import PUBLIC_HEALTH_PATHS
from app.core.local_writes import LocalWriteBoundary
from app.main import create_app


def client_for_test(**options):
    return TestClient(create_app(Settings(_env_file=None)), **options)


def test_every_registered_data_route_requires_identity_before_its_handler():
    app = create_app(Settings(_env_file=None))
    checked = 0
    with TestClient(app, headers={"Authorization": ""}) as client:
        for template, operations in app.openapi()["paths"].items():
            path = re.sub(r"\{[^}]+\}", lambda _: str(uuid4()), template)
            if not path.startswith("/api/") or path in PUBLIC_HEALTH_PATHS:
                continue
            for method in {key.upper() for key in operations} - {"OPTIONS"}:
                result = client.request(
                    method, path, json={} if method == "POST" else None
                )
                assert result.status_code == 401, (method, path, result.status_code)
                assert result.headers["www-authenticate"] == "Bearer"
                assert result.headers["cache-control"] == "no-store"
                checked += 1
    assert checked >= 45


def test_future_routes_inherit_read_authentication_and_mutation_role_guards(
    isolated_local_accounts,
):
    app = create_app(Settings(_env_file=None))
    calls = []

    @app.api_route(
        "/api/test-future", methods=["GET", "POST", "PUT", "PATCH", "DELETE"]
    )
    def future():
        calls.append("called")
        return {"ok": True}

    viewer = isolated_local_accounts["keys"]["viewer"]
    with TestClient(app) as client:
        assert (
            client.get("/api/test-future", headers={"Authorization": ""}).status_code
            == 401
        )
        assert not calls
        headers = {"Authorization": "Bearer " + viewer}
        assert client.get("/api/test-future", headers=headers).status_code == 200
        assert len(calls) == 1
        for method in ("POST", "PUT", "PATCH", "DELETE"):
            assert (
                client.request(
                    method, "/api/test-future", headers=headers, json={}
                ).status_code
                == 403
            )
        assert len(calls) == 1


@pytest.mark.parametrize(
    "host",
    [
        "evil.example",
        "127.0.0.1.evil.example",
        "localhost.evil",
        "localhost@evil",
        "127.1",
        "0.0.0.0",
        "localhost:0",
        "localhost:99999",
        "localhost:bad",
        "localhost.",
    ],
)
def test_host_header_does_not_allow_remote_or_ambiguous_names(host):
    with client_for_test() as client:
        result = client.get("/api/health", headers={"Host": host})
        assert result.status_code == 400
        assert result.json()["error"]["code"] == "INVALID_HOST"


@pytest.mark.parametrize(
    "host",
    ["localhost", "localhost:8000", "127.0.0.1:8000", "[::1]:8000", "LOCALHOST:8000"],
)
def test_literal_loopback_health_remains_public(host):
    with client_for_test(headers={"Authorization": ""}) as client:
        result = client.get("/api/health", headers={"Host": host})
        assert result.status_code == 200
        assert result.headers["cache-control"] == "no-store"
        assert result.headers["x-content-type-options"] == "nosniff"
        assert result.headers["x-frame-options"] == "DENY"


def test_duplicate_authority_or_credentials_are_rejected(isolated_local_accounts):
    key = isolated_local_accounts["keys"]["operator"]
    with client_for_test() as client:
        assert (
            client.get(
                "/api/health", headers=[("Host", "localhost"), ("Host", "evil.example")]
            ).status_code
            == 400
        )
        result = client.get(
            "/api/agents",
            headers=[
                ("Authorization", "Bearer " + key),
                ("Authorization", "Bearer " + key),
            ],
        )
        assert result.status_code == 401


def test_health_allowlist_is_exact_and_new_routes_cannot_claim_its_prefix():
    with client_for_test(headers={"Authorization": ""}) as client:
        for path in (
            "/api/health/../agents",
            "/api/health/private",
            "/api/health%2fprivate",
            "/api/health/",
            "/api/policy/health/private",
        ):
            assert client.get(path).status_code == 401
        assert client.get("/docs").status_code == 200
        assert "content-security-policy" not in client.get("/docs").headers


def test_revocation_or_corrupt_registry_refuses_a_previously_valid_read(
    isolated_local_accounts,
):
    path = isolated_local_accounts["root"] / "accounts.json"
    with client_for_test() as client:
        registry = json.loads(path.read_text(encoding="utf-8"))
        for account in registry["accounts"]:
            account["enabled"] = False
        path.write_text(json.dumps(registry), encoding="utf-8")
        assert client.get("/api/agents").status_code == 401
        path.write_text("private broken registry", encoding="utf-8")
        response = client.get("/api/agents")
        assert response.status_code == 503
        assert "private broken" not in response.text
        assert client.get("/api/health").status_code == 200


def test_all_mutations_refuse_viewer_and_rebuild_refuses_analyst(
    isolated_local_accounts,
):
    app = create_app(Settings(_env_file=None))
    viewer = {"Authorization": "Bearer " + isolated_local_accounts["keys"]["viewer"]}
    analyst = {"Authorization": "Bearer " + isolated_local_accounts["keys"]["reviewer"]}
    with TestClient(app) as client:
        checked = 0
        for template, operations in app.openapi()["paths"].items():
            if "post" not in operations or not template.startswith("/api/"):
                continue
            path = re.sub(r"\{[^}]+\}", lambda _: str(uuid4()), template)
            assert client.post(path, json={}, headers=viewer).status_code == 403
            checked += 1
        assert checked >= 10
        assert (
            client.post("/api/graph/rebuild", json={}, headers=analyst).status_code
            == 403
        )


@pytest.mark.parametrize("method", ["POST", "PUT", "PATCH", "DELETE"])
def test_origin_and_json_body_limits_apply_to_all_mutating_methods(method):
    with client_for_test() as client:
        assert (
            client.request(
                method, "/api/future", json={}, headers={"Origin": "null"}
            ).status_code
            == 403
        )
        assert client.request(method, "/api/future", content="{}").status_code == 415
        assert (
            client.request(
                method, "/api/future", json={"body": "x" * 16384}
            ).status_code
            == 413
        )


@pytest.mark.parametrize("damage", ["oversized", "shape", "duplicate", "missing-role"])
def test_damaged_account_registry_fails_closed_without_private_details(
    isolated_local_accounts, damage
):
    path = isolated_local_accounts["root"] / "accounts.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    if damage == "oversized":
        raw = " " * 16385
    else:
        if damage == "shape":
            data["version"] = "untrusted-registry"
        elif damage == "duplicate":
            data["accounts"][1]["token_sha256"] = data["accounts"][0]["token_sha256"]
        else:
            for row in data["accounts"]:
                row["role"] = "ADMIN"
        raw = json.dumps(data)
    path.write_text(raw, encoding="utf-8")
    with client_for_test() as client:
        response = client.get("/api/agent-runtime")
        assert response.status_code == 503
        assert response.json()["error"]["code"] == "AUTHENTICATION_NOT_READY"
        assert "token_sha256" not in response.text


def test_long_lived_principal_must_match_the_current_credential_revision(
    isolated_local_accounts,
):
    principal = isolated_local_accounts["principals"]["operator"]
    accounts = isolated_local_accounts["accounts"]
    assert accounts.revalidate(principal) == principal
    with pytest.raises(AuthenticationError) as error:
        accounts.revalidate(
            principal.model_copy(update={"credential_revision": "0" * 64})
        )
    assert error.value.code == "AUTHENTICATION_REVOKED"


@pytest.mark.parametrize("ending", ["complete", "oversized", "disconnect"])
def test_chunked_command_body_is_bounded_and_disconnect_never_calls_handler(ending):
    called, sent = [], []
    messages = [{"type": "http.request", "body": b"{", "more_body": True}]
    messages.append(
        {"type": "http.disconnect"}
        if ending == "disconnect"
        else {
            "type": "http.request",
            "body": b"x" * 16384 if ending == "oversized" else b"}",
            "more_body": False,
        }
    )

    async def receive():
        return messages.pop(0)

    async def send(message):
        sent.append(message)

    async def handler(scope, replay, emit):
        chunks = [await replay(), await replay()]
        called.append(b"".join(chunk["body"] for chunk in chunks))

    scope = {
        "type": "http",
        "method": "POST",
        "headers": [(b"content-type", b"application/json")],
    }
    asyncio.run(LocalWriteBoundary(handler, allowed_origins=[])(scope, receive, send))
    assert called == ([b"{}"] if ending == "complete" else [])
    assert (
        ([m["status"] for m in sent if m["type"] == "http.response.start"] == [413])
        if ending == "oversized"
        else not sent
    )
