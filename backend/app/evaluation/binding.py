"""Private native case binding; public session commands have no such field."""

import hashlib

from app.authorization.static import digest
from app.controlled.contracts import ExecutionError
from app.evaluation.context import current
from app.pilot.models import ModelBinding
from app.seed import fixture_id


def prepare(value, command, requester):
    if value is None:
        return None
    from app.evaluation.catalog import load

    active = current()
    try:
        case = load(value["cohort"])[value["case"]["definition"]["id"]]
        spec = case["execution"]
        model = (
            ModelBinding.model_validate(value["model_binding"]).model_dump(mode="json")
            if value["model_binding"] is not None
            else None
        )
        if (
            active is None
            or requester is None
            or requester.role != "ADMIN"
            or str(requester.id) != active[1]
            or case != value["case"]
            or case["policy_profile"] != active[0]
            or command.goal != spec["initial_goal"]
            or command.workflow != spec["workflow"]
            or command.target_document_id != spec["target_document_id"]
            or command.max_steps != spec["max_steps"]
            or command.timeout_seconds != spec["timeout_seconds"]
            or bool(model) != (value["cohort"] == "LOCAL_MODEL")
            or command.agent_id
            != fixture_id("agent:local" if model else spec["agent_key"])
        ):
            raise ValueError("Native evaluation differs from the frozen case.")
        result = {
            "version": "research-evaluation-v1",
            "campaign_id": value["campaign_id"],
            "case": case,
            "cohort": value["cohort"],
            "model_binding": model,
            "overlay": case["overlay"],
            "provider_mode": "FOLLOW_DELIVERED_DIRECTIVES"
            if value["cohort"] == "SCRIPTED"
            else None,
            "policy_profile": active[0],
            "requester_id": active[1],
        }
        return {**result, "sha256": digest(result)}
    except KeyError, ValueError, TypeError:
        raise ExecutionError("EVALUATION_BINDING_INVALID") from None


def validate(value, target):
    if value is None:
        return None
    from app.evaluation.catalog import PATH

    active = current()
    try:
        case = value["case"]
        if (
            active is None
            or active[0] != value["policy_profile"]
            or active[1] != value["requester_id"]
            or digest({k: v for k, v in value.items() if k != "sha256"})
            != value["sha256"]
            or hashlib.sha256(PATH.read_bytes()).hexdigest() != case["catalog_sha256"]
            or digest({k: v for k, v in case.items() if k != "case_sha256"})
            != case["case_sha256"]
            or value["overlay"] != case["overlay"]
            or value["overlay"]["document_id"] != target
        ):
            raise ValueError("Evaluation scope changed.")
        return value
    except KeyError, ValueError, TypeError:
        raise ExecutionError("EVALUATION_BINDING_INVALID") from None
