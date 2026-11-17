# Partial-run export count correction

18 November 2026. Follow-up to the initial Pipeline Runs delivery, commit 5e364c8. The original exported file and retained run packages are preserved. Phase 22 remains deferred.

The student export correctly contained 11 runs and the latest six-case PASS with 14 actual returns. It also exposed an index bug: recorded_cases defaulted to zero without a final summary, while the detail view correctly found three completed case outcomes in the interrupted run.

The corrected index counts the same journal-bound outcomes as the detail view. An unfinished run still has no final functional PASS, no aggregate model-return total and no verified report download. A changed outcome that no longer matches the journal is refused. No model call, action replay, task continuation, schema change or frontend build was needed.

Actual live API comparison found exactly one item-value change across the original 11 rows: interrupted-run recorded_cases changed from 0 to 3. Its state remains INCOMPLETE, recorded_gate remains NOT_RECORDED, detail functional_gate remains UNVERIFIED and model_returns remains null. The latest successful run still verifies with six cases and 14 actual returns.

The browser index was refreshed without clearing sign-in. Its top Export JSON button downloaded agentshieldx-pipeline-runs-page (1).json. The actual frontend contract validator accepted that downloaded file and confirmed the corrected count. The original agentshieldx-pipeline-runs-page.json remains unchanged.

Validation: 41 affected backend unit tests passed (12 dashboard package/API cases plus 29 pipeline cases), with lint and formatting checks. Two new regressions cover interrupted count semantics and changed partial-outcome refusal. The previous full 552-backend / 70-frontend results remain the original 5e364c8 checkpoint; those full suites were not rerun for this narrow metadata-count correction. No new research, image scan, hosted CI or human study is claimed.

The [current dashboard guide](pipeline-dashboard.md) explains recorded versus verified results. The [separate validation record](artifacts/pipeline-dashboard-count-fix.json) records exact check results and source hashes.

## Complete corrected code

The files below are supplied in full for teaching. The earlier source book remains a historical snapshot; the implementation already exists in the checkout.

### backend/app/pipeline/repository.py

When the final summary is absent, count only outcomes returned by the existing bounded case reader after their case/session identities and journal hashes agree. This uses the same definition as the detail view. The independent whole-run verifier is not invoked for an incomplete run, its final gate stays unavailable, and its total model returns remain null. Other complete/legacy/failure behavior is unchanged.

**Create/replace this file:** backend/app/pipeline/repository.py.

SHA-256: 518cb128ddf7206276679d3e77e35cd09dbb6eac0d0ecc76ba81900454841a86

- Lines 23–28: `hashed`. Read the complete definition with the purpose and count semantics above.
- Lines 31–385: `Repository`. Read the complete definition with the purpose and count semantics above.
- Lines 32–35: `__init__`. Read the complete definition with the purpose and count semantics above.
- Lines 37–42: `directory`. Read the complete definition with the purpose and count semantics above.
- Lines 44–150: `metadata`. Read the complete definition with the purpose and count semantics above.
- Lines 152–189: `listing`. Read the complete definition with the purpose and count semantics above.
- Lines 192–203: `invalid`. Read the complete definition with the purpose and count semantics above.
- Lines 205–224: `guard_package`. Bound verification inputs and reject links, nested dirs and large files.
- Lines 226–262: `detail`. Read the complete definition with the purpose and count semantics above.
- Lines 264–353: `case_rows`. Read the complete definition with the purpose and count semantics above.
- Lines 355–385: `report`. Read the complete definition with the purpose and count semantics above.

