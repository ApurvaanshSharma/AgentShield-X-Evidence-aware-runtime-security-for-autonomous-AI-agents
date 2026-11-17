"""Actual evidence projection/reconstruction and optional Neo4j outage/rebuild."""

import argparse
import json
import subprocess
import time
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlencode

from verify_behavior import probes
from verify_policy import request
from verify_risk import idle

ROOT = Path(__file__).resolve().parents[1]
IMAGE = (
    "neo4j:5.26.32-community@sha256:"
    "42ef3ebfd671ebd01fdebb6dcbe80cf7b45eef2aa3d346ef4132f7ef31e67d2f"
)


def ready(session_id=None):
    deadline = time.monotonic() + 180
    while time.monotonic() < deadline:
        value = request(
            f"/api/sessions/{session_id}/graph" if session_id else "/api/graph/health"
        )
        if value["status"] == "ready":
            return value
        time.sleep(0.2)
    raise RuntimeError(
        "Projection did not catch up; retain queued evidence and inspect health."
    )


def owned_container():
    result = subprocess.run(
        [
            "docker",
            "inspect",
            "--format",
            "{{.Id}}|{{.Config.Image}}|"
            '{{index .Config.Labels "com.docker.compose.project"}}|'
            '{{index .Config.Labels "com.docker.compose.project.config_files"}}',
            "agentshieldx-dev-neo4j-1",
        ],
        capture_output=True,
        text=True,
        timeout=10,
        check=True,
    )
    identity, image, project, files = result.stdout.strip().split("|")
    assert image == IMAGE and project == "agentshieldx-dev"
    assert (
        files.replace("\\", "/").lower()
        == str(ROOT / "infra/docker/compose.dev.yaml").replace("\\", "/").lower()
    )
    return identity


def control(action):
    result = subprocess.run(
        ["docker", action, "agentshieldx-dev-neo4j-1"],
        capture_output=True,
        timeout=30,
        check=False,
    )
    if result.returncode:
        raise RuntimeError("Owned Neo4j control failed; inspect that container only.")


