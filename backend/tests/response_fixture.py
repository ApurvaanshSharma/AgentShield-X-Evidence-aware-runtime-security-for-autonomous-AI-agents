"""Synthetic references for transport-only tests, never runtime authorization."""

from uuid import uuid4

from app.authorization.static import digest


def executable_reference(intent):
    return {
        "version": "response-v1",
        "id": str(uuid4()),
        "record_sha256": "a" * 64,
        "effect": "ALLOW",
        "executable": True,
        "effective_action_sha256": digest(intent.model_dump(mode="json")),
        "capability_revision": 0,
        "approval_id": None,
    }
