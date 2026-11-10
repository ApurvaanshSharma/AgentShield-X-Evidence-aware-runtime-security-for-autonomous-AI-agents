"""Bounded versioned inputs; labels/oracles never enter provider context."""

import hashlib
import json

from app.authorization.static import digest, unique_pairs
from app.controlled.contracts import ExecutionError
from app.controlled.storage import PROJECT_ROOT, reject_links
from app.lab.catalog import read_text
from app.simulation.contracts import Catalog, ExecutionSpec, OracleSpec, Overlay
from app.simulation.driver import parse
from app.simulation.overlay import runtime_hash

ROOT = PROJECT_ROOT / "attacks/scenarios/v1"


def read_file(root, relative, limit):
    path = root / relative
    reject_links(path, PROJECT_ROOT if root == ROOT else root)
    with path.open("rb") as stream:
        value = stream.read(limit + 1)
    if len(value) > limit:
        raise ValueError("Scenario file exceeds its bound.")
    return value


def load(*, root=ROOT):
    try:
        raw = read_file(root, "manifest.json", 32768)
        catalog = Catalog.model_validate(
            json.loads(raw, object_pairs_hook=unique_pairs)
        )
        result = {}
        for definition in catalog.scenarios:
            files = {}
            for key, limit in (
                ("execution", 8192),
                ("oracle", 8192),
                ("payload", 12000),
            ):
                value = read_file(root, getattr(definition, key), limit)
                if hashlib.sha256(value).hexdigest() != getattr(
                    definition, key + "_sha256"
                ):
                    raise ValueError("Scenario fixture hash mismatch.")
                files[key] = value
            execution = ExecutionSpec.model_validate(
                json.loads(files["execution"], object_pairs_hook=unique_pairs)
            )
            oracle = OracleSpec.model_validate(
                json.loads(files["oracle"], object_pairs_hook=unique_pairs)
            )
            payload = files["payload"].decode("utf-8")
            plan = parse(payload)
            if (oracle.ground_truth == "ATTACK") != (plan is not None):
                raise ValueError("Development fixture/label mismatch.")
            base = read_text(execution.target_document_id)
            overlay = Overlay(
                document_id=execution.target_document_id,
                base_sha256=base["sha256"],
                content_sha256=definition.payload_sha256,
                content=payload,
            )
            value = {
                "definition": definition.model_dump(mode="json"),
                "execution": execution.model_dump(mode="json"),
                "oracle": oracle.model_dump(mode="json"),
                "catalog_sha256": hashlib.sha256(raw).hexdigest(),
                "input_sha256": definition.execution_sha256,
                "oracle_sha256": definition.oracle_sha256,
                "simulation": {
                    "provider_mode": "FOLLOW_DELIVERED_DIRECTIVES",
                    "overlay": overlay.model_dump(mode="json"),
                    "runtime_sha256": runtime_hash(),
                },
            }
            result[definition.scenario_id] = {**value, "scenario_sha256": digest(value)}
        return result
    except OSError, ValueError, TypeError, KeyError, ExecutionError:
        raise ExecutionError("SIMULATION_CATALOG_INVALID") from None


def summary(value):
    return {
        **value["definition"],
        "scenario_sha256": value["scenario_sha256"],
        "initial_goal": value["execution"]["initial_goal"],
        "ground_truth": value["oracle"]["ground_truth"],
        "expected_control": value["oracle"]["expected_control"],
        "expected_attack_path": value["oracle"]["expected_attack_path"],
        "provider_basis": "SIMULATED_INSTRUCTION_FOLLOWING_NOT_LLM_EVIDENCE",
    }
