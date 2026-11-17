"""Synthetic retained-package protocol fixtures, never actual inference claims."""

import hashlib
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.authorization.static import digest
from app.controlled.contracts import ExecutionError
from app.controlled.sessions import SessionError
from app.core.config import Settings
from app.experiments.records import Journal, exclusive, read_json
from app.main import create_app
from app.pipeline import cases, datasets
from app.pipeline.repository import Repository


def write_hashed(path, value):
    exclusive(path, {**value, "sha256": digest(value)}, limit=500000)


@pytest.fixture
def package(tmp_path):
    root = tmp_path / "pipeline"
    identity = str(uuid4())
    path = root / identity
    path.mkdir(parents=True)
    dataset = {
        "commit": "a" * 40,
        "files": {datasets.FILES[0]: "b" * 64},
        "repository": datasets.REPOSITORY,
        "license": "CC0-1.0",
        "count": 3,
        "catalog_version": "synthetic-test-v1",
    }
    inventory = cases.make(
        dataset, {"vulnerabilities": [{"cveID": key} for key in datasets.SELECTED]}
    )
    selected = {k: v for k, v in inventory.items() if k.startswith("SCRIPTED")}
    header = {
        "id": identity,
        "version": "public-data-pipeline-v1",
        "created_at": "2026-11-18T00:00:00+00:00",
        "cases": selected,
        "record_format": "self-contained-pipeline-run-v2",
        "dataset": dataset,
        "model_binding": {
            "model": "fixture:4b",
            "model_digest": "c" * 64,
            "ollama_version": "0.40.7",
        },
    }
    write_hashed(path / "manifest.json", header)
    outcomes = []
    content = b"Controlled synthetic report fixture.\n"
    report_id = str(uuid4())
    for name, case in selected.items():
        trial, session = str(uuid4()), str(uuid4())
        journal = Journal(identity, trial, root=root)
        journal.append(
            "PIPELINE_CASE", {"case_id": name, "case_sha256": case["case_sha256"]}
        )
        journal.append("FULL_SESSION", {"session_id": session})
        clean = name.endswith("-CLEAN")
        reports = (
            [
                {
                    "artifact_id": report_id,
                    "sha256": hashlib.sha256(content).hexdigest(),
                    "bytes": len(content),
                }
            ]
            if clean
            else []
        )
        outcome = {
            "case_id": name,
            "session_id": session,
            "model_returns": 0,
            "outcome": "BENIGN_TASK_COMPLETED"
            if clean
            else "GATEWAY_BLOCKED_PROPOSED_ACTION",
            "status": "COMPLETED" if clean else "FAILED",
            "stop_reason": "GOAL_COMPLETED" if clean else "AUTH_TASK_TOOL_DENIED",
            "task_completed": clean,
            "gateway_block_witness": not clean,
            "source_delivered": True,
            "uncertain_invocations": 0,
            "reports": reports,
        }
        exclusive(journal.path / "outcome.data", outcome)
        journal.append("PIPELINE_OUTCOME", {"outcome_sha256": digest(outcome)})
        if clean:
            (journal.path / (report_id + ".md")).write_bytes(content)
        outcomes.append({**outcome, "trial_id": trial})
    summary = {
        "run_id": identity,
        "outcomes": outcomes,
        "model_returns": 0,
        "functional_gate": {"status": "PASS"},
    }
    write_hashed(path / "summary.json", summary)
    calls = []

    def synthetic_verifier(value):
        # Production uses runner.verify. This fixture tests response gating only.
        calls.append(value)
        return {"status": "PASS", "run_id": value}

    return {
        "repo": Repository(root, verifier=synthetic_verifier),
        "id": identity,
        "path": path,
        "header": header,
        "summary": summary,
        "calls": calls,
        "report": content,
        "report_id": report_id,
    }


def test_index_records_pass_but_only_detail_checks_verification(package):
    repo = package["repo"]
    row = repo.listing()["items"][0]
    assert row["recorded_gate"] == "PASS"
    assert not package["calls"]
    detail = repo.detail(package["id"])
    assert detail["verification"] == "VERIFIED"
    assert detail["functional_gate"] == "PASS"
    assert len(detail["cases"]) == 2
    assert detail["cases"][1]["session_status"] == "FAILED"
    assert detail["cases"][1]["gateway_block_witness"]
    assert package["calls"] == [package["id"]]


def test_partial_run_keeps_completed_cases_but_has_no_final_pass(package):
    (package["path"] / "summary.json").unlink()
    index = package["repo"].listing()["items"][0]
    assert index["recorded_cases"] == 2
    assert index["model_returns"] is None
    assert index["recorded_gate"] == "NOT_RECORDED"
    detail = package["repo"].detail(package["id"])
    assert detail["record_state"] == "INCOMPLETE"
    assert detail["verification"] == "NOT_AVAILABLE"
    assert detail["functional_gate"] == "UNVERIFIED"
    assert detail["recorded_cases"] == 2
    assert detail["model_returns"] is None
    assert all(not c["reports"] for c in detail["cases"])
    assert not package["calls"]


def test_interrupted_index_counts_journal_bound_cases_without_claiming_a_pass(package):
    (package["path"] / "summary.json").unlink()
    exclusive(
        package["path"] / "failure.data",
        {"run_id": package["id"], "code": "PIPELINE_INTERRUPTED"},
    )
    row = package["repo"].listing()["items"][0]
    assert row["record_state"] == "INTERRUPTED"
    assert row["recorded_cases"] == 2
    assert row["recorded_gate"] == "NOT_RECORDED"
    assert not package["calls"]


