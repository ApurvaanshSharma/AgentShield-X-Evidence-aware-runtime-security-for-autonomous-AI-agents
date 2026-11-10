"""Verified fixed OPA response query, separate from unchanged hard grants."""

import time
from uuid import uuid4

from app.authorization.static import digest
from app.controlled.contracts import ExecutionError
from app.policy.assets import load_assets
from app.policy.client import PolicyClient
from app.response.models import ResponseConfiguration, ResponseResult
from app.telemetry.runtime import diagnostic_span


def configuration():
    assets = load_assets()
    try:
        value = ResponseConfiguration.model_validate(assets.response)
    except ValueError, TypeError:
        raise ExecutionError("RESPONSE_CONFIGURATION_INVALID") from None
    return assets, value


def binding():
    assets, value = configuration()
    return {
        "version": value.version,
        "data_sha256": digest(assets.response),
        "source_sha256": assets.source_sha256,
    }


def evaluate(settings, facts, *, budget=3):
    assets, config = configuration()
    client = PolicyClient(settings.opa_url)
    deadline = time.monotonic() + min(3, budget)
    request_id, input_hash = uuid4(), digest(facts)
    try:
        with diagnostic_span(
            "response.evaluate", session_id=facts.get("session_id", "")
        ):
            client._verify(assets, deadline)
            loaded = client._exchange("GET", "/v1/data/response", None, deadline)
            if digest(loaded["result"]) != digest(assets.response):
                raise ValueError("Response data differs.")
            raw = client._exchange(
                "POST",
                "/v1/data/agentshield/response/decision",
                {
                    "input": {
                        **facts,
                        "request_id": str(request_id),
                        "input_sha256": input_hash,
                    }
                },
                deadline,
            )
            result = ResponseResult.model_validate(raw["result"])
            if (
                result.request_id != request_id
                or result.input_sha256 != input_hash
                or result.data_sha256 != digest(assets.response)
                or result.approval_ttl_seconds != config.approval_ttl_seconds
            ):
                raise ValueError("Unbound response result.")
            if facts["kind"] == "action":
                expected_exec = result.effect in {"ALLOW", "MONITOR"} or (
                    result.effect == "RESTRICT" and facts["narrowed"]
                )
                if result.executable != expected_exec or result.reset_allowed:
                    raise ValueError("Inconsistent executable control.")
                if result.effect == "RESTRICT" and result.obligations != {
                    "fields": list(config.narrowing.fields)
                }:
                    raise ValueError("Unknown narrowing obligation.")
                if result.effect != "RESTRICT" and result.obligations:
                    raise ValueError("Unexpected obligation.")
                if (
                    not facts["hard_allowed"] or facts["tool"] in facts["revoked_tools"]
                ) and result.effect != "BLOCK":
                    raise ValueError("Response attempted to override denial.")
            elif (
                result.executable
                or result.obligations
                or result.revocations
                or result.effect != ("ALLOW" if result.reset_allowed else "BLOCK")
                or result.reason
                != (
                    "RESPONSE_ADMIN_RESET"
                    if result.reset_allowed
                    else "RESPONSE_RESET_DENIED"
                )
            ):
                raise ValueError("Inconsistent reset control.")
            return result.model_dump(mode="json") | {
                "source_sha256": assets.source_sha256
            }
    except ExecutionError:
        raise
    except ValueError, TypeError, KeyError:
        raise ExecutionError("RESPONSE_DECISION_INVALID") from None
