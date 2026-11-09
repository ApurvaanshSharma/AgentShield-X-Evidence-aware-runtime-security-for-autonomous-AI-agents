"""Hash-bound operational observations are separate from redacted audit copies."""

import hashlib
import os
import stat
from uuid import UUID

from pydantic import ValidationError

from app.controlled.contracts import ExecutionError, Observation
from app.controlled.storage import PROJECT_ROOT, reject_links
from app.schemas.catalog import EventRead

OBSERVATION_ROOT = PROJECT_ROOT / ".local-data" / "observations-v2"
MAX_BYTES = 131_072


def observation_path(session_id, call_id, *, root=OBSERVATION_ROOT):
    path = root / str(UUID(str(session_id))) / f"{UUID(str(call_id))}.json"
    reject_links(path, PROJECT_ROOT if root == OBSERVATION_ROOT else root)
    return path


def store_observation(session_id, observation, *, private=(), root=OBSERVATION_ROOT):
    raw = observation.model_dump_json().encode()
    if len(raw) > MAX_BYTES or any(secret.encode() in raw for secret in private):
        raise ExecutionError("OBSERVATION_CONTENT_REFUSED")
    path = observation_path(session_id, observation.call_id, root=root)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        reject_links(path, PROJECT_ROOT if root == OBSERVATION_ROOT else root)
        if len(list(path.parent.glob("*.json"))) >= 20:
            raise ExecutionError("OBSERVATION_CAPACITY_REACHED")
        with path.open("xb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
    except OSError:
        raise ExecutionError("OBSERVATION_PERSISTENCE_FAILED") from None
    return {
        "version": "observations-v2",
        "sha256": hashlib.sha256(raw).hexdigest(),
        "bytes": len(raw),
    }


def restore_observation(event, *, root=OBSERVATION_ROOT):
    try:
        EventRead.model_validate(event)
        if event.schema_version == 1:
            return Observation.model_validate(
                {key: event.payload[key] for key in ("call_id", "tool", "result")}
            )
        reference = event.payload["observation_ref"]
        if reference["version"] != "observations-v2":
            raise ValueError("Unknown observation version.")
        with observation_path(event.session_id, event.invocation_id, root=root).open(
            "rb"
        ) as stream:
            if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                raise ValueError("Not a regular observation file.")
            raw = stream.read(MAX_BYTES + 1)
        if (
            len(raw) != reference["bytes"]
            or len(raw) > MAX_BYTES
            or hashlib.sha256(raw).hexdigest() != reference["sha256"]
        ):
            raise ValueError("Observation integrity mismatch.")
        observation = Observation.model_validate_json(raw)
        if (
            str(observation.call_id) != event.payload["call_id"]
            or observation.tool != event.payload["tool"]
        ):
            raise ValueError("Observation binding mismatch.")
        return observation
    except OSError, ValueError, KeyError, TypeError, ValidationError:
        raise ExecutionError("OBSERVATION_UNAVAILABLE") from None
