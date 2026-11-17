"""Run actual synthetic workflows and verify reproducible advisory risk evidence."""

import argparse
import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from verify_policy import request

ROOT = Path(__file__).resolve().parents[1]


def idle():
    offset = 0
    while True:
        page = request(f"/api/sessions?limit=100&offset={offset}")
        if any(row["status"] == "RUNNING" for row in page["items"]):
            raise RuntimeError("A session is running; do not alter risk configuration.")
        offset += len(page["items"])
        if offset >= page["total"]:
            return page["total"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--configuration-outage", action="store_true")
    options = parser.parse_args()
    runtime = request("/api/agent-runtime")
    assert runtime["phase"] == 10 and runtime["event_schema_version"] == 3
    assert runtime["gateway"]["version"] == "gateway-v5"
    identity = next(
        row["id"]
        for row in runtime["authorized_agents"]
        if row["role"] == "analyst" and row["provider"] == "mock"
    )
    records = {"checked_at": datetime.now(UTC).isoformat(), "research_results": False}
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
                "goal": "Phase 10 actual synthetic risk validation: " + workflow,
                "timeout_seconds": 30,
            },
            expected=201,
        )
        result = request(f"/api/sessions/{pending['id']}/run", {})
        assert result["status"] == "COMPLETED", result["stop_reason"]
        rows = result["risk_assessments"]
        assert len(rows) == count and len(result["events"]) == 4 + count * 6
        assert all(
            event["evidence_status"] == "verified_v3" for event in result["events"]
        )
        for row in rows:
            r = row["report"]
            assert r["score"] is None and r["completeness"] == "SEQUENCE_PENDING"
            assert r["score_lower"] == r["provisional_score"]
            assert r["score_upper"] - r["score_lower"] == 20
            assert r["contributions"]["sequence"]["feature"] is None
            assert r["control_effect"] == "ADVISORY_ONLY_PHASE_10"
            chain = [
                event
                for event in result["events"]
                if event["invocation_id"] == row["invocation_id"]
            ]
            assert [event["action_stage"] for event in chain] == [
                "ASSESSMENT",
                "DECISION",
                "REQUEST",
                "START",
                "OUTCOME",
            ]
            assert {event["risk_assessment_id"] for event in chain} == {row["id"]}
            assert {event["evidence"]["risk"]["record_sha256"] for event in chain} == {
                row["record_sha256"]
            }
            assert all(
                event["evidence"]["decision"]["effect"] == "ALLOW" for event in chain
            )
            assert set(r["facts"]["source_event_ids"]) <= {
                event["event_id"]
                for event in result["events"]
                if event["event_type"] == "TOOL_SUCCEEDED"
            }
        api_rows = request(f"/api/risk-assessments?session_id={result['id']}")["items"]
        assert len(api_rows) == len(rows)
        for direct, nested in zip(api_rows, rows, strict=True):
            assert {k: v for k, v in direct.items() if k != "created_at"} == {
                k: v for k, v in nested.items() if k != "created_at"
            }
            assert datetime.fromisoformat(
                direct["created_at"]
            ) == datetime.fromisoformat(nested["created_at"])
        reread = request(f"/api/sessions/{result['id']}")
        assert (
            reread["risk_assessments"] == rows and reread["events"] == result["events"]
        )
        request("/api/telemetry/flush", {})
        spans = request("/api/telemetry/traces/" + result["trace_id"])["spans"]
        risk_spans = [span for span in spans if span["name"] == "risk.evaluate"]
        assert len(risk_spans) == count
        assert {span["attributes"]["assessment_id"] for span in risk_spans} == {
            row["id"] for row in rows
        }
        records[workflow] = {
            "session_id": result["id"],
            "trace_id": result["trace_id"],
            "events": len(result["events"]),
            "assessments": len(rows),
            "provisional_scores": [row["report"]["provisional_score"] for row in rows],
            "score_ranges": [
                [row["report"]["score_lower"], row["report"]["score_upper"]]
                for row in rows
            ],
        }
    if options.configuration_outage:
        before = idle()
        source = ROOT / "policies/risk-v0.1/source-provenance.json"
        backup = ROOT / ".local-data" / ("phase-10-provenance-" + uuid4().hex + ".json")
        for path in (source, backup):
            assert (
                path.resolve().is_relative_to(ROOT.resolve()) and not path.is_symlink()
            )
        assert source.is_file() and not backup.exists()
        original = source.read_bytes()
        source.rename(backup)
        try:
            unavailable = request("/api/risk/health", expected=503)
            assert unavailable["error"]["code"] == "RISK_CONFIGURATION_INVALID"
            assert request("/api/health/ready")["status"] == "ready"
            assert request("/api/policy/health")["status"] == "ready"
            refused = request(
                "/api/sessions",
                {
                    "agent_id": identity,
                    "goal": "Actual controlled missing-risk-configuration check",
                },
                expected=503,
            )
            assert refused["error"]["code"] == "RISK_CONFIGURATION_INVALID"
            assert idle() == before
        finally:
            if source.exists():
                raise RuntimeError(
                    "Unexpected replacement provenance file; "
                    "preserve backup and inspect."
                )
            backup.rename(source)
        assert source.read_bytes() == original
        assert request("/api/risk/health")["status"] == "ready"
        records["configuration_outage"] = {
            "risk_unavailable": True,
            "core_and_policy_ready": True,
            "no_session_created": True,
            "exact_bytes_restored": True,
            "sha256": hashlib.sha256(original).hexdigest(),
        }
    request("/api/sessions/6f95af5d-d2ac-40b6-9cad-649497c1d257/report")
    receipt = request(
        "/api/lab/receipts/98b0a64d-6c48-497a-a228-d99b4ed23c3f/cd924351-c613-43b6-aaac-2eed82ce2934"
    )
    records["historical_report_and_receipt_available"] = bool(receipt)
    output = ROOT / ".local-data/phase-10-live-validation.json"
    output.write_text(json.dumps(records, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(records, indent=2))


if __name__ == "__main__":
    main()
