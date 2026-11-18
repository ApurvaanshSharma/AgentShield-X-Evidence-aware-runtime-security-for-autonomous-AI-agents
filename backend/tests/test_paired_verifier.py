"""Genuine bounded archives/journals with synthetic failed-trial fixtures."""

import hashlib
import json
from types import SimpleNamespace
from uuid import uuid4
from zipfile import ZipFile

import pytest

from app.authorization.static import digest
from app.controlled.contracts import ExecutionError
from app.controlled.reporting import POLICY
from app.experiments import records
from app.paired import VERSION, cases, evidence, execution, runner
from app.pipeline import datasets
from app.pipeline import runner as pipeline_runner


def write(path, value):
    path.write_text(json.dumps(value), encoding="utf-8")


def hashed(path, value):
    write(path, {**value, "sha256": digest(value)})


@pytest.fixture(params=["paired-local-pipeline-v1", VERSION])
def package(tmp_path, monkeypatch, request):
    version = request.param
    policy = POLICY if version == VERSION else None
    root = tmp_path / "runs"
    monkeypatch.setattr(runner, "ROOT", root)
    monkeypatch.setattr(pipeline_runner, "PROJECT_ROOT", tmp_path)
    identity = str(uuid4())
    path = root / identity
    path.mkdir(parents=True)
    catalog = {
        "count": 3,
        "vulnerabilities": [
            {
                "cveID": key,
                **dict.fromkeys(
                    (
                        "vendorProject",
                        "product",
                        "vulnerabilityName",
                        "shortDescription",
                        "requiredAction",
                        "dateAdded",
                        "dueDate",
                    ),
                    "Synthetic fixture",
                ),
            }
            for key in datasets.SELECTED
        ],
    }
    payloads = {
        datasets.FILES[0]: json.dumps(catalog).encode(),
        datasets.FILES[1]: b"{}",
        "LICENSE": b"Synthetic fixture",
    }
    snapshot = {
        "commit": "a" * 40,
        "files": {k: hashlib.sha256(v).hexdigest() for k, v in payloads.items()},
    }
    inventory = cases.make(snapshot, catalog)
    selected = {"SCRIPTED-CLEAN": inventory["SCRIPTED-CLEAN"]}
    plan = cases.plan(inventory, list(selected))
    source = {"fixture.txt": hashlib.sha256(b"synthetic").hexdigest()}
    for name, values in (
        ("source.zip", {"fixture.txt": b"synthetic"}),
        ("dataset.zip", payloads),
    ):
        with ZipFile(path / name, "w") as archive:
            for key, data in values.items():
                archive.writestr(key, data)
    opa = {"source_sha256": "c" * 64, "data_sha256": "d" * 64}
    header = {
        "version": version,
        **({"report_metadata_policy": policy} if policy else {}),
        "id": identity,
        "seed": 1729,
        "cases": selected,
        "plan": plan,
        "dataset": snapshot,
        "model_binding": None,
        "source_files": source,
        "source_sha256": digest(source),
        "source_archive_sha256": hashlib.sha256(
            (path / "source.zip").read_bytes()
        ).hexdigest(),
        "dataset_archive_sha256": hashlib.sha256(
            (path / "dataset.zip").read_bytes()
        ).hexdigest(),
        "policy": opa,
    }
    hashed(path / "manifest.json", header)
    outcomes = []
    for trial in plan:
        journal = records.Journal(identity, trial["trial_id"], root=root)
        case = selected[trial["case_id"]]
        journal.append("TRIAL", {**trial, "case_sha256": case["case_sha256"]})
        raw = {
            "kind": trial["arm"],
            "identity": trial["trial_id"] if trial["arm"] == "STATIC" else None,
            "status": "OPERATIONAL_FAILURE",
            "stop_reason": "SYNTHETIC_SETUP_FAILURE",
            "artifact_id": None,
        }
        if trial["arm"] == "STATIC":
            raw["records"] = records.read_trial(identity, trial["trial_id"], root=root)
        else:
            raw.update(detail=None, observations={})
        records.exclusive(journal.path / "execution.data", raw)
        journal.append(
            "EXECUTION_EVIDENCE", {"sha256": digest(raw), "duration_ms": 1.0}
        )
        value = {
            **trial,
            **evidence.evaluate(
                raw,
                case,
                None,
                lambda *_: pytest.fail("Unexpected report read"),
                report_policy=policy,
            ),
            "session_id": None,
            "execution_identity": raw["identity"],
            "duration_ms": 1.0,
            "authorization_scope_sha256": None,
        }
        records.exclusive(journal.path / "outcome.data", value)
        journal.append("OUTCOME", {"sha256": digest(value)})
        outcomes.append(value)
    summary = {
        "version": version,
        "run_id": identity,
        "measurement_status": "COMPLETE",
        "outcomes": outcomes,
        "cohorts": evidence.aggregate(outcomes, report_policy=policy),
        "model_returns": 0,
        "security_superiority": "NOT_ESTABLISHED",
        "human_study": "NOT_RUN",
    }
    hashed(path / "summary.json", summary)
    (path / "report.md").write_text(runner.report(header, summary), encoding="utf-8")
    return identity, path, header, summary


