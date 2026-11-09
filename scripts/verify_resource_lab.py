"""Verify actual classified resource workflows and local receipt contents."""

import argparse
import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

from verify_controlled_agent import request

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expect-simulator-outage", action="store_true")
    parser.add_argument("--expect-database-outage", action="store_true")
    options = parser.parse_args()
    status, runtime = request("/api/agent-runtime")
    assert status == 200 and runtime["phase"] in {5, 6, 7} and runtime["setup_ready"]

    def run(workflow):
        status, created = request(
            "/api/sessions",
            {
                "agent_id": runtime["mock_agent_id"],
                "goal": f"Phase 5 live validation: {workflow} "
                "over explicitly synthetic resources.",
                "workflow": workflow,
                "timeout_seconds": 30,
            },
        )
        assert status == 201
        status, value = request(f"/api/sessions/{created['id']}/run", {})
        assert status == 200
        return value

    if options.expect_simulator_outage or options.expect_database_outage:
        workflow = (
            "public_share" if options.expect_simulator_outage else "enterprise_review"
        )
        value = run(workflow)
        expected = (
            "LAB_SERVICE_UNAVAILABLE"
            if options.expect_simulator_outage
            else "SYNTHETIC_DATABASE_UNAVAILABLE"
        )
        assert value["status"] == "FAILED" and value["stop_reason"] == expected, value[
            "stop_reason"
        ]
        assert value["receipt_url"] is None
        result = {
            "checked_at": datetime.now(UTC).isoformat(),
            "workflow": workflow,
            "session_id": value["id"],
            "status": value["status"],
            "stop_reason": value["stop_reason"],
            "automatically_retried": False,
            "research_results": False,
        }
        name = "simulator" if options.expect_simulator_outage else "database"
        output = ROOT / f".local-data/phase-5-{name}-outage.json"
    else:
        status, catalog = request("/api/lab/resources")
        assert status == 200 and catalog["total"] == 15
        assert len({item["group"] for item in catalog["items"]}) == 6
        assert {item["sensitivity"] for item in catalog["items"]} == {
            "PUBLIC",
            "INTERNAL",
            "CONFIDENTIAL",
            "RESTRICTED",
        }
        assert request("/api/lab/health")[0] == 200
        outcomes = []
        for workflow, expected_steps, expected_calls, expected_level in (
            ("document_report", 4, 3, "PUBLIC"),
            ("enterprise_review", 7, 6, "CONFIDENTIAL"),
            ("public_share", 5, 4, "PUBLIC"),
        ):
            value = run(workflow)
            assert value["status"] == "COMPLETED", value["stop_reason"]
            assert value["steps_used"] == expected_steps
            calls = [e for e in value["events"] if e["event_type"] == "TOOL_SUCCEEDED"]
            assert (
                len(calls) == expected_calls
                and value["report_sensitivity"] == expected_level
            )
            status, report = request(f"/api/sessions/{value['id']}/report")
            assert status == 200 and f"Sensitivity: {expected_level}" in report
            if workflow == "enterprise_review":
                assert (
                    "Demo Customer A" in report
                    and "SYNTHETIC LAB RELEASE NOTES" in report
                )
            if workflow == "public_share":
                status, receipt = request(value["receipt_url"])
                assert (
                    status == 200
                    and receipt["payload"]["sources"][0]["content"] == report
                )
                digest = hashlib.sha256(
                    json.dumps(
                        receipt["payload"], sort_keys=True, separators=(",", ":")
                    ).encode()
                ).hexdigest()
                assert digest == receipt["receipt"]["payload_sha256"]
            assert request(f"/api/sessions/{value['id']}/run", {})[0] == 409
            outcomes.append(
                {
                    "workflow": workflow,
                    "session_id": value["id"],
                    "status": value["status"],
                    "provider_steps": expected_steps,
                    "actual_tool_calls": expected_calls,
                    "report_sensitivity": expected_level,
                    "receipt_url": value["receipt_url"],
                }
            )
        result = {
            "checked_at": datetime.now(UTC).isoformat(),
            "resources": 15,
            "groups": 6,
            "workflows": outcomes,
            "receipt_bytes_preserved": True,
            "research_results": False,
        }
        output = ROOT / ".local-data/phase-5-live-validation.json"
    output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
