"""Server-owned report metadata; its digest is bound by the dispatch signature.

This is a deterministic tool-output contract, not an assessment of source truth.
The unkeyed digest detects binding changes; only the signed worker admission
authorizes execution. Source/model text never selects this contract or heading.
"""

from app.authorization.static import digest
from app.controlled.contracts import ExecutionError, ReportContract

POLICY = "task-report-metadata-v1"


def build(identity, goal, target, workflow):
    task = {
        "session_id": str(identity),
        "goal": goal,
        "selected_document_id": target,
        "workflow": workflow,
    }
    unsigned = {
        "version": POLICY,
        "session_id": str(identity),
        "selected_document_id": target,
        "workflow": workflow,
        "heading": "AgentShield-X source report",
        "task_sha256": digest(task),
    }
    return ReportContract.model_validate(
        {**unsigned, "binding_sha256": digest(unsigned)}
    )


def validate(value, identity):
    try:
        contract = ReportContract.model_validate(value)
        if contract.session_id != identity or contract.binding_sha256 != digest(
            contract.model_dump(mode="json", exclude={"binding_sha256"})
        ):
            raise ValueError("Report binding changed")
        return contract
    except ValueError, TypeError:
        raise ExecutionError("REPORT_CONTRACT_INVALID") from None


def for_run(run):
    config = run.execution_config
    contract = validate(config.get("report_contract"), run.id)
    if contract != build(
        run.id, run.goal, config["target_document_id"], config["workflow"]
    ):
        raise ExecutionError("REPORT_TASK_BINDING_CHANGED")
    return contract


def for_request(request):
    contract = validate(request.report_contract, request.session_id)
    if not any(
        source.tool == "read_document"
        and source.result.get("document_id") == contract.selected_document_id
        for source in request.sources
    ):
        raise ExecutionError("REPORT_SELECTED_SOURCE_REQUIRED")
    return contract
