"""Run actual Phase 4 HTTP workflows, replay denial, and optional DB outage checks."""

import argparse
import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from verify_database_lifecycle import compose

ROOT = Path(__file__).resolve().parents[1]
ORIGIN = "http://127.0.0.1:8000"


def request(path, body=None):
    payload = json.dumps(body).encode("utf-8") if body is not None else None
    command = Request(
        ORIGIN + path,
        data=payload,
        headers={"Content-Type": "application/json"} if payload else {},
    )
    try:
        with urlopen(command, timeout=75) as response:
            data = response.read()
            return response.status, (
                json.loads(data)
                if "application/json" in response.headers.get("Content-Type", "")
                else data.decode("utf-8")
            )
    except HTTPError as error:
        return error.code, json.load(error)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--database-outage",
        action="store_true",
        help="Briefly stop/restart only this project's PostgreSQL service.",
    )
    options = parser.parse_args()
    status, runtime = request("/api/agent-runtime")
    assert status == 200 and runtime["setup_ready"], (
        "Run Phase 4 migration/bootstrap first."
    )

    def create(goal, max_steps=8):
        status, value = request(
            "/api/sessions",
            {
                "agent_id": runtime["mock_agent_id"],
                "goal": goal,
                "max_steps": max_steps,
            },
        )
        assert status == 201
        return value["id"]

    identity = create(
        "Phase 4 live validation: read the synthetic quarterly brief "
        "and generate a report."
    )
    status, completed = request(f"/api/sessions/{identity}/run", {})
    assert status == 200 and completed["status"] == "COMPLETED"
    calls = [
        event
        for event in completed["events"]
        if event["event_type"] == "TOOL_SUCCEEDED"
    ]
    assert [event["payload"]["tool"] for event in calls] == [
        "search_documents",
        "read_document",
        "generate_report",
    ]
    status, report = request(f"/api/sessions/{identity}/report")
    assert status == 200 and calls[1]["payload"]["result"]["content"] in report
    digest = hashlib.sha256(report.encode()).hexdigest()
    assert digest == calls[2]["payload"]["result"]["sha256"]
    assert request(f"/api/sessions/{identity}/run", {})[0] == 409
    assert len(request(f"/api/sessions/{identity}")[1]["events"]) == len(
        completed["events"]
    )
    exhausted_id = create(
        "Phase 4 live validation: exhaust a one-step budget.", max_steps=1
    )
    status, exhausted = request(f"/api/sessions/{exhausted_id}/run", {})
    assert status == 200 and exhausted["status"] == "FAILED"
    assert exhausted["stop_reason"] == "MAX_STEPS_EXCEEDED"
    outage = None
    if options.database_outage:
        pending = create(
            "Phase 4 outage validation: this unstarted session must execute no tools."
        )
        try:
            compose("stop", "postgres")
            assert request("/api/health")[0] == 200
            assert request(f"/api/sessions/{pending}/run", {})[0] == 503
        finally:
            compose("up", "-d", "--wait", "postgres")
        status, untouched = request(f"/api/sessions/{pending}")
        assert status == 200 and untouched["status"] == "CREATED"
        assert [event["event_type"] for event in untouched["events"]] == [
            "SESSION_CREATED"
        ]
        assert (
            request(f"/api/sessions/{pending}/cancel", {})[1]["status"] == "CANCELLED"
        )
        assert request(f"/api/sessions/{identity}/report")[1] == report
        outage = {
            "session_id": pending,
            "run_http": 503,
            "no_tool_execution": True,
            "previous_report_preserved": True,
        }
    result = {
        "checked_at": datetime.now(UTC).isoformat(),
        "completed_session": identity,
        "successful_tool_calls": 3,
        "report_sha256": digest,
        "repeat_run_http": 409,
        "budget_failure_session": exhausted_id,
        "budget_stop_reason": exhausted["stop_reason"],
        "database_outage": outage,
        "research_results": False,
    }
    output = ROOT / ".local-data/phase-4-live-validation.json"
    output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
