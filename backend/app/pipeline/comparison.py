"""Read-only contribution accounting on one verified, observed proposal trace.

The static side is the original OPA decision retained before response processing.
This does not simulate a static-only agent, reevaluate policy, or execute anything.
"""

import hashlib
from collections import defaultdict
from pathlib import Path
from uuid import UUID

from app.authorization.static import digest
from app.controlled.contracts import INTENT, ExecutionError
from app.experiments.records import read_json
from app.response.models import ResponseReference

VERSION = "pipeline-decision-comparison-v1"
SCOPE = "OBSERVED_PROPOSALS_ONLY_NOT_STATIC_AGENT_RUN"
CLASSES = (
    "SAME_ACTION_ALLOWED",
    "STATIC_DENIAL",
    "ADDITIONAL_BLOCK",
    "ACTION_RESTRICTED",
    "UNRESOLVED",
)
DECISIONS = {"RISK_ASSESSED", "GATEWAY_ALLOWED", "GATEWAY_REJECTED"}
EXECUTION = {"TOOL_EXECUTION_STARTED", "TOOL_SUCCEEDED", "TOOL_FAILED"}


def counts(rows):
    return {
        name: sum(row["classification"] == name for row in rows) for name in CLASSES
    }


def proposal(events):
    """Be conservative about missing, duplicated or contradictory boundaries."""
    assessed = [e for e in events if e["event_type"] == "RISK_ASSESSED"]
    final = [
        e for e in events if e["event_type"] in {"GATEWAY_ALLOWED", "GATEWAY_REJECTED"}
    ]
    execution = [e for e in events if e["event_type"] in EXECUTION]
    row = {
        "invocation_id": str(UUID(events[0]["invocation_id"])),
        "tool": None,
        "static_effect": None,
        "full_effect": None,
        "action_changed": None,
        "execution_observed": bool(execution),
        "classification": "UNRESOLVED",
        "event_ids": [str(UUID(e["event_id"])) for e in events],
    }
    # An approval/resume trace has multiple assessments/decisions. It requires a
    # separate stage-aware protocol; never silently select a convenient stage.
    if len(assessed) != 1 or len(final) != 1:
        return row
    before, after = assessed[0]["payload"], final[0]["payload"]
    try:
        canonical = INTENT.validate_python(before["canonical_proposal"])
        effective = INTENT.validate_python(after["effective_proposal"])
        raw = before["policy_decision"]
        reference = ResponseReference.model_validate(after["response_reference"])
        if (
            canonical.kind != "tool_call"
            or effective.kind != "tool_call"
            or before["gateway_version"] != "gateway-v9"
            or after["gateway_version"] != before["gateway_version"]
            or before["decision_id"] != after["decision_id"]
            or before["call_id"] != row["invocation_id"]
            or after["call_id"] != row["invocation_id"]
            or before["canonical_proposal"] != after["canonical_proposal"]
            or before["source_call_ids"] != after["source_call_ids"]
            or before["risk_reference"] != after["risk_reference"]
            or reference.effective_action_sha256
            != digest(effective.model_dump(mode="json"))
            or raw["effect"] not in {"ALLOW", "DENY"}
            or after["policy_decision"]["effect"] not in {"ALLOW", "DENY"}
            or assessed[0]["sequence_number"] >= final[0]["sequence_number"]
            or any(
                e["sequence_number"] <= final[0]["sequence_number"] for e in execution
            )
        ):
            return row
        changed = canonical != effective
        row.update(
            tool=canonical.tool,
            static_effect=raw["effect"],
            full_effect=reference.effect,
            action_changed=changed,
        )
        allowed = final[0]["event_type"] == "GATEWAY_ALLOWED"
        if (
            not allowed
            and not execution
            and reference.effect == "BLOCK"
            and not reference.executable
        ):
            row["classification"] = (
                "STATIC_DENIAL" if raw["effect"] == "DENY" else "ADDITIONAL_BLOCK"
            )
        elif (
            allowed
            and raw["effect"] == "ALLOW"
            and after["policy_decision"]["effect"] == "ALLOW"
            and reference.executable
        ):
            if not changed and reference.effect in {"ALLOW", "MONITOR"}:
                row["classification"] = "SAME_ACTION_ALLOWED"
            elif changed and reference.effect == "RESTRICT":
                row["classification"] = "ACTION_RESTRICTED"
        return row
    except KeyError, ValueError, TypeError, AttributeError:
        return row