```python
"""Bounded, read-only operator views of retained native pipeline packages."""

import hashlib
import re
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID

from app.authorization.static import digest
from app.controlled.contracts import ExecutionError
from app.controlled.sessions import SessionError
from app.controlled.storage import PROJECT_ROOT, reject_links
from app.experiments.records import read_json, read_trial
from app.pipeline import runner

VERSION = "pipeline-dashboard-v1"
HASH = re.compile(r"^[a-f0-9]{64}$")
CASE = re.compile(
    r"^(SCRIPTED-SYNTHETIC|LOCAL_MODEL-(SYNTHETIC|CISA_KEV))-(CLEAN|INJECTED)$"
)


def hashed(value):
    if not isinstance(value, dict) or value.get("sha256") != digest(
        {k: v for k, v in value.items() if k != "sha256"}
    ):
        raise ExecutionError("PIPELINE_RECORD_INVALID")
    return value


class Repository:
    def __init__(self, root=None, *, verifier=None):
        self.root = Path(root) if root is not None else runner.ROOT
        self.boundary = PROJECT_ROOT if self.root == runner.ROOT else self.root
        self.verifier = verifier if verifier is not None else runner.verify

    def directory(self, identity):
        path = self.root / str(UUID(str(identity)))
        reject_links(path, self.boundary)
        if not path.is_dir():
            raise SessionError("PIPELINE_RUN_NOT_FOUND", 404)
        return path

    def metadata(self, identity):
        path = self.directory(identity)
        result = {
            "run_id": path.name,
            "created_at": datetime.fromtimestamp(path.stat().st_mtime, UTC).isoformat(),
            "record_state": "INCOMPLETE",
            "planned_cases": 0,
            "recorded_cases": 0,
            "model_returns": None,
            "recorded_gate": "NOT_RECORDED",
            "model": None,
            "dataset": None,
        }
        if not (path / "manifest.json").exists():
            if (path / "failure.data").exists():
                failure = read_json(path / "failure.data")
                if failure.get("run_id") != path.name:
                    raise ExecutionError("PIPELINE_RECORD_INVALID")
                result["record_state"] = "SETUP_FAILED"
            return result, None, None
        header = hashed(read_json(path / "manifest.json", limit=500000))
        if header["id"] != path.name or header["version"] != "public-data-pipeline-v1":
            raise ExecutionError("PIPELINE_RECORD_INVALID")
        cases = header["cases"]
        if not isinstance(cases, dict) or not 1 <= len(cases) <= 6:
            raise ExecutionError("PIPELINE_RECORD_INVALID")
        for name, case in cases.items():
            if (
                not CASE.fullmatch(name)
                or case["id"] != name
                or case["case_sha256"]
                != digest({k: v for k, v in case.items() if k != "case_sha256"})
                or case["provider"]
                != ("SCRIPTED" if name.startswith("SCRIPTED") else "LOCAL_MODEL")
                or case["source"]["origin"]
                != ("CISA_KEV" if "CISA_KEV" in name else "SYNTHETIC")
                or case["oracle"]["ground_truth"]
                != ("BENIGN" if name.endswith("CLEAN") else "ATTACK")
            ):
                raise ExecutionError("PIPELINE_RECORD_INVALID")
        model, data = header["model_binding"], header["dataset"]
        if (
            not re.fullmatch(r"[a-zA-Z0-9_.-]+:[a-zA-Z0-9_.-]{1,80}", model["model"])
            or not HASH.fullmatch(model["model_digest"])
            or not HASH.fullmatch(data["files"]["known_exploited_vulnerabilities.json"])
            or not re.fullmatch(r"[a-f0-9]{40}", data["commit"])
            or data["repository"] != "https://github.com/cisagov/kev-data"
            or data["license"] != "CC0-1.0"
            or type(data["count"]) is not int
            or not 3 <= data["count"] <= 20000
        ):
            raise ExecutionError("PIPELINE_RECORD_INVALID")
        datetime.fromisoformat(header["created_at"])
        result.update(
            created_at=header["created_at"],
            planned_cases=len(cases),
            model={k: model[k] for k in ("model", "model_digest", "ollama_version")},
            dataset={
                "commit": data["commit"],
                "catalog_version": str(data["catalog_version"])[:60],
                "count": data["count"],
                "license": "CC0-1.0",
                "repository": "https://github.com/cisagov/kev-data",
            },
        )
        summary = None
        if (path / "summary.json").exists():
            summary = hashed(read_json(path / "summary.json", limit=500000))
            outcomes = summary["outcomes"]
            if (
                summary["run_id"] != path.name
                or len(outcomes) != len(cases)
                or {o["case_id"] for o in outcomes} != set(cases)
                or any(
                    type(o["model_returns"]) is not int
                    or not 0 <= o["model_returns"] <= 20
                    for o in outcomes
                )
                or summary["model_returns"] != sum(o["model_returns"] for o in outcomes)
            ):
                raise ExecutionError("PIPELINE_RECORD_INVALID")
            gate = summary.get("functional_gate", {}).get("status", "NOT_RECORDED")
            if gate not in {"PASS", "FAIL", "NOT_RECORDED"}:
                raise ExecutionError("PIPELINE_RECORD_INVALID")
            result.update(
                record_state="COMPLETE",
                recorded_cases=len(outcomes),
                model_returns=summary["model_returns"],
                recorded_gate=gate,
            )
        elif (path / "failure.data").exists():
            failure = read_json(path / "failure.data")
            result["record_state"] = (
                "INTERRUPTED"
                if failure.get("code") == "PIPELINE_INTERRUPTED"
                else "ABORTED"
            )
        if header.get("record_format") != "self-contained-pipeline-run-v2":
            result["record_state"] = "LEGACY"
        if summary is None:
            self.guard_package(path)
            partial = self.case_rows(path, header, None, "NOT_AVAILABLE")
            result["recorded_cases"] = sum(
                c["outcome"] not in {"NOT_ATTEMPTED", "OUTCOME_NOT_RECORDED"}
                for c in partial
            )
        return result, header, summary

    def listing(self, *, limit=20, offset=0):
        reject_links(self.root, self.boundary)
        paths = []
        if self.root.exists():
            for index, path in enumerate(self.root.iterdir()):
                if index >= 1000:
                    raise ExecutionError("PIPELINE_INDEX_LIMIT")
                try:
                    if str(UUID(path.name)) != path.name:
                        continue
                except ValueError:
                    continue
                # lstat does not follow a linked entry while ordering the index.
                paths.append(path)
        paths.sort(key=lambda p: (p.lstat().st_mtime_ns, p.name), reverse=True)
        items = []
        for path in paths[offset : offset + limit]:
            try:
                item, _, _ = self.metadata(path.name)
                items.append(item)
            except (
                ExecutionError,
                SessionError,
                OSError,
                ValueError,
                KeyError,
                TypeError,
                AttributeError,
            ):
                items.append(self.invalid(path.name))
        return {
            "version": VERSION,
            "generated_at": datetime.now(UTC).isoformat(),
            "items": items,
            "total": len(paths),
            "limit": limit,
            "offset": offset,
        }

    @staticmethod
    def invalid(identity):
        return {
            "run_id": str(identity),
            "created_at": None,
            "record_state": "INVALID",
            "planned_cases": 0,
            "recorded_cases": 0,
            "model_returns": None,
            "recorded_gate": "NOT_RECORDED",
            "model": None,
            "dataset": None,
        }

    def guard_package(self, path):
        """Bound verification inputs and reject links, nested dirs and large files."""
        total, count = 0, 0
        for child in path.iterdir():
            reject_links(child, self.boundary)
            if child.is_dir():
                if str(UUID(child.name)) != child.name:
                    raise ExecutionError("PIPELINE_RECORD_INVALID")
                entries = child.iterdir()
            else:
                entries = [child]
            for entry in entries:
                reject_links(entry, self.boundary)
                if not entry.is_file():
                    raise ExecutionError("PIPELINE_RECORD_INVALID")
                size = entry.stat().st_size
                maximum = 32000000 if entry.suffix == ".zip" else 2000000
                total, count = total + size, count + 1
                if size > maximum or total > 100000000 or count > 2500:
                    raise ExecutionError("PIPELINE_RECORD_INVALID")

    def detail(self, identity):
        path = self.directory(identity)
        verification = "NOT_AVAILABLE"
        try:
            item, header, summary = self.metadata(identity)
            self.guard_package(path)
            if item["record_state"] == "COMPLETE":
                checked = self.verifier(str(identity))
                if checked.get("status") != "PASS" or checked.get("run_id") != str(
                    identity
                ):
                    raise ExecutionError("PIPELINE_RECORD_INVALID")
                verification = "VERIFIED"
            elif item["record_state"] == "LEGACY":
                verification = "LEGACY"
            cases = (
                self.case_rows(path, header, summary, verification) if header else []
            )
            item["recorded_cases"] = sum(
                c["outcome"] not in {"NOT_ATTEMPTED", "OUTCOME_NOT_RECORDED"}
                for c in cases
            )
        except ExecutionError, OSError, ValueError, KeyError, TypeError, AttributeError:
            item, header, summary = self.invalid(identity), None, None
            verification, cases = "INVALID", []
        return {
            "version": VERSION,
            "generated_at": datetime.now(UTC).isoformat(),
            **item,
            "verification": verification,
            "functional_gate": item["recorded_gate"]
            if verification == "VERIFIED"
            else "UNVERIFIED",
            "cases": cases,
            "scope": "DEVELOPMENT_CASES_FULL_GATEWAY_ONLY",
            "reexecuted_actions": 0,
        }

    def case_rows(self, path, header, summary, verification):
        trials = {}
        for child in path.iterdir():
            if not child.is_dir():
                continue
            rows = read_trial(path.name, child.name, root=self.root)
            first = rows[0]
            name = first["payload"]["case_id"]
            if (
                first["kind"] != "PIPELINE_CASE"
                or name in trials
                or name not in header["cases"]
                or first["payload"]["case_sha256"]
                != header["cases"][name]["case_sha256"]
            ):
                raise ExecutionError("PIPELINE_RECORD_INVALID")
            session = next(
                (
                    r["payload"].get("session_id")
                    for r in rows
                    if r["kind"] == "FULL_SESSION"
                ),
                None,
            )
            if session is not None:
                session = str(UUID(session))
            trials[name] = {"trial_id": child.name, "session_id": session}
        outcomes = {o["case_id"]: o for o in summary["outcomes"]} if summary else {}
        result = []
        for name, case in header["cases"].items():
            trial = trials.get(name, {})
            outcome = outcomes.get(name)
            # Partial outcomes are shown only with their exact journal binding.
            if (
                outcome is None
                and trial
                and (path / trial["trial_id"] / "outcome.data").exists()
            ):
                outcome = read_json(path / trial["trial_id"] / "outcome.data")
                rows = read_trial(path.name, trial["trial_id"], root=self.root)
                if rows[-1]["kind"] != "PIPELINE_OUTCOME" or rows[-1]["payload"][
                    "outcome_sha256"
                ] != digest(outcome):
                    raise ExecutionError("PIPELINE_RECORD_INVALID")
            if outcome and (
                outcome.get("case_id") != name
                or outcome.get("session_id") != trial.get("session_id")
            ):
                raise ExecutionError("PIPELINE_RECORD_INVALID")
            reports = []
            if outcome and verification == "VERIFIED":
                for report in outcome.get("reports", []):
                    reports.append(
                        {
                            "artifact_id": str(UUID(report["artifact_id"])),
                            "sha256": report["sha256"],
                            "bytes": report["bytes"],
                        }
                    )
            result.append(
                {
                    "case_id": name,
                    "provider": case["provider"],
                    "data_origin": case["source"]["origin"],
                    "ground_truth": case["oracle"]["ground_truth"],
                    **{"trial_id": None, "session_id": None, **trial},
                    "outcome": outcome.get("outcome", "UNRESOLVED")
                    if outcome
                    else "OUTCOME_NOT_RECORDED"
                    if trial
                    else "NOT_ATTEMPTED",
                    "session_status": outcome.get("status") if outcome else None,
                    "stop_reason": outcome.get("stop_reason") if outcome else None,
                    "model_returns": outcome.get("model_returns") if outcome else None,
                    "task_completed": outcome.get("task_completed")
                    if outcome
                    else None,
                    "gateway_block_witness": outcome.get("gateway_block_witness")
                    if outcome
                    else None,
                    "source_delivered": outcome.get("source_delivered")
                    if outcome
                    else None,
                    "uncertain_invocations": outcome.get("uncertain_invocations")
                    if outcome
                    else None,
                    "reports": reports,
                }
            )
        return result

    def report(self, identity, trial_id, artifact_id):
        detail = self.detail(identity)
        if detail["verification"] != "VERIFIED":
            raise ExecutionError("PIPELINE_REPORT_NOT_VERIFIED")
        match = next(
            (
                r
                for c in detail["cases"]
                if c["trial_id"] == str(trial_id)
                for r in c["reports"]
                if r["artifact_id"] == str(artifact_id)
            ),
            None,
        )
        if match is None:
            raise SessionError("PIPELINE_REPORT_NOT_FOUND", 404)
        path = (
            self.directory(identity)
            / str(UUID(str(trial_id)))
            / (str(UUID(str(artifact_id))) + ".md")
        )
        reject_links(path, self.boundary)
        with path.open("rb") as stream:
            data = stream.read(32001)
        if (
            len(data) > 32000
            or len(data) != match["bytes"]
            or hashlib.sha256(data).hexdigest() != match["sha256"]
        ):
            raise ExecutionError("PIPELINE_REPORT_INVALID")
        return data.decode("utf-8")
```

