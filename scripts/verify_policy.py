"""Real synthetic workflows; optional outage stops/restores only project OPA."""

import argparse
import json
import subprocess
import time
from datetime import UTC, datetime
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]


def request(path, body=None, *, expected=200, opa=False, method=None):
    origin = "http://127.0.0.1:8182" if opa else "http://127.0.0.1:8000"
    command = Request(
        origin + path,
        data=None if body is None else json.dumps(body).encode(),
        headers={"Content-Type": "application/json"},
        method=method,
    )
    try:
        with urlopen(command, timeout=75) as response:
            status, raw = response.status, response.read()
    except HTTPError as error:
        status, raw = error.code, error.read()
    assert status == expected, f"Unexpected HTTP {status} for {path}."
    try:
        return json.loads(raw)
    except ValueError:
        return raw.decode("utf-8")


def compose(action):
    result = subprocess.run(
        [
            "docker",
            "compose",
            "--env-file",
            str(ROOT / ".env"),
            "-f",
            str(ROOT / "infra/docker/compose.dev.yaml"),
            "-p",
            "agentshieldx-dev",
            action,
            "opa",
        ],
        cwd=ROOT,
        check=False,
        capture_output=True,
        timeout=30,
    )
    if result.returncode:
        raise RuntimeError("Project OPA control failed; inspect its service status.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--opa-outage",
        action="store_true",
        help="Briefly stop/restore only agentshieldx-dev's OPA.",
    )
    options = parser.parse_args()
    runtime = request("/api/agent-runtime")
    assert runtime["phase"] == 8 and runtime["setup_ready"]
    assert runtime["gateway"]["policy_implemented"] is True
    identities = {
        a["role"]: a["id"]
        for a in runtime["authorized_agents"]
        if a["provider"] == "mock"
    }
    results = {"checked_at": datetime.now(UTC).isoformat(), "research_results": False}
    for workflow, role, calls, level in [
        ("document_report", "public_reader", 3, "PUBLIC"),
        ("enterprise_review", "analyst", 6, "CONFIDENTIAL"),
        ("public_share", "public_reader", 4, "PUBLIC"),
    ]:
        created = request(
            "/api/sessions",
            {
                "agent_id": identities[role],
                "workflow": workflow,
                "goal": "Phase 8 functional verification over synthetic resources: "
                + workflow,
                "timeout_seconds": 30,
            },
            expected=201,
        )
        path = "/api/sessions/" + created["id"]
        done = request(path + "/run", {})
        assert done["status"] == "COMPLETED", done["stop_reason"]
        assert done["report_sensitivity"] == level
        admissions = [e for e in done["events"] if e["event_type"] == "GATEWAY_ALLOWED"]
        assert len(admissions) == calls
        for event in admissions:
            decision = event["payload"]["policy_decision"]
            assert decision["effect"] == "ALLOW"
            assert decision["policy_version"] == "opa-auth-v1"
            assert len(decision["source_sha256"]) == len(decision["data_sha256"]) == 64
            assert event["payload"]["authorization"]["role"] == role
        report = request(path + "/report")
        assert report
        if workflow == "public_share":
            receipt = request(done["receipt_url"])
            assert receipt["payload"]["sources"][0]["content"] == report
        request(path + "/run", {}, expected=409)
        results[workflow] = {
            "session_id": created["id"],
            "status": done["status"],
            "role": role,
            "admissions": calls,
            "sensitivity": level,
        }
    request(
        "/api/sessions",
        {
            "agent_id": identities["public_reader"],
            "goal": "Synthetic forbidden enterprise selection",
            "workflow": "enterprise_review",
        },
        expected=403,
    )
    request(
        "/api/sessions",
        {
            "agent_id": identities["public_reader"],
            "goal": "Synthetic role override",
            "role": "analyst",
        },
        expected=422,
    )
    for method, path in [
        ("PUT", "/v1/data/authorization"),
        ("PUT", "/v1/policies/phase8-probe"),
        ("POST", "/v1/query"),
        ("GET", "/v1/data/system/authz/allow"),
    ]:
        request(
            path, None if method == "GET" else {}, expected=401, opa=True, method=method
        )
    results["opa_administrative_refusals"] = {"requests": 4, "http_status": 401}
    if options.opa_outage:
        offset = 0
        while True:
            page = request(f"/api/sessions?limit=100&offset={offset}")
            assert all(row["status"] != "RUNNING" for row in page["items"])
            offset += len(page["items"])
            if offset >= page["total"]:
                break
            assert page["items"]
        pending = request(
            "/api/sessions",
            {
                "agent_id": identities["public_reader"],
                "timeout_seconds": 30,
                "goal": "Phase 8 actual OPA outage; "
                "zero steps before explicit recovery run",
            },
            expected=201,
        )
        path = "/api/sessions/" + pending["id"]
        try:
            compose("stop")
            request("/api/policy/health", expected=503)
            request("/api/health")
            request("/api/health/ready")
            request(path + "/run", {}, expected=503)
            stopped = request(path)
            assert stopped["status"] == "CREATED" and stopped["steps_used"] == 0
            assert [e["event_type"] for e in stopped["events"]] == ["SESSION_CREATED"]
            request(
                "/api/sessions",
                {
                    "agent_id": identities["public_reader"],
                    "goal": "OPA offline creation must fail",
                },
                expected=503,
            )
            results["outage"] = {
                "session_id": pending["id"],
                "http_status": 503,
                "steps_while_offline": 0,
                "tool_requests_while_offline": 0,
            }
        finally:
            compose("start")
        for _ in range(30):
            try:
                request("/api/policy/health")
                break
            except OSError, AssertionError:
                time.sleep(0.2)
        else:
            raise RuntimeError("OPA did not recover; inspect the project service.")
        done = request(path + "/run", {})
        assert done["status"] == "COMPLETED"
        results["outage"]["explicit_run_after_restore"] = done["status"]
    results["policy_health"] = request("/api/policy/health")
    destination = ROOT / ".local-data/phase-8-live-validation.json"
    destination.parent.mkdir(exist_ok=True)
    destination.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
