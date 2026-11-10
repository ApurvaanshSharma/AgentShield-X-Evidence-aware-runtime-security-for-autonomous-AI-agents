"""Synthetic response protocol corruption; no real grant or tool invocation."""

import pytest

from app.authorization.static import digest
from app.controlled.contracts import ExecutionError
from app.core.config import Settings
from app.policy.client import PolicyClient
from app.response.policy import configuration, evaluate


@pytest.mark.parametrize(
    "change",
    [
        {"executable": True},
        {"effect": "BLOCK"},
        {"obligations": {"fields": ["customer_id"]}},
        {"input_sha256": "0" * 64},
    ],
)
def test_malformed_reset_cannot_grant_a_capability_reset(monkeypatch, change):
    assets, config = configuration()
    monkeypatch.setattr(PolicyClient, "_verify", lambda *_args: None)

    def exchange(self, method, path, payload, deadline):
        if method == "GET":
            return {"result": assets.response}
        return {
            "result": {
                "version": "response-v1",
                "request_id": payload["input"]["request_id"],
                "input_sha256": payload["input"]["input_sha256"],
                "data_sha256": digest(assets.response),
                "effect": "ALLOW",
                "reason": "RESPONSE_ADMIN_RESET",
                "executable": False,
                "obligations": {},
                "revocations": [],
                "approval_ttl_seconds": config.approval_ttl_seconds,
                "reset_allowed": True,
                **change,
            }
        }

    monkeypatch.setattr(PolicyClient, "_exchange", exchange)
    with pytest.raises(ExecutionError, match="RESPONSE_DECISION_INVALID"):
        evaluate(
            Settings(_env_file=None),
            {
                "kind": "reset",
                "session_id": "",
                "actor_role": "ADMIN",
                "reason": "Synthetic protocol-only check",
                "session_status": "FAILED",
            },
        )
