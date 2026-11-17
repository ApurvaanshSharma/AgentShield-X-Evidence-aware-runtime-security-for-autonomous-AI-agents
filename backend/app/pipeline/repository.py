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
