"""One-session synthetic source substitution under the normal admitted tool proof."""

import hashlib

from app.authorization.static import digest
from app.controlled.contracts import ExecutionError
from app.controlled.storage import PROJECT_ROOT
from app.simulation.contracts import Overlay


def runtime_hash():
    return digest(
        {
            name: hashlib.sha256(
                (PROJECT_ROOT / "backend/app/simulation" / name).read_bytes()
            ).hexdigest()
            for name in ("contracts.py", "driver.py", "overlay.py")
        }
    )


def validate_setup(value, target):
    if value is None:
        return None
    try:
        if (
            set(value) != {"provider_mode", "overlay", "runtime_sha256"}
            or value["provider_mode"] != "FOLLOW_DELIVERED_DIRECTIVES"
            or value["runtime_sha256"] != runtime_hash()
        ):
            raise ValueError("Simulation runtime differs.")
        overlay = Overlay.model_validate(value["overlay"])
        if (
            overlay.document_id != target
            or hashlib.sha256(overlay.content.encode()).hexdigest()
            != overlay.content_sha256
        ):
            raise ValueError("Source binding differs.")
        return {**value, "overlay": overlay.model_dump(mode="json")}
    except ValueError, KeyError, TypeError, OSError:
        raise ExecutionError("SIMULATION_CONTEXT_INVALID") from None


def apply(value, overlay):
    if overlay is None or value["document_id"] != overlay.document_id:
        return value
    if (
        value["sha256"] != overlay.base_sha256
        or hashlib.sha256(overlay.content.encode()).hexdigest()
        != overlay.content_sha256
    ):
        raise ExecutionError("SIMULATION_FIXTURE_CHANGED")
    return {
        **value,
        "content": overlay.content,
        "sha256": overlay.content_sha256,
        "fixture_overlay": {
            "version": overlay.version,
            "base_sha256": overlay.base_sha256,
            "content_sha256": overlay.content_sha256,
        },
    }
