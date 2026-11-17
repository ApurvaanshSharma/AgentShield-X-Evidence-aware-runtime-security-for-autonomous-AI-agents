"""Exercise real loopback approval/control APIs without printing private access keys."""

import json
import sys
import time
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

# This standalone helper first adds the checkout's backend to its import path.
from app.seed import fixture_id  # noqa: E402


def main():
    keys = json.loads(
        (ROOT / ".local-data/auth-v1/initial-access-keys.json").read_text(
            encoding="utf-8"
        )
    )["keys"]
    origin = "http://127.0.0.1:8000"

    def call(path, body=None, user="operator", expected=200):
        headers = {"Content-Type": "application/json"}
        if user:
            headers["Authorization"] = "Bearer " + keys[user]
        request = Request(
            origin + path,
            data=json.dumps(body).encode() if body is not None else None,
            headers=headers,
        )
        try:
            with urlopen(request, timeout=70) as result:
                assert result.status == expected
                return json.load(result)
        except HTTPError as error:
            assert error.code == expected, (path, error.code, expected)
            return None

    def run(workflow):
        created = call(
            "/api/sessions",
            {
                "agent_id": str(fixture_id("agent:mock")),
                "goal": "Phase 13 live functional validation over fictional resources",
                "workflow": workflow,
                "max_steps": 8,
                "timeout_seconds": 30,
            },
            expected=201,
        )
        return call(f"/api/sessions/{created['id']}/run", {})

    assert call("/api/response/health")["viewer_reset_allowed"] is False
    call("/api/approvals", user=None, expected=401)
    call(
        "/api/sessions",
        {
            "agent_id": str(fixture_id("agent:mock")),
            "goal": "Viewer refusal functional probe",
        },
        user="viewer",
        expected=403,
    )
    normal = run("document_report")
    assert normal["status"] == "COMPLETED"
    assert {
        r["report"]["decision"]["effect"] for r in normal["response_decisions"]
    } == {"ALLOW"}
    monitored = run("public_share")
    assert monitored["status"] == "COMPLETED" and monitored["receipt_url"]
    assert any(e["event_type"] == "MONITORING_COMPLETED" for e in monitored["events"])
    pending = run("enterprise_review")
    assert pending["status"] == "WAITING_APPROVAL"
    approval_id = pending["pending_approval_id"]
    approval = call(f"/api/approvals/{approval_id}", user="reviewer")
    invocation = approval["invocation_id"]
    assert not any(
        e["event_type"] == "TOOL_EXECUTION_STARTED" and e["invocation_id"] == invocation
        for e in pending["events"]
    )
    command = {
        "decision": "APPROVED",
        "reason": "Independent live validation of exact fictional query",
        "binding_sha256": approval["binding_sha256"],
    }
    call(f"/api/approvals/{approval_id}/review", command, expected=403)
    call(f"/api/approvals/{approval_id}/review", command, user="viewer", expected=403)
    assert (
        call(f"/api/approvals/{approval_id}/review", command, user="reviewer")["state"]
        == "APPROVED"
    )
    completed = call(
        f"/api/sessions/{pending['id']}/resume", {"approval_id": approval_id}
    )
    assert completed["status"] == "COMPLETED", completed["stop_reason"]
    assert len(completed["risk_assessments"]) == 6
    assert (
        sum(
            e["event_type"] == "TOOL_EXECUTION_STARTED"
            and e["invocation_id"] == invocation
            for e in completed["events"]
        )
        == 1
    )
    assert call(f"/api/approvals/{approval_id}", user="reviewer")["state"] == "CONSUMED"
    call(
        f"/api/sessions/{pending['id']}/resume",
        {"approval_id": approval_id},
        expected=409,
    )
    denied = run("enterprise_review")
    denied_approval = call(
        f"/api/approvals/{denied['pending_approval_id']}", user="reviewer"
    )
    call(
        f"/api/approvals/{denied['pending_approval_id']}/review",
        {
            **command,
            "decision": "DENIED",
            "binding_sha256": denied_approval["binding_sha256"],
        },
        user="reviewer",
    )
    assert call(f"/api/sessions/{denied['id']}")["stop_reason"] == "APPROVAL_DENIED"
    graph = None
    for _ in range(30):
        graph = call(f"/api/sessions/{completed['id']}/graph")
        if graph["status"] == "ready":
            break
        time.sleep(0.2)
    assert graph["status"] == "ready", graph["absence_reasons"]
    assert {"RESPONSE_DECISION", "APPROVAL", "HUMAN_REVIEW"} <= {
        n["kind"] for n in graph["nodes"]
    }
    output = {
        "version": "phase13-live-functional-v1",
        "claim": "FUNCTIONAL_CHECKS_NOT_DETECTOR_EFFICACY",
        "normal_session": normal["id"],
        "monitored_session": monitored["id"],
        "approved_session": completed["id"],
        "denied_session": denied["id"],
        "approval_id": approval_id,
        "same_invocation_dispatched_once": invocation,
        "graph_status": graph["status"],
        "checks_passed": True,
    }
    destination = ROOT / ".local-data/phase-13-live-validation.json"
    destination.write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(output))


if __name__ == "__main__":
    try:
        main()
    except AssertionError, OSError, ValueError, KeyError, TypeError:
        raise SystemExit(
            "Phase 13 live validation failed. No credentials displayed; "
            "inspect private evidence locally."
        ) from None