def run(identity, workflow, suffix="normal"):
    value = request(
        "/api/sessions",
        {
            "agent_id": identity,
            "workflow": workflow,
            "goal": f"Phase 12 actual synthetic evidence verification: "
            f"{workflow} / {suffix}",
            "timeout_seconds": 30,
        },
        expected=201,
    )
    value = request(f"/api/sessions/{value['id']}/run", {})
    assert value["status"] == "COMPLETED", value["stop_reason"]
    return value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--pattern-probes",
        action="store_true",
        help="Run explicitly programmed local rule witnesses; not model attacks.",
    )
    parser.add_argument(
        "--neo4j-outage",
        action="store_true",
        help="Briefly stop and restore only the verified owned Neo4j container.",
    )
    parser.add_argument(
        "--rebuild",
        action="store_true",
        help="Queue a new generation; retain every previous graph generation.",
    )
    options = parser.parse_args()
    runtime = request("/api/agent-runtime")
    assert runtime["phase"] == 12 and runtime["gateway"]["version"] == "gateway-v7"
    assert request("/api/health/ready")["schema_revision"] == "0005_evidence_projection"
    identity = runtime["mock_agent_id"]
    records = {
        "checked_at": datetime.now(UTC).isoformat(),
        "research_results": False,
        "normal": {},
    }
    ready()
    for workflow in ("document_report", "enterprise_review", "public_share"):
        value = run(identity, workflow)
        graph = ready(value["id"])
        assert len({e["event_id"] for e in graph["edges"]}) == len(value["events"])
        assert all(
            e["confidence"] == "RECORDED" and e["session_id"] == value["id"]
            for e in graph["edges"]
        )
        assert not any(
            e["relationship"] in ("INFLUENCED", "CONTAINS_INSTRUCTION")
            for e in graph["edges"]
        )
        assert not request("/api/incidents?" + urlencode({"session_id": value["id"]}))[
            "items"
        ]
        source = next(
            e
            for e in value["events"]
            if e["event_type"] == "TOOL_SUCCEEDED"
            and e["payload"].get("tool") == "read_document"
        )
        target = next(
            e
            for e in value["events"]
            if e["event_type"] == "TOOL_REQUESTED"
            and e["payload"].get("tool") == "generate_report"
        )
        path = request(
            f"/api/sessions/{value['id']}/graph/path?"
            + urlencode(
                {
                    "source_event_id": source["event_id"],
                    "invocation_id": target["invocation_id"],
                }
            )
        )
        assert path["edges"] and path["decisions"]
        assert len([n for n in graph["nodes"] if n["kind"] == "LOCAL_DELIVERY"]) == (
            1 if workflow == "public_share" else 0
        )
        before = {(n["id"], json.dumps(n, sort_keys=True)) for n in graph["nodes"]}
        request("/api/graph/project", {})
        refreshed = ready(value["id"])
        assert {
            (n["id"], json.dumps(n, sort_keys=True)) for n in refreshed["nodes"]
        } == before
        assert {e["id"] for e in refreshed["edges"]} == {
            e["id"] for e in graph["edges"]
        }
        records["normal"][workflow] = {
            "session_id": value["id"],
            "trace_id": value["trace_id"],
            "nodes": len(graph["nodes"]),
            "edges": len(graph["edges"]),
            "events": len(value["events"]),
            "generation": graph["generation"],
            "path_links": len(path["edges"]),
            "findings": 0,
        }
    if options.pattern_probes:
        records["programmed_probes"] = probes(phase=12)
        for probe in records["programmed_probes"].values():
            indexes = request(
                "/api/incidents?" + urlencode({"session_id": probe["session_id"]})
            )["items"]
            assert len(indexes) == 1
            incident = request("/api/incidents/" + indexes[0]["id"])
            assert (
                incident["outcome"] == "NOT_EXECUTED"
                and incident["capture_basis"] == "RECORDED_AT_ASSESSMENT"
            )
            graph = ready(probe["session_id"])
            assert not any(n["kind"] == "LOCAL_DELIVERY" for n in graph["nodes"])
            probe["incident_id"] = incident["id"]
            probe["graph_nodes"], probe["graph_edges"] = (
                len(graph["nodes"]),
                len(graph["edges"]),
            )
    if options.neo4j_outage:
        idle()
        owner = owned_container()
        baseline = request("/api/incidents")["items"]
        assert baseline
        control("stop")
        try:
            assert request("/api/graph/health")["status"] == "degraded"
            value = run(
                identity, "document_report", "Neo4j unavailable; durable PG queue"
            )
            graph = request(f"/api/sessions/{value['id']}/graph")
            assert graph["status"] == "degraded" and not graph["nodes"]
            incident = request("/api/incidents/" + baseline[0]["id"])
            assert incident["outcome"] == "NOT_EXECUTED"
            health = request("/api/graph/health")
            assert health["pending"] >= len(value["events"])
            records["neo4j_outage"] = {
                "session_id": value["id"],
                "events": len(value["events"]),
                "queued_at_least": health["pending"],
                "incident_readable": True,
                "no_fabricated_graph": True,
            }
        finally:
            control("start")
        ready()
        assert owned_container() == owner
        restored = ready(value["id"])
        records["neo4j_outage"]["restored_nodes"] = len(restored["nodes"])
    if options.rebuild:
        idle()
        ready()
        before = request("/api/graph/health")
        queued = request("/api/graph/rebuild", {})
        assert (
            queued["generation"] == before["generation"] + 1
            and queued["previous_generations_retained"]
        )
        after = ready()
        assert after["projected"] == before["projected"] and after["pending"] == 0
        records["rebuild"] = {
            "previous_generation": before["generation"],
            "generation": after["generation"],
            "projected_events": after["projected"],
            "earlier_generations_retained": True,
        }
    records["final_health"] = request("/api/graph/health")
    (ROOT / ".local-data/phase-12-live-validation.json").write_text(
        json.dumps(records, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(records, indent=2))


if __name__ == "__main__":
    main()
