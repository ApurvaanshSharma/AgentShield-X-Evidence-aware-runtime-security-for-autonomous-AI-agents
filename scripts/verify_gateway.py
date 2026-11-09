"""Verify real Phase 6 mediation; optional outage touches only project Postgres."""

import argparse
import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

from verify_controlled_agent import request
from verify_database_lifecycle import compose

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database-outage", action="store_true")
    options = parser.parse_args()
    status, runtime = request("/api/agent-runtime")
    assert status == 200 and runtime["phase"] in {6, 7} and runtime["setup_ready"]
    assert runtime["gateway"] == {
        "version": "gateway-v2" if runtime["phase"] == 7 else "gateway-v1",
        "mandatory": True,
        "authorization_implemented": runtime["phase"] == 7,
        "policy_implemented": False,
    }

    def create(workflow):
        status, value = request(
            "/api/sessions",
            {
                "agent_id": runtime["mock_agent_id"],
                "workflow": workflow,
                "goal": f"Phase 6 live gateway validation: {workflow} "
                "over synthetic resources.",
                "timeout_seconds": 30,
            },
        )
        assert status == 201
        return value["id"]

    outcomes, covered = [], set()
    for workflow, count in (
        ("document_report", 3),
        ("enterprise_review", 6),
        ("public_share", 4),
    ):
        identity = create(workflow)
        status, value = request(f"/api/sessions/{identity}/run", {})
        assert status == 200 and value["status"] == "COMPLETED", value["stop_reason"]
        calls = [e for e in value["events"] if e["event_type"] == "TOOL_SUCCEEDED"]
        assert len(calls) == count
        decisions = set()
        for call in calls:
            chain = [
                e
                for e in value["events"]
                if e["payload"].get("call_id") == call["payload"]["call_id"]
            ]
            assert [e["event_type"] for e in chain] == [
                "GATEWAY_ALLOWED",
                "TOOL_REQUESTED",
                "TOOL_SUCCEEDED",
            ]
            assert len({e["payload"]["decision_id"] for e in chain}) == 1
            assert len({e["payload"]["request_sha256"] for e in chain}) == 1
            decisions.add(chain[0]["payload"]["decision_id"])
            covered.add(call["payload"]["tool"])
        assert len(decisions) == count
        assert "gateway_proof" not in json.dumps(value)
        status, report = request(f"/api/sessions/{identity}/report")
        assert status == 200
        if workflow == "public_share":
            status, receipt = request(value["receipt_url"])
            assert (
                status == 200 and receipt["payload"]["sources"][0]["content"] == report
            )
        assert request(f"/api/sessions/{identity}/run", {})[0] == 409
        outcomes.append(
            {
                "workflow": workflow,
                "session_id": identity,
                "status": value["status"],
                "actual_tool_calls": len(calls),
                "gateway_admissions": len(decisions),
                "report_sensitivity": value["report_sensitivity"],
                "report_sha256": hashlib.sha256(report.encode()).hexdigest(),
            }
        )
    assert covered == {
        "search_documents",
        "read_document",
        "generate_report",
        "query_database",
        "read_file",
        "call_internal_api",
        "send_external_request",
    }
    for path in ("/api/tools/invoke", "/api/gateway/execute", "/api/lab/execute"):
        assert request(path, {})[0] == 404
    assert (
        request(
            "/api/sessions",
            {
                "agent_id": runtime["mock_agent_id"],
                "goal": "Phase 6 invalid mode validation",
                "mode": "unprotected",
            },
        )[0]
        == 422
    )
    outage = None
    if options.database_outage:
        pending = create("document_report")
        try:
            compose("stop", "postgres")
            assert request("/api/health")[0] == 200
            assert request(f"/api/sessions/{pending}/run", {})[0] == 503
        finally:
            compose("up", "-d", "--wait", "postgres")
        status, untouched = request(f"/api/sessions/{pending}")
        assert status == 200 and untouched["status"] == "CREATED"
        assert [e["event_type"] for e in untouched["events"]] == ["SESSION_CREATED"]
        assert (
            request(f"/api/sessions/{pending}/cancel", {})[1]["status"] == "CANCELLED"
        )
        outage = {"session_id": pending, "run_http": 503, "no_tool_execution": True}
    result = {
        "checked_at": datetime.now(UTC).isoformat(),
        "workflows": outcomes,
        "covered_tools": sorted(covered),
        "database_outage": outage,
        "direct_endpoints_http": 404,
        "client_mode_http": 422,
        "repeat_run_http": 409,
        "research_results": False,
    }
    (ROOT / ".local-data/phase-6-live-validation.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
