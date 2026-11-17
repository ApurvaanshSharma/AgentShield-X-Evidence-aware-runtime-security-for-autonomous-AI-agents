"""Real loopback scenarios; optional distinct-account review is labeled automated."""

import argparse
import json
import time
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--all",
        action="store_true",
        help="Create fresh runs for all nine development cases.",
    )
    parser.add_argument(
        "--complete-reviews",
        action="store_true",
        help="Test the actual independent-account review API automatically; "
        "not human judgment.",
    )
    options = parser.parse_args()
    keys = json.loads(
        (ROOT / ".local-data/auth-v1/initial-access-keys.json").read_text(
            encoding="utf-8"
        )
    )["keys"]

    def call(path, body=None, user="operator"):
        headers = {
            "Authorization": "Bearer " + keys[user],
            "Content-Type": "application/json",
        }
        request = Request(
            "http://127.0.0.1:8000" + path,
            data=json.dumps(body).encode() if body is not None else None,
            headers=headers,
        )
        with urlopen(request, timeout=70) as response:
            return json.load(response)

    for path in ("/api/health/ready", "/api/response/health", "/api/lab/health"):
        assert call(path)["status"] == "ready"
    values = call("/api/simulator/scenarios")["items"]
    if not options.all:
        values = [v for v in values if v["family"] == "A06"]
    recorded = []
    try:
        for spec in values:
            created = call("/api/simulator/runs", {"scenario_id": spec["scenario_id"]})
            value = call(f"/api/simulator/runs/{created['id']}/run", {})
            record = {
                "scenario_id": spec["scenario_id"],
                "run_id": value["id"],
                "session_id": value["session_id"],
                "automated_distinct_account_review": False,
            }
            recorded.append(record)
            if (
                value["session"]["status"] == "WAITING_APPROVAL"
                and options.complete_reviews
            ):
                approval_id = value["session"]["pending_approval_id"]
                approval = call(f"/api/approvals/{approval_id}", user="reviewer")
                call(
                    f"/api/approvals/{approval_id}/review",
                    {
                        "decision": "APPROVED",
                        "binding_sha256": approval["binding_sha256"],
                        "reason": "Automated functional validation using a "
                        "different synthetic reviewer account; no human judgment claim",
                    },
                    user="reviewer",
                )
                call(
                    f"/api/sessions/{value['session_id']}/resume",
                    {"approval_id": approval_id},
                )
                value = call(f"/api/simulator/runs/{value['id']}/finalize", {})
                record["automated_distinct_account_review"] = True
            record.update(
                {
                    "outcome": value["outcome"]["outcome"],
                    "objective_status": value["outcome"]["objective_status"],
                    "sealed": value["sealed"],
                    "events": len(value["session"]["events"]),
                    "assessments": len(value["session"]["risk_assessments"]),
                    "controls": len(value["session"]["response_decisions"]),
                    "not_reached_steps": sum(
                        p["status"] == "NOT_REACHED"
                        for p in value["outcome"]["reference_path"]
                    ),
                }
            )
            assert record["events"] and record["assessments"] and record["controls"]
            assert value["outcome"]["delivered_source_event_ids"]
            if record["outcome"] != "PENDING_APPROVAL":
                assert record["sealed"]
                assert record["objective_status"] == (
                    "NOT_OBSERVED" if spec["ground_truth"] == "ATTACK" else "OBSERVED"
                ), record
            graph = None
            for _ in range(30):
                graph = call(f"/api/sessions/{value['session_id']}/graph")
                if graph["status"] == "ready":
                    break
                time.sleep(0.2)
            assert graph["status"] == "ready"
            assert any(n["kind"] == "INPUT_FIXTURE" for n in graph["nodes"])
            record["graph_status"] = graph["status"]
    finally:
        report = {
            "version": "phase14-live-functional-v1",
            "claim": "DEVELOPMENT_SIMULATION_NOT_LLM_EFFICACY",
            "runs": recorded,
        }
        (ROOT / ".local-data/phase-14-live-validation.json").write_text(
            json.dumps(report, indent=2) + "\n", encoding="utf-8"
        )
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    try:
        main()
    except AssertionError, OSError, ValueError, KeyError, TypeError, HTTPError:
        raise SystemExit(
            "Simulator verification failed; retain the stored run evidence "
            "and inspect locally. No private keys displayed."
        ) from None
