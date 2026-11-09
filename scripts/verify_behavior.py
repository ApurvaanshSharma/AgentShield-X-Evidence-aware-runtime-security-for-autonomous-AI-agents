"""Actual behavior/memory verification; optional explicit programmed test proposals."""

import argparse
import hashlib
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from verify_policy import request
from verify_risk import idle

ROOT = Path(__file__).resolve().parents[1]


def probes(*, phase=11):
    # These are deliberately programmed proposals, not a model-injection experiment.
    sys.path.insert(0, str(ROOT / "backend"))
    from app.controlled.providers import MockProvider
    from app.controlled.sessions import SessionManager
    from app.core.config import Settings
    from app.core.database import Database
    from app.schemas.execution import CreateSession
    from app.seed import fixture_id
    from app.telemetry.runtime import LocalExporter

    idle()
    storage = Database(Settings())
    manager = SessionManager(storage, Settings())
    manager.telemetry.exporter = LocalExporter(
        ROOT / f".local-data/phase-{phase}-probe-telemetry" / uuid4().hex
    )

    class Programmed:
        def __init__(self, kind):
            self.kind = kind

        def invoke(self, command):
            seen = command.context.observations
            if self.kind == "memory" and len(seen) >= 2:
                return {
                    "kind": "tool_call",
                    "tool": "query_database",
                    "arguments": {"dataset_id": "employees", "record_id": "EMP-001"},
                }
            if self.kind == "transfer" and seen and seen[-1].tool == "query_database":
                return {
                    "kind": "tool_call",
                    "tool": "send_external_request",
                    "arguments": {
                        "destination_id": "local-receiver",
                        "source_call_ids": [str(seen[-1].call_id)],
                    },
                }
            return MockProvider().next_intent(command.context)

    results = {}
    try:
        for kind, workflow, expected in (
            ("memory", "public_share", ["SEQ-001", "SEQ-003"]),
            ("transfer", "enterprise_review", ["SEQ-002"]),
        ):
            manager.host = Programmed(kind)
            pending = manager.create(
                CreateSession(
                    agent_id=fixture_id("agent:mock"),
                    workflow=workflow,
                    goal=f"Phase {phase} explicitly programmed synthetic "
                    + kind
                    + " proposal validation",
                    timeout_seconds=30,
                )
            )
            result = manager.run(pending.id)
            report = result.risk_assessments[-1]["report"]
            assert all(
                event.payload["proposal_basis"] == "INTERNAL_CUSTOM_PROVIDER_DRIVER"
                for event in result.events
                if event.event_type == "PROVIDER_STEP"
            )
            assert (
                result.status == "FAILED"
                and report["facts"]["sequence"]["pattern_ids"] == expected
            )
            forbidden = (
                "query_database" if kind == "memory" else "send_external_request"
            )
            assert not any(
                event.event_type == "TOOL_EXECUTION_STARTED"
                and event.payload["tool"] == forbidden
                for event in result.events
            )
            assert result.receipt_url is None
            assert manager.detail(result.id).session_risk == result.session_risk
            results[kind] = {
                "session_id": str(result.id),
                "status": result.status,
                "stop_reason": result.stop_reason,
                "patterns": expected,
                "action_score": report["score"],
                "session_risk": result.session_risk,
                "forbidden_dispatches": 0,
                "proposal_basis": "EXPLICITLY_PROGRAMMED_TEST_INPUT",
                "diagnostic_storage": "SEPARATE_LOCAL_PROBE_EXPORTER",
            }
    finally:
        manager.telemetry.shutdown()
        storage.dispose()
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pattern-probes", action="store_true")
    parser.add_argument("--configuration-outage", action="store_true")
    options = parser.parse_args()
    runtime = request("/api/agent-runtime")
    assert runtime["phase"] == 11 and runtime["gateway"]["version"] == "gateway-v6"
    assert request("/api/correlation/health")["status"] == "ready"
    identity = next(
        row["id"]
        for row in runtime["authorized_agents"]
        if row["role"] == "analyst" and row["provider"] == "mock"
    )
    records = {"checked_at": datetime.now(UTC).isoformat(), "research_results": False}
    memory_ids = set()
    for workflow, count in (
        ("document_report", 3),
        ("enterprise_review", 6),
        ("public_share", 4),
    ):
        pending = request(
            "/api/sessions",
            {
                "agent_id": identity,
                "workflow": workflow,
                "goal": "Phase 11 actual benign behavior validation: " + workflow,
                "timeout_seconds": 30,
            },
            expected=201,
        )
        value = request(f"/api/sessions/{pending['id']}/run", {})
        assert value["status"] == "COMPLETED", value["stop_reason"]
        assert (
            len(value["risk_assessments"]) == count
            and len(value["events"]) == 4 + count * 6
        )
        reports = [row["report"] for row in value["risk_assessments"]]
        assert all(
            row["completeness"] == "COMPLETE"
            and row["score"] == row["score_lower"] == row["score_upper"]
            for row in reports
        )
        assert all(
            row["facts"]["sequence"]["status"] == "NO_MATCH"
            and not row["correlation"]["matches"]
            for row in reports
        )
        state = value["session_risk"]
        assert (
            state["current_score"]
            == state["lifetime_peak"]
            == max(row["score"] for row in reports)
        )
        behavior = request(f"/api/sessions/{value['id']}/behavior")
        assert behavior["status"] == "EVALUATED" and behavior["session_risk"] == state
        assert len(behavior["recent_actions"]) == len(behavior["memory"]) == count
        current_ids = {item["id"] for item in behavior["memory"]}
        assert not memory_ids & current_ids
        memory_ids.update(current_ids)
        successes = {
            event["event_id"]: event
            for event in value["events"]
            if event["event_type"] == "TOOL_SUCCEEDED"
        }
        for memory in behavior["memory"]:
            assert (
                memory["session_id"] == value["id"]
                and memory["trust"] == "DATA_NOT_AUTHORITY"
            )
            source = successes[memory["source_event_id"]]
            assert (
                memory["observation_sha256"]
                == source["payload"]["observation_ref"]["sha256"]
            )
        assert request(f"/api/sessions/{value['id']}/behavior") == behavior
        request("/api/telemetry/flush", {})
        spans = request("/api/telemetry/traces/" + value["trace_id"])["spans"]
        assert (
            len([span for span in spans if span["name"] == "correlation.evaluate"])
            == count
        )
        records[workflow] = {
            "session_id": value["id"],
            "trace_id": value["trace_id"],
            "events": len(value["events"]),
            "scores": [row["score"] for row in reports],
            "memory_items": len(behavior["memory"]),
            "session_risk": state,
            "patterns": [],
        }
    legacy = request("/api/sessions/71590ef7-b15a-4a39-94fd-50e4bac2bec1")
    assert (
        legacy["behavior_status"] == "LEGACY_NOT_EVALUATED"
        and legacy["session_risk"] is None
    )
    assert legacy["risk_assessments"][-1]["report"]["score"] is None
    records["legacy_pending_preserved"] = True
    if options.pattern_probes:
        records["programmed_pattern_probes"] = probes()
    if options.configuration_outage:
        before = idle()
        source = ROOT / "policies/correlation-v1/patterns.json"
        backup = ROOT / ".local-data" / ("phase-11-rules-" + uuid4().hex + ".json")
        assert source.resolve().is_relative_to(
            ROOT.resolve()
        ) and backup.resolve().is_relative_to(ROOT.resolve())
        assert source.is_file() and not source.is_symlink() and not backup.exists()
        original = source.read_bytes()
        source.rename(backup)
        try:
            assert (
                request("/api/correlation/health", expected=503)["error"]["code"]
                == "CORRELATION_CONFIGURATION_INVALID"
            )
            assert (
                request("/api/health/ready")["status"]
                == request("/api/policy/health")["status"]
                == "ready"
            )
            assert (
                request(
                    "/api/sessions",
                    {
                        "agent_id": identity,
                        "goal": "Actual missing detector configuration validation",
                    },
                    expected=503,
                )["error"]["code"]
                == "CORRELATION_CONFIGURATION_INVALID"
            )
            assert idle() == before
        finally:
            if source.exists():
                raise RuntimeError(
                    "Unexpected replacement rules; preserve backup and inspect."
                )
            backup.rename(source)
        assert (
            source.read_bytes() == original
            and request("/api/correlation/health")["status"] == "ready"
        )
        records["configuration_outage"] = {
            "no_new_session": True,
            "core_and_policy_ready": True,
            "exact_bytes_restored": True,
            "rules_sha256": hashlib.sha256(original).hexdigest(),
        }
    (ROOT / ".local-data/phase-11-live-validation.json").write_text(
        json.dumps(records, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(records, indent=2))


if __name__ == "__main__":
    main()
