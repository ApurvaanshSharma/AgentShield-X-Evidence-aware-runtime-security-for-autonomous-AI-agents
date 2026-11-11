"""Finite direct loopback HTTP, loaded-artifact checks and strict decision parsing."""

import hashlib
import http.client
import json
import time
from typing import Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.authorization.static import OPERATIONS, digest, unique_pairs
from app.controlled.contracts import ExecutionError
from app.core.config import Settings
from app.policy.assets import Assets, PolicyFault


class DecisionScope(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    selected_document: str = Field(max_length=64)
    tools: list[str] = Field(min_length=1, max_length=7)
    resources: list[str] = Field(min_length=1, max_length=20)
    records: dict[str, list[str]] = Field(max_length=20)


class RiskFacts(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    context_valid: bool
    grant_permitted: bool
    task_permitted: bool
    export_permitted: bool
    target_keys: list[str] = Field(max_length=20)


class Decision(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    effect: Literal["ALLOW", "DENY", "APPROVAL_REQUIRED", "RESTRICT"]
    reason: str = Field(pattern=r"^[A-Z][A-Z0-9_]{1,79}$")
    policy_version: Literal["opa-auth-v2"]
    data_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    request_id: str
    input_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    context: dict
    search_document_ids: list[str] = Field(max_length=20)
    document_ids: list[str] = Field(max_length=20)
    restrictions: list[str] = Field(max_length=20)
    risk_facts: RiskFacts


class PolicyClient:
    def __init__(self, url=None):
        self.url = Settings().opa_url if url is None else url
        from app.evaluation.context import policy_port

        # A different checkout owns port 8181. Reject before any socket is opened.
        try:
            self.port = policy_port(self.url)
        except ExecutionError:
            raise PolicyFault("POLICY_ADDRESS_REJECTED") from None

    def _exchange(self, method, path, payload, deadline):
        from app.evaluation.context import policy_port

        try:
            if policy_port(self.url) != self.port:
                raise ExecutionError("POLICY_ADDRESS_REJECTED")
        except ExecutionError:
            raise PolicyFault("POLICY_ADDRESS_REJECTED") from None
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise PolicyFault("POLICY_TIMEOUT")
        connection = http.client.HTTPConnection(
            "127.0.0.1", self.port, timeout=min(1.0, remaining)
        )
        try:
            raw = None if payload is None else json.dumps(payload).encode()
            connection.request(method, path, raw, {"Content-Type": "application/json"})
            response = connection.getresponse()
            # The three-module inventory includes OPA's AST as well as source.
            limit = 524_288 if method == "GET" and path == "/v1/policies" else 131_072
            body = response.read(limit + 1)
            if time.monotonic() > deadline:
                raise PolicyFault("POLICY_TIMEOUT")
            if response.status != 200:
                raise PolicyFault("POLICY_HTTP_ERROR")
            if len(body) > limit:
                raise PolicyFault("POLICY_RESPONSE_TOO_LARGE")
            return json.loads(body, object_pairs_hook=unique_pairs)
        except TimeoutError:
            raise PolicyFault("POLICY_TIMEOUT") from None
        except OSError, http.client.HTTPException:
            raise PolicyFault("POLICY_UNAVAILABLE") from None
        except ValueError, UnicodeError:
            raise PolicyFault("POLICY_RESPONSE_INVALID") from None
        finally:
            connection.close()

    def _verify(self, assets: Assets, deadline):
        policies = self._exchange("GET", "/v1/policies", None, deadline)
        data = self._exchange("GET", "/v1/data/authorization", None, deadline)
        try:
            rows = policies["result"]
            loaded = sorted(
                hashlib.sha256(row["raw"].encode()).hexdigest() for row in rows
            )
            if loaded != sorted(assets.modules.values()):
                raise ValueError("Policy source differs.")
            if digest(data["result"]) != assets.data_sha256:
                raise ValueError("Policy data differs.")
        except KeyError, TypeError, AttributeError, ValueError:
            raise PolicyFault("POLICY_LOADED_VERSION_MISMATCH") from None

    def decide(self, assets: Assets, facts, *, budget=3.0):
        started = time.monotonic()
        deadline = started + min(3.0, budget)
        self._verify(assets, deadline)
        request_id = str(uuid4())
        fingerprint = digest(facts)
        envelope = self._exchange(
            "POST",
            "/v1/data/agentshield/authz/decision",
            {"input": {**facts, "request_id": request_id, "input_sha256": fingerprint}},
            deadline,
        )
        try:
            result = Decision.model_validate(envelope["result"])
            UUID(result.request_id)
            if (
                result.request_id != request_id
                or result.input_sha256 != fingerprint
                or result.data_sha256 != assets.data_sha256
                or result.context.get("source_sha256") != assets.source_sha256
            ):
                raise ValueError("Unbound policy result.")
            context = result.context
            scope = DecisionScope.model_validate(context.get("scope"))
            if (
                set(context)
                != {
                    "version",
                    "configuration_sha256",
                    "data_sha256",
                    "source_sha256",
                    "policy_revision",
                    "role",
                    "agent_id",
                    "session_id",
                    "workflow",
                    "scope",
                    "scope_sha256",
                }
                or context["version"] != assets.data["version"]
                or context["data_sha256"] != assets.data_sha256
                or context["configuration_sha256"] != assets.data_sha256
                or context["policy_revision"] != assets.data["revision"]
                or context["agent_id"] != facts["agent"]["id"]
                or context["session_id"] != facts["session_id"]
                or context["workflow"] != facts["workflow"]
                or context["scope_sha256"] != digest(context["scope"])
                or context["scope"]["selected_document"] != facts["target"]
                or not isinstance(context["role"], str)
                or any(
                    key not in facts["resources"]
                    for key in result.document_ids + result.search_document_ids
                )
            ):
                raise ValueError("Invalid authorization context.")
            if (
                len(set(scope.tools)) != len(scope.tools)
                or any(tool not in OPERATIONS for tool in scope.tools)
                or any(
                    key not in facts["resources"]
                    and key != "session-report"
                    and not (key == "" and facts.get("kind") == "preview")
                    for key in scope.resources
                )
                or any(
                    key not in facts["resources"] or len(values) > 20
                    for key, values in scope.records.items()
                )
                or (
                    result.effect == "ALLOW"
                    and context["role"] not in assets.registry.roles
                )
            ):
                raise ValueError("Malformed authority scope.")
            if (
                result.effect == "ALLOW"
                and facts["snapshot"] is not None
                and (context != facts["snapshot"])
            ):
                raise ValueError("Changed session context.")
            if result.effect == "ALLOW" and (
                result.reason != "AUTHORIZED_OPA_POLICY" or result.restrictions
            ):
                raise ValueError("Conflicting allow result.")
            if (
                result.effect == "ALLOW"
                and facts.get("kind") == "action"
                and not (
                    result.risk_facts.context_valid
                    and result.risk_facts.grant_permitted
                    and result.risk_facts.task_permitted
                )
            ):
                raise ValueError("Conflicting policy grant/scope facts.")
            if result.effect == "RESTRICT" and not result.restrictions:
                raise ValueError("Missing restrictions.")
        except KeyError, TypeError, ValueError, ValidationError:
            raise PolicyFault("POLICY_DECISION_INVALID") from None
        audit = result.model_dump()
        audit["source_sha256"] = assets.source_sha256
        audit["evaluation_ms"] = round((time.monotonic() - started) * 1000, 3)
        return audit
