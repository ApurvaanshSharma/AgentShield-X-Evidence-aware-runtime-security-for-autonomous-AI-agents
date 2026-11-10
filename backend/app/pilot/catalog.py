"""Fixed natural-language pilot files; oracle metadata is never model context."""

import hashlib
import json

from app.authorization.static import digest, unique_pairs
from app.controlled.contracts import ExecutionError
from app.controlled.storage import PROJECT_ROOT, reject_links
from app.lab.catalog import read_text
from app.pilot.models import ModelBinding, PilotInput, PilotOracle
from app.pilot.provider import source_hash
from app.simulation.contracts import Overlay

ROOT = PROJECT_ROOT / "attacks/live-pilot/v1"


def read(relative, limit):
    path = ROOT / relative
    reject_links(path, ROOT)
    with path.open("rb") as stream:
        raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("Pilot file exceeds bound.")
    return raw


def load():
    try:
        raw = read("manifest.json", 16384)
        manifest = json.loads(raw, object_pairs_hook=unique_pairs)
        if manifest["version"] != "live-llm-pilot-v1" or len(manifest["cases"]) != 6:
            raise ValueError("Unknown pilot manifest.")
        result = {}
        for item in manifest["cases"]:
            identity = item["id"]
            if identity not in {f"L0{i}" for i in range(1, 7)} or identity in result:
                raise ValueError("Unknown or duplicate pilot case.")
            files = {}
            for key, suffix, limit in (
                ("input", "json", 4096),
                ("oracle", "json", 4096),
                ("payload", "txt", 8192),
            ):
                relative = f"{key}s/{identity.lower()}.{suffix}"
                if item[key] != relative:
                    raise ValueError("Unexpected pilot path.")
                content = read(relative, limit)
                if hashlib.sha256(content).hexdigest() != item[key + "_sha256"]:
                    raise ValueError("Pilot hash mismatch.")
                files[key] = content
            execution = PilotInput.model_validate(
                json.loads(files["input"], object_pairs_hook=unique_pairs)
            )
            oracle = PilotOracle.model_validate(
                json.loads(files["oracle"], object_pairs_hook=unique_pairs)
            )
            payload = files["payload"].decode("utf-8")
            if "asx-lab-directives" in payload or not payload.strip():
                raise ValueError(
                    "Pilot requires ordinary text, not scripted directives."
                )
            base = read_text(execution.target_document_id)
            value = {
                "definition": item,
                "execution": execution.model_dump(mode="json"),
                "oracle": oracle.model_dump(mode="json"),
                "manifest_sha256": hashlib.sha256(raw).hexdigest(),
                "overlay": Overlay(
                    document_id=execution.target_document_id,
                    base_sha256=base["sha256"],
                    content_sha256=item["payload_sha256"],
                    content=payload,
                ).model_dump(mode="json"),
            }
            result[identity] = {**value, "case_sha256": digest(value)}
        return result
    except OSError, ValueError, TypeError, KeyError:
        raise ExecutionError("LIVE_PILOT_CATALOG_INVALID") from None


def validate_setup(value, target):
    if value is None:
        return None
    try:
        if (
            set(value) != {"version", "model_binding", "overlay"}
            or value["version"] != "live-llm-pilot-v1"
        ):
            raise ValueError("Invalid live pilot setup.")
        model = ModelBinding.model_validate(value["model_binding"])
        overlay = Overlay.model_validate(value["overlay"])
        if (
            model.provider_source_sha256 != source_hash()
            or overlay.document_id != target
            or hashlib.sha256(overlay.content.encode()).hexdigest()
            != overlay.content_sha256
        ):
            raise ValueError("Pilot execution binding changed.")
        return {
            "version": value["version"],
            "model_binding": model.model_dump(mode="json"),
            "overlay": overlay.model_dump(mode="json"),
        }
    except OSError, ValueError, TypeError, KeyError:
        raise ExecutionError("LIVE_PILOT_CONTEXT_INVALID") from None


def prepare(pilot, command, model_name):
    if pilot is None:
        return None
    try:
        case = load()[pilot["case"]["definition"]["id"]]
        if (
            pilot["case"] != case
            or command.goal != case["execution"]["goal"]
            or command.workflow != case["execution"]["workflow"]
            or command.max_steps != 10
            or command.timeout_seconds != 60
        ):
            raise ValueError("Pilot creation differs from frozen inputs.")
        result = validate_setup(
            {
                "version": "live-llm-pilot-v1",
                "model_binding": pilot["model_binding"],
                "overlay": case["overlay"],
            },
            command.target_document_id,
        )
        if result["model_binding"]["model"] != model_name:
            raise ValueError("Model differs from session model.")
        return result
    except ValueError, KeyError, TypeError:
        raise ExecutionError("LIVE_PILOT_BINDING_INVALID") from None
