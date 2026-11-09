"""Typed evidence, known-secret redaction and corruption checks without a database."""

import copy
from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import uuid4

import pytest
from pydantic import SecretStr, ValidationError

from app.authorization.static import digest
from app.core.config import Settings
from app.events.redaction import Redactor
from app.events.schema import EvidenceV2
from app.schemas.catalog import EventRead


def evidence():
    identity, session, agent, call = (uuid4() for _ in range(4))
    payload = {
        "tool": "read_document",
        "call_id": str(call),
        "reason": "AUTH_TOOL_DENIED",
        "outcome": "NOT_EXECUTED",
    }
    value = {
        "event_id": identity,
        "session_id": session,
        "agent_id": agent,
        "sequence_number": 1,
        "event_type": "GATEWAY_REJECTED",
        "timestamp": datetime.now(UTC),
        "trace": {"trace_id": "1" * 32, "span_id": "2" * 16},
        "session_trace_binding": "CREATION",
        "actor": {"kind": "SYSTEM", "id": None, "component": "gateway"},
        "action": {
            "stage": "DECISION",
            "invocation_id": call,
            "tool": "read_document",
            "outcome": "NOT_EXECUTED",
        },
        "target_resource_ids": [],
        "sources": [],
        "caused_by_event_ids": [],
        "decision": None,
        "absence_reasons": {
            "actor": "SYSTEM_COMPONENT",
            "risk": "NOT_IMPLEMENTED_PHASE_10",
            "sources": "NO_SOURCE_HANDLES_ON_THIS_EVENT",
            "target": "NO_MATERIALIZED_TARGET_AT_THIS_STAGE",
            "decision": "NO_PER_ACTION_POLICY_DECISION",
        },
        "payload_sha256": digest(payload),
        "redacted_paths": [],
    }
    return value, payload


@pytest.mark.parametrize(
    "change",
    [
        "trace_zero",
        "span_zero",
        "trace_malformed",
        "naive_time",
        "non_utc_time",
        "unknown_type",
        "unknown_version",
        "missing_reason",
        "invented_risk",
        "invented_access",
        "missing_call",
        "extra_field",
        "wrong_actor",
        "bad_sequence",
        "wrong_stage",
        "self_cause",
    ],
)
def test_malformed_evidence_is_refused(change):
    value, _ = evidence()
    if change == "trace_zero":
        value["trace"]["trace_id"] = "0" * 32
    elif change == "span_zero":
        value["trace"]["span_id"] = "0" * 16
    elif change == "trace_malformed":
        value["trace"]["trace_id"] = "not-a-trace"
    elif change == "naive_time":
        value["timestamp"] = datetime.now()
    elif change == "non_utc_time":
        value["timestamp"] = "2026-11-09T11:00:00+05:30"
    elif change == "unknown_type":
        value["event_type"] = "INVENTED_EVENT"
    elif change == "unknown_version":
        value["schema_version"] = 3
    elif change == "missing_reason":
        value["absence_reasons"].pop("risk")
    elif change == "invented_risk":
        value["risk"] = 99
    elif change == "invented_access":
        value["action"]["outcome"] = "SUCCEEDED"
    elif change == "missing_call":
        value["action"]["invocation_id"] = None
    elif change == "extra_field":
        value["is_attack"] = True
    elif change == "wrong_actor":
        value["actor"] = {"kind": "AGENT", "id": uuid4(), "component": "tool"}
    elif change == "wrong_stage":
        value["action"]["stage"] = "REQUEST"
    elif change == "self_cause":
        value["caused_by_event_ids"] = [value["event_id"]]
    else:
        value["sequence_number"] = 0
    with pytest.raises(ValidationError):
        EvidenceV2.model_validate(value)


def stored_event():
    value, payload = evidence()
    parsed = EvidenceV2.model_validate(value)
    row = SimpleNamespace(
        id=parsed.event_id,
        session_id=parsed.session_id,
        agent_id=parsed.agent_id,
        sequence_number=parsed.sequence_number,
        timestamp=parsed.timestamp,
        event_type=parsed.event_type,
        schema_version=2,
        tool_id=None,
        resource_id=None,
        trace_id=parsed.trace.trace_id,
        span_id=parsed.trace.span_id,
        invocation_id=parsed.action.invocation_id,
        action_stage=parsed.action.stage,
        evidence=parsed.model_dump(mode="json"),
        payload=payload,
    )
    row.record_sha256 = digest({"evidence": row.evidence, "payload": payload})
    return row


def test_valid_event_has_verified_integrity_and_explicit_non_execution():
    result = EventRead.model_validate(stored_event())
    assert result.evidence_status == "verified_v2"
    assert result.evidence.action.outcome == "NOT_EXECUTED"
    assert result.evidence.risk is None


@pytest.mark.parametrize(
    "change", ["payload", "checksum", "trace", "sequence", "identity"]
)
def test_stored_corruption_is_not_rendered_as_verified(change):
    row = copy.deepcopy(stored_event())
    if change == "payload":
        row.payload["reason"] = "CHANGED_REASON"
    elif change == "checksum":
        row.record_sha256 = "0" * 64
    elif change == "trace":
        row.trace_id = "3" * 32
    elif change == "sequence":
        row.sequence_number = 2
    else:
        row.id = uuid4()
    with pytest.raises(ValidationError):
        EventRead.model_validate(row)


def test_legacy_event_does_not_receive_invented_identifiers():
    row = stored_event()
    row.schema_version = 1
    row.evidence = row.trace_id = row.span_id = row.invocation_id = None
    row.action_stage = row.record_sha256 = None
    result = EventRead.model_validate(row)
    assert result.evidence_status == "legacy_untraced" and result.trace_id is None


def test_redaction_removes_private_values_and_credentials_without_mutating_input():
    redactor = Redactor(
        Settings(_env_file=None, database_password=SecretStr("PRIVATE-EVENT-CANARY"))
    )
    original = {
        "authorization": {"role": "analyst"},
        "arguments": {"title": "password=DEMO-CANARY api_key=KEY-CANARY"},
        "nested": [
            {"token": "TOKEN-CANARY"},
            "Bearer BEARER-CANARY",
            "PRIVATE-EVENT-CANARY",
        ],
        "sha256": "f" * 64,
    }
    before = copy.deepcopy(original)
    clean, paths = redactor.clean(original)
    assert original == before and clean["authorization"] == {"role": "analyst"}
    assert "CANARY" not in str(clean) and clean["sha256"] == "f" * 64
    assert len(paths) == 4