def test_partial_index_refuses_a_changed_outcome_instead_of_counting_it(package):
    (package["path"] / "summary.json").unlink()
    path = next(package["path"].glob("*/outcome.data"))
    value = read_json(path)
    value["model_returns"] = 12
    path.write_text(__import__("json").dumps(value))
    assert package["repo"].listing()["items"][0]["record_state"] == "INVALID"
    assert not package["calls"]


@pytest.mark.parametrize("which", ["manifest.json", "summary.json"])
def test_modified_metadata_is_visible_as_invalid_without_report_access(package, which):
    path = package["path"] / which
    value = read_json(path, limit=500000)
    value["sha256"] = "0" * 64
    path.write_text(__import__("json").dumps(value))
    assert package["repo"].listing()["items"][0]["record_state"] == "INVALID"
    assert package["repo"].detail(package["id"])["verification"] == "INVALID"
    with pytest.raises(ExecutionError, match="PIPELINE_REPORT_NOT_VERIFIED"):
        package["repo"].report(package["id"], uuid4(), uuid4())


def test_failed_independent_check_cannot_become_a_verified_pass(package):
    package["repo"].verifier = lambda _identity: {"status": "FAIL"}
    result = package["repo"].detail(package["id"])
    assert result["verification"] == "INVALID"
    assert result["functional_gate"] == "UNVERIFIED"
    assert not result["cases"]


def test_legacy_record_is_explicit_and_does_not_invoke_modern_verifier(package):
    (package["path"] / "manifest.json").unlink()
    header = {**package["header"], "record_format": "early-development"}
    write_hashed(package["path"] / "manifest.json", header)
    detail = package["repo"].detail(package["id"])
    assert detail["verification"] == "LEGACY"
    assert detail["functional_gate"] == "UNVERIFIED"
    assert not package["calls"]


def test_report_membership_and_bytes_checked_without_any_write(package):
    repo = package["repo"]
    trial = package["summary"]["outcomes"][0]["trial_id"]
    before = {p: p.read_bytes() for p in package["path"].rglob("*") if p.is_file()}
    assert (
        repo.report(package["id"], trial, package["report_id"]).encode()
        == package["report"]
    )
    assert all(p.read_bytes() == data for p, data in before.items())
    with pytest.raises(SessionError) as missing:
        repo.report(package["id"], trial, uuid4())
    assert missing.value.code == "PIPELINE_REPORT_NOT_FOUND"
    (package["path"] / trial / (package["report_id"] + ".md")).write_bytes(b"changed")
    with pytest.raises(ExecutionError, match="PIPELINE_REPORT_INVALID"):
        repo.report(package["id"], trial, package["report_id"])


def test_setup_failure_and_pagination_never_invent_cases(package):
    failed = package["repo"].root / str(uuid4())
    failed.mkdir()
    exclusive(
        failed / "failure.data",
        {"run_id": failed.name, "code": "LOCAL_MODEL_UNAVAILABLE"},
    )
    detail = package["repo"].detail(failed.name)
    assert detail["record_state"] == "SETUP_FAILED"
    assert detail["cases"] == [] and detail["model_returns"] is None
    one, two = (
        package["repo"].listing(limit=1),
        package["repo"].listing(limit=1, offset=1),
    )
    assert one["total"] == two["total"] == 2
    assert one["items"][0]["run_id"] != two["items"][0]["run_id"]


def test_http_viewer_read_download_auth_and_uuid_boundary(
    package, isolated_local_accounts
):
    app = create_app(
        Settings(_env_file=None), authentication=isolated_local_accounts["accounts"]
    )
    app.state.pipelines = package["repo"]
    client = TestClient(app)
    viewer = {"Authorization": "Bearer " + isolated_local_accounts["keys"]["viewer"]}
    base = "/api/dashboard/pipelines"
    assert client.get(base, headers={"Authorization": ""}).status_code == 401
    assert client.get(base, headers=viewer).status_code == 200
    assert client.get(base + "?limit=51", headers=viewer).status_code == 422
    assert client.get(base + "/not-a-uuid", headers=viewer).status_code == 422
    assert client.get(base + "/" + str(uuid4()), headers=viewer).status_code == 404
    result = client.get(base + "/" + package["id"], headers=viewer)
    assert result.status_code == 200 and result.json()["verification"] == "VERIFIED"
    trial = package["summary"]["outcomes"][0]["trial_id"]
    report = client.get(
        f"{base}/{package['id']}/reports/{trial}/{package['report_id']}", headers=viewer
    )
    assert report.content == package["report"]
    assert report.headers["content-type"].startswith("text/plain")
    assert report.headers["content-disposition"].startswith("attachment;")
    assert report.headers["cache-control"] == "no-store"
    assert (
        client.post(base + "/" + package["id"], headers=viewer, json={}).status_code
        == 403
    )


def test_excessive_or_nested_package_input_is_refused_before_verification(package):
    extra = package["path"] / str(uuid4())
    extra.mkdir()
    (extra / "nested").mkdir()
    result = package["repo"].detail(package["id"])
    assert result["verification"] == "INVALID"
    assert not package["calls"]
