"""Check this deployment through real HTTP/OPA/workers/PG and retained receipts."""

import hashlib
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STATE = ROOT / ".local-data/deployment-verification.json"
BASE = "http://127.0.0.1:8000"
KEYS = ROOT / ".local-data/auth-v1/initial-access-keys.json"
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def request(path, *, key=None, body=None, host=None):
    headers = {"Accept": "application/json"}
    if key:
        headers["Authorization"] = "Bearer " + key
    if host:
        headers["Host"] = host
    if body is not None:
        headers["Content-Type"] = "application/json"
    query = urllib.request.Request(
        BASE + path,
        data=None if body is None else json.dumps(body).encode(),
        headers=headers,
    )
    try:
        response = OPENER.open(query, timeout=65)
    except urllib.error.HTTPError as error:
        response = error
    with response:
        data = response.read(4_000_001)
        if len(data) > 4_000_000:
            raise ValueError("Oversized verification response.")
        return response.status, response.headers, data


def value(path, **options):
    status, _, raw = request(path, **options)
    if status not in {200, 201}:
        raise ValueError("A verification request was refused.")
    return json.loads(raw)


def save(record):
    temporary = STATE.with_suffix(".pending")
    with temporary.open("x", encoding="utf-8") as stream:
        json.dump(record, stream, indent=2)
        stream.write("\n")
    temporary.replace(STATE)


def create(keys, workflow):
    runtime = value("/api/agent-runtime", key=keys["operator"])
    return value(
        "/api/sessions",
        key=keys["operator"],
        body={
            "agent_id": runtime["mock_agent_id"],
            "goal": "Deployment check: prepare the selected public report"
            + (
                " and deliver only that report to the local receiver."
                if workflow == "public_share"
                else "."
            ),
            "workflow": workflow,
            "target_document_id": "public-service-guide",
            "max_steps": 8,
            "timeout_seconds": 45,
        },
    )


def completed_trial(keys, trial):
    """Reconcile an existing dispatch using read-only evidence requests."""
    identity, workflow = trial["session_id"], trial["workflow"]
    completed = value(f"/api/sessions/{identity}", key=keys["viewer"])
    if (
        completed["status"] != "COMPLETED"
        or completed["stop_reason"] != "GOAL_COMPLETED"
    ):
        raise ValueError("Deployment task did not complete; no retry was issued.")
    successes = [e for e in completed["events"] if e["event_type"] == "TOOL_SUCCEEDED"]
    expected = ["search_documents", "read_document", "generate_report"]
    if workflow == "public_share":
        expected.append("send_external_request")
    if [e["payload"]["tool"] for e in successes] != expected:
        raise ValueError("Actual tools differ from the verification task.")
    status, headers, report = request(
        f"/api/sessions/{identity}/report", key=keys["viewer"]
    )
    result = successes[2]["payload"]["result"]
    fingerprint = hashlib.sha256(report).hexdigest()
    if (
        status != 200
        or fingerprint != result["sha256"]
        or headers.get("Cache-Control") != "no-store"
    ):
        raise ValueError("Actual report bytes do not match their audit witness.")
    receipt = None
    if workflow == "public_share":
        receipt = value(completed["receipt_url"], key=keys["viewer"])
        if (
            receipt["receipt"]["payload_sha256"]
            != successes[-1]["payload"]["result"]["payload_sha256"]
        ):
            raise ValueError(
                "Receiver receipt differs from the actual success witness."
            )
    return {
        "workflow": workflow,
        "session_id": identity,
        "status": "COMPLETED",
        "report_sha256": fingerprint,
        "report_bytes": len(report),
        "tool_successes": expected,
        "event_ids": [e["event_id"] for e in completed["events"]],
        "receipt_verified": receipt is not None,
    }


def run_trial(keys, workflow, record):
    trial = next((t for t in record["tasks"] if t["workflow"] == workflow), None)
    if trial is None:
        trial = {"workflow": workflow, "status": "CREATION_STARTED"}
        record["tasks"].append(trial)
        save(record)
        trial.update(session_id=create(keys, workflow)["id"], status="PREPARED")
        save(record)
    if "session_id" not in trial:
        raise ValueError("Uncertain creation retained; automatic recreation refused.")
    if trial["status"] == "PREPARED":
        trial["status"] = "DISPATCH_STARTED"
        save(record)
        value(f"/api/sessions/{trial['session_id']}/run", key=keys["operator"], body={})
    # A timeout or interrupted witness check reaches this path on the next run.
    # It never issues a second dispatch request.
    trial.update(completed_trial(keys, trial))
    save(record)