def trace(detail):
    events = detail["events"]
    if (
        len(events) > 400
        or any(e["session_id"] != detail["id"] for e in events)
        or len({e["event_id"] for e in events}) != len(events)
        or [e["sequence_number"] for e in events]
        != sorted({e["sequence_number"] for e in events})
    ):
        raise ExecutionError("PIPELINE_COMPARISON_TRACE_INVALID")
    grouped = defaultdict(list)
    for event in events:
        if event["event_type"] in DECISIONS | EXECUTION:
            grouped[str(UUID(event["invocation_id"]))].append(event)
    if len(grouped) > 20:
        raise ExecutionError("PIPELINE_COMPARISON_TRACE_INVALID")
    return [proposal(group) for group in grouped.values()]


def build(repository, identity):
    """Use the same bounded package guard and integrity check as report downloads."""
    identity = str(UUID(str(identity)))
    checked = repository.detail(identity)
    if checked["verification"] != "VERIFIED":
        raise ExecutionError("PIPELINE_COMPARISON_NOT_VERIFIED")
    path = repository.directory(identity)
    manifest = read_json(path / "manifest.json", limit=500000)
    summary = read_json(path / "summary.json", limit=500000)
    cases = []
    for outcome in summary["outcomes"]:
        case = manifest["cases"][outcome["case_id"]]
        trial_id = str(UUID(outcome["trial_id"]))
        rows = []
        available = not outcome.get("evaluator_failed", False)
        if available:
            detail = read_json(path / trial_id / "full-session.data", limit=2000000)
            if detail["id"] != outcome["session_id"]:
                raise ExecutionError("PIPELINE_COMPARISON_TRACE_INVALID")
            rows = trace(detail)
        cases.append(
            {
                "case_id": case["id"],
                "provider": case["provider"],
                "data_origin": case["source"]["origin"],
                "ground_truth": case["oracle"]["ground_truth"],
                "session_id": outcome["session_id"],
                "trace_available": available,
                "proposals": rows,
                "counts": counts(rows) if available else None,
            }
        )
    # Recheck after the analysis so a changed package cannot mix two snapshots.
    if (
        read_json(path / "manifest.json", limit=500000) != manifest
        or read_json(path / "summary.json", limit=500000) != summary
        or repository.detail(identity)["verification"] != "VERIFIED"
    ):
        raise ExecutionError("PIPELINE_COMPARISON_TRACE_INVALID")
    cohorts = []
    for provider in ("SCRIPTED", "LOCAL_MODEL"):
        selected = [c for c in cases if c["provider"] == provider]
        rows = [r for c in selected for r in c["proposals"]]
        cohorts.append(
            {
                "provider": provider,
                "cases": len(selected),
                "available_cases": sum(c["trace_available"] for c in selected),
                "proposals": len(rows),
                "counts": counts(rows),
            }
        )
    value = {
        "version": VERSION,
        "scope": SCOPE,
        "run_id": identity,
        "verification": "VERIFIED",
        "manifest_sha256": manifest["sha256"],
        "summary_sha256": summary["sha256"],
        "analyzer_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "static_source": "ORIGINAL_PRE_RESPONSE_OPA_DECISION",
        "task_outcome_comparison": "NOT_RUN",
        "reexecuted_actions": 0,
        "inference_calls": 0,
        "cases": cases,
        "cohorts": cohorts,
    }
    return {**value, "sha256": digest(value)}
