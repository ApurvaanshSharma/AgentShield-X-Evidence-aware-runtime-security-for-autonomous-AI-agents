"""Verify real correlated audit/SDK traces; optional preserved local export outage."""

import argparse
import hashlib
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from verify_policy import request

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--telemetry-outage",
        action="store_true",
        help="Preserve trace storage, block exports, then restore exact bytes.",
    )
    options = parser.parse_args()
    runtime = request("/api/agent-runtime")
    assert runtime["phase"] == 9 and runtime["event_schema_version"] == 2
    assert runtime["gateway"]["version"] == "gateway-v4"
    identity = next(
        a["id"]
        for a in runtime["authorized_agents"]
        if a["role"] == "analyst" and a["provider"] == "mock"
    )
    results = {"checked_at": datetime.now(UTC).isoformat(), "research_results": False}

    def run(workflow, *, exported=True):
        created = request(
            "/api/sessions",
            {
                "agent_id": identity,
                "workflow": workflow,
                "goal": "Phase 9 actual synthetic event/trace validation: " + workflow,
                "timeout_seconds": 30,
            },
            expected=201,
        )
        value = request(f"/api/sessions/{created['id']}/run", {})
        assert value["status"] == "COMPLETED", value["stop_reason"]
        trace_id = value["trace_id"]
        assert trace_id == created["trace_id"] and len(trace_id) == 32
        events = value["events"]
        assert all(
            e["schema_version"] == 2
            and e["trace_id"] == trace_id
            and e["evidence_status"] == "verified_v2"
            for e in events
        )
        assert [e["sequence_number"] for e in events] == list(range(1, len(events) + 1))
        assert len({e["event_id"] for e in events}) == len(events)
        calls = {e["invocation_id"] for e in events if e["invocation_id"]}
        assert (
            len(calls)
            == {"document_report": 3, "enterprise_review": 6, "public_share": 4}[
                workflow
            ]
        )
        for call in calls:
            chain = [e for e in events if e["invocation_id"] == call]
            assert [e["action_stage"] for e in chain] == [
                "DECISION",
                "REQUEST",
                "START",
                "OUTCOME",
            ]
            assert all(e["evidence"]["decision"]["effect"] == "ALLOW" for e in chain)
        page = request(
            f"/api/events?session_id={value['id']}&trace_id={trace_id}&limit=100"
        )
        assert [e["event_id"] for e in page["items"]] == [e["event_id"] for e in events]
        assert page["total"] == len(events)
        for event in events:
            for source in event["evidence"]["sources"]:
                assert source["event_id"] in {
                    e["event_id"]
                    for e in events
                    if e["event_type"] == "TOOL_SUCCEEDED"
                    and e["invocation_id"] == source["invocation_id"]
                }
        request("/api/telemetry/flush", {})
        traces = request("/api/telemetry/traces/" + trace_id)
        assert traces["authoritative"] is False
        if exported:
            assert {e["span_id"] for e in events} <= {
                s["span_id"] for s in traces["spans"]
            }
            prepared = {
                item["attributes"]["event_id"]
                for span in traces["spans"]
                for item in span["events"]
                if item["name"] == "audit.prepared"
            }
            assert {e["event_id"] for e in events} <= prepared
        request(f"/api/sessions/{value['id']}/run", {}, expected=409)
        return {
            "session_id": value["id"],
            "trace_id": trace_id,
            "status": value["status"],
            "events": len(events),
            "tool_calls": len(calls),
            "report_sensitivity": value["report_sensitivity"],
            "exported_spans": traces.get("total"),
        }

    results["runs"] = {
        workflow: run(workflow)
        for workflow in ("document_report", "enterprise_review", "public_share")
    }
    request("/api/telemetry/traces/" + "0" * 32, expected=422)
    request("/api/events?trace_id=invalid", expected=422)
    empty = request("/api/telemetry/traces/" + "e" * 32)
    assert empty["total"] == 0 and empty["absence_reason"]
    if options.telemetry_outage:
        offset = 0
        while True:
            page = request(f"/api/sessions?limit=100&offset={offset}")
            assert all(row["status"] != "RUNNING" for row in page["items"])
            offset += len(page["items"])
            if offset >= page["total"]:
                break
            assert page["items"]
        request("/api/telemetry/flush", {})
        sys.path.insert(0, str(ROOT / "backend"))
        from app.controlled.storage import reject_links

        directory = ROOT / ".local-data/telemetry/v1"
        preserved = directory.with_name("v1-preserved-" + uuid4().hex)
        assert (
            directory.resolve() == directory
            and preserved.parent.resolve() == directory.parent
        )
        reject_links(directory, ROOT)
        assert directory.is_dir() and not preserved.exists()
        before = hashlib.sha256((directory / "spans.jsonl").read_bytes()).hexdigest()
        baseline = request("/api/telemetry/health")
        directory.rename(preserved)
        marker = "agentshieldx-phase9-export-outage-" + uuid4().hex
        try:
            with directory.open("x", encoding="utf-8") as stream:
                stream.write(marker)
            lost = run("document_report", exported=False)
            request("/api/telemetry/flush", {})
            health = request("/api/telemetry/health")
            assert (
                health["status"] == "degraded" and health["failed"] > baseline["failed"]
            )
            assert health["dropped"] > baseline["dropped"]
            assert (
                request("/api/health/ready")["schema_revision"]
                == "0003_correlated_events"
            )
            assert request("/api/policy/health")["status"] == "ready"
        finally:
            assert (
                directory.is_file() and directory.read_text(encoding="utf-8") == marker
            )
            # Only our verified unique marker, never a directory/user file.
            directory.unlink()
            preserved.rename(directory)
        assert (
            hashlib.sha256((directory / "spans.jsonl").read_bytes()).hexdigest()
            == before
        )
        gap = request("/api/telemetry/traces/" + lost["trace_id"])
        assert gap["total"] == 0 and gap["absence_reason"]
        recovered = run("document_report")
        assert request("/api/telemetry/health")["status"] == "ready"
        results["outage"] = {
            "audit_completed_despite_export_failure": lost,
            "outage_health": health,
            "trace_bytes_restored": True,
            "explicit_new_run_after_restore": recovered,
        }
    results["telemetry_health"] = request("/api/telemetry/health")
    destination = ROOT / ".local-data/phase-9-live-validation.json"
    destination.parent.mkdir(exist_ok=True)
    destination.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