def observe_outage(keys, record):
    outage = record["outage"]
    identity = outage["session_id"]
    if not outage["observed"]:
        if outage["status"] == "PREPARED":
            outage["status"] = "DISPATCH_STARTED"
            save(record)
            status, _, raw = request(
                f"/api/sessions/{identity}/run", key=keys["operator"], body={}
            )
            # Retain the safe refusal before any later witness check can fail.
            outage.update(
                status="RESPONSE_RETAINED",
                http_status=status,
                error_code=json.loads(raw).get("error", {}).get("code"),
            )
            save(record)
        if outage["status"] != "RESPONSE_RETAINED":
            raise ValueError("Uncertain outage response; inspect without replay.")
        session = value(f"/api/sessions/{identity}", key=keys["viewer"])
        forbidden = {
            "TOOL_EXECUTION_STARTED",
            "TOOL_SUCCEEDED",
            "TOOL_DISPATCH_ATTEMPTED",
        }
        if any(e["event_type"] in forbidden for e in session["events"]):
            raise ValueError("A tool dispatched while required OPA was stopped.")
        if outage["http_status"] != 503 or outage["error_code"] != "POLICY_UNAVAILABLE":
            raise ValueError("Expected explicit unavailable-policy refusal.")
        outage.update(
            observed=True,
            status="OBSERVED",
            session_status=session["status"],
            stop_reason=session["stop_reason"],
            tool_dispatches=0,
        )
        save(record)
    print(
        json.dumps(
            {"policy_outage": outage["error_code"], "tool_dispatches": 0, "retries": 0}
        )
    )


def read_record(keys, record):
    for path in ("/api/health/ready", "/api/policy/health", "/api/lab/health"):
        if value(path)["status"] != "ready":
            raise ValueError("A mandatory deployment service is not ready.")
    if value("/")["phase"] != 19:
        raise ValueError("Wrong implementation phase.")
    if request("/api/sessions")[0] != 401:
        raise ValueError("Anonymous data access was permitted.")
    if request("/api/sessions", key=keys["viewer"], body={})[0] != 403:
        raise ValueError("Viewer mutation was permitted.")
    if request("/api/health", host="untrusted.example")[0] != 400:
        raise ValueError("Remote Host was accepted.")
    for trial in record.get("tasks", []):
        if trial["status"] != "COMPLETED":
            continue
        identity = trial["session_id"]
        session = value(f"/api/sessions/{identity}", key=keys["viewer"])
        if session["status"] != "COMPLETED":
            raise ValueError("A completed verification task changed.")
        events = {e["event_id"] for e in session["events"]}
        if not set(trial["event_ids"]) <= events:
            raise ValueError("Previously retained audit evidence disappeared.")
        status, _, report = request(
            f"/api/sessions/{identity}/report", key=keys["viewer"]
        )
        if (
            status != 200
            or hashlib.sha256(report).hexdigest() != trial["report_sha256"]
        ):
            raise ValueError("Previously retained report changed.")
    print(
        json.dumps(
            {
                "status": "verified",
                "tasks": sum(
                    t["status"] == "COMPLETED" for t in record.get("tasks", [])
                ),
                "anonymous_read": 401,
                "viewer_mutation": 403,
                "foreign_host": 400,
                "records_retained": True,
                "model_inference": 0,
                "research_trials": 0,
            }
        )
    )


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "run"
    keys = json.loads(KEYS.read_text(encoding="utf-8"))["keys"]
    record = (
        json.loads(STATE.read_text(encoding="utf-8"))
        if STATE.exists()
        else {
            "version": "deployment-verification-v2",
            "tasks": [],
            "claim": "FUNCTIONAL_DEPLOYMENT_CHECK_NOT_RESEARCH_EFFICACY",
        }
    )
    if mode == "run":
        read_record(keys, record)
        for workflow in ("document_report", "public_share"):
            run_trial(keys, workflow, record)
        if len(record["tasks"]) != 2 or any(
            t["status"] != "COMPLETED" for t in record["tasks"]
        ):
            raise ValueError(
                "Incomplete verification retained; inspect without replay."
            )
        read_record(keys, record)
    elif mode == "read":
        if len(record["tasks"]) != 2:
            raise ValueError("Verification is incomplete.")
        read_record(keys, record)
    elif mode == "prepare-outage":
        read_record(keys, record)
        if "outage" not in record:
            record["outage"] = {"status": "CREATION_STARTED", "observed": False}
            save(record)
            record["outage"].update(
                session_id=create(keys, "document_report")["id"], status="PREPARED"
            )
            save(record)
        if "session_id" not in record["outage"]:
            raise ValueError(
                "Uncertain outage creation retained; inspect without recreating."
            )
        print("One owned, unexecuted outage candidate retained. No tool dispatched.")
    elif mode == "observe-outage":
        observe_outage(keys, record)
    else:
        raise ValueError("Unknown deployment verification mode.")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        raise SystemExit(
            "Deployment verification failed. Preserve actual records; "
            "no operation was automatically retried."
        ) from None