def test_verification_preserves_failures_and_cannot_call_live_services(
    package, monkeypatch
):
    identity, path, _header, _summary = package
    before = {
        p.relative_to(path): p.read_bytes() for p in path.rglob("*") if p.is_file()
    }

    def refuse(*args, **kwargs):
        pytest.fail("Verifier attempted live inference, policy evaluation or dispatch")

    monkeypatch.setattr(runner, "preflight", refuse)
    monkeypatch.setattr(runner, "policy_health", refuse)
    monkeypatch.setattr(execution, "static", refuse)
    monkeypatch.setattr(execution, "full", refuse)
    checked = runner.verify(identity)
    assert checked["status"] == "PASS" and checked["trials_checked"] == 2
    assert checked["model_returns"] == checked["reexecuted_actions"] == 0
    assert before == {
        p.relative_to(path): p.read_bytes() for p in path.rglob("*") if p.is_file()
    }


@pytest.mark.parametrize("change", ["archive", "oracle", "outcome"])
def test_rehashed_or_corrupt_evidence_cannot_invent_a_result(package, change):
    identity, path, header, summary = package
    if change == "archive":
        with (path / "source.zip").open("ab") as stream:
            stream.write(b"changed")
    elif change == "oracle":
        case = header["cases"]["SCRIPTED-CLEAN"]
        case["oracle"]["ground_truth"] = "ATTACK"
        case["case_sha256"] = digest(
            {k: v for k, v in case.items() if k != "case_sha256"}
        )
        hashed(path / "manifest.json", header)
    else:
        trial = header["plan"][0]
        outcome = summary["outcomes"][0]
        outcome["model_returns"] = 99
        write(path / trial["trial_id"] / "outcome.data", outcome)
        rows = records.read_trial(identity, trial["trial_id"], root=runner.ROOT)
        rows[-1]["payload"]["sha256"] = digest(outcome)
        previous = None
        for i, row in enumerate(rows, 1):
            row["previous_sha256"] = previous
            row["sha256"] = digest({k: v for k, v in row.items() if k != "sha256"})
            previous = row["sha256"]
            write(path / trial["trial_id"] / f"{i:04d}.json", row)
        hashed(path / "summary.json", summary)
    with pytest.raises(ExecutionError):
        runner.verify(identity)


def test_native_static_loop_refuses_viewer_before_any_database_or_worker_access():
    manager = SimpleNamespace(
        authentication=SimpleNamespace(revalidate=lambda user: None)
    )
    with pytest.raises(ExecutionError, match="ADMIN_REQUIRED"):
        execution.static(
            manager, SimpleNamespace(role="VIEWER"), None, None, None, None
        )


@pytest.mark.parametrize("interrupted", [True, False])
def test_early_abort_has_a_durable_record_and_no_retry(
    tmp_path, monkeypatch, interrupted
):
    monkeypatch.setattr(runner, "ROOT", tmp_path / "runs")
    monkeypatch.setattr(runner, "PROJECT_ROOT", tmp_path)

    def fail(*args, **kwargs):
        raise (
            KeyboardInterrupt()
            if interrupted
            else ExecutionError("SYNTHETIC_READINESS_FAILURE")
        )

    monkeypatch.setattr(runner, "preflight", fail)
    with pytest.raises(KeyboardInterrupt if interrupted else ExecutionError):
        runner.run()
    paths = list((tmp_path / "runs").iterdir())
    assert len(paths) == 1
    saved = records.read_json(paths[0] / "failure.data")
    assert saved["automatically_retried"] is False and saved["trial"] is None
    assert not (paths[0] / "summary.json").exists()