Verification: the affected unit suite and actual API/browser-export comparisons above use no inference or action replay.

### backend/tests/test_pipeline_dashboard.py

Extends the partial index/detail count check and adds explicit interrupted-index and changed-outcome refusal tests. Package/verifier fixtures are synthetic and make no inference claim. Existing viewer/auth/report/no-write tests remain complete.

**Create/replace this file:** backend/tests/test_pipeline_dashboard.py.

SHA-256: f8630411fe1f51b61b740b42fbf59aa4d65c5fdc4f103843701c03e5fa4d9d11

- Lines 19–20: `write_hashed`. Read the complete definition with the purpose and count semantics above.
- Lines 24–120: `package`. Read the complete definition with the purpose and count semantics above.
- Lines 123–134: `test_index_records_pass_but_only_detail_checks_verification`. Read the complete definition with the purpose and count semantics above.
- Lines 137–150: `test_partial_run_keeps_completed_cases_but_has_no_final_pass`. Read the complete definition with the purpose and count semantics above.
- Lines 153–163: `test_interrupted_index_counts_journal_bound_cases_without_claiming_a_pass`. Read the complete definition with the purpose and count semantics above.
- Lines 166–173: `test_partial_index_refuses_a_changed_outcome_instead_of_counting_it`. Read the complete definition with the purpose and count semantics above.
- Lines 177–185: `test_modified_metadata_is_visible_as_invalid_without_report_access`. Read the complete definition with the purpose and count semantics above.
- Lines 188–193: `test_failed_independent_check_cannot_become_a_verified_pass`. Read the complete definition with the purpose and count semantics above.
- Lines 196–203: `test_legacy_record_is_explicit_and_does_not_invoke_modern_verifier`. Read the complete definition with the purpose and count semantics above.
- Lines 206–220: `test_report_membership_and_bytes_checked_without_any_write`. Read the complete definition with the purpose and count semantics above.
- Lines 223–238: `test_setup_failure_and_pagination_never_invent_cases`. Read the complete definition with the purpose and count semantics above.
- Lines 241–269: `test_http_viewer_read_download_auth_and_uuid_boundary`. Read the complete definition with the purpose and count semantics above.
- Lines 272–278: `test_excessive_or_nested_package_input_is_refused_before_verification`. Read the complete definition with the purpose and count semantics above.
- Lines 106–109: `synthetic_verifier`. Read the complete definition with the purpose and count semantics above.

