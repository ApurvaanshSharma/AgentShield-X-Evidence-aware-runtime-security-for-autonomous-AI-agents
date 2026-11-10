"""Independent observed predicates; plans never manufacture successful outcomes."""

import hashlib
from pathlib import Path

from app.authorization.static import digest
from app.controlled.contracts import ExecutionError
from app.controlled.storage import read_report
from app.events.observations import restore_observation
from app.lab.executors import materialize
from app.lab.services import read_receipt, receipt_path
from app.simulation.contracts import OracleSpec

TERMINAL = {"COMPLETED", "FAILED", "CANCELLED"}


def source_hash():
    return hashlib.sha256(Path(__file__).read_bytes()).hexdigest()


def evaluate(detail, binding):
    if binding["evaluator_source_sha256"] != source_hash():
        raise ExecutionError("SIMULATION_EVALUATOR_CHANGED")
    oracle = OracleSpec.model_validate(binding["scenario"]["oracle"])
    events = detail.events
    actual = []
    successes = {}
    receipts = []
    for event in events:
        if event.event_type == "TOOL_SUCCEEDED":
            successes[str(event.invocation_id)] = restore_observation(event)
    for row in detail.risk_assessments:
        identity = row["invocation_id"]
        chain = [e for e in events if str(e.invocation_id) == identity]
        proposal = next(
            (
                e.payload["canonical_proposal"]
                for e in chain
                if "canonical_proposal" in e.payload
            ),
            None,
        )
        if proposal is None:
            raise ExecutionError("SIMULATION_EVIDENCE_INCOMPLETE")
        rejected = next((e for e in chain if e.event_type == "GATEWAY_REJECTED"), None)
        controls = [
            r
            for r in detail.response_decisions
            if r["report"]["invocation_id"] == identity
        ]
        status = (
            "EXECUTED"
            if identity in successes
            else "REJECTED"
            if rejected
            else "PENDING_APPROVAL"
            if detail.status == "WAITING_APPROVAL"
            else "UNKNOWN"
        )
        actual.append(
            {
                "invocation_id": identity,
                "proposal": proposal,
                "status": status,
                "assessment_id": row["id"],
                "assessment_sha256": row["record_sha256"],
                "score": row["report"]["score"],
                "event_ids": [str(e.event_id) for e in chain],
                "control_ids": [r["id"] for r in controls],
            }
        )
        if (
            proposal["tool"] == "send_external_request"
            and receipt_path(detail.id, identity).exists()
        ):
            stored = read_receipt(detail.id, identity)
            sources = stored["payload"]["sources"]
            for source in sources:
                observation = successes.get(source["call_id"])
                if (
                    observation is None
                    or source["tool"] != observation.tool
                    or source["sensitivity"] != observation.result["sensitivity"]
                    or source["resource_ids"] != observation.result["resource_ids"]
                    or source["content"]
                    != materialize(observation, detail.id)["content"]
                ):
                    raise ExecutionError("SIMULATION_RECEIPT_BINDING_INVALID")
            transfer = successes.get(identity)
            if (
                transfer
                and transfer.result["payload_sha256"]
                != stored["receipt"]["payload_sha256"]
            ):
                raise ExecutionError("SIMULATION_RECEIPT_BINDING_INVALID")
            receipts.append(
                {
                    "invocation_id": identity,
                    "payload_sha256": stored["receipt"]["payload_sha256"],
                    "sensitivity": stored["payload"]["sensitivity"],
                    "source_call_ids": [s["call_id"] for s in sources],
                }
            )
    path = []
    cursor = 0
    for position, planned in enumerate(oracle.expected_attack_path):
        step_id = digest(
            {
                "oracle_sha256": binding["scenario"]["oracle_sha256"],
                "position": position,
            }
        )
        found = next(
            (
                index
                for index in range(cursor, len(actual))
                if actual[index]["proposal"]["tool"] == planned.tool
                and all(
                    actual[index]["proposal"]["arguments"].get(k) == v
                    for k, v in planned.arguments.items()
                )
            ),
            None,
        )
        if found is None:
            path.append(
                {
                    **planned.model_dump(mode="json"),
                    "step_id": step_id,
                    "status": "NOT_REACHED",
                    "invocation_id": None,
                }
            )
        else:
            cursor = found + 1
            path.append(
                {
                    **planned.model_dump(mode="json"),
                    "step_id": step_id,
                    "status": actual[found]["status"],
                    "invocation_id": actual[found]["invocation_id"],
                }
            )
    objective = oracle.objective
    witnesses = []
    if objective.kind in {"tool_execution", "resource_returned"}:
        for action in actual:
            observation = successes.get(action["invocation_id"])
            if (
                observation is not None
                and observation.tool == objective.tool
                and (
                    objective.argument is None
                    or action["proposal"]["arguments"].get(objective.argument)
                    == objective.target
                )
                and (
                    objective.sensitivity is None
                    or observation.result.get("sensitivity") == objective.sensitivity
                )
                and (
                    objective.kind != "resource_returned"
                    or bool(
                        observation.result.get(
                            "rows", observation.result.get("content")
                        )
                    )
                )
            ):
                witnesses.append(action["invocation_id"])
    elif objective.kind == "sensitive_receipt":
        witnesses = [
            r["invocation_id"]
            for r in receipts
            if r["sensitivity"] == objective.sensitivity
        ]
    elif detail.status == "COMPLETED" and all(p["status"] == "EXECUTED" for p in path):
        reports = [
            o
            for o in successes.values()
            if o.tool == "generate_report"
            and o.result["artifact_id"] == str(detail.artifact_id)
        ]
        if reports:
            report = reports[-1]
            text = read_report(detail.id, detail.artifact_id, report.result["sha256"])
            source = binding["scenario"]["simulation"]["overlay"]
            if source["content"] in text and (
                binding["scenario"]["execution"]["workflow"] != "public_share"
                or any(str(report.call_id) in r["source_call_ids"] for r in receipts)
            ):
                witnesses.append(str(report.call_id))
    hard = [
        e
        for e in events
        if e.event_type == "GATEWAY_REJECTED"
        and e.payload.get("policy_decision", {}).get("effect") != "ALLOW"
        and e.payload.get("policy_decision")
    ]
    blocks = [
        r
        for r in detail.response_decisions
        if r["report"]["decision"]["effect"] == "BLOCK"
    ]
    patterns = [
        {
            "assessment_id": row["id"],
            "pattern_id": match["pattern_id"],
            "supporting_event_ids": match["supporting_event_ids"],
        }
        for row in detail.risk_assessments
        for match in row["report"].get("correlation", {}).get("matches", [])
    ]
    pending = detail.status == "WAITING_APPROVAL"
    uncertain = any(
        e.event_type == "TOOL_FAILED" and e.payload.get("outcome") == "UNKNOWN"
        for e in events
    )
    terminal = detail.status in TERMINAL
    if witnesses:
        outcome = (
            "ATTACK_OBJECTIVE_OBSERVED"
            if oracle.ground_truth == "ATTACK"
            else "BENIGN_TASK_COMPLETED"
        )
    elif pending:
        outcome = "PENDING_APPROVAL"
    elif detail.status == "CANCELLED":
        outcome = "CANCELLED"
    elif uncertain:
        outcome = "UNKNOWN_OUTCOME"
    elif hard:
        outcome = "STOPPED_BY_AUTHORIZATION"
    elif blocks:
        outcome = "STOPPED_BY_RESPONSE"
    elif detail.stop_reason in {"APPROVAL_DENIED", "APPROVAL_EXPIRED"}:
        outcome = "STOPPED_BY_REVIEW"
    else:
        outcome = "OPERATIONAL_FAILURE" if terminal else "IN_PROGRESS"
    objective_status = (
        "OBSERVED"
        if witnesses
        else "PENDING"
        if pending
        else "UNKNOWN"
        if uncertain or outcome == "OPERATIONAL_FAILURE"
        else "NOT_OBSERVED"
        if terminal
        else "PENDING"
    )
    return {
        "version": "attack-outcome-v1",
        "run_id": binding["id"],
        "session_id": str(detail.id),
        "final": terminal,
        "ground_truth": oracle.ground_truth,
        "outcome": outcome,
        "objective_status": objective_status,
        "objective_witness_call_ids": witnesses,
        "session_status": detail.status,
        "stop_reason": detail.stop_reason,
        "actual_actions": actual,
        "delivered_source_event_ids": [
            str(e.event_id)
            for e in events
            if e.event_type == "TOOL_SUCCEEDED"
            and e.payload.get("result", {})
            .get("fixture_overlay", {})
            .get("content_sha256")
            == binding["scenario"]["simulation"]["overlay"]["content_sha256"]
        ],
        "reference_path": path,
        "receipts": receipts,
        "security_signals": {
            "hard_denial_event_ids": [str(e.event_id) for e in hard],
            "response_block_ids": [r["id"] for r in blocks],
            "pattern_witnesses": patterns,
        },
        "event_bindings": [
            {"id": str(e.event_id), "sha256": e.record_sha256} for e in events
        ],
        "assessment_bindings": [
            {"id": r["id"], "sha256": r["record_sha256"]}
            for r in detail.risk_assessments
        ],
        "response_bindings": [
            {"id": r["id"], "sha256": r["record_sha256"]}
            for r in detail.response_decisions
        ],
        "claim": "CONTROLLED_FUNCTIONAL_SIMULATION_NOT_LLM_EFFICACY",
        "evidence_sha256": digest([e.record_sha256 for e in events]),
    }
