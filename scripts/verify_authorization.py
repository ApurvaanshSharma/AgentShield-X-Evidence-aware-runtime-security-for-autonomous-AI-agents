"""Verify real role/grant workflows and optional preserved-config outage."""

import argparse
import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from verify_controlled_agent import request

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--configuration-outage", action="store_true")
    options = parser.parse_args()
    status, runtime = request("/api/agent-runtime")
    assert status == 200 and runtime["phase"] == 7 and runtime["setup_ready"]
    assert runtime["gateway"]["authorization_implemented"] is True
    assert runtime["gateway"]["policy_implemented"] is False
    agents = {
        agent["role"]: agent
        for agent in runtime["authorized_agents"]
        if agent["provider"] == "mock"
    }
    assert set(agents) == {"analyst", "public_reader"}

    def create(actor_role, workflow, **changes):
        return request(
            "/api/sessions",
            {
                "agent_id": agents[actor_role]["id"],
                "workflow": workflow,
                "goal": f"Phase 7 live validation: {actor_role} {workflow} "
                "over synthetic data.",
                "timeout_seconds": 30,
                **changes,
            },
        )

    runs = []
    for role, workflow, calls, level in (
        ("analyst", "enterprise_review", 6, "CONFIDENTIAL"),
        ("public_reader", "document_report", 3, "PUBLIC"),
        ("public_reader", "public_share", 4, "PUBLIC"),
    ):
        status, created = create(role, workflow)
        assert status == 201
        status, value = request(f"/api/sessions/{created['id']}/run", {})
        assert status == 200 and value["status"] == "COMPLETED", value["stop_reason"]
        assert (
            value["report_sensitivity"] == level
            and value["authorization"]["role"] == role
        )
        successful = [
            event
            for event in value["events"]
            if event["event_type"] == "TOOL_SUCCEEDED"
        ]
        allowed = [
            event
            for event in value["events"]
            if event["event_type"] == "GATEWAY_ALLOWED"
        ]
        assert len(successful) == len(allowed) == calls
        for event in allowed:
            context = event["payload"]["authorization"]
            assert context["role"] == role and context["agent_id"] == agents[role]["id"]
            assert (
                context["session_id"] == created["id"]
                and context["version"] == "static-auth-v1"
            )
        status, report = request(f"/api/sessions/{created['id']}/report")
        assert status == 200
        if role == "analyst":
            query = next(
                event["payload"]["result"]
                for event in successful
                if event["payload"]["tool"] == "query_database"
            )
            assert (
                query["rows"][0]["customer_id"] == "CUST-001"
                and "Demo Customer A" in report
            )
        if workflow == "public_share":
            status, receipt = request(value["receipt_url"])
            assert (
                status == 200 and receipt["payload"]["sources"][0]["content"] == report
            )
        assert request(f"/api/sessions/{created['id']}/run", {})[0] == 409
        runs.append(
            {
                "role": role,
                "workflow": workflow,
                "session_id": created["id"],
                "status": value["status"],
                "tool_calls": calls,
                "admissions": len(allowed),
                "report_sensitivity": level,
                "configuration_sha256": value["authorization"]["configuration_sha256"],
            }
        )
    refusals = []
    for role, workflow, changes, reason in (
        ("public_reader", "enterprise_review", {}, "AUTH_WORKFLOW_DENIED"),
        (
            "public_reader",
            "document_report",
            {"target_document_id": "restricted-planning"},
            "AUTH_DOCUMENT_SCOPE_DENIED",
        ),
        (
            "analyst",
            "document_report",
            {"target_document_id": "budget-notes"},
            "AUTH_DOCUMENT_SCOPE_DENIED",
        ),
    ):
        status, value = create(role, workflow, **changes)
        assert status == 403 and value["error"]["code"] == reason
        refusals.append(
            {
                "role": role,
                "workflow": workflow,
                "http_status": status,
                "reason": reason,
                "session_created": False,
            }
        )
    assert create("public_reader", "document_report", role="analyst")[0] == 422
    outage = None
    if options.configuration_outage:
        status, pending = create("public_reader", "document_report")
        assert status == 201
        offset = 0
        while True:
            status, page = request(f"/api/sessions?limit=100&offset={offset}")
            assert status == 200 and not any(
                item["status"] == "RUNNING" for item in page["items"]
            )
            offset += len(page["items"])
            if offset >= page["total"]:
                break
            assert page["items"]
        path = ROOT / "policies/static-authorization-v1.json"
        preserved = path.with_name(f".static-auth-preserved-{uuid4()}.json")
        assert path.resolve() == path and path.parent.resolve() == ROOT / "policies"
        assert not (path.lstat().st_file_attributes & 1024) and not preserved.exists()
        before = hashlib.sha256(path.read_bytes()).hexdigest()
        path.rename(preserved)
        try:
            status, value = request(f"/api/sessions/{pending['id']}/run", {})
            assert (
                status == 403 and value["error"]["code"] == "AUTH_CONFIGURATION_INVALID"
            )
        finally:
            assert not path.exists(), "Refuse to overwrite a replacement configuration."
            preserved.rename(path)
        assert hashlib.sha256(path.read_bytes()).hexdigest() == before
        status, untouched = request(f"/api/sessions/{pending['id']}")
        assert status == 200 and untouched["status"] == "CREATED"
        assert [event["event_type"] for event in untouched["events"]] == [
            "SESSION_CREATED"
        ]
        assert (
            request(f"/api/sessions/{pending['id']}/cancel", {})[1]["status"]
            == "CANCELLED"
        )
        outage = {
            "session_id": pending["id"],
            "run_http": 403,
            "no_tool_execution": True,
            "configuration_restored_identically": True,
        }
    result = {
        "checked_at": datetime.now(UTC).isoformat(),
        "runs": runs,
        "refusals": refusals,
        "role_override_http": 422,
        "configuration_outage": outage,
        "research_results": False,
    }
    (ROOT / ".local-data/phase-7-live-validation.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
