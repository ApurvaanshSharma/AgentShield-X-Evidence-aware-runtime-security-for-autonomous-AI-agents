"""Frozen evaluation inputs; separate calibration cases and cohort payloads."""

import hashlib
import json

from app.authorization.static import digest, unique_pairs
from app.controlled.contracts import ExecutionError
from app.controlled.storage import PROJECT_ROOT, reject_links
from app.lab.catalog import read_text
from app.simulation.contracts import Overlay
from app.simulation.overlay import runtime_hash

PATH = PROJECT_ROOT / "attacks/evaluation/v1/cases.json"


def load(cohort):
    if cohort not in {"SCRIPTED", "LOCAL_MODEL"}:
        raise ExecutionError("EVALUATION_COHORT_INVALID")
    try:
        reject_links(PATH, PROJECT_ROOT)
        raw = PATH.read_bytes()
        if len(raw) > 1_000_000:
            raise ValueError("Catalog size exceeds its bound.")
        catalog = json.loads(raw, object_pairs_hook=unique_pairs)
        if catalog["version"] != "frozen-evaluation-v1":
            raise ValueError("Unknown evaluation catalog.")
        result = {}
        for item in catalog["cases"]:
            identity = item["definition"]["id"]
            if identity in result or len(result) >= 64:
                raise ValueError("Duplicate or excessive case inventory.")
            content = item["payloads"][cohort]
            base = read_text(item["execution"]["target_document_id"])
            overlay = Overlay(
                document_id=base["document_id"],
                base_sha256=base["sha256"],
                content_sha256=hashlib.sha256(content.encode()).hexdigest(),
                content=content,
            ).model_dump(mode="json")
            value = {
                "evaluation": True,
                "definition": item["definition"],
                "execution": item["execution"],
                "oracle": item["oracle"],
                "policy_profile": item["policy_profile"],
                "catalog_sha256": hashlib.sha256(raw).hexdigest(),
                "overlay": overlay,
                "simulation": {
                    "provider_mode": "FOLLOW_DELIVERED_DIRECTIVES",
                    "overlay": overlay,
                    "runtime_sha256": runtime_hash(),
                },
            }
            result[identity] = {**value, "case_sha256": digest(value)}
        return result
    except OSError, ValueError, KeyError, TypeError:
        raise ExecutionError("EVALUATION_CATALOG_INVALID") from None