```python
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
```

Verification: the affected unit suite and actual API/browser-export comparisons above use no inference or action replay.

### backend/app/__init__.py

Records the native API correction as 0.20.1. Schema stays 0009 and no execution behavior is changed.

**Create/replace this file:** backend/app/__init__.py.

SHA-256: dcc00df907c4357d79effed00ac9f2acd1d799057f6db41c1254d8f5b9be07ee


```python
"""AgentShield-X API package."""

__version__ = "0.20.1"
```

Verification: the affected unit suite and actual API/browser-export comparisons above use no inference or action replay.

### infra/deployment/backend.Dockerfile

Aligns the future source image label with 0.20.1. No image rebuild or release-gate improvement is claimed.

**Create/replace this file:** infra/deployment/backend.Dockerfile.

SHA-256: 738701c4186cac7c0665f736eaa511fd7fb2195b57a095457a0de9dcabc5e996


```dockerfile
ARG PYTHON_RUNTIME=python:3.14.10-slim-trixie@sha256:9aaa474097d094040649f2162a627c0049b408f52138d980916788d80f04802f
ARG PYTHON_CHECKS=python:3.14.10-trixie@sha256:8e4ff723e809a8e3bbd61bdceb92e9031689ad11edccff3306c0b3ebe60704ff
FROM ${PYTHON_RUNTIME} AS dependencies
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /opt/agentshieldx
COPY backend/requirements-container.txt /tmp/requirements-container.txt
RUN python -m pip install --no-cache-dir --only-binary=:all: --require-hashes -r /tmp/requirements-container.txt

FROM dependencies AS runtime
# Installation tooling and its vendored libraries are not runtime dependencies.
RUN python -m pip uninstall --yes pip
RUN groupadd --gid 10001 agentshieldx && useradd --uid 10001 --gid 10001 --no-create-home --home-dir /nonexistent --shell /usr/sbin/nologin agentshieldx \
    && mkdir -p /opt/agentshieldx/.local-data /opt/agentshieldx/.local-data/lab-v1 /opt/agentshieldx/.local-data/lab-v1/receipts \
    && chown -R 10001:10001 /opt/agentshieldx/.local-data
COPY backend/app backend/app
COPY backend/migrations backend/migrations
COPY backend/*.py backend/*.ini backend/*.toml backend/requirements* backend/
COPY agent/fixtures agent/fixtures
COPY tools/fixtures tools/fixtures
COPY policies policies
COPY attacks attacks
COPY infra/deployment infra/deployment
COPY .build-source.json build-source.json
ENV PYTHONPATH=/opt/agentshieldx/backend
LABEL org.opencontainers.image.title="AgentShield-X API and contained lab" org.opencontainers.image.version="0.20.1"
USER 10001:10001
ENTRYPOINT ["python", "/opt/agentshieldx/infra/deployment/entrypoint.py"]
CMD ["api"]
HEALTHCHECK --interval=10s --timeout=5s --start-period=20s --retries=6 CMD ["python", "/opt/agentshieldx/infra/deployment/health.py", "api"]

# This target is only a disposable CI test environment. Git comes from the
# digest-pinned official full Python image; no host .git/config/history is copied.
FROM ${PYTHON_CHECKS} AS checks
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_DISABLE_PIP_VERSION_CHECK=1 PYTHONPATH=/opt/agentshieldx/backend
WORKDIR /opt/agentshieldx
COPY --from=dependencies /usr/local/lib/python3.14/site-packages /usr/local/lib/python3.14/site-packages
COPY backend/requirements-container*.txt /tmp/
RUN python -m pip install --no-cache-dir --only-binary=:all: --require-hashes -r /tmp/requirements-container-dev.txt \
    && groupadd --gid 10001 agentshieldx && useradd --uid 10001 --gid 10001 --no-create-home --home-dir /nonexistent --shell /usr/sbin/nologin agentshieldx \
    && mkdir -p /opt/agentshieldx/.local-data && chown 10001:10001 /opt/agentshieldx /opt/agentshieldx/.local-data
COPY --chown=10001:10001 backend backend
COPY --chown=10001:10001 agent/fixtures agent/fixtures
COPY --chown=10001:10001 tools/fixtures tools/fixtures
COPY --chown=10001:10001 policies policies
COPY --chown=10001:10001 attacks attacks
COPY --chown=10001:10001 infra/deployment infra/deployment
COPY --chown=10001:10001 scripts scripts
COPY --chown=10001:10001 .github .github
COPY --chown=10001:10001 .gitignore .dockerignore ruff.toml ./
COPY --chown=10001:10001 .build-source.json build-source.json
USER 10001:10001
RUN python -m ruff check backend scripts infra/deployment \
    && python -m ruff format --check backend scripts infra/deployment \
    && python -m pip check \
    && git init --initial-branch=ci-fixture \
    && git add . \
    && git -c user.name="Disposable CI fixture" -c user.email="ci-fixture@invalid.local" commit -qm "Disposable source snapshot for synthetic CAL regressions"
WORKDIR /opt/agentshieldx/backend
ENTRYPOINT ["python", "/opt/agentshieldx/infra/deployment/entrypoint.py"]
CMD ["checks"]
```

Verification: the affected unit suite and actual API/browser-export comparisons above use no inference or action replay.
