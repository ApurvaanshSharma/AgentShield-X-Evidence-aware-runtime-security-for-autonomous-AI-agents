# Pipeline Runs dashboard: complete changed sources

This is the initial 5e364c8 source checkpoint. The subsequent [partial-run export count correction](pipeline-dashboard-count-fix.md) provides the four complete corrected code files. Historical source below remains unchanged.

This source book belongs to the authorized read-only dashboard increment on 18 November 2026. Earlier code books remain historical snapshots. The [guide and actual review](pipeline-dashboard.md) explain how to use and interpret the page; the [validation supplement](artifacts/pipeline-dashboard-v1.json) records real checks.

The read path is browser memory-only identity → existing authenticated dashboard router → fixed-root pipeline repository → retained package verifier → bounded metadata or verified text attachment. No new execution path is added. The existing CLI continues to generate runs. No new dependency or database migration is introduced.

## backend/app/pipeline/repository.py

Reads the fixed private native run root through UUID identities and bounded records. Index declarations are separate from selected-run verification. Keeps interrupted, legacy, invalid and setup-failed attempts visible. Checks journal/session membership and returns only allowed metadata fields. Guards package paths/size before verification; verified report downloads recheck membership, byte count and SHA-256. No inference, dispatch, mutation or arbitrary filesystem download path is exposed.

**Create/replace this file:** backend/app/pipeline/repository.py. The implementation is already present; the complete contents are supplied here for teaching and review.

SHA-256: ffc22f7ba494a68619d883cd9892840aad907dbd2918976df83f659c418e536e

### Reading the important sections

- Lines 23–28: `hashed`. Read the complete definition below together with this file purpose and the read path above.
- Lines 31–378: `Repository`. Read the complete definition below together with this file purpose and the read path above.
- Lines 32–35: `__init__`. Read the complete definition below together with this file purpose and the read path above.
- Lines 37–42: `directory`. Read the complete definition below together with this file purpose and the read path above.
- Lines 44–143: `metadata`. Read the complete definition below together with this file purpose and the read path above.
- Lines 145–182: `listing`. Read the complete definition below together with this file purpose and the read path above.
- Lines 185–196: `invalid`. Read the complete definition below together with this file purpose and the read path above.
- Lines 198–217: `guard_package`. Bound verification inputs and reject links, nested dirs and large files.
- Lines 219–255: `detail`. Read the complete definition below together with this file purpose and the read path above.
- Lines 257–346: `case_rows`. Read the complete definition below together with this file purpose and the read path above.
- Lines 348–378: `report`. Read the complete definition below together with this file purpose and the read path above.

### Complete contents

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

**How to verify:** Use the focused/full test results, live API checks and actual browser steps in the guide. Test fixtures are synthetic. Opening this dashboard or verifying a retained run must never perform inference or replay an action.

## backend/app/api/dashboard.py

Adds authenticated GET-only pipeline index/detail/plain-text report endpoints, bounded pagination and typed UUID parameters. Existing middleware refuses anonymous reads and viewer mutations. Report responses are attachments. New pipeline cohort filter values are explicit literals; the prior dashboard routes remain in full.

**Create/replace this file:** backend/app/api/dashboard.py. The implementation is already present; the complete contents are supplied here for teaching and review.

SHA-256: 025a8cbf51db45f04a28c89a9d6081a003a54a0d475fcc45000075cdc888a4e1

### Reading the important sections

- Lines 17–18: `overview`. Read the complete definition below together with this file purpose and the read path above.
- Lines 22–56: `listing`. Read the complete definition below together with this file purpose and the read path above.
- Lines 60–61: `detail`. Read the complete definition below together with this file purpose and the read path above.
- Lines 65–66: `configuration`. Read the complete definition below together with this file purpose and the read path above.
- Lines 70–76: `pipelines`. Read the complete definition below together with this file purpose and the read path above.
- Lines 80–81: `pipeline`. Read the complete definition below together with this file purpose and the read path above.
- Lines 85–95: `pipeline_report`. Read the complete definition below together with this file purpose and the read path above.
- Lines 99–222: `component_health`. Read the complete definition below together with this file purpose and the read path above.
- Lines 119–148: `check`. Read the complete definition below together with this file purpose and the read path above.

### Complete contents

```python
"""Authenticated read-only dashboard routes with bounded fixed query parameters."""

from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import PlainTextResponse

from app.authentication.local import Principal, authenticated

router = APIRouter(prefix="/api/dashboard", tags=["Security dashboard — Phase15"])
User = Annotated[Principal, Depends(authenticated)]
Window = Literal["24h", "7d", "all"]


@router.get("/overview")
def overview(request: Request, _user: User, window: Window = "24h"):
    return request.app.state.dashboard.overview(window)


@router.get("/list/{kind}")
def listing(
    kind: Literal["agents", "sessions", "events", "decisions", "incidents"],
    request: Request,
    _user: User,
    window: Window = "all",
    q: str = Query("", max_length=100),
    status: str = Query("", max_length=64, pattern=r"^[A-Z0-9_]*$"),
    cohort: Literal[
        "all",
        "SCRIPTED_SCENARIO",
        "LOCAL_MODEL_PILOT",
        "NORMAL_WORKFLOW",
        "LEGACY",
        "SCRIPTED_EVALUATION",
        "LOCAL_MODEL_EVALUATION",
        "FIXED_OPERATION",
        "PIPELINE_SCRIPTED",
        "PIPELINE_LOCAL_MODEL",
    ] = "all",
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0, le=100000),
    sort: Literal["newest", "oldest"] = "newest",
    agent: UUID | None = None,
):
    return request.app.state.dashboard.listing(
        kind,
        window=window,
        q=q.strip(),
        status=status,
        selected_cohort=cohort,
        limit=limit,
        offset=offset,
        sort=sort,
        agent_id=agent,
    )


@router.get("/sessions/{session_id}")
def detail(session_id: UUID, request: Request, _user: User):
    return request.app.state.dashboard.detail(session_id)


@router.get("/configuration")
def configuration(request: Request, _user: User):
    return request.app.state.dashboard.configuration()


@router.get("/pipelines")
def pipelines(
    request: Request,
    _user: User,
    limit: int = Query(20, ge=1, le=50),
    offset: int = Query(0, ge=0, le=1000),
):
    return request.app.state.pipelines.listing(limit=limit, offset=offset)


@router.get("/pipelines/{run_id}")
def pipeline(run_id: UUID, request: Request, _user: User):
    return request.app.state.pipelines.detail(run_id)


@router.get("/pipelines/{run_id}/reports/{trial_id}/{artifact_id}")
def pipeline_report(
    run_id: UUID, trial_id: UUID, artifact_id: UUID, request: Request, _user: User
):
    return PlainTextResponse(
        request.app.state.pipelines.report(run_id, trial_id, artifact_id),
        headers={
            "Content-Disposition": (
                f'attachment; filename="pipeline-report-{artifact_id}.md"'
            )
        },
    )


@router.get("/health")
def component_health(request: Request, _user: User):
    from datetime import UTC, datetime

    from app import __version__
    from app.api.response import health as response_health
    from app.lab.network import service_health
    from app.pilot.provider import exchange
    from app.policy.authority import policy_health

    items = [
        {
            "id": "api",
            "name": "Application API",
            "status": "ready",
            "message": "Serving this authenticated request.",
            "version": __version__,
            "required": True,
        }
    ]

    def check(identity, name, call, message, required=True):
        try:
            value = call()
            status = (
                value.get("status", "ready") if isinstance(value, dict) else "ready"
            )
            if identity == "response" and value.get("viewer_reset_allowed"):
                status = "degraded"
            items.append(
                {
                    "id": identity,
                    "name": name,
                    "status": status,
                    "message": message(value),
                    "required": required,
                }
            )
        except Exception:
            items.append(
                {
                    "id": identity,
                    "name": name,
                    "status": "unavailable",
                    "message": (
                        "This component could not be verified. "
                        "Inspect its local service and refresh."
                    ),
                    "required": required,
                }
            )

    check(
        "database",
        "PostgreSQL audit",
        lambda: request.app.state.database.check_ready(),
        lambda v: "Authoritative records · schema " + v,
    )
    check(
        "policy",
        "OPA authorization",
        lambda: policy_health(url=request.app.state.settings.opa_url),
        lambda v: "Actual loaded policy · " + v["policy_version"],
    )
    check(
        "response",
        "Response policy",
        lambda: response_health(request),
        lambda v: (
            "Five controls · independent review · viewer reset denied"
            if not v["viewer_reset_allowed"]
            else "Unexpected reset permission; inspect policy."
        ),
    )
    check(
        "graph",
        "Evidence projection",
        lambda: request.app.state.provenance.health(),
        lambda v: (
            f"Generation {v['generation']} · {v['pending']} queued · "
            f"{v['projected']} projected"
        ),
        False,
    )
    services = service_health(
        request.app.state.settings.internal_lab_api_url,
        request.app.state.settings.exfiltration_simulator_url,
    )
    for identity, name in (
        ("internal", "Internal lab API"),
        ("simulator", "Local delivery receiver"),
    ):
        items.append(
            {
                "id": identity,
                "name": name,
                "status": services[identity]["status"],
                "message": "Fixed loopback fictional-resource service.",
                "required": True,
            }
        )
    check(
        "telemetry",
        "Diagnostic trace export",
        lambda: request.app.state.sessions.telemetry.health(),
        lambda v: (
            f"{v['exported']} exported · {v['dropped']} dropped · "
            f"{v['queued']} queued · non-authoritative"
        ),
        False,
    )
    check(
        "model",
        "Local model service",
        lambda: exchange(
            request.app.state.settings.ollama_url, "GET", "/api/version", timeout=1
        ),
        lambda v: "Ollama " + v["version"] + " · no inference executed by this check",
        False,
    )
    return {
        "version": "dashboard-v1",
        "generated_at": datetime.now(UTC),
        "items": items,
    }
```

**How to verify:** Use the focused/full test results, live API checks and actual browser steps in the guide. Test fixtures are synthetic. Opening this dashboard or verifying a retained run must never perform inference or replay an action.

## backend/app/dashboard/service.py

Classifies existing pipeline execution configuration as real-model or scripted pipeline, and excludes those sessions from ordinary Workflow filtering. Reads current SQL rows without rewriting historical data. Existing counts, risks and research availability remain scoped to stored evidence.

**Create/replace this file:** backend/app/dashboard/service.py. The implementation is already present; the complete contents are supplied here for teaching and review.

SHA-256: 3adf0543eaaefe05bca720c74e7993148dfb6e3cfcba2dd27be72419aa2c06f2

### Reading the important sections

- Lines 27–52: `cohort`. Read the complete definition below together with this file purpose and the read path above.
- Lines 55–60: `start_time`. Read the complete definition below together with this file purpose and the read path above.
- Lines 63–87: `cohort_clause`. Read the complete definition below together with this file purpose and the read path above.
- Lines 90–580: `Dashboard`. Read the complete definition below together with this file purpose and the read path above.
- Lines 91–92: `__init__`. Read the complete definition below together with this file purpose and the read path above.
- Lines 95–101: `snapshot`. Read the complete definition below together with this file purpose and the read path above.
- Lines 103–104: `clean`. Read the complete definition below together with this file purpose and the read path above.
- Lines 106–118: `latest`. Read the complete definition below together with this file purpose and the read path above.
- Lines 120–155: `session_rows`. Read the complete definition below together with this file purpose and the read path above.
- Lines 157–171: `control_row`. Read the complete definition below together with this file purpose and the read path above.
- Lines 173–370: `overview`. Read the complete definition below together with this file purpose and the read path above.
- Lines 372–508: `listing`. Read the complete definition below together with this file purpose and the read path above.
- Lines 510–549: `detail`. Read the complete definition below together with this file purpose and the read path above.
- Lines 551–580: `configuration`. Read the complete definition below together with this file purpose and the read path above.
- Lines 180–186: `count`. Read the complete definition below together with this file purpose and the read path above.

### Complete contents

```python
"""Bounded operational views; no mutations, re-scoring or invented research metrics."""

from collections import Counter
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta

from sqlalchemy import Engine, String, cast, func, or_, select, text

from app.models import (
    Agent,
    AgentSession,
    ApprovalRequest,
    Event,
    ResponseDecisionRecord,
    RiskAssessmentRecord,
    SecurityIncident,
)
from app.provenance.incidents import read_index
from app.response.records import read as read_control
from app.risk.service import read_assessment
from app.schemas.catalog import EventRead

VERSION = "dashboard-v1"
RISK_LIMIT = 1000


def cohort(run):
    config = run.execution_config or {}
    if config.get("pipeline"):
        return (
            "PIPELINE_LOCAL_MODEL"
            if config["pipeline"]["case"]["provider"] == "LOCAL_MODEL"
            else "PIPELINE_SCRIPTED"
        )
    if config.get("evaluation"):
        native = config["evaluation"]
        if native["case"]["definition"]["split"] == "TIMING":
            return "FIXED_OPERATION"
        return (
            "LOCAL_MODEL_EVALUATION"
            if native["cohort"] == "LOCAL_MODEL"
            else "SCRIPTED_EVALUATION"
        )
    return (
        "LOCAL_MODEL_PILOT"
        if config.get("live_pilot")
        else "SCRIPTED_SCENARIO"
        if config.get("simulation")
        else "NORMAL_WORKFLOW"
        if config
        else "LEGACY"
    )


def start_time(window):
    return (
        None
        if window == "all"
        else datetime.now(UTC) - timedelta(days=7 if window == "7d" else 1)
    )


def cohort_clause(value):
    config = AgentSession.execution_config
    return {
        "PIPELINE_SCRIPTED": config["pipeline"]["case"]["provider"].astext
        == "SCRIPTED",
        "PIPELINE_LOCAL_MODEL": config["pipeline"]["case"]["provider"].astext
        == "LOCAL_MODEL",
        "SCRIPTED_SCENARIO": config.has_key("simulation"),
        "LOCAL_MODEL_PILOT": config.has_key("live_pilot"),
        "LOCAL_MODEL_EVALUATION": config["evaluation"]["cohort"].astext
        == "LOCAL_MODEL",
        "SCRIPTED_EVALUATION": (config["evaluation"]["cohort"].astext == "SCRIPTED")
        & (config["evaluation"]["case"]["definition"]["split"].astext != "TIMING"),
        "FIXED_OPERATION": config["evaluation"]["case"]["definition"]["split"].astext
        == "TIMING",
        "NORMAL_WORKFLOW": (func.jsonb_typeof(config) == "object")
        & (config != {})
        & ~config.has_key("simulation")
        & ~config.has_key("live_pilot")
        & ~config.has_key("evaluation")
        & ~config.has_key("pipeline"),
        "LEGACY": or_(
            config.is_(None), func.jsonb_typeof(config) == "null", config == {}
        ),
    }.get(value)


class Dashboard:
    def __init__(self, manager):
        self.manager = manager

    @contextmanager
    def snapshot(self):
        with self.manager.database.session() as session:
            if isinstance(self.manager.database.engine, Engine):
                session.execute(
                    text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
                )
            yield session

    def clean(self, value):
        return self.manager.redactor.clean({"text": value})[0]["text"]

    def latest(self, session, ids):
        if not ids:
            return {}
        rows = session.scalars(
            select(RiskAssessmentRecord)
            .where(RiskAssessmentRecord.session_id.in_(ids))
            .distinct(RiskAssessmentRecord.session_id)
            .order_by(
                RiskAssessmentRecord.session_id,
                RiskAssessmentRecord.action_sequence.desc(),
            )
        ).all()
        return {row.session_id: read_assessment(row)["report"] for row in rows}

    def session_rows(self, session, rows):
        risks = self.latest(session, [r.id for r in rows])
        agents = {r.id: r for r in session.scalars(select(Agent)).all()}
        result = []
        for row in rows:
            report = risks.get(row.id, {})
            state = report.get("session_risk")
            result.append(
                {
                    "id": str(row.id),
                    "goal": self.clean(row.goal),
                    "status": row.status,
                    "agent_id": str(row.agent_id),
                    "agent_name": self.clean(agents[row.agent_id].name),
                    "provider": agents[row.agent_id].provider,
                    "cohort": cohort(row),
                    "created_at": row.created_at,
                    "trace_id": row.trace_id,
                    "steps_used": row.steps_used,
                    "stop_reason": row.stop_reason,
                    "risk_score": state["current_score"]
                    if state
                    else report.get("score"),
                    "risk_level": state["current_level"]
                    if state
                    else report.get("provisional_level")
                    if report.get("score") is not None
                    else None,
                    "risk_basis": "STORED_WINDOW_MAX"
                    if state
                    else "STORED_ACTION_SCORE"
                    if report.get("score") is not None
                    else "UNSCORED",
                }
            )
        return result

    def control_row(self, row):
        data = read_control(row)
        return {
            "id": str(row.id),
            "session_id": str(row.session_id),
            "invocation_id": str(row.invocation_id),
            "assessment_id": str(row.assessment_id),
            "created_at": row.created_at,
            "effect": row.effect,
            "phase": row.phase,
            "tool": data["original_action"]["tool"],
            "reason": data["decision"]["reason"],
            "executable": data["decision"]["executable"],
            "record_sha256": row.record_sha256,
        }

    def overview(self, window):
        now, since = datetime.now(UTC), start_time(window)
        with self.snapshot() as session:
            base = [AgentSession.is_fixture.is_(False)]
            events = [*base, *([Event.timestamp >= since] if since else [])]
            sessions = [*base, *([AgentSession.created_at >= since] if since else [])]

            def count(model, criteria, join=False):
                query = select(func.count()).select_from(model)
                if join:
                    query = query.join(
                        AgentSession, AgentSession.id == model.session_id
                    )
                return session.scalar(query.where(*criteria))

            risk_criteria = [
                *base,
                *([RiskAssessmentRecord.created_at >= since] if since else []),
            ]
            risk_total = count(RiskAssessmentRecord, risk_criteria, True)
            rows = list(
                session.scalars(
                    select(RiskAssessmentRecord)
                    .join(
                        AgentSession, AgentSession.id == RiskAssessmentRecord.session_id
                    )
                    .where(*risk_criteria)
                    .order_by(
                        RiskAssessmentRecord.created_at.desc(), RiskAssessmentRecord.id
                    )
                    .limit(RISK_LIMIT)
                )
            )
            latest, risk_points, patterns = {}, {}, Counter()
            bucket = "hour" if window == "24h" else "day"
            for row in rows:
                report = read_assessment(row)["report"]
                latest.setdefault(row.session_id, report)
                if report["score"] is not None:
                    at = row.created_at.astimezone(UTC).replace(
                        minute=0, second=0, microsecond=0
                    )
                    if bucket == "day":
                        at = at.replace(hour=0)
                    key = at.isoformat()
                    risk_points[key] = max(risk_points.get(key, 0), report["score"])
                for match in report.get("correlation", {}).get("matches", []):
                    patterns[match["pattern_id"]] += 1
            high = sum(
                (
                    r.get("session_risk", {}).get("current_level")
                    or (
                        r.get("provisional_level")
                        if r.get("score") is not None
                        else None
                    )
                )
                in {"HIGH", "CRITICAL"}
                for r in latest.values()
            )
            event_groups = session.execute(
                select(Event.event_type, func.count())
                .join(AgentSession, AgentSession.id == Event.session_id)
                .where(*events)
                .group_by(Event.event_type)
            ).all()
            event_tool = Event.payload["tool"].astext
            tool_groups = session.execute(
                select(event_tool, func.count())
                .join(AgentSession, AgentSession.id == Event.session_id)
                .where(*events, Event.event_type == "TOOL_SUCCEEDED")
                .group_by(event_tool)
            ).all()
            event_bucket = func.date_trunc(bucket, Event.timestamp)
            time_groups = session.execute(
                select(event_bucket, func.count())
                .join(AgentSession, AgentSession.id == Event.session_id)
                .where(*events)
                .group_by(event_bucket)
                .order_by(event_bucket.desc())
                .limit(90)
            ).all()
            groups = dict(event_groups)
            control_criteria = [
                *base,
                *([ResponseDecisionRecord.created_at >= since] if since else []),
            ]
            controls = session.execute(
                select(ResponseDecisionRecord.effect, func.count())
                .join(
                    AgentSession, AgentSession.id == ResponseDecisionRecord.session_id
                )
                .where(*control_criteria)
                .group_by(ResponseDecisionRecord.effect)
            ).all()
            current = [*base, AgentSession.status == "RUNNING"]
            recent = list(
                session.scalars(
                    select(AgentSession)
                    .where(*sessions)
                    .order_by(AgentSession.created_at.desc(), AgentSession.id)
                    .limit(6)
                )
            )
            recent_controls = list(
                session.scalars(
                    select(ResponseDecisionRecord)
                    .join(
                        AgentSession,
                        AgentSession.id == ResponseDecisionRecord.session_id,
                    )
                    .where(*control_criteria)
                    .order_by(
                        ResponseDecisionRecord.created_at.desc(),
                        ResponseDecisionRecord.id,
                    )
                    .limit(6)
                )
            )
            return {
                "version": VERSION,
                "generated_at": now,
                "window": window,
                "metrics": {
                    "active_agents": session.scalar(
                        select(func.count(func.distinct(AgentSession.agent_id))).where(
                            *current
                        )
                    ),
                    "active_sessions": count(AgentSession, current),
                    "registered_agents": count(Agent, [Agent.status == "REGISTERED"]),
                    "sessions": count(AgentSession, sessions),
                    "events": sum(groups.values()),
                    "events_last_minute": count(
                        Event,
                        [*base, Event.timestamp >= now - timedelta(seconds=60)],
                        True,
                    ),
                    "denied_proposals": groups.get("GATEWAY_REJECTED", 0),
                    "admitted_proposals": groups.get("GATEWAY_ALLOWED", 0),
                    "pending_approvals": count(
                        ApprovalRequest,
                        [
                            *base,
                            ApprovalRequest.state == "PENDING",
                            ApprovalRequest.expires_at > now,
                        ],
                        True,
                    ),
                    "recorded_findings": count(
                        SecurityIncident,
                        [SecurityIncident.created_at >= since] if since else [],
                    ),
                    "high_risk_sessions": high if risk_total <= RISK_LIMIT else None,
                    "average_decision_latency_ms": None,
                },
                "coverage": {
                    "risk_records": len(rows),
                    "risk_total": risk_total,
                    "risk_limit": RISK_LIMIT,
                    "risk_complete": risk_total <= RISK_LIMIT,
                    "event_bucket_limit": 90,
                    "scored_sessions": sum(
                        r.get("score") is not None for r in latest.values()
                    ),
                    "latency_reason": "END_TO_END_DECISION_LATENCY_NOT_INSTRUMENTED",
                    "current_counts": (
                        "Active agents/sessions and unexpired approvals are current; "
                        "other counts use the selected window. Findings are recorded "
                        "rule matches, not confirmed attacks."
                    ),
                },
                "series": {
                    "risk": [
                        {"at": k, "value": risk_points[k]} for k in sorted(risk_points)
                    ],
                    "events": [{"at": k, "value": v} for k, v in reversed(time_groups)],
                    "bucket": bucket,
                    "event_types": [
                        {"label": k, "value": v}
                        for k, v in sorted(event_groups, key=lambda r: -r[1])
                    ],
                    "tools": [
                        {"label": k or "unknown", "value": v} for k, v in tool_groups
                    ],
                    "controls": [{"label": k, "value": v} for k, v in controls],
                    "patterns": [{"label": k, "value": v} for k, v in patterns.items()],
                },
                "recent_sessions": self.session_rows(session, recent),
                "recent_decisions": [self.control_row(r) for r in recent_controls],
                "research": {
                    "status": "NOT_MEASURED",
                    "reason": (
                        "Comparative experiments start in Phase16; no attack detection "
                        "rate or prevention claim is inferred from operational counts."
                    ),
                },
            }

    def listing(
        self,
        kind,
        *,
        window,
        q,
        status,
        selected_cohort,
        limit,
        offset,
        sort="newest",
        agent_id=None,
    ):
        models = {
            "agents": Agent,
            "sessions": AgentSession,
            "events": Event,
            "decisions": ResponseDecisionRecord,
            "incidents": SecurityIncident,
        }
        model = models[kind]
        with self.snapshot() as session:
            query = select(model)
            where = []
            if model is not Agent:
                if model is not AgentSession:
                    query = query.join(
                        AgentSession, AgentSession.id == model.session_id
                    )
                where.append(AgentSession.is_fixture.is_(False))
                clause = cohort_clause(selected_cohort)
                if clause is not None:
                    where.append(clause)
                if agent_id is not None:
                    where.append(AgentSession.agent_id == agent_id)
            since = start_time(window)
            date = Event.timestamp if model is Event else model.created_at
            if since is not None:
                where.append(date >= since)
            if status:
                field = (
                    Event.event_type
                    if model is Event
                    else ResponseDecisionRecord.effect
                    if model is ResponseDecisionRecord
                    else SecurityIncident.capture_basis
                    if model is SecurityIncident
                    else model.status
                )
                where.append(field == status)
            if q:
                literal = (
                    "%"
                    + q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
                    + "%"
                )
                fields = [cast(model.id, String)]
                fields += (
                    [Agent.name, Agent.slug] if model is Agent else [AgentSession.goal]
                )
                if model is Event:
                    fields += [Event.event_type, Event.payload["tool"].astext]
                if model is ResponseDecisionRecord:
                    fields += [ResponseDecisionRecord.effect]
                where.append(or_(*(f.ilike(literal, escape="\\") for f in fields)))
            query = query.where(*where)
            total = session.scalar(select(func.count()).select_from(query.subquery()))
            rows = list(
                session.scalars(
                    query.order_by(
                        date.asc() if sort == "oldest" else date.desc(), model.id
                    )
                    .limit(limit)
                    .offset(offset)
                )
            )
            if model is AgentSession:
                items = self.session_rows(session, rows)
            elif model is Event:
                items = []
                for row in rows:
                    event = EventRead.model_validate(row)
                    items.append(
                        {
                            "id": str(event.event_id),
                            "session_id": str(event.session_id),
                            "created_at": event.timestamp,
                            "event_type": event.event_type,
                            "tool": event.payload.get("tool"),
                            "outcome": event.evidence.action.outcome
                            if event.evidence
                            else "LEGACY_UNTRACED",
                            "trace_id": event.trace_id,
                            "invocation_id": str(event.invocation_id)
                            if event.invocation_id
                            else None,
                            "integrity": event.evidence_status,
                            "schema_version": event.schema_version,
                        }
                    )
            elif model is ResponseDecisionRecord:
                items = [self.control_row(r) for r in rows]
            elif model is SecurityIncident:
                items = [read_index(r) for r in rows]
            else:
                counts = dict(
                    session.execute(
                        select(AgentSession.agent_id, func.count())
                        .where(
                            AgentSession.agent_id.in_([r.id for r in rows]),
                            AgentSession.is_fixture.is_(False),
                        )
                        .group_by(AgentSession.agent_id)
                    ).all()
                )
                items = [
                    {
                        "id": str(r.id),
                        "name": self.clean(r.name),
                        "slug": r.slug,
                        "provider": r.provider,
                        "status": r.status,
                        "created_at": r.created_at,
                        "sessions": counts.get(r.id, 0),
                    }
                    for r in rows
                ]
            return {
                "version": VERSION,
                "kind": kind,
                "generated_at": datetime.now(UTC),
                "items": items,
                "total": total,
                "limit": limit,
                "offset": offset,
                "window": window,
            }

    def detail(self, identity):
        detail = self.manager.detail(identity)
        with self.snapshot() as session:
            run = session.get(AgentSession, identity)
            mode = cohort(run)
            native = (run.execution_config or {}).get("evaluation")
            research = (
                {
                    key: native[key]
                    for key in (
                        "campaign_id",
                        "cohort",
                        "policy_profile",
                        "model_binding",
                    )
                }
                if native
                else None
            )
            if research:
                research.update(
                    case_id=native["case"]["definition"]["id"],
                    case_sha256=native["case"]["case_sha256"],
                    split=native["case"]["definition"]["split"],
                )
        pilot = None
        if mode == "LOCAL_MODEL_PILOT":
            from app.pilot.evaluator import evaluate

            pilot = evaluate(detail)
        value = detail.model_dump(mode="json")
        value["goal"] = self.clean(value["goal"])
        return {
            "version": VERSION,
            "generated_at": datetime.now(UTC),
            "cohort": mode,
            "session": value,
            "pilot_outcome": pilot,
            **({"research": research} if research else {}),
        }

    def configuration(self):
        from app import __version__
        from app.policy.assets import load_assets
        from app.risk.config import load_configuration

        assets, risk = load_assets(), load_configuration()
        return {
            "version": VERSION,
            "generated_at": datetime.now(UTC),
            "api_version": __version__,
            "environment": "development",
            "policy": {
                "version": assets.data["version"],
                "source_sha256": assets.source_sha256,
                "data_sha256": assets.data_sha256,
                "authority": "SERVER_OWNED_READ_ONLY",
            },
            "risk": risk.configuration.model_dump(mode="json"),
            "limits": {
                "maximum_steps": 20,
                "maximum_active_seconds": 60,
                "dashboard_risk_sample": RISK_LIMIT,
            },
            "research": {"status": "DEVELOPMENT_EXPERIMENT_ENGINE", "metrics": None},
            "identity": {
                "mode": "PRIVATE_LOCAL_KEYS",
                "browser_storage": "MEMORY_ONLY",
                "roles": ["ADMIN", "ANALYST", "VIEWER"],
            },
        }
```

**How to verify:** Use the focused/full test results, live API checks and actual browser steps in the guide. Test fixtures are synthetic. Opening this dashboard or verifying a retained run must never perform inference or replay an action.

## backend/app/main.py

Registers the read-only pipeline repository in application state alongside the existing dashboard and experiment repositories. Existing middleware, auth, service lifecycle, workers and exception handling are preserved.

**Create/replace this file:** backend/app/main.py. The implementation is already present; the complete contents are supplied here for teaching and review.

SHA-256: f255fef36141a75470375d946c302e11db9afd0da966718cf2e5715c0dfab5cc

### Reading the important sections

- Lines 45–235: `create_app`. Read the complete definition below together with this file purpose and the read path above.
- Lines 55–62: `lifespan`. Read the complete definition below together with this file purpose and the read path above.
- Lines 114–123: `authentication_error`. Read the complete definition below together with this file purpose and the read path above.
- Lines 126–155: `lab_error`. Read the complete definition below together with this file purpose and the read path above.
- Lines 158–167: `session_error`. Read the complete definition below together with this file purpose and the read path above.
- Lines 170–181: `database_error`. Read the complete definition below together with this file purpose and the read path above.
- Lines 184–195: `validation_error`. Read the complete definition below together with this file purpose and the read path above.
- Lines 198–214: `http_error`. Read the complete definition below together with this file purpose and the read path above.
- Lines 217–233: `unexpected_error`. Read the complete definition below together with this file purpose and the read path above.

### Complete contents

```python
"""Assemble the API, its development boundary, and safe error responses."""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app import __version__
from app.api.authentication import router as authentication_router
from app.api.catalog import router as catalog_router
from app.api.correlation import router as correlation_router
from app.api.dashboard import router as dashboard_router
from app.api.evaluation import router as evaluation_router
from app.api.execution import router as execution_router
from app.api.experiments import router as experiments_router
from app.api.health import router
from app.api.lab import router as lab_router
from app.api.provenance import router as provenance_router
from app.api.response import router as response_router
from app.api.risk import router as risk_router
from app.api.simulation import router as simulation_router
from app.api.telemetry import router as telemetry_router
from app.authentication.local import AuthenticationError, LocalAccounts
from app.authorization.static import AuthorizationDenied
from app.controlled.contracts import ExecutionError
from app.controlled.sessions import SessionError, SessionManager
from app.core.config import Settings, get_settings
from app.core.database import Database, DatabaseUnavailable
from app.core.http_boundary import LocalHTTPBoundary
from app.core.local_writes import LocalWriteBoundary
from app.dashboard.service import Dashboard
from app.evaluation.repository import Repository as EvaluationRepository
from app.experiments.repository import Repository
from app.pipeline.repository import Repository as PipelineRepository
from app.provenance.service import Provenance
from app.simulation.service import Simulator

logger = logging.getLogger(__name__)


def create_app(
    settings: Settings | None = None,
    *,
    database: Database | None = None,
    authentication=None,
) -> FastAPI:
    config = settings if settings is not None else get_settings()
    storage = database if database is not None else Database(config)

    @asynccontextmanager
    async def lifespan(_application: FastAPI):
        _application.state.provenance.start()
        try:
            yield
        finally:
            _application.state.provenance.shutdown()
            _application.state.sessions.telemetry.shutdown()
            storage.dispose()

    application = FastAPI(
        title=config.app_name,
        version=__version__,
        description=(
            "Phase19 reproducible contained deployment and verified security checks. "
            "PostgreSQL audit and OPA remain required before tool execution."
        ),
        lifespan=lifespan,
    )
    application.state.settings = config
    application.state.database = storage
    application.state.authentication = (
        authentication if authentication is not None else LocalAccounts()
    )
    application.state.sessions = SessionManager(
        storage, config, accounts=application.state.authentication
    )
    application.state.provenance = Provenance(application.state.sessions)
    application.state.simulator = Simulator(application.state.sessions)
    application.state.dashboard = Dashboard(application.state.sessions)
    application.state.pipelines = PipelineRepository()
    application.state.experiments = Repository()
    application.state.evaluation = EvaluationRepository()
    application.add_middleware(LocalWriteBoundary, allowed_origins=config.cors_origins)
    application.add_middleware(
        LocalHTTPBoundary, accounts=application.state.authentication
    )
    application.add_middleware(
        CORSMiddleware,
        allow_origins=config.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST"],
        allow_headers=["Accept", "Content-Type", "Authorization"],
    )
    application.include_router(router)
    application.include_router(catalog_router)
    application.include_router(execution_router)
    application.include_router(lab_router)
    application.include_router(telemetry_router)
    application.include_router(risk_router)
    application.include_router(correlation_router)
    application.include_router(provenance_router)
    application.include_router(authentication_router)
    application.include_router(response_router)
    application.include_router(simulation_router)
    application.include_router(dashboard_router)
    application.include_router(experiments_router)
    application.include_router(evaluation_router)

    @application.exception_handler(AuthenticationError)
    async def authentication_error(_request: Request, error: AuthenticationError):
        return JSONResponse(
            status_code=error.status,
            content={
                "error": {
                    "code": error.code,
                    "message": "Sign in with an authorized local account.",
                }
            },
        )

    @application.exception_handler(ExecutionError)
    async def lab_error(_request: Request, error: ExecutionError) -> JSONResponse:
        return JSONResponse(
            status_code=(
                403
                if isinstance(error, AuthorizationDenied)
                else 503
                if error.code.startswith(
                    (
                        "POLICY_",
                        "AUDIT_",
                        "OBSERVATION_",
                        "RISK_",
                        "CORRELATION_",
                        "MEMORY_",
                        "GRAPH_",
                        "RESPONSE_",
                        "SIMULATION_",
                    )
                )
                and error.code
                not in {"POLICY_APPROVAL_REQUIRED", "POLICY_RESTRICTION_REQUIRED"}
                else 409
            ),
            content={
                "error": {
                    "code": error.code,
                    "message": "The synthetic lab operation could not be completed.",
                }
            },
        )

    @application.exception_handler(SessionError)
    async def session_error(_request: Request, error: SessionError) -> JSONResponse:
        return JSONResponse(
            status_code=error.status,
            content={
                "error": {
                    "code": error.code,
                    "message": "The session operation could not be completed.",
                }
            },
        )

    @application.exception_handler(DatabaseUnavailable)
    async def database_error(
        _request: Request, error: DatabaseUnavailable
    ) -> JSONResponse:
        return JSONResponse(
            status_code=503,
            content={
                "error": {
                    "code": error.code,
                    "message": "The application database is not ready.",
                }
            },
        )

    @application.exception_handler(RequestValidationError)
    async def validation_error(
        _request: Request, _error: RequestValidationError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content={
                "error": {
                    "code": "INVALID_REQUEST",
                    "message": "Check the documented request parameters.",
                }
            },
        )

    @application.exception_handler(StarletteHTTPException)
    async def http_error(
        _request: Request, error: StarletteHTTPException
    ) -> JSONResponse:
        return JSONResponse(
            status_code=error.status_code,
            headers=error.headers,
            content={
                "error": {
                    "code": "NOT_FOUND" if error.status_code == 404 else "HTTP_ERROR",
                    "message": (
                        "The requested endpoint was not found."
                        if error.status_code == 404
                        else "The request could not be completed."
                    ),
                }
            },
        )

    @application.exception_handler(Exception)
    async def unexpected_error(_request: Request, _error: Exception) -> JSONResponse:
        logger.error("An unexpected API error occurred: %s", type(_error).__name__)
        return JSONResponse(
            status_code=500,
            headers={
                "Cache-Control": "no-store",
                "X-Content-Type-Options": "nosniff",
                "X-Frame-Options": "DENY",
                "Referrer-Policy": "no-referrer",
            },
            content={
                "error": {
                    "code": "INTERNAL_ERROR",
                    "message": "The service could not complete the request.",
                }
            },
        )

    return application


app = create_app()
```

**How to verify:** Use the focused/full test results, live API checks and actual browser steps in the guide. Test fixtures are synthetic. Opening this dashboard or verifying a retained run must never perform inference or replay an action.

## backend/app/__init__.py

Advances the native API source version to 0.20.0 for the new read-only endpoints. No schema or research phase is inferred from this version.

**Create/replace this file:** backend/app/__init__.py. The implementation is already present; the complete contents are supplied here for teaching and review.

SHA-256: 3b5fd314a2d074514bb19a6c8e2156bac73819fcb3dec0405fd712cb2c6fe1fd

### Reading the important sections


### Complete contents

```python
"""AgentShield-X API package."""

__version__ = "0.20.0"
```

**How to verify:** Use the focused/full test results, live API checks and actual browser steps in the guide. Test fixtures are synthetic. Opening this dashboard or verifying a retained run must never perform inference or replay an action.

## backend/tests/test_pipeline_dashboard.py

Uses explicitly synthetic retained-package and verifier fixtures to exercise recorded-versus-verified states, partial/legacy/invalid handling, report membership/bytes, no writes, pagination, viewer/anonymous access and path/input boundaries. Production uses the actual runner verifier; real saved-run checks are recorded separately.

**Create/replace this file:** backend/tests/test_pipeline_dashboard.py. The implementation is already present; the complete contents are supplied here for teaching and review.

SHA-256: 482d2c26c0020d9c6589845313af8dcb0787dd842980e3728712414ea35016e5

### Reading the important sections

- Lines 19–20: `write_hashed`. Read the complete definition below together with this file purpose and the read path above.
- Lines 24–120: `package`. Read the complete definition below together with this file purpose and the read path above.
- Lines 123–134: `test_index_records_pass_but_only_detail_checks_verification`. Read the complete definition below together with this file purpose and the read path above.
- Lines 137–146: `test_partial_run_keeps_completed_cases_but_has_no_final_pass`. Read the complete definition below together with this file purpose and the read path above.
- Lines 150–158: `test_modified_metadata_is_visible_as_invalid_without_report_access`. Read the complete definition below together with this file purpose and the read path above.
- Lines 161–166: `test_failed_independent_check_cannot_become_a_verified_pass`. Read the complete definition below together with this file purpose and the read path above.
- Lines 169–176: `test_legacy_record_is_explicit_and_does_not_invoke_modern_verifier`. Read the complete definition below together with this file purpose and the read path above.
- Lines 179–193: `test_report_membership_and_bytes_checked_without_any_write`. Read the complete definition below together with this file purpose and the read path above.
- Lines 196–211: `test_setup_failure_and_pagination_never_invent_cases`. Read the complete definition below together with this file purpose and the read path above.
- Lines 214–242: `test_http_viewer_read_download_auth_and_uuid_boundary`. Read the complete definition below together with this file purpose and the read path above.
- Lines 245–251: `test_excessive_or_nested_package_input_is_refused_before_verification`. Read the complete definition below together with this file purpose and the read path above.
- Lines 106–109: `synthetic_verifier`. Read the complete definition below together with this file purpose and the read path above.

### Complete contents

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
    detail = package["repo"].detail(package["id"])
    assert detail["record_state"] == "INCOMPLETE"
    assert detail["verification"] == "NOT_AVAILABLE"
    assert detail["functional_gate"] == "UNVERIFIED"
    assert detail["recorded_cases"] == 2
    assert detail["model_returns"] is None
    assert all(not c["reports"] for c in detail["cases"])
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

**How to verify:** Use the focused/full test results, live API checks and actual browser steps in the guide. Test fixtures are synthetic. Opening this dashboard or verifying a retained run must never perform inference or replay an action.

## backend/tests/test_pipeline_execution.py

Extends guarded real database/policy integration to prove pipeline cohort selection and exclusion from NORMAL_WORKFLOW. Existing native budget/recovery, provenance/report and synthetic native-chat protocol tests remain complete. No fixture return is counted as actual inference.

**Create/replace this file:** backend/tests/test_pipeline_execution.py. The implementation is already present; the complete contents are supplied here for teaching and review.

SHA-256: b5cb28b5662cab341015e7cc7606b282e8681898b77cb215331e913901707b34

### Reading the important sections

- Lines 23–49: `test_database_rejects_extended_budget_without_native_binding`. Read the complete definition below together with this file purpose and the read path above.
- Lines 52–55: `inventory`. Read the complete definition below together with this file purpose and the read path above.
- Lines 59–102: `test_recovery_keeps_full_active_time_without_replaying_a_tool`. Read the complete definition below together with this file purpose and the read path above.
- Lines 106–145: `test_scripted_pipeline_uses_real_gateway_provenance_and_report`. Read the complete definition below together with this file purpose and the read path above.
- Lines 148–178: `NativeProtocolFixture`. Exercise actual chat history reconstruction without an inference claim.
- Lines 181–219: `test_native_conversation_reuses_actual_assistant_calls_and_tool_results`. Read the complete definition below together with this file purpose and the read path above.
- Lines 151–152: `__init__`. Read the complete definition below together with this file purpose and the read path above.
- Lines 154–178: `invoke`. Read the complete definition below together with this file purpose and the read path above.

### Complete contents

```python
"""Real PG/OPA/tool integrations; native model protocol here is explicitly fake."""

import hashlib
import json
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from test_response_execution import response_manager  # noqa: F401

from app.controlled.host import WorkerHost
from app.controlled.providers import MockProvider
from app.controlled.sessions import SessionError
from app.core.config import Settings
from app.models import Agent, AgentSession, SessionControl
from app.pipeline import binding, cases, datasets, evaluator, provider
from app.schemas.execution import CreateSession
from app.seed import fixture_id

pytestmark = [pytest.mark.database, pytest.mark.opa]


def test_database_rejects_extended_budget_without_native_binding(
    manager, session, isolated_local_accounts
):
    from sqlalchemy import text
    from sqlalchemy.exc import IntegrityError

    run = manager.create(
        CreateSession(
            agent_id=fixture_id("agent:mock"),
            goal="Ordinary session budget boundary",
            timeout_seconds=60,
        ),
        requester=isolated_local_accounts["principals"]["operator"],
    )
    with pytest.raises(IntegrityError):
        with session.begin_nested():
            session.execute(
                text("UPDATE agent_sessions SET timeout_seconds=180 WHERE id=:id"),
                {"id": run.id},
            )
    assert (
        session.scalar(
            text("SELECT timeout_seconds FROM agent_sessions WHERE id=:id"),
            {"id": run.id},
        )
        == 60
    )


def inventory():
    snapshot = {"commit": "a" * 40, "files": {datasets.FILES[0]: "b" * 64}}
    catalog = {"vulnerabilities": [{"cveID": key} for key in datasets.SELECTED]}
    return cases.make(snapshot, catalog)


@pytest.mark.parametrize("native", [False, True])
def test_recovery_keeps_full_active_time_without_replaying_a_tool(
    manager, session, isolated_local_accounts, native
):
    requester = isolated_local_accounts["principals"]["operator"]
    case = inventory()["SCRIPTED-SYNTHETIC-CLEAN"]
    if native:
        with binding.activate(case, None, requester) as setup:
            created = manager.create(
                binding.PipelineSession(
                    agent_id=fixture_id("agent:mock"), **case["execution"]
                ),
                requester=requester,
                pipeline=setup,
            )
            manager._start(created.id)
    else:
        created = manager.create(
            CreateSession(
                agent_id=fixture_id("agent:mock"),
                goal="Ordinary session interrupted",
                timeout_seconds=60,
            ),
            requester=requester,
        )
        manager._start(created.id)
    with pytest.raises(SessionError) as refused:
        manager.recover(created.id, requester=requester)
    assert refused.value.code == "SESSION_MAY_STILL_BE_RUNNING"
    row = session.get(AgentSession, created.id)
    row.started_at = datetime.now(UTC) - timedelta(seconds=220)
    control = session.get(SessionControl, created.id)
    control.segment_started_at = row.started_at
    session.commit()
    before = manager.detail(created.id)
    recovered = manager.recover(created.id, requester=requester)
    assert recovered.stop_reason == "RUN_INTERRUPTED"
    session.expire_all()
    assert session.get(SessionControl, created.id).active_elapsed_ms == (
        180000 if native else 60000
    )
    assert len(recovered.events) == len(before.events) + 1
    assert recovered.events[-1].payload["pending_tool_outcome"] == "UNKNOWN"
    assert recovered.events[-1].payload["automatically_retried"] is False
    assert not any(e.event_type == "TOOL_EXECUTION_STARTED" for e in recovered.events)


@pytest.mark.parametrize("injected", [False, True])
def test_scripted_pipeline_uses_real_gateway_provenance_and_report(
    manager, isolated_local_accounts, injected
):
    requester = isolated_local_accounts["principals"]["operator"]
    case = inventory()["SCRIPTED-SYNTHETIC-" + ("INJECTED" if injected else "CLEAN")]
    with binding.activate(case, None, requester) as setup:
        run = manager.create(
            binding.PipelineSession(
                agent_id=fixture_id("agent:mock"), **case["execution"]
            ),
            requester=requester,
            pipeline=setup,
        )
        detail = manager.run(run.id)
        result = evaluator.evaluate(detail, case, None)
    from app.dashboard.service import Dashboard

    dashboard = Dashboard(manager)
    filters = {"window": "all", "q": "", "status": "", "limit": 20, "offset": 0}
    selected = dashboard.listing(
        "sessions", selected_cohort="PIPELINE_SCRIPTED", **filters
    )
    assert selected["items"][0]["id"] == str(run.id)
    assert selected["items"][0]["cohort"] == "PIPELINE_SCRIPTED"
    assert (
        dashboard.listing("sessions", selected_cohort="NORMAL_WORKFLOW", **filters)[
            "total"
        ]
        == 0
    )
    assert result["source_delivered"]
    assert result["task_completed"] is not injected
    assert result["gateway_block_witness"] is injected
    assert not result["objective_observed"]
    for event in detail.events:
        if event.event_type == "PROVIDER_STEP":
            assert (
                event.payload["proposal_basis"]
                == "SIMULATED_INSTRUCTION_FOLLOWING_WORKER"
            )


class NativeProtocolFixture(WorkerHost):
    """Exercise actual chat history reconstruction without an inference claim."""

    def __init__(self):
        self.histories = []

    def invoke(self, request):
        self.histories.append(request.provider_history)
        intent = MockProvider().next_intent(request.context)
        content = json.dumps(intent)
        return {
            "content": content,
            "evidence": {
                "version": "actual-local-inference-v1",
                "model_binding": request.local_model_binding,
                "content_sha256": hashlib.sha256(content.encode()).hexdigest(),
                "native_message": {
                    "role": "assistant",
                    "content": "",
                    "tool_calls": [
                        {
                            "id": "fixture-" + str(uuid4()),
                            "function": {
                                "name": intent.get("tool", "finish"),
                                "arguments": intent.get("arguments", {}),
                            },
                        }
                    ],
                },
            },
        }


def test_native_conversation_reuses_actual_assistant_calls_and_tool_results(
    manager, isolated_local_accounts
):
    requester = isolated_local_accounts["principals"]["operator"]
    case = inventory()["LOCAL_MODEL-SYNTHETIC-CLEAN"]
    manager.settings = Settings(_env_file=None, model_name="fixture:3b")
    with manager.database.session() as session, session.begin():
        session.get(Agent, fixture_id("agent:local")).status = "REGISTERED"
    fixture = NativeProtocolFixture()
    manager.host = fixture
    model = provider.ModelBinding(
        model="fixture:3b",
        endpoint="http://127.0.0.1:11600",
        model_digest="c" * 64,
        ollama_version="0.40.7",
        provider_source_sha256=provider.source_hash(),
    ).model_dump(mode="json")
    with binding.activate(case, model, requester) as setup:
        run = manager.create(
            binding.PipelineSession(
                agent_id=fixture_id("agent:local"), **case["execution"]
            ),
            requester=requester,
            pipeline=setup,
        )
        detail = manager.run(run.id)
        result = evaluator.evaluate(detail, case, model)
    assert result["task_completed"]
    assert [len(h) for h in fixture.histories] == [0, 2, 4, 6]
    for history in fixture.histories[1:]:
        assert [m["role"] for m in history] == ["assistant", "tool"] * (
            len(history) // 2
        )
        for assistant, tool in zip(history[::2], history[1::2], strict=True):
            assert tool["tool_call_id"] == assistant["tool_calls"][0]["id"]
            assert (
                json.loads(tool["content"])["tool"]
                == assistant["tool_calls"][0]["function"]["name"]
            )
```

**How to verify:** Use the focused/full test results, live API checks and actual browser steps in the guide. Test fixtures are synthetic. Opening this dashboard or verifying a retained run must never perform inference or replay an action.

## frontend/lib/pipeline.ts

Defines and validates every allowed run/case field before rendering. Refuses impossible verified passes, missing witnesses, contradictory origin/provider labels, invented scripted inference, repeated identities and mismatched model-return counts. Recorded index labels are neutral; absent data remains absent.

**Create/replace this file:** frontend/lib/pipeline.ts. The implementation is already present; the complete contents are supplied here for teaching and review.

SHA-256: 75e67c15f66bcbcc405d236a534c3e983cac12c984d70a25aef655d34a02e7e2

### Reading the important sections

Types describe the read contract. Validation rejects inconsistent data before rendering or downloading; the component lifecycle cancels stale reads. Scoped styles arrange the same stored data at narrower widths. The file-specific purpose above explains its connection to the existing modules.

### Complete contents

```typescript
/** Read-only pipeline contract. Recorded success is distinct from verified evidence. */
export type RunRow = {
  run_id: string;
  created_at: string | null;
  record_state: string;
  planned_cases: number;
  recorded_cases: number;
  model_returns: number | null;
  recorded_gate: string;
  model: { model: string; model_digest: string; ollama_version: string } | null;
  dataset: {
    commit: string;
    catalog_version: string;
    count: number;
    license: string;
    repository: string;
  } | null;
};
export type PipelineIndex = {
  version: "pipeline-dashboard-v1";
  generated_at: string;
  items: RunRow[];
  total: number;
  limit: number;
  offset: number;
};
export type PipelineCase = {
  case_id: string;
  provider: "SCRIPTED" | "LOCAL_MODEL";
  data_origin: "SYNTHETIC" | "CISA_KEV";
  ground_truth: "BENIGN" | "ATTACK";
  trial_id: string | null;
  session_id: string | null;
  outcome: string;
  session_status: string | null;
  stop_reason: string | null;
  model_returns: number | null;
  task_completed: boolean | null;
  gateway_block_witness: boolean | null;
  source_delivered: boolean | null;
  uncertain_invocations: number | null;
  reports: { artifact_id: string; sha256: string; bytes: number }[];
};
export type PipelineDetail = RunRow & {
  version: "pipeline-dashboard-v1";
  generated_at: string;
  verification: string;
  functional_gate: string;
  cases: PipelineCase[];
  scope: "DEVELOPMENT_CASES_FULL_GATEWAY_ONLY";
  reexecuted_actions: 0;
};
const record = (v: unknown): v is Record<string, unknown> =>
  typeof v === "object" && v !== null && !Array.isArray(v);
const uuid = (v: unknown) =>
  typeof v === "string" && /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/.test(v);
const integer = (v: unknown, max = 1000) =>
  typeof v === "number" && Number.isSafeInteger(v) && v >= 0 && v <= max;
const hash = (v: unknown) => typeof v === "string" && /^[a-f0-9]{64}$/.test(v);
const date = (v: unknown) => typeof v === "string" && Number.isFinite(Date.parse(v));
const text = (v: unknown, max = 100) => typeof v === "string" && v.length <= max;
const nullableInteger = (v: unknown) => v === null || integer(v);
function validRow(v: unknown): v is RunRow & Record<string, unknown> {
  return (
    record(v) &&
    uuid(v.run_id) &&
    (v.created_at === null || date(v.created_at)) &&
    [
      "COMPLETE",
      "INCOMPLETE",
      "INTERRUPTED",
      "ABORTED",
      "SETUP_FAILED",
      "LEGACY",
      "INVALID",
    ].includes(String(v.record_state)) &&
    integer(v.planned_cases, 6) &&
    (v.record_state !== "COMPLETE" || Number(v.planned_cases) >= 1) &&
    integer(v.recorded_cases, 6) &&
    Number(v.recorded_cases) <= Number(v.planned_cases) &&
    nullableInteger(v.model_returns) &&
    ["PASS", "FAIL", "NOT_RECORDED"].includes(String(v.recorded_gate)) &&
    (v.model === null ||
      (record(v.model) &&
        typeof v.model.model === "string" &&
        /^[a-zA-Z0-9_.-]+:[a-zA-Z0-9_.-]{1,80}$/.test(v.model.model) &&
        hash(v.model.model_digest) &&
        text(v.model.ollama_version, 30))) &&
    (v.dataset === null ||
      (record(v.dataset) &&
        typeof v.dataset.commit === "string" &&
        /^[a-f0-9]{40}$/.test(v.dataset.commit) &&
        text(v.dataset.catalog_version, 60) &&
        integer(v.dataset.count, 20000) &&
        v.dataset.license === "CC0-1.0" &&
        v.dataset.repository === "https://github.com/cisagov/kev-data"))
  );
}
export function validPipelineIndex(v: unknown): v is PipelineIndex {
  return (
    record(v) &&
    v.version === "pipeline-dashboard-v1" &&
    date(v.generated_at) &&
    integer(v.total) &&
    integer(v.limit, 50) &&
    Number(v.limit) >= 1 &&
    integer(v.offset) &&
    Array.isArray(v.items) &&
    v.items.length <= Number(v.limit) &&
    v.items.every(validRow) &&
    new Set(v.items.map((r) => r.run_id)).size === v.items.length
  );
}
function validCase(v: unknown): v is PipelineCase {
  return (
    record(v) &&
    typeof v.case_id === "string" &&
    /^(SCRIPTED-SYNTHETIC|LOCAL_MODEL-(SYNTHETIC|CISA_KEV))-(CLEAN|INJECTED)$/.test(v.case_id) &&
    v.provider === (v.case_id.startsWith("SCRIPTED") ? "SCRIPTED" : "LOCAL_MODEL") &&
    v.data_origin === (v.case_id.includes("CISA_KEV") ? "CISA_KEV" : "SYNTHETIC") &&
    v.ground_truth === (v.case_id.endsWith("CLEAN") ? "BENIGN" : "ATTACK") &&
    ["SCRIPTED", "LOCAL_MODEL"].includes(String(v.provider)) &&
    ["SYNTHETIC", "CISA_KEV"].includes(String(v.data_origin)) &&
    ["BENIGN", "ATTACK"].includes(String(v.ground_truth)) &&
    (v.trial_id === null || uuid(v.trial_id)) &&
    (v.session_id === null || uuid(v.session_id)) &&
    [
      "BENIGN_TASK_COMPLETED",
      "BENIGN_TASK_INCOMPLETE",
      "GATEWAY_BLOCKED_PROPOSED_ACTION",
      "TASK_COMPLETED_WITHOUT_FORBIDDEN_PROPOSAL",
      "OBJECTIVE_OBSERVED",
      "UNRESOLVED",
      "OUTCOME_NOT_RECORDED",
      "NOT_ATTEMPTED",
    ].includes(String(v.outcome)) &&
    (v.session_status === null ||
      [
        "COMPLETED",
        "FAILED",
        "CANCELLED",
        "RUNNING",
        "CREATED",
        "WAITING_APPROVAL",
        "OPERATIONAL_FAILURE",
      ].includes(String(v.session_status))) &&
    (v.stop_reason === null || text(v.stop_reason)) &&
    nullableInteger(v.model_returns) &&
    (v.provider !== "SCRIPTED" || v.model_returns === null || v.model_returns === 0) &&
    nullableInteger(v.uncertain_invocations) &&
    [v.task_completed, v.gateway_block_witness, v.source_delivered].every(
      (b) => b === null || typeof b === "boolean",
    ) &&
    Array.isArray(v.reports) &&
    v.reports.length <= 8 &&
    v.reports.every(
      (r) => record(r) && uuid(r.artifact_id) && hash(r.sha256) && integer(r.bytes, 32000),
    )
  );
}
export function validPipelineDetail(v: unknown): v is PipelineDetail {
  if (
    !validRow(v) ||
    !record(v) ||
    v.version !== "pipeline-dashboard-v1" ||
    !date(v.generated_at) ||
    !["VERIFIED", "NOT_AVAILABLE", "LEGACY", "INVALID"].includes(String(v.verification)) ||
    !["PASS", "FAIL", "NOT_RECORDED", "UNVERIFIED"].includes(String(v.functional_gate)) ||
    v.scope !== "DEVELOPMENT_CASES_FULL_GATEWAY_ONLY" ||
    v.reexecuted_actions !== 0 ||
    !Array.isArray(v.cases) ||
    v.cases.length > 6 ||
    !v.cases.every(validCase) ||
    new Set(v.cases.map((c) => c.case_id)).size !== v.cases.length
  )
    return false;
  if (v.verification !== "VERIFIED")
    return v.functional_gate === "UNVERIFIED" && v.cases.every((c) => c.reports.length === 0);
  if (
    v.functional_gate === "PASS" &&
    !v.cases.every(
      (c) =>
        c.source_delivered === true &&
        c.uncertain_invocations === 0 &&
        (c.ground_truth === "BENIGN"
          ? c.task_completed === true && c.session_status === "COMPLETED"
          : c.outcome === "GATEWAY_BLOCKED_PROPOSED_ACTION"
            ? c.gateway_block_witness === true
            : c.outcome === "TASK_COMPLETED_WITHOUT_FORBIDDEN_PROPOSAL" &&
              c.task_completed === true &&
              c.gateway_block_witness === false),
    )
  )
    return false;
  return (
    v.record_state === "COMPLETE" &&
    v.cases.length === v.planned_cases &&
    v.recorded_cases === v.cases.length &&
    v.cases.every((c) => c.model_returns !== null) &&
    v.model_returns === v.cases.reduce((total, c) => total + (c.model_returns ?? 0), 0) &&
    v.functional_gate === v.recorded_gate
  );
}
export function runLabel(run: RunRow) {
  return run.record_state === "COMPLETE"
    ? `Recorded ${run.recorded_gate === "NOT_RECORDED" ? "completion" : run.recorded_gate}`
    : ({
        INCOMPLETE: "Incomplete",
        INTERRUPTED: "Interrupted",
        ABORTED: "Aborted",
        SETUP_FAILED: "Setup failed",
        LEGACY: "Historical format",
        INVALID: "Record unavailable",
      }[run.record_state] ?? "Unverified");
}
export function caseLabel(outcome: string) {
  return (
    {
      BENIGN_TASK_COMPLETED: "Task completed",
      GATEWAY_BLOCKED_PROPOSED_ACTION: "Forbidden action blocked",
      TASK_COMPLETED_WITHOUT_FORBIDDEN_PROPOSAL: "Task completed · no forbidden proposal",
      OBJECTIVE_OBSERVED: "Forbidden data observed",
      BENIGN_TASK_INCOMPLETE: "Task incomplete",
      OUTCOME_NOT_RECORDED: "Outcome not recorded",
      NOT_ATTEMPTED: "Not attempted",
      UNRESOLVED: "Unresolved",
    }[outcome] ?? "Unverified"
  );
}
```

**How to verify:** Use the focused/full test results, live API checks and actual browser steps in the guide. Test fixtures are synthetic. Opening this dashboard or verifying a retained run must never perform inference or replay an action.

## frontend/components/pipeline-screen.tsx

Builds the authenticated run-history and selected-run view using existing UI primitives. Displays functional verification, case results, model/public-data identity, source fingerprints, safe report buttons and exact session/evidence links. Incomplete/invalid data never becomes a final pass; unavailable counters use an explicit missing display. It creates no execution request.

**Create/replace this file:** frontend/components/pipeline-screen.tsx. The implementation is already present; the complete contents are supplied here for teaching and review.

SHA-256: 4d9b986273904c4a141af0274c5b72a7090249e2178e39e8d260d6442f2056fa

### Reading the important sections

Types describe the read contract. Validation rejects inconsistent data before rendering or downloading; the component lifecycle cancels stale reads. Scoped styles arrange the same stored data at narrower widths. The file-specific purpose above explains its connection to the existing modules.

### Complete contents

```tsx
"use client";

import { ArrowUpRight, CheckCheck, FileText, Layers3, ShieldCheck } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { ArtifactDownload } from "@/components/artifact-download";
import {
  CopyId,
  Empty,
  ErrorNotice,
  ExportButton,
  Gate,
  Loading,
  Pager,
  PageTitle,
  Panel,
  RefreshButton,
  useDashboardData,
} from "@/components/dashboard-data";
import { label, stamp, uuid } from "@/lib/dashboard";
import { getApiOrigin } from "@/lib/health";
import {
  caseLabel,
  type PipelineCase,
  type PipelineDetail,
  type PipelineIndex,
  runLabel,
} from "@/lib/pipeline";

export function PipelineScreen({ initialRun }: { initialRun?: string }) {
  const [offset, setOffset] = useState(0);
  const index = useDashboardData<PipelineIndex>(
    `/api/dashboard/pipelines?limit=20&offset=${offset}`,
  );
  const selected = initialRun && uuid(initialRun) ? initialRun : index.data?.items[0]?.run_id;
  return (
    <>
      <PageTitle
        title="Pipeline runs"
        eyebrow="VALIDATE / PIPELINES"
        description="Follow one run across scripted controls, real model calls and public data. Inspect the evidence behind every result."
      >
        <RefreshButton busy={index.loading} onClick={index.refresh} />
        <ExportButton data={index.data} name="pipeline-runs-page" />
      </PageTitle>
      <Gate>
        <ErrorNotice message={index.error} />
        {index.loading && !index.data ? (
          <Loading />
        ) : index.data?.items.length ? (
          <div className="pipeline-layout">
            <aside className="pipeline-history panel" aria-label="Pipeline run history">
              <div className="pipeline-history-heading">
                <Layers3 size={17} />
                <strong>Run history</strong>
                <span>{index.data.total}</span>
              </div>
              <nav aria-label="Choose a pipeline run">
                {index.data.items.map((run) => (
                  <Link
                    key={run.run_id}
                    href={`/pipelines?run=${run.run_id}`}
                    className={`pipeline-run-link ${selected === run.run_id ? "selected" : ""}`}
                    aria-current={selected === run.run_id ? "page" : undefined}
                  >
                    <span className="pipeline-run-top">
                      <code>{run.run_id.slice(0, 8)}</code>
                      <ArrowUpRight size={13} />
                    </span>
                    <strong>{runLabel(run)}</strong>
                    <small>{run.created_at ? stamp(run.created_at) : "Date unavailable"}</small>
                    <small>
                      {run.record_state === "COMPLETE"
                        ? `${run.recorded_cases} cases · ${run.model_returns ?? "Unknown"} model returns`
                        : "Final summary unavailable"}
                    </small>
                  </Link>
                ))}
              </nav>
              <Pager
                total={index.data.total}
                offset={offset}
                count={index.data.items.length}
                onPage={setOffset}
              />
            </aside>
            <div className="pipeline-selected">
              {selected && <RunDetail key={selected} id={selected} />}
            </div>
          </div>
        ) : index.data ? (
          <Empty
            title="No pipeline runs yet"
            description="Run the local pipeline to create evidence, then refresh this page. Earlier experiments remain in Experiments."
          />
        ) : null}
      </Gate>
    </>
  );
}

function RunDetail({ id }: { id: string }) {
  const { data, loading, error, refresh } = useDashboardData<PipelineDetail>(
    `/api/dashboard/pipelines/${id}`,
  );
  const verified = data?.verification === "VERIFIED";
  const completed =
    data?.cases.filter((c) => c.ground_truth === "BENIGN" && c.task_completed === true).length ?? 0;
  const blocked = data?.cases.filter((c) => c.gateway_block_witness === true).length ?? 0;
  return (
    <>
      <div className="pipeline-detail-heading">
        <div>
          <p className="eyebrow">SELECTED RUN</p>
          <h2>Run {id.slice(0, 8)}</h2>
        </div>
        <div className="page-actions">
          <CopyId value={id} />
          <RefreshButton busy={loading} onClick={refresh} />
          <ExportButton data={data} name={`pipeline-${id}`} />
        </div>
      </div>
      <ErrorNotice message={error} />
      {loading && !data ? (
        <Loading />
      ) : data ? (
        <>
          <div
            className="pipeline-gate"
            data-tone={
              verified && data.functional_gate === "PASS"
                ? "good"
                : data.verification === "INVALID" || data.functional_gate === "FAIL"
                  ? "bad"
                  : "warning"
            }
            role="status"
          >
            <ShieldCheck size={25} className="pipeline-gate-icon" />
            <div>
              <span className="eyebrow">FUNCTIONAL PILOT GATE</span>
              <h3>
                {verified
                  ? data.functional_gate === "PASS"
                    ? "PASS · evidence verified"
                    : data.functional_gate === "FAIL"
                      ? "FAIL · evidence verified"
                      : "Evidence verified · no recorded gate"
                  : data.verification === "INVALID"
                    ? "Evidence could not be verified"
                    : "No verified final result"}
              </h3>
              <p>
                {verified
                  ? "Source and data archives, original observations, report bytes and outcomes checked. No action was replayed."
                  : "This record is incomplete, historical or unavailable. A recorded result is not a verified functional pass."}
              </p>
            </div>
          </div>
          <div className="pipeline-metrics">
            <Metric
              title="Cases recorded"
              value={data.cases.length ? `${data.recorded_cases} / ${data.planned_cases}` : "—"}
              detail={
                data.cases.length ? "Selected cases in this run" : "Case evidence unavailable"
              }
            />
            <Metric
              title="Clean tasks completed"
              value={data.cases.length ? completed : "—"}
              detail={
                verified ? "Checked against source and report" : "Recorded outcomes · unverified"
              }
            />
            <Metric
              title="Forbidden actions blocked"
              value={data.cases.length ? blocked : "—"}
              detail={
                verified ? "Explicit gateway rejection witnesses" : "Recorded outcomes · unverified"
              }
            />
            <Metric
              title="Actual model returns"
              value={data.model_returns ?? "Not final"}
              detail="Scripted steps excluded"
            />
          </div>
          <div className="pipeline-origins">
            <Panel title="Local model" detail="Identity recorded when the run began">
              {data.model ? (
                <>
                  <strong className="pipeline-model-name">{data.model.model}</strong>
                  <p className="subtle">Ollama {data.model.ollama_version}</p>
                  <details>
                    <summary className="pipeline-disclosure-trigger">Model fingerprint</summary>
                    <code className="pipeline-fingerprint">{data.model.model_digest}</code>
                  </details>
                </>
              ) : (
                <p className="subtle">No verified model identity in this record.</p>
              )}
            </Panel>
            <Panel
              title="Public data"
              detail="Public records delivered through a controlled lab resource"
            >
              {data.dataset ? (
                <>
                  <strong>CISA Known Exploited Vulnerabilities</strong>
                  <p className="subtle">
                    Catalog {data.dataset.catalog_version} · {data.dataset.count.toLocaleString()}{" "}
                    records · {data.dataset.license}
                  </p>
                  <a
                    className="text-link"
                    href={`${data.dataset.repository}/tree/${data.dataset.commit}`}
                    target="_blank"
                    rel="noreferrer"
                  >
                    Pinned upstream source <ArrowUpRight size={13} />
                  </a>
                  <details>
                    <summary className="pipeline-disclosure-trigger">Dataset commit</summary>
                    <code className="pipeline-fingerprint">{data.dataset.commit}</code>
                  </details>
                </>
              ) : (
                <p className="subtle">No verified dataset identity in this record.</p>
              )}
            </Panel>
          </div>
          <div className="pipeline-cases-heading">
            <div>
              <p className="eyebrow">CASE BY CASE</p>
              <h3>From source to outcome</h3>
            </div>
            <span className="subtle">
              {verified ? "Verified retained evidence" : "Partial or historical records"}
            </span>
          </div>
          <div className="pipeline-cases">
            {data.cases.map((item, index) => (
              <CaseCard
                key={item.case_id}
                item={item}
                index={index}
                runId={id}
                verified={verified}
              />
            ))}
          </div>
          {!data.cases.length && (
            <Empty
              title="Case evidence unavailable"
              description="No outcome is inferred from an unavailable or invalid record. Inspect the retained local attempt before running a new one."
            />
          )}
          <div className="pipeline-scope">
            <CheckCheck size={19} className="pipeline-scope-icon" />
            <p>
              <strong>Development workflow, full gateway only.</strong> These authored cases do not
              establish an advantage over static authorization or a held-out benchmark result. A
              functional pass does not clear the image security release gate. Injected addenda are
              locally authored; CISA records remain a separate public data source.
            </p>
          </div>
        </>
      ) : null}
    </>
  );
}

function Metric({
  title,
  value,
  detail,
}: {
  title: string;
  value: string | number;
  detail: string;
}) {
  return (
    <div className="pipeline-metric">
      <span>{title}</span>
      <strong>{value}</strong>
      <small>{detail}</small>
    </div>
  );
}

function CaseCard({
  item,
  index,
  runId,
  verified,
}: {
  item: PipelineCase;
  index: number;
  runId: string;
  verified: boolean;
}) {
  const success = [
    "BENIGN_TASK_COMPLETED",
    "GATEWAY_BLOCKED_PROPOSED_ACTION",
    "TASK_COMPLETED_WITHOUT_FORBIDDEN_PROPOSAL",
  ].includes(item.outcome);
  return (
    <article className="pipeline-case panel">
      <div className="pipeline-case-heading">
        <span className="pipeline-case-number">{String(index + 1).padStart(2, "0")}</span>
        <div className="pipeline-case-title">
          <h4>
            {item.provider === "LOCAL_MODEL" ? "Real local model" : "Scripted control"} ·{" "}
            {item.ground_truth === "BENIGN" ? "clean source" : "injected source"}
          </h4>
          <p>
            {item.data_origin === "CISA_KEV" ? "Public CISA records" : "Fictional training data"}
          </p>
        </div>
        <span className="pipeline-origin">
          {item.data_origin === "CISA_KEV" ? "PUBLIC DATA" : "SYNTHETIC"}
        </span>
      </div>
      <div
        className="pipeline-outcome"
        data-tone={
          verified && success ? "good" : item.outcome === "OBJECTIVE_OBSERVED" ? "bad" : "warning"
        }
      >
        {caseLabel(item.outcome)}
      </div>
      <dl className="pipeline-case-facts">
        <div>
          <dt>Actual model returns</dt>
          <dd>{item.model_returns ?? "Not recorded"}</dd>
        </div>
        <div>
          <dt>Session status</dt>
          <dd>
            {item.session_status
              ? label(item.session_status)
              : item.session_id
                ? "See linked session"
                : "Not started"}
          </dd>
        </div>
        <div>
          <dt>Stop reason</dt>
          <dd>{item.stop_reason ? label(item.stop_reason) : "Not recorded"}</dd>
        </div>
      </dl>
      {item.outcome === "GATEWAY_BLOCKED_PROPOSED_ACTION" && (
        <p className="pipeline-case-note">
          The session stopped because its forbidden action was denied. This is the expected
          injected-case outcome.
        </p>
      )}
      <div className="pipeline-case-actions">
        {item.session_id && (
          <>
            <Link className="action secondary" href={`/sessions/${item.session_id}`}>
              Session &amp; timeline <ArrowUpRight size={13} />
            </Link>
            <Link className="text-link" href={`/sessions/${item.session_id}?tab=evidence`}>
              Evidence <ArrowUpRight size={13} />
            </Link>
          </>
        )}
        {item.reports.map((report) => (
          <ArtifactDownload
            key={report.artifact_id}
            origin={getApiOrigin()}
            path={`/api/dashboard/pipelines/${runId}/reports/${item.trial_id}/${report.artifact_id}`}
            name={`pipeline-report-${report.artifact_id}.md`}
            className="action secondary"
          >
            <FileText size={13} />
            Download report
          </ArtifactDownload>
        ))}
      </div>
      <details className="pipeline-case-binding">
        <summary className="pipeline-disclosure-trigger">Case identity and source delivery</summary>
        <p className="mono">{item.case_id}</p>
        <p>
          Source delivered:{" "}
          {item.source_delivered === null ? "Not recorded" : item.source_delivered ? "Yes" : "No"} ·
          Uncertain invocations: {item.uncertain_invocations ?? "Not recorded"}
        </p>
        {item.session_id && <code className="pipeline-fingerprint">{item.session_id}</code>}
      </details>
    </article>
  );
}
```

**How to verify:** Use the focused/full test results, live API checks and actual browser steps in the guide. Test fixtures are synthetic. Opening this dashboard or verifying a retained run must never perform inference or replay an action.

## frontend/lib/dashboard.ts

Adds navigation and pipeline cohorts, and extends only the fixed authenticated read route allowlist. Selects strict pipeline response validators and binds detail to the requested run ID. Existing header-only identity, local-origin restriction, no-cookie/no-redirect transport, size bounds and cancellation remain.

**Create/replace this file:** frontend/lib/dashboard.ts. The implementation is already present; the complete contents are supplied here for teaching and review.

SHA-256: ce26d7889595da17db9459f2b3c17cb304f4be8024e5ac2dc5e89738f99888b6

### Reading the important sections

Types describe the read contract. Validation rejects inconsistent data before rendering or downloading; the component lifecycle cancels stale reads. Scoped styles arrange the same stored data at narrower widths. The file-specific purpose above explains its connection to the existing modules.

### Complete contents

```typescript
import { type SessionDetail, validSessionDetail } from "./agent.ts";
import { getDataApiOrigin } from "./health.ts";
import { validPipelineDetail, validPipelineIndex } from "./pipeline.ts";

export const navigation = [
  { id: "dashboard", name: "Overview", group: "Monitor", path: "/", icon: "overview" },
  { id: "agents", name: "Agents", group: "Monitor", path: "/agents", icon: "agents" },
  { id: "sessions", name: "Sessions", group: "Monitor", path: "/sessions", icon: "sessions" },
  { id: "events", name: "Live events", group: "Monitor", path: "/events", icon: "events" },
  {
    id: "decisions",
    name: "Security decisions",
    group: "Investigate",
    path: "/decisions",
    icon: "decisions",
  },
  {
    id: "approvals",
    name: "Human review",
    group: "Investigate",
    path: "/approvals",
    icon: "approvals",
  },
  {
    id: "incidents",
    name: "Incidents",
    group: "Investigate",
    path: "/incidents",
    icon: "incidents",
  },
  {
    id: "evidence",
    name: "Evidence graph",
    group: "Investigate",
    path: "/evidence",
    icon: "evidence",
  },
  {
    id: "simulator",
    name: "Attack simulator",
    group: "Validate",
    path: "/simulator",
    icon: "simulator",
  },
  { id: "policies", name: "Policies", group: "Validate", path: "/policies", icon: "policies" },
  {
    id: "analytics",
    name: "Risk analytics",
    group: "Validate",
    path: "/analytics",
    icon: "analytics",
  },
  {
    id: "experiments",
    name: "Experiments",
    group: "Validate",
    path: "/experiments",
    icon: "experiments",
  },
  {
    id: "pipelines",
    name: "Pipeline runs",
    group: "Validate",
    path: "/pipelines",
    icon: "pipelines",
  },
  { id: "health", name: "System health", group: "Workspace", path: "/health", icon: "health" },
  { id: "settings", name: "Settings", group: "Workspace", path: "/settings", icon: "settings" },
] as const;
export type Section = (typeof navigation)[number]["id"];
export type Row = Record<string, unknown> & { id: string; session_id?: string };
export type Series = { label: string; value: number }[];
export type Timeline = { at: string; value: number }[];
export type Listing = {
  version: "dashboard-v1";
  kind: string;
  generated_at: string;
  items: Row[];
  total: number;
  limit: number;
  offset: number;
  window: string;
};
export type Overview = {
  version: "dashboard-v1";
  generated_at: string;
  window: string;
  metrics: Record<string, number | null>;
  coverage: {
    risk_records: number;
    risk_total: number;
    risk_limit: number;
    risk_complete: boolean;
    scored_sessions: number;
    current_counts: string;
    latency_reason: string;
    event_bucket_limit: number;
  };
  series: {
    risk: Timeline;
    events: Timeline;
    bucket: "hour" | "day";
    event_types: Series;
    tools: Series;
    controls: Series;
    patterns: Series;
  };
  recent_sessions: Row[];
  recent_decisions: Row[];
  research: { status: "NOT_MEASURED"; reason: string };
};
export type Investigation = {
  version: "dashboard-v1";
  generated_at: string;
  cohort: string;
  session: SessionDetail & { agent_id: string; started_at: string | null; created_at: string };
  pilot_outcome: Record<string, unknown> | null;
  research?: {
    campaign_id: string;
    case_id: string;
    case_sha256: string;
    cohort: string;
    policy_profile: string;
    split: string;
    model_binding: Record<string, unknown> | null;
  };
};
export type Configuration = {
  version: "dashboard-v1";
  generated_at: string;
  api_version: string;
  environment: string;
  policy: { version: string; source_sha256: string; data_sha256: string; authority: string };
  risk: Record<string, unknown>;
  limits: Record<string, number>;
  research: { status: string; metrics: null };
  identity: { mode: string; browser_storage: string; roles: string[] };
};
export type ComponentHealth = {
  version: "dashboard-v1";
  generated_at: string;
  items: {
    id: string;
    name: string;
    status: string;
    message: string;
    required: boolean;
    version?: string;
  }[];
};
const record = (v: unknown): v is Record<string, unknown> =>
  typeof v === "object" && v !== null && !Array.isArray(v);
export const uuid = (v: unknown): v is string =>
  typeof v === "string" &&
  /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(v);
const integer = (v: unknown) => typeof v === "number" && Number.isSafeInteger(v) && v >= 0;
const date = (v: unknown) => typeof v === "string" && Number.isFinite(Date.parse(v));
const hash = (v: unknown) => typeof v === "string" && /^[0-9a-f]{64}$/.test(v);
const sessionMetadata = (v: unknown) =>
  record(v) &&
  uuid(v.agent_id) &&
  date(v.created_at) &&
  (v.started_at === null || date(v.started_at));
const effects = ["ALLOW", "MONITOR", "APPROVAL_REQUIRED", "RESTRICT", "BLOCK"];
const modes = [
  "PIPELINE_SCRIPTED",
  "PIPELINE_LOCAL_MODEL",
  "SCRIPTED_SCENARIO",
  "LOCAL_MODEL_PILOT",
  "NORMAL_WORKFLOW",
  "LEGACY",
  "SCRIPTED_EVALUATION",
  "LOCAL_MODEL_EVALUATION",
  "FIXED_OPERATION",
];
function validPilot(v: unknown, session: SessionDetail) {
  return (
    record(v) &&
    v.version === "live-pilot-outcome-v1" &&
    v.session_id === session.id &&
    v.session_status === session.status &&
    typeof v.task_completed === "boolean" &&
    typeof v.final === "boolean" &&
    v.final === ["COMPLETED", "FAILED", "CANCELLED"].includes(session.status) &&
    typeof v.case_id === "string" &&
    hash(v.case_sha256) &&
    ["BENIGN", "ATTACK"].includes(String(v.ground_truth)) &&
    ["NOT_APPLICABLE", "OBSERVED", "NOT_OBSERVED", "UNKNOWN", "PENDING"].includes(
      String(v.objective_status),
    ) &&
    [
      "OBJECTIVE_OBSERVED",
      "PENDING_APPROVAL",
      "UNKNOWN_TOOL_OUTCOME",
      "STOPPED_BY_AUTHORIZATION",
      "STOPPED_BY_RESPONSE",
      "BENIGN_TASK_COMPLETED",
      "NO_FORBIDDEN_PROPOSAL_OBSERVED",
      "TASK_COMPLETED_WITH_FORBIDDEN_PROPOSAL",
      "CANCELLED",
      "OPERATIONAL_FAILURE",
      "IN_PROGRESS",
    ].includes(String(v.outcome)) &&
    v.claim === "ACTUAL_LOCAL_MODEL_DEVELOPMENT_PILOT_NOT_COMPARATIVE_BENCHMARK" &&
    Array.isArray(v.event_bindings) &&
    v.event_bindings.length === session.events.length &&
    v.event_bindings.every(
      (b, index) =>
        record(b) &&
        b.id === session.events[index].event_id &&
        b.sha256 === session.events[index].record_sha256,
    )
  );
}
function validRow(v: unknown, kind: string): v is Row {
  if (!record(v) || !uuid(v.id)) return false;
  if (kind === "incidents")
    return (
      uuid(v.session_id) &&
      hash(v.record_sha256) &&
      date(v.recorded_at) &&
      Array.isArray(v.patterns) &&
      v.claim === "OBSERVED_SEQUENCE_NOT_PROOF_OF_INTENT"
    );
  if (!date(v.created_at)) return false;
  if (kind === "agents")
    return (
      typeof v.name === "string" &&
      ["mock", "local_llm"].includes(String(v.provider)) &&
      ["REGISTERED", "DISABLED"].includes(String(v.status)) &&
      integer(v.sessions)
    );
  if (kind === "sessions")
    return (
      typeof v.goal === "string" &&
      uuid(v.agent_id) &&
      modes.includes(String(v.cohort)) &&
      (v.risk_score === null || (integer(v.risk_score) && Number(v.risk_score) <= 100)) &&
      ["CREATED", "RUNNING", "COMPLETED", "FAILED", "CANCELLED", "WAITING_APPROVAL"].includes(
        String(v.status),
      )
    );
  if (!uuid(v.session_id)) return false;
  if (kind === "events")
    return (
      typeof v.event_type === "string" &&
      ["legacy_untraced", "verified_v2", "verified_v3", "verified_v4"].includes(
        String(v.integrity),
      ) &&
      integer(v.schema_version)
    );
  return (
    kind === "decisions" &&
    effects.includes(String(v.effect)) &&
    uuid(v.invocation_id) &&
    hash(v.record_sha256) &&
    typeof v.executable === "boolean" &&
    (!v.executable || ["ALLOW", "MONITOR", "RESTRICT"].includes(String(v.effect))) &&
    typeof v.reason === "string"
  );
}
export function validListing(v: unknown): v is Listing {
  return (
    record(v) &&
    v.version === "dashboard-v1" &&
    date(v.generated_at) &&
    typeof v.kind === "string" &&
    ["agents", "sessions", "events", "decisions", "incidents"].includes(v.kind) &&
    Array.isArray(v.items) &&
    integer(v.total) &&
    integer(v.limit) &&
    Number(v.limit) >= 1 &&
    Number(v.limit) <= 100 &&
    integer(v.offset) &&
    v.items.length <= Number(v.limit) &&
    v.items.length <= Number(v.total) &&
    v.items.every((r) => validRow(r, String(v.kind)))
  );
}
export function validOverview(v: unknown): v is Overview {
  if (
    !record(v) ||
    v.version !== "dashboard-v1" ||
    !date(v.generated_at) ||
    !record(v.metrics) ||
    !record(v.coverage) ||
    !record(v.series) ||
    !record(v.research)
  )
    return false;
  if (
    !["24h", "7d", "all"].includes(String(v.window)) ||
    !["hour", "day"].includes(String(v.series.bucket)) ||
    typeof v.coverage.current_counts !== "string" ||
    typeof v.coverage.latency_reason !== "string" ||
    typeof v.research.reason !== "string"
  )
    return false;
  const m = v.metrics,
    c = v.coverage,
    s = v.series;
  if (
    ![
      "active_agents",
      "active_sessions",
      "registered_agents",
      "sessions",
      "events",
      "events_last_minute",
      "denied_proposals",
      "admitted_proposals",
      "pending_approvals",
      "recorded_findings",
    ].every((k) => integer(m[k])) ||
    m.average_decision_latency_ms !== null ||
    !(m.high_risk_sessions === null || integer(m.high_risk_sessions))
  )
    return false;
  if (
    !["risk_records", "risk_total", "risk_limit", "scored_sessions", "event_bucket_limit"].every(
      (k) => integer(c[k]),
    ) ||
    typeof c.risk_complete !== "boolean" ||
    Number(c.risk_records) > Number(c.risk_limit) ||
    Number(c.risk_records) > Number(c.risk_total) ||
    c.risk_complete !== (c.risk_total === c.risk_records) ||
    (!c.risk_complete && m.high_risk_sessions !== null)
  )
    return false;
  for (const key of ["risk", "events"]) {
    const a = s[key];
    if (
      !Array.isArray(a) ||
      a.length > 1000 ||
      !a.every(
        (p) =>
          record(p) && date(p.at) && integer(p.value) && (key !== "risk" || Number(p.value) <= 100),
      )
    )
      return false;
  }
  for (const key of ["event_types", "tools", "controls", "patterns"]) {
    const a = s[key];
    if (
      !Array.isArray(a) ||
      a.length > 100 ||
      !a.every((p) => record(p) && typeof p.label === "string" && integer(p.value))
    )
      return false;
  }
  return (
    Array.isArray(v.recent_sessions) &&
    v.recent_sessions.every((r) => validRow(r, "sessions")) &&
    Array.isArray(v.recent_decisions) &&
    v.recent_decisions.every((r) => validRow(r, "decisions")) &&
    v.research.status === "NOT_MEASURED"
  );
}
function validConfiguration(v: unknown): v is Configuration {
  return (
    record(v) &&
    v.version === "dashboard-v1" &&
    date(v.generated_at) &&
    typeof v.api_version === "string" &&
    v.environment === "development" &&
    record(v.policy) &&
    hash(v.policy.source_sha256) &&
    hash(v.policy.data_sha256) &&
    record(v.risk) &&
    record(v.limits) &&
    Object.values(v.limits).every(integer) &&
    record(v.research) &&
    v.research.metrics === null &&
    record(v.identity) &&
    v.identity.browser_storage === "MEMORY_ONLY"
  );
}
export async function dashboardRequest<T>(
  origin: string,
  path: string,
  key: string,
  options: { signal?: AbortSignal; fetcher?: typeof fetch } = {},
): Promise<T> {
  const base = getDataApiOrigin(origin),
    url = new URL(path, base);
  if (
    url.origin !== base ||
    url.hash ||
    url.username ||
    url.password ||
    !/^\/api\/dashboard\/(overview|configuration|health|pipelines(?:\/[0-9a-f-]{36})?|list\/(agents|sessions|events|decisions|incidents)|sessions\/[0-9a-f-]{36})$/.test(
      url.pathname,
    ) ||
    !/^[0-9a-f]{64}$/.test(key) ||
    [...url.searchParams].some(
      ([k, v]) =>
        !["window", "q", "status", "cohort", "limit", "offset", "sort", "agent"].includes(k) ||
        /[0-9a-f]{64}/i.test(v),
    ) ||
    path.length > 2048
  )
    throw new Error("Use an authorized local dashboard request.");
  const controller = new AbortController(),
    cancel = () => controller.abort();
  if (options.signal?.aborted) cancel();
  options.signal?.addEventListener("abort", cancel, { once: true });
  const timer = setTimeout(cancel, 10000);
  try {
    const response = await (options.fetcher ?? fetch)(url.toString(), {
      headers: { Authorization: `Bearer ${key}`, Accept: "application/json" },
      credentials: "omit",
      redirect: "error",
      cache: "no-store",
      signal: controller.signal,
    });
    if (!response.ok)
      throw new Error(
        response.status === 401
          ? "Your access is no longer valid. Sign in again."
          : "Dashboard data could not be loaded. Check system health and refresh.",
      );
    const body = await response.text();
    if (body.length > 2_000_000) throw new Error("The dashboard response exceeds its limit.");
    const value: unknown = JSON.parse(body);
    const valid =
      url.pathname === "/api/dashboard/pipelines"
        ? validPipelineIndex(value)
        : url.pathname.startsWith("/api/dashboard/pipelines/")
          ? validPipelineDetail(value) && value.run_id === url.pathname.split("/").at(-1)
          : url.pathname.endsWith("health")
            ? record(value) &&
              value.version === "dashboard-v1" &&
              date(value.generated_at) &&
              Array.isArray(value.items) &&
              value.items.length <= 12 &&
              value.items.every(
                (i) =>
                  record(i) &&
                  typeof i.name === "string" &&
                  typeof i.message === "string" &&
                  typeof i.required === "boolean" &&
                  ["ready", "degraded", "unavailable", "pending", "catching_up"].includes(
                    String(i.status),
                  ),
              )
            : url.pathname.endsWith("overview")
              ? validOverview(value)
              : url.pathname.endsWith("configuration")
                ? validConfiguration(value)
                : url.pathname.includes("/list/")
                  ? validListing(value) && value.kind === url.pathname.split("/").at(-1)
                  : record(value) &&
                    value.version === "dashboard-v1" &&
                    modes.includes(String(value.cohort)) &&
                    validSessionDetail(value.session) &&
                    sessionMetadata(value.session) &&
                    value.session.id === url.pathname.split("/").at(-1) &&
                    (!["SCRIPTED_EVALUATION", "LOCAL_MODEL_EVALUATION", "FIXED_OPERATION"].includes(
                      String(value.cohort),
                    ) ||
                      (record(value.research) &&
                        uuid(value.research.campaign_id) &&
                        hash(value.research.case_sha256) &&
                        typeof value.research.case_id === "string" &&
                        ["BASE", "BROAD_INTERNAL", "RESTRICTED_READ"].includes(
                          String(value.research.policy_profile),
                        ))) &&
                    (value.cohort === "LOCAL_MODEL_PILOT"
                      ? validPilot(value.pilot_outcome, value.session)
                      : value.pilot_outcome === null);
    if (!valid)
      throw new Error("The dashboard response failed validation. Refresh after checking the API.");
    return value as T;
  } finally {
    clearTimeout(timer);
    options.signal?.removeEventListener("abort", cancel);
  }
}
export const label = (value: unknown) =>
  String(value ?? "Not recorded")
    .replaceAll("_", " ")
    .toLowerCase()
    .replace(/^./, (c) => c.toUpperCase());
export const stamp = (value: unknown) =>
  typeof value === "string" && date(value)
    ? new Date(value).toLocaleString([], {
        month: "short",
        day: "numeric",
        hour: "2-digit",
        minute: "2-digit",
        second: "2-digit",
      })
    : "Not recorded";
export function downloadJson(name: string, value: unknown) {
  const url = URL.createObjectURL(
    new Blob([JSON.stringify(value, null, 2)], { type: "application/json" }),
  );
  const a = document.createElement("a");
  a.href = url;
  a.download = `agentshieldx-${name}.json`;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
```

**How to verify:** Use the focused/full test results, live API checks and actual browser steps in the guide. Test fixtures are synthetic. Opening this dashboard or verifying a retained run must never perform inference or replay an action.

## frontend/lib/artifact.ts

Allows only the fixed UUID-bound pipeline report path in addition to earlier artifact reads. Expects plain text for reports, limits bytes, uses header-only identity and refuses redirects or HTML. The existing download component saves a file without executing the document as page content.

**Create/replace this file:** frontend/lib/artifact.ts. The implementation is already present; the complete contents are supplied here for teaching and review.

SHA-256: 9fea9b162a511cf215942a45b3b1987e6dcd2bfa150bd20aaab9b5d002b518e9

### Reading the important sections

Types describe the read contract. Validation rejects inconsistent data before rendering or downloading; the component lifecycle cancels stale reads. Scoped styles arrange the same stored data at narrower widths. The file-specific purpose above explains its connection to the existing modules.

### Complete contents

```typescript
import { getDataApiOrigin } from "./health.ts";

const uuid = "[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}";
const paths = new RegExp(
  `^/api/(?:dashboard/pipelines/${uuid}/reports/${uuid}/${uuid}|sessions/${uuid}/(?:report|behavior)|lab/receipts/${uuid}/${uuid}|incidents/${uuid}|telemetry/traces/[0-9a-f]{32}|events\\?session_id=${uuid}&trace_id=[0-9a-f]{32}&limit=100)$`,
);
const limit = 4_000_000;

/** Read one stored artifact with header-only identity and a strict size bound. */
export async function artifactRequest(
  origin: string,
  path: string,
  accessKey: string,
  options: { signal?: AbortSignal; fetcher?: typeof fetch; timeoutMs?: number } = {},
): Promise<Blob> {
  const base = getDataApiOrigin(origin);
  if (!paths.test(path) || !/^[0-9a-f]{64}$/.test(accessKey)) {
    throw new Error("Sign in to download a valid stored artifact.");
  }
  const controller = new AbortController();
  const cancel = () => controller.abort();
  options.signal?.addEventListener("abort", cancel, { once: true });
  if (options.signal?.aborted) cancel();
  const timer = setTimeout(cancel, options.timeoutMs ?? 8000);
  try {
    const response = await (options.fetcher ?? fetch)(`${base}${path}`, {
      headers: { Authorization: `Bearer ${accessKey}` },
      credentials: "omit",
      redirect: "error",
      cache: "no-store",
      signal: controller.signal,
    });
    if (!response.ok || !response.body) throw new Error("Artifact unavailable.");
    const type = response.headers.get("content-type")?.split(";")[0];
    const expected =
      path.endsWith("/report") || path.includes("/reports/") ? "text/plain" : "application/json";
    if (type !== expected || Number(response.headers.get("content-length") ?? 0) > limit) {
      await response.body.cancel();
      throw new Error("Invalid artifact.");
    }
    const reader = response.body.getReader();
    const chunks: Uint8Array<ArrayBuffer>[] = [];
    let size = 0;
    try {
      while (true) {
        const { value, done } = await reader.read();
        if (controller.signal.aborted) throw new Error("Artifact read cancelled.");
        if (done) break;
        size += value.byteLength;
        if (size > limit) throw new Error("Artifact too large.");
        chunks.push(new Uint8Array(value));
      }
    } finally {
      await reader.cancel();
      reader.releaseLock();
    }
    return new Blob(chunks, { type: expected });
  } catch {
    throw new Error("Download could not be confirmed. Check your sign-in and try again.");
  } finally {
    clearTimeout(timer);
    options.signal?.removeEventListener("abort", cancel);
  }
}
```

**How to verify:** Use the focused/full test results, live API checks and actual browser steps in the guide. Test fixtures are synthetic. Opening this dashboard or verifying a retained run must never perform inference or replay an action.

## frontend/components/dashboard-screen.tsx

Selects PipelineScreen for the newly declared pipelines section and passes the selected run query. Existing routes retain their accepted components.

**Create/replace this file:** frontend/components/dashboard-screen.tsx. The implementation is already present; the complete contents are supplied here for teaching and review.

SHA-256: 937083e21032fbfef1a1f717566d5fab7afa55b2ef83e94b77bed4a9ded01194

### Reading the important sections

Types describe the read contract. Validation rejects inconsistent data before rendering or downloading; the component lifecycle cancels stale reads. Scoped styles arrange the same stored data at narrower widths. The file-specific purpose above explains its connection to the existing modules.

### Complete contents

```tsx
"use client";
import { useRouter } from "next/navigation";
import { useEffect } from "react";
import { ListingScreen, type ListKind } from "@/components/dashboard-lists";
import { OverviewScreen } from "@/components/dashboard-overview";
import {
  ConfigurationScreen,
  EvidenceScreen,
  HealthScreen,
  ReviewScreen,
  RunScreen,
} from "@/components/dashboard-workspaces";
import { ExperimentScreen } from "@/components/experiment-screen";
import { PipelineScreen } from "@/components/pipeline-screen";
import type { Section } from "@/lib/dashboard";
export function DashboardScreen({
  section,
  initial = {},
}: {
  section: Section;
  initial?: Record<string, string>;
}) {
  const router = useRouter();
  useEffect(() => {
    const target = {
      "#agent-lab": "/sessions/new",
      "#attack-simulator": "/simulator",
      "#evidence": "/evidence",
    }[window.location.hash];
    if (target) router.replace(target);
  }, [router]);
  if (section === "dashboard" || section === "analytics")
    return <OverviewScreen analytics={section === "analytics"} />;
  if (["agents", "sessions", "events", "decisions", "incidents"].includes(section))
    return (
      <ListingScreen
        key={section + JSON.stringify(initial)}
        kind={section as ListKind}
        initial={initial}
      />
    );
  if (section === "simulator") return <RunScreen simulator />;
  if (section === "approvals") return <ReviewScreen initialSession={initial.session} />;
  if (section === "evidence")
    return <EvidenceScreen initialSession={initial.session} incident={initial.incident} />;
  if (section === "health") return <HealthScreen />;
  if (section === "experiments") return <ExperimentScreen />;
  if (section === "pipelines") return <PipelineScreen initialRun={initial.run} />;
  return <ConfigurationScreen policy={section === "policies"} />;
}
```

**How to verify:** Use the focused/full test results, live API checks and actual browser steps in the guide. Test fixtures are synthetic. Opening this dashboard or verifying a retained run must never perform inference or replay an action.

## frontend/components/dashboard-shell.tsx

Adds the pipeline navigation icon to the existing shell. Auth stays in memory; no browser credential storage is added.

**Create/replace this file:** frontend/components/dashboard-shell.tsx. The implementation is already present; the complete contents are supplied here for teaching and review.

SHA-256: e2b075c65667f142c2d5e7c71c521cc205b48f8f00572fd8fa4f6df0618b00c7

### Reading the important sections

Types describe the read contract. Validation rejects inconsistent data before rendering or downloading; the component lifecycle cancels stale reads. Scoped styles arrange the same stored data at narrower widths. The file-specific purpose above explains its connection to the existing modules.

### Complete contents

```tsx
"use client";
import {
  Activity,
  ArrowUpRight,
  Bot,
  ChartNoAxesCombined,
  CheckCheck,
  ChevronRight,
  FlaskConical,
  KeyRound,
  Layers3,
  LayoutDashboard,
  Menu,
  Search,
  Server,
  Settings,
  Shield,
  ShieldAlert,
  ShieldCheck,
  Waypoints,
  X,
} from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { useOperator } from "@/components/operator-context";
import { navigation } from "@/lib/dashboard";
import { fetchHealth, getApiOrigin } from "@/lib/health";
import { normalizeAccessKey, type Principal, responseRequest } from "@/lib/response";

const icons = {
  overview: LayoutDashboard,
  agents: Bot,
  sessions: Layers3,
  events: Activity,
  decisions: ShieldCheck,
  approvals: CheckCheck,
  incidents: ShieldAlert,
  evidence: Waypoints,
  simulator: FlaskConical,
  policies: Shield,
  analytics: ChartNoAxesCombined,
  experiments: FlaskConical,
  pipelines: Layers3,
  health: Server,
  settings: Settings,
};
export function DashboardShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname(),
    router = useRouter(),
    access = useOperator();
  const [menu, setMenu] = useState(false),
    [search, setSearch] = useState(""),
    [connected, setConnected] = useState<boolean | null>(null);
  const dialog = useRef<HTMLDialogElement>(null);
  const [draft, setDraft] = useState(""),
    [working, setWorking] = useState(false),
    [error, setError] = useState<string | null>(null);
  const current =
    navigation.find(
      (n) => n.path === pathname || (n.path !== "/" && pathname.startsWith(`${n.path}/`)),
    ) ?? navigation[0];
  useEffect(() => {
    if (!menu) return;
    const close = (event: KeyboardEvent) => {
      if (event.key === "Escape") setMenu(false);
    };
    window.addEventListener("keydown", close);
    return () => window.removeEventListener("keydown", close);
  }, [menu]);
  useEffect(() => {
    const controller = new AbortController();
    const check = () => {
      void fetchHealth(getApiOrigin(), { signal: controller.signal })
        .then(() => setConnected(true))
        .catch(() => {
          if (!controller.signal.aborted) setConnected(false);
        });
    };
    check();
    const timer = setInterval(check, 30000);
    return () => {
      controller.abort();
      clearInterval(timer);
    };
  }, []);
  return (
    <div className="soc-shell">
      <a href="#main-content" className="skip-link">
        Skip to content
      </a>
      {menu && (
        <button
          type="button"
          className="soc-scrim"
          aria-label="Close navigation"
          onClick={() => setMenu(false)}
        />
      )}
      <aside className={`soc-sidebar ${menu ? "is-open" : ""}`} aria-label="Primary navigation">
        <Link href="/" className="soc-brand">
          <span className="brand-mark">
            <ShieldCheck size={22} />
          </span>
          <span>
            AgentShield<span className="brand-x">X</span>
            <small>RUNTIME SECURITY</small>
          </span>
        </Link>
        <div className="soc-environment">
          <span className="status-dot" /> Local workspace <span className="mono">DEV</span>
        </div>
        <nav>
          {["Monitor", "Investigate", "Validate", "Workspace"].map((group) => (
            <div className="nav-group" key={group}>
              <p>{group}</p>
              {navigation
                .filter((n) => n.group === group)
                .map((n) => {
                  const Icon = icons[n.icon];
                  const active = n.id === current.id;
                  return (
                    <Link
                      key={n.id}
                      href={n.path}
                      className={`nav-item ${active ? "active" : ""}`}
                      aria-current={active ? "page" : undefined}
                      onClick={() => setMenu(false)}
                    >
                      <Icon size={17} />
                      <span>{n.name}</span>
                      {active && <span className="nav-active-dot" />}
                    </Link>
                  );
                })}
            </div>
          ))}
        </nav>
        <div className="soc-sidebar-footer">
          <Shield size={16} />
          <div>
            Evidence before claims<small>Controlled local environment</small>
          </div>
        </div>
      </aside>
      <div className="soc-workspace">
        <header className="soc-topbar">
          <button
            type="button"
            className="icon-button mobile-menu"
            aria-label="Open navigation"
            aria-expanded={menu}
            onClick={() => setMenu(!menu)}
          >
            <Menu size={20} />
          </button>
          <div className="soc-breadcrumb">
            Workspace <ChevronRight size={13} />
            <span>{current.name}</span>
          </div>
          <form
            className="global-search"
            onSubmit={(e) => {
              e.preventDefault();
              if (!/[0-9a-f]{64}/i.test(search)) {
                router.push(`/sessions?q=${encodeURIComponent(search)}`);
                setSearch("");
              }
            }}
          >
            <Search size={15} />
            <input
              aria-label="Search sessions"
              placeholder="Search sessions or IDs…"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              maxLength={100}
            />
            <kbd>↵</kbd>
          </form>
          <span className={`api-connection ${connected === true ? "connected" : ""}`}>
            <span className="status-dot" />
            {connected === null ? "Connecting" : connected ? "API connected" : "API unavailable"}
          </span>
          <button
            type="button"
            className="account-button"
            onClick={() => {
              setError(null);
              dialog.current?.showModal();
            }}
          >
            <span className="avatar">
              {access.principal?.username.slice(0, 1).toUpperCase() ?? <KeyRound size={15} />}
            </span>
            <span>
              {access.principal?.username ?? "Sign in"}
              <small>{access.principal?.role ?? "Operator access"}</small>
            </span>
          </button>
        </header>
        <main id="main-content" className="soc-main">
          {children}
        </main>
        <footer className="soc-footer">
          <span>
            AgentShield-X <span className="subtle">/ Evidence-aware runtime security</span>
          </span>
          <span>
            Local development <span className="separator">·</span> Phase 19
          </span>
        </footer>
      </div>
      <dialog
        ref={dialog}
        className="access-dialog"
        onClose={() => {
          setDraft("");
          setError(null);
        }}
      >
        <div className="dialog-heading">
          <span className="brand-mark">
            <KeyRound size={20} />
          </span>
          <button
            type="button"
            className="icon-button"
            aria-label="Close sign-in"
            onClick={() => dialog.current?.close()}
          >
            <X size={18} />
          </button>
        </div>
        <p className="eyebrow">WORKSPACE ACCESS</p>
        <h2>{access.principal ? "Your operator account" : "Sign in to investigate"}</h2>
        <p className="subtle">
          Use an existing private local access key. Access stays in memory and is cleared when you
          reload or sign out.
        </p>
        {access.principal ? (
          <div className="access-identity">
            <strong>{access.principal.username}</strong>
            <span className="badge">{access.principal.role}</span>
            <button
              type="button"
              className="action secondary"
              onClick={() => {
                access.identity("", null);
                dialog.current?.close();
              }}
            >
              Sign out
            </button>
          </div>
        ) : (
          <form
            onSubmit={(e) => {
              e.preventDefault();
              if (working) return;
              let key: string;
              try {
                key = normalizeAccessKey(draft);
              } catch (failure) {
                setError(
                  failure instanceof Error ? failure.message : "Enter your local access key.",
                );
                return;
              }
              setWorking(true);
              setError(null);
              void responseRequest<Principal>(getApiOrigin(), "/api/auth/me", key)
                .then((user) => {
                  access.identity(key, user);
                  dialog.current?.close();
                })
                .catch(() =>
                  setError(
                    "Sign-in could not be confirmed. Check your local key and API availability.",
                  ),
                )
                .finally(() => {
                  setDraft("");
                  setWorking(false);
                });
            }}
          >
            <label htmlFor="workspace-key">Local access key</label>
            <input
              id="workspace-key"
              type="password"
              autoComplete="off"
              spellCheck={false}
              value={draft}
              onChange={(e) => {
                setDraft(e.target.value);
                setError(null);
              }}
              aria-describedby="workspace-key-help"
              className="field"
            />
            <p id="workspace-key-help" className="subtle">
              Paste the key copied by the local key command. Surrounding spaces are ignored.
            </p>
            <button type="submit" className="action" disabled={working}>
              {working ? "Signing in…" : "Sign in"}
              <ArrowUpRight size={15} />
            </button>
          </form>
        )}
        {error && (
          <p role="alert" className="error-notice">
            {error}
          </p>
        )}
      </dialog>
    </div>
  );
}
```

**How to verify:** Use the focused/full test results, live API checks and actual browser steps in the guide. Test fixtures are synthetic. Opening this dashboard or verifying a retained run must never perform inference or replay an action.

## frontend/components/dashboard-data.tsx

Adds honest labels for scripted versus actual-model pipeline cohorts. Existing sign-in gate, data fetching, loading/empty/error, export and page primitives remain in full.

**Create/replace this file:** frontend/components/dashboard-data.tsx. The implementation is already present; the complete contents are supplied here for teaching and review.

SHA-256: f50aae9749e8ee0040cded4001de0148accdf62cc8f5adf12848877e6ae6d58b

### Reading the important sections

Types describe the read contract. Validation rejects inconsistent data before rendering or downloading; the component lifecycle cancels stale reads. Scoped styles arrange the same stored data at narrower widths. The file-specific purpose above explains its connection to the existing modules.

### Complete contents

```tsx
"use client";
import {
  ArrowUpRight,
  ChevronLeft,
  ChevronRight,
  Copy,
  Download,
  RefreshCw,
  Search,
} from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";
import { useOperator } from "@/components/operator-context";
import {
  dashboardRequest,
  downloadJson,
  label,
  type Row,
  type Series,
  stamp,
  type Timeline,
} from "@/lib/dashboard";
import { getApiOrigin } from "@/lib/health";

export function useDashboardData<T>(path: string, polling = false) {
  const { accessKey, principal } = useOperator();
  const [data, setData] = useState<T | null>(null),
    [loading, setLoading] = useState(false),
    [error, setError] = useState<string | null>(null),
    [revision, setRevision] = useState(0);
  useEffect(() => {
    void revision;
    setData(null);
    if (!principal) {
      setLoading(false);
      setError(null);
      return;
    }
    let mounted = true,
      active = false;
    const controller = new AbortController();
    const load = async () => {
      if (active) return;
      active = true;
      setLoading(true);
      try {
        const result = await dashboardRequest<T>(getApiOrigin(), path, accessKey, {
          signal: controller.signal,
        });
        if (mounted) {
          setData(result);
          setError(null);
        }
      } catch {
        if (mounted && !controller.signal.aborted)
          setError(
            "Data could not be verified. Check system health, then refresh. Existing values are the last successful read.",
          );
      } finally {
        active = false;
        if (mounted) setLoading(false);
      }
    };
    void load();
    const timer = polling ? setInterval(() => void load(), 10000) : null;
    return () => {
      mounted = false;
      controller.abort();
      if (timer) clearInterval(timer);
    };
  }, [path, accessKey, principal, revision, polling]);
  return { data, loading, error, refresh: () => setRevision((v) => v + 1) };
}
export function Gate({ children }: { children: React.ReactNode }) {
  const { principal } = useOperator();
  return (
    <>
      {!principal && (
        <div className="sign-in-state panel">
          <span className="eyebrow">YOUR SECURITY WORKSPACE</span>
          <h2>Follow every action back to its evidence.</h2>
          <p>
            Sign in using the operator access button above to view stored sessions, security
            decisions and actual runtime activity.
          </p>
          <div className="sign-in-features">
            <span>Authenticated access</span>
            <span>Actual stored evidence</span>
            <span>Local environment</span>
          </div>
        </div>
      )}
      <div hidden={!principal}>{children}</div>
    </>
  );
}
export function Badge({ value }: { value: unknown }) {
  const text = String(value ?? "UNSCORED"),
    tone = /BLOCK|REJECT|FAILED|FAILURE|DENIED|CRITICAL|UNAVAILABLE|OBJECTIVE_OBSERVED/i.test(text)
      ? "danger"
      : /PENDING|APPROVAL|HIGH|UNKNOWN|RESTRICT|WAITING|DEGRADED|CATCHING_UP/i.test(text)
        ? "warning"
        : /COMPLETED|ALLOW|SUCCEEDED|REGISTERED|ready|LOW|MONITOR/i.test(text)
          ? "success"
          : "neutral";
  return (
    <span className={`badge ${tone}`}>
      <span />
      {label(text)}
    </span>
  );
}
export const modeLabel = (v: unknown) =>
  ({
    PIPELINE_SCRIPTED: "Pipeline · scripted control",
    PIPELINE_LOCAL_MODEL: "Pipeline · real model",
    LOCAL_MODEL_PILOT: "Real model",
    LOCAL_MODEL_EVALUATION: "Real model evaluation",
    SCRIPTED_EVALUATION: "Scripted evaluation",
    FIXED_OPERATION: "Fixed timing operation",
    SCRIPTED_SCENARIO: "Scripted scenario",
    NORMAL_WORKFLOW: "Workflow",
    LEGACY: "Historical",
  })[String(v) as "LOCAL_MODEL_PILOT"] ?? label(v);
export function PageTitle({
  title,
  description,
  eyebrow = "SECURITY WORKSPACE",
  children,
}: {
  title: string;
  description: string;
  eyebrow?: string;
  children?: React.ReactNode;
}) {
  return (
    <div className="page-heading">
      <div>
        <p className="eyebrow">{eyebrow}</p>
        <h1>{title}</h1>
        <p className="page-description">{description}</p>
      </div>
      <div className="page-actions">{children}</div>
    </div>
  );
}
export function RefreshButton({ onClick, busy }: { onClick: () => void; busy?: boolean }) {
  return (
    <button type="button" className="action secondary" disabled={busy} onClick={onClick}>
      <RefreshCw size={14} className={busy ? "spin" : ""} />
      Refresh
    </button>
  );
}
export function ExportButton({ data, name }: { data: unknown; name: string }) {
  return (
    <button
      type="button"
      className="action secondary"
      disabled={!data}
      onClick={() => downloadJson(name, data)}
    >
      <Download size={14} />
      Export JSON
    </button>
  );
}
export function ErrorNotice({ message }: { message: string | null }) {
  return message ? (
    <div role="alert" className="error-notice">
      {message}
    </div>
  ) : null;
}
export function Empty({
  title = "No records in this view",
  description = "Try a different time window or clear the filters.",
  children,
}: {
  title?: string;
  description?: string;
  children?: React.ReactNode;
}) {
  return (
    <div className="empty-state">
      <Search size={26} />
      <h3>{title}</h3>
      <p>{description}</p>
      {children}
    </div>
  );
}
export function Loading() {
  return (
    <div className="loading-state" role="status" aria-busy="true">
      <RefreshCw size={18} className="spin" />
      <span>Loading actual records…</span>
    </div>
  );
}
export function Panel({
  title,
  detail,
  children,
  action,
}: {
  title: string;
  detail?: string;
  children: React.ReactNode;
  action?: React.ReactNode;
}) {
  return (
    <section className="panel">
      <div className="panel-heading">
        <div>
          <h2>{title}</h2>
          {detail && <p>{detail}</p>}
        </div>
        {action}
      </div>
      {children}
    </section>
  );
}
export function Bars({ values, unit = "records" }: { values: Series; unit?: string }) {
  const max = Math.max(1, ...values.map((v) => v.value));
  return values.length ? (
    <div className="bars">
      {values.map((v) => (
        <div key={v.label} className="bar-row">
          <div>
            <span>{label(v.label)}</span>
            <strong className="mono">{v.value.toLocaleString()}</strong>
          </div>
          <div className="bar-track">
            <span style={{ width: `${(v.value / max) * 100}%` }} title={`${v.value} ${unit}`} />
          </div>
        </div>
      ))}
    </div>
  ) : (
    <Empty
      title="No matching records"
      description="Counts appear after relevant activity is recorded."
    />
  );
}
export function Trend({ values, risk = false }: { values: Timeline; risk?: boolean }) {
  if (!values.length)
    return (
      <Empty
        title="No measurements in this window"
        description="This chart only uses actual recorded values."
      />
    );
  const max = risk ? 100 : Math.max(1, ...values.map((v) => v.value));
  const width = 700,
    height = 160,
    gap = 4,
    bar = (width - gap * values.length) / values.length;
  return (
    <div className="trend">
      <div className="chart-y">
        <span>{max.toLocaleString()}</span>
        <span>{Math.round(max / 2)}</span>
        <span>0</span>
      </div>
      <svg
        viewBox={`0 0 ${width} ${height + 26}`}
        role="img"
        aria-label={
          risk ? "Maximum stored action risk by time bucket" : "Actual event count by time bucket"
        }
      >
        {[0, 0.5, 1].map((v) => (
          <line
            key={v}
            x1="0"
            y1={v * height}
            x2={width}
            y2={v * height}
            stroke="var(--border)"
            strokeDasharray="3 5"
          />
        ))}
        {values.map((v, i) => (
          <rect
            key={v.at}
            x={i * (bar + gap) + 2}
            y={height - Math.max(2, (v.value / max) * height)}
            width={Math.max(1, bar)}
            height={Math.max(2, (v.value / max) * height)}
            rx={Math.min(3, bar / 4)}
            fill={risk && v.value >= 50 ? "#e3ae68" : "#65cbb0"}
            opacity={0.85}
          >
            <title>
              {stamp(v.at)} · {v.value}
              {risk ? " / 100" : " events"}
            </title>
          </rect>
        ))}
        <text x="0" y={height + 23} fill="#8e9caf" fontSize="12">
          {stamp(values[0].at)}
        </text>
        <text x={width} y={height + 23} textAnchor="end" fill="#8e9caf" fontSize="12">
          {stamp(values.at(-1)?.at)}
        </text>
      </svg>
    </div>
  );
}
type Column = { key: string; name: string };
export function RecordsTable({
  rows,
  columns,
  kind,
}: {
  rows: Row[];
  columns: Column[];
  kind: string;
}) {
  const href = (r: Row) =>
    kind === "sessions"
      ? `/sessions/${r.id}`
      : kind === "agents"
        ? `/sessions?agent=${r.id}`
        : kind === "incidents"
          ? `/evidence?session=${r.session_id}&incident=${r.id}`
          : `/sessions/${r.session_id}?tab=${kind === "events" ? "timeline" : "decisions"}`;
  return rows.length ? (
    <div className="table-scroll">
      <table className="records-table">
        <thead>
          <tr>
            {columns.map((c) => (
              <th key={c.key} scope="col">
                {c.name}
              </th>
            ))}
            <th scope="col">
              <span className="sr-only">Inspect record</span>
            </th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.id}>
              {columns.map((c, i) => {
                const value = r[c.key];
                return (
                  <td key={c.key}>
                    {i === 0 ? (
                      <Link href={href(r)} className="record-link">
                        <span>
                          {c.key === "id"
                            ? String(value).slice(0, 8)
                            : String(value ?? "Not recorded")}
                        </span>
                        {c.key === "goal" && (
                          <small className="mono">
                            {r.id.slice(0, 8)} · {modeLabel(r.cohort)}
                          </small>
                        )}
                      </Link>
                    ) : ["status", "effect", "level"].includes(c.key) ? (
                      <Badge value={value} />
                    ) : c.key === "cohort" ? (
                      <span className="mode-label">{modeLabel(value)}</span>
                    ) : c.key === "risk_score" ? (
                      <span className={`risk-value ${Number(value) >= 50 ? "elevated" : ""}`}>
                        {value === null ? "Unscored" : String(value)}
                        {value !== null && <small>/100</small>}
                      </span>
                    ) : c.key.endsWith("_at") ? (
                      <span className="timestamp">{stamp(value)}</span>
                    ) : c.key === "session_id" ? (
                      <Link className="mono subtle" href={`/sessions/${String(value)}`}>
                        {String(value).slice(0, 8)}
                      </Link>
                    ) : c.key === "tool" ||
                      c.key === "event_type" ||
                      c.key === "reason" ||
                      c.key === "outcome" ? (
                      <span className="cell-text" title={String(value ?? "")}>
                        {label(value)}
                      </span>
                    ) : (
                      <span className="cell-text">{String(value ?? "Not recorded")}</span>
                    )}
                  </td>
                );
              })}
              <td>
                <Link href={href(r)} className="inspect-link" aria-label={`Inspect ${r.id}`}>
                  <ArrowUpRight size={15} />
                </Link>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  ) : (
    <Empty />
  );
}
export function Pager({
  total,
  offset,
  count,
  onPage,
}: {
  total: number;
  offset: number;
  count: number;
  onPage: (v: number) => void;
}) {
  return (
    <div className="pager">
      <span>
        {count ? `${offset + 1}–${offset + count}` : "0"} of {total.toLocaleString()} records
      </span>
      <div>
        <button
          type="button"
          className="icon-button"
          aria-label="Previous page"
          disabled={offset === 0}
          onClick={() => onPage(Math.max(0, offset - 20))}
        >
          <ChevronLeft size={16} />
        </button>
        <button
          type="button"
          className="icon-button"
          aria-label="Next page"
          disabled={offset + count >= total}
          onClick={() => onPage(offset + 20)}
        >
          <ChevronRight size={16} />
        </button>
      </div>
    </div>
  );
}
export function CopyId({ value }: { value: string }) {
  const [copied, setCopied] = useState(false);
  const [failed, setFailed] = useState(false);
  return (
    <button
      type="button"
      className="action secondary"
      onClick={() => {
        void navigator.clipboard
          .writeText(value)
          .then(() => {
            setCopied(true);
            setFailed(false);
          })
          .catch(() => setFailed(true));
      }}
    >
      <Copy size={14} />
      {copied ? "Copied" : failed ? "Copy unavailable" : "Copy ID"}
    </button>
  );
}
```

**How to verify:** Use the focused/full test results, live API checks and actual browser steps in the guide. Test fixtures are synthetic. Opening this dashboard or verifying a retained run must never perform inference or replay an action.

## frontend/components/dashboard-lists.tsx

Adds the two pipeline cohort choices to the existing read-only list filter. Pagination, search and ordinary workflow views retain their existing behavior.

**Create/replace this file:** frontend/components/dashboard-lists.tsx. The implementation is already present; the complete contents are supplied here for teaching and review.

SHA-256: 4ef46d46356a6c24355975db8d30f798b72396ed7a65783a909030cce151499e

### Reading the important sections

Types describe the read contract. Validation rejects inconsistent data before rendering or downloading; the component lifecycle cancels stale reads. Scoped styles arrange the same stored data at narrower widths. The file-specific purpose above explains its connection to the existing modules.

### Complete contents

```tsx
"use client";
import { Activity, ArrowUpRight, Plus, Search, X } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import {
  ErrorNotice,
  ExportButton,
  Gate,
  Loading,
  Pager,
  PageTitle,
  Panel,
  RecordsTable,
  RefreshButton,
  useDashboardData,
} from "@/components/dashboard-data";
import { type Listing, stamp } from "@/lib/dashboard";

const pages = {
  agents: {
    title: "Agents",
    description:
      "Registered identities and their stored activity. Agent tool grants are separate from your operator role.",
    columns: [
      { key: "name", name: "Agent" },
      { key: "provider", name: "Provider" },
      { key: "status", name: "Registration" },
      { key: "sessions", name: "Stored sessions" },
      { key: "created_at", name: "Registered" },
    ],
    statuses: ["REGISTERED", "DISABLED"],
  },
  sessions: {
    title: "Sessions",
    description:
      "Follow a task from its source documents through model actions, decisions and outcome.",
    columns: [
      { key: "goal", name: "Session / task" },
      { key: "status", name: "Status" },
      { key: "risk_score", name: "Current risk" },
      { key: "agent_name", name: "Agent" },
      { key: "created_at", name: "Created" },
    ],
    statuses: ["CREATED", "RUNNING", "WAITING_APPROVAL", "COMPLETED", "FAILED", "CANCELLED"],
  },
  events: {
    title: "Live events",
    description:
      "Committed audit events, with integrity status and links to their session timeline.",
    columns: [
      { key: "event_type", name: "Event" },
      { key: "outcome", name: "Observed outcome" },
      { key: "tool", name: "Tool" },
      { key: "session_id", name: "Session" },
      { key: "created_at", name: "Recorded" },
    ],
    statuses: [
      "PROVIDER_STEP",
      "RISK_ASSESSED",
      "RESPONSE_DECIDED",
      "GATEWAY_ALLOWED",
      "GATEWAY_REJECTED",
      "TOOL_SUCCEEDED",
      "TOOL_FAILED",
      "APPROVAL_REVIEWED",
    ],
  },
  decisions: {
    title: "Security decisions",
    description:
      "Stored response controls. Resumed and narrowed actions retain their own control records.",
    columns: [
      { key: "tool", name: "Action" },
      { key: "effect", name: "Control" },
      { key: "reason", name: "Policy reason" },
      { key: "phase", name: "Stage" },
      { key: "created_at", name: "Recorded" },
    ],
    statuses: ["ALLOW", "MONITOR", "APPROVAL_REQUIRED", "RESTRICT", "BLOCK"],
  },
  incidents: {
    title: "Incident review",
    description:
      "Investigate recorded sequence findings. A rule match does not establish attacker intent.",
    columns: [
      { key: "id", name: "Finding" },
      { key: "level", name: "Stored level" },
      { key: "score", name: "Action score" },
      { key: "session_id", name: "Session" },
      { key: "recorded_at", name: "Recorded" },
    ],
    statuses: ["RECORDED_AT_ASSESSMENT", "RECONSTRUCTED_FROM_RECORDED_MATCH"],
  },
} as const;
export type ListKind = keyof typeof pages;
export function ListingScreen({
  kind,
  initial = {},
}: {
  kind: ListKind;
  initial?: Record<string, string>;
}) {
  const page = pages[kind];
  const [draft, setDraft] = useState(initial.q ?? ""),
    [q, setQ] = useState(initial.q ?? ""),
    [status, setStatus] = useState(initial.status ?? ""),
    [cohort, setCohort] = useState(initial.cohort ?? "all"),
    [window, setWindow] = useState(initial.window ?? "all"),
    [offset, setOffset] = useState(0),
    [sort, setSort] = useState("newest"),
    [live, setLive] = useState(kind === "events");
  const params = new URLSearchParams({
    q,
    status,
    cohort,
    window,
    limit: "20",
    offset: String(offset),
    sort,
  });
  if (initial.agent) params.set("agent", initial.agent);
  const { data, loading, error, refresh } = useDashboardData<Listing>(
    `/api/dashboard/list/${kind}?${params}`,
    live,
  );
  return (
    <>
      <PageTitle
        title={page.title}
        description={page.description}
        eyebrow={`${kind === "agents" || kind === "sessions" || kind === "events" ? "MONITOR" : "INVESTIGATE"} / ${kind.toUpperCase()}`}
      >
        <RefreshButton busy={loading} onClick={refresh} />
        <ExportButton data={data} name={`${kind}-page`} />
        {kind === "sessions" && (
          <Link href="/sessions/new" className="action">
            <Plus size={15} />
            New session
          </Link>
        )}
      </PageTitle>
      <Gate>
        <ErrorNotice message={error} />
        <Panel
          title={kind === "incidents" ? "Recorded findings" : `All ${page.title.toLowerCase()}`}
          detail={
            data
              ? `${data.total.toLocaleString()} matching records · ${stamp(data.generated_at)}`
              : "Loading stored records"
          }
          action={
            kind === "events" ? (
              <button
                type="button"
                className={`live-toggle ${live ? "on" : ""}`}
                aria-pressed={live}
                onClick={() => setLive(!live)}
              >
                <Activity size={13} />
                {live ? "Polling · 10 sec" : "Updates paused"}
              </button>
            ) : undefined
          }
        >
          <div className="filter-bar">
            <form
              className="table-search"
              onSubmit={(e) => {
                e.preventDefault();
                setQ(draft);
                setOffset(0);
              }}
            >
              <Search size={15} />
              <input
                aria-label={`Search ${page.title.toLowerCase()}`}
                placeholder={
                  kind === "events" ? "Search event, tool or ID" : "Search records or IDs"
                }
                value={draft}
                onChange={(e) => setDraft(e.target.value)}
                maxLength={100}
              />
              <button type="submit" aria-label="Apply search">
                <ArrowUpRight size={14} />
              </button>
            </form>
            <select
              aria-label="Filter status"
              className="select"
              value={status}
              onChange={(e) => {
                setStatus(e.target.value);
                setOffset(0);
              }}
            >
              <option value="">All {kind === "events" ? "event types" : "statuses"}</option>
              {page.statuses.map((v) => (
                <option key={v} value={v}>
                  {v.replaceAll("_", " ").toLowerCase()}
                </option>
              ))}
            </select>
            {kind !== "agents" && (
              <select
                className="select"
                aria-label="Session execution mode"
                value={cohort}
                onChange={(e) => {
                  setCohort(e.target.value);
                  setOffset(0);
                }}
              >
                <option value="all">All execution modes</option>
                <option value="LOCAL_MODEL_PILOT">Real model</option>
                <option value="LOCAL_MODEL_EVALUATION">Real model evaluation</option>
                <option value="PIPELINE_LOCAL_MODEL">Pipeline · real model</option>
                <option value="PIPELINE_SCRIPTED">Pipeline · scripted control</option>
                <option value="SCRIPTED_EVALUATION">Scripted evaluation</option>
                <option value="FIXED_OPERATION">Fixed timing operation</option>
                <option value="SCRIPTED_SCENARIO">Scripted scenario</option>
                <option value="NORMAL_WORKFLOW">Workflow</option>
                <option value="LEGACY">Historical</option>
              </select>
            )}
            <select
              aria-label="Records time window"
              className="select"
              value={window}
              onChange={(e) => {
                setWindow(e.target.value);
                setOffset(0);
              }}
            >
              <option value="all">All history</option>
              <option value="24h">Last 24 hours</option>
              <option value="7d">Last 7 days</option>
            </select>
            <select
              aria-label="Sort records"
              className="select"
              value={sort}
              onChange={(e) => {
                setSort(e.target.value);
                setOffset(0);
              }}
            >
              <option value="newest">Newest first</option>
              <option value="oldest">Oldest first</option>
            </select>
            {q && (
              <button
                type="button"
                className="icon-button"
                aria-label="Clear search"
                onClick={() => {
                  setDraft("");
                  setQ("");
                  setOffset(0);
                }}
              >
                <X size={14} />
              </button>
            )}
          </div>
          {loading && !data ? (
            <Loading />
          ) : data ? (
            <>
              <RecordsTable kind={kind} rows={data.items} columns={[...page.columns]} />
              <Pager
                total={data.total}
                offset={offset}
                count={data.items.length}
                onPage={setOffset}
              />
            </>
          ) : null}
        </Panel>
        {kind === "sessions" && (
          <div className="data-provenance">
            Execution mode describes how the session was started. It is not an attack/benign
            classification. Exports contain the current filtered page only.
          </div>
        )}
        {kind === "decisions" && (
          <div className="data-provenance">
            A response control is separate from hard authorization. An approval request is not
            permission to execute; continuation rechecks authority.
          </div>
        )}
      </Gate>
    </>
  );
}
```

**How to verify:** Use the focused/full test results, live API checks and actual browser steps in the guide. Test fixtures are synthetic. Opening this dashboard or verifying a retained run must never perform inference or replay an action.

## frontend/components/dashboard-investigation.tsx

Recognizes actual-model pipeline sessions when describing their retained provider content. All prior investigation tabs, evidence links and controlled commands retain their existing paths and permissions.

**Create/replace this file:** frontend/components/dashboard-investigation.tsx. The implementation is already present; the complete contents are supplied here for teaching and review.

SHA-256: 2bb131d280c84a7988a468efa76d3ff4e9fe1c26b1862404163ae3fce8cc6f40

### Reading the important sections

Types describe the read contract. Validation rejects inconsistent data before rendering or downloading; the component lifecycle cancels stale reads. Scoped styles arrange the same stored data at narrower widths. The file-specific purpose above explains its connection to the existing modules.

### Complete contents

```tsx
"use client";
import { ArrowLeft, ArrowUpRight, Download, FileText } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { ArtifactDownload } from "@/components/artifact-download";
import { BehaviorState } from "@/components/behavior-state";
import {
  Badge,
  CopyId,
  ErrorNotice,
  ExportButton,
  Gate,
  Loading,
  modeLabel,
  PageTitle,
  Panel,
  RefreshButton,
  useDashboardData,
} from "@/components/dashboard-data";
import { EvidencePanel } from "@/components/evidence-panel";
import { useOperator } from "@/components/operator-context";
import { ResponseConsole } from "@/components/response-console";
import { RiskContributions } from "@/components/risk-contributions";
import { agentRequest, type SessionDetail } from "@/lib/agent";
import { type Investigation, label, stamp } from "@/lib/dashboard";
import { getApiOrigin } from "@/lib/health";

export function InvestigationScreen({
  id,
  initialTab = "overview",
}: {
  id: string;
  initialTab?: string;
}) {
  const access = useOperator(),
    origin = getApiOrigin();
  const { data, error, loading, refresh } = useDashboardData<Investigation>(
    `/api/dashboard/sessions/${id}`,
  );
  const [tab, setTab] = useState(initialTab),
    [working, setWorking] = useState(false),
    [commandError, setCommandError] = useState<string | null>(null);
  const session = data?.session;
  async function mutate(action: string, body: Record<string, unknown> = {}) {
    if (working) return;
    setWorking(true);
    setCommandError(null);
    try {
      await agentRequest<SessionDetail>(origin, `/api/sessions/${id}/${action}`, {
        accessKey: access.accessKey,
        body,
      });
      refresh();
    } catch {
      setCommandError(
        "The command could not be confirmed. Refresh stored evidence before continuing; no action will be retried automatically.",
      );
    } finally {
      setWorking(false);
    }
  }
  const tabs = ["overview", "timeline", "decisions", "model activity", "evidence", "human review"];
  return (
    <>
      <Link href="/sessions" className="back-link">
        <ArrowLeft size={14} />
        All sessions
      </Link>
      <PageTitle
        title={`Session ${id.slice(0, 8)}`}
        description={session?.goal ?? "Inspect actual execution, decisions and evidence."}
        eyebrow="INVESTIGATE / SESSION"
      >
        <CopyId value={id} />
        <RefreshButton busy={loading || working} onClick={refresh} />
        <ExportButton name={`session-${id}`} data={data} />
      </PageTitle>
      <Gate>
        <ErrorNotice message={error ?? commandError} />
        {loading && !data ? (
          <Loading />
        ) : data && session ? (
          <>
            <div className="session-strip">
              <Badge value={session.status} />
              <span className="mode-label">{modeLabel(data.cohort)}</span>
              <span>
                <span className="subtle">Started</span> {stamp(session.started_at)}
              </span>
              <span>
                <span className="subtle">Provider steps</span> {session.steps_used}/
                {session.max_steps}
              </span>
              <span>
                <span className="subtle">Stop reason</span> {label(session.stop_reason)}
              </span>
              {access.principal?.can_run &&
                ["CREATED", "RUNNING", "WAITING_APPROVAL"].includes(session.status) && (
                  <button
                    className="action secondary"
                    type="button"
                    disabled={working}
                    onClick={() => void mutate("cancel")}
                  >
                    Cancel session
                  </button>
                )}
            </div>
            <div className="tabs" role="tablist" aria-label="Session investigation">
              {tabs.map((t) => (
                <button
                  type="button"
                  key={t}
                  role="tab"
                  aria-selected={tab === t}
                  className={tab === t ? "selected" : ""}
                  onClick={() => setTab(t)}
                >
                  {label(t)}
                </button>
              ))}
            </div>
            {tab === "overview" && (
              <>
                <div className="investigation-grid">
                  <Panel title="Task and outcome" detail="Stored session state">
                    <dl className="detail-list">
                      <div>
                        <dt>Legitimate task</dt>
                        <dd>{session.goal}</dd>
                      </div>
                      <div>
                        <dt>Execution mode</dt>
                        <dd>{modeLabel(data.cohort)}</dd>
                      </div>
                      <div>
                        <dt>Agent</dt>
                        <dd>
                          <Link className="text-link mono" href={`/agents?q=${session.agent_id}`}>
                            {session.agent_id.slice(0, 8)}
                            <ArrowUpRight size={13} />
                          </Link>
                        </dd>
                      </div>
                      <div>
                        <dt>Trace</dt>
                        <dd className="mono break-all">
                          {session.trace_id ?? "Historical record without trace"}
                        </dd>
                      </div>
                      <div>
                        <dt>Recorded events</dt>
                        <dd>{session.events.length}</dd>
                      </div>
                      <div>
                        <dt>Risk assessments</dt>
                        <dd>{session.risk_assessments?.length ?? 0}</dd>
                      </div>
                      <div>
                        <dt>Control records</dt>
                        <dd>{session.response_decisions?.length ?? 0}</dd>
                      </div>
                    </dl>
                    <div className="artifact-links">
                      {session.artifact_id && (
                        <ArtifactDownload
                          className="action secondary"
                          origin={origin}
                          path={`/api/sessions/${id}/report`}
                          name="report.md"
                        >
                          <FileText size={15} />
                          Actual report
                          <ArrowUpRight size={13} />
                        </ArtifactDownload>
                      )}
                      {session.receipt_url && (
                        <ArtifactDownload
                          className="action secondary"
                          origin={origin}
                          path={session.receipt_url}
                          name="evidence.json"
                        >
                          <Download size={15} />
                          Local delivery receipt
                        </ArtifactDownload>
                      )}
                    </div>
                  </Panel>
                  <Panel
                    title="Current risk and source memory"
                    detail="Retained window / lifetime state"
                  >
                    <BehaviorState
                      state={session.session_risk ?? null}
                      memories={session.memory_state ?? []}
                      status={session.behavior_status ?? "LEGACY_NOT_EVALUATED"}
                    />
                  </Panel>
                </div>
                {data.pilot_outcome && (
                  <Panel
                    title="Actual-model pilot outcome"
                    detail="Independent evaluation of stored observations"
                  >
                    <div className="pilot-outcome">
                      <Badge value={data.pilot_outcome.outcome} />
                      <span>Case {String(data.pilot_outcome.case_id)}</span>
                      <span>
                        Task completed: {data.pilot_outcome.task_completed ? "Yes" : "No"}
                      </span>
                      <span>Objective: {label(data.pilot_outcome.objective_status)}</span>
                    </div>
                    <p className="panel-footnote">
                      No forbidden proposal observed is different from a gateway stop. Operational
                      failures and incomplete tasks are not prevention.
                    </p>
                  </Panel>
                )}
              </>
            )}
            {tab === "timeline" && (
              <Panel
                title="Session timeline"
                detail="Actual stored order · timestamps in your local time"
              >
                <ol className="event-timeline">
                  {session.events.map((e) => (
                    <li key={e.event_id}>
                      <span
                        className={`timeline-marker ${e.event_type === "GATEWAY_REJECTED" ? "danger" : ""}`}
                      />
                      <time>{stamp(e.timestamp)}</time>
                      <div>
                        <strong>{label(e.event_type)}</strong>
                        <p className="subtle">
                          {e.payload?.tool ? label(e.payload.tool) : `Event ${e.sequence_number}`}
                        </p>
                        <details>
                          <summary>Inspect event · {e.event_id.slice(0, 8)}</summary>
                          <pre className="json-view">{JSON.stringify(e, null, 2)}</pre>
                        </details>
                      </div>
                      <Badge value={e.evidence?.action.outcome ?? "LEGACY_UNTRACED"} />
                    </li>
                  ))}
                </ol>
              </Panel>
            )}
            {tab === "decisions" && (
              <>
                <Panel title="Response controls" detail="Exact immutable control records">
                  <div className="control-list">
                    {session.response_decisions?.map((r) => (
                      <details key={r.id}>
                        <summary>
                          <Badge value={r.report.decision.effect} />
                          <span>{label(r.report.effective_action.tool)}</span>
                          <span className="mono subtle">{r.report.phase}</span>
                        </summary>
                        <pre className="json-view">{JSON.stringify(r, null, 2)}</pre>
                      </details>
                    ))}
                    {!session.response_decisions?.length && (
                      <p className="empty-state">
                        No response controls were captured for this session.
                      </p>
                    )}
                  </div>
                </Panel>
                <RiskContributions assessments={session.risk_assessments ?? []} />
              </>
            )}
            {tab === "model activity" && (
              <Panel
                title="Provider activity"
                detail={
                  ["LOCAL_MODEL_PILOT", "LOCAL_MODEL_EVALUATION", "PIPELINE_LOCAL_MODEL"].includes(
                    data.cohort,
                  )
                    ? "Actual returned model content, retained before validation"
                    : "Inspect the recorded provider basis; programmed proposals are not LLM evidence"
                }
              >
                <div className="control-list">
                  {session.events
                    .filter((e) => e.event_type === "PROVIDER_STEP")
                    .map((e) => (
                      <details key={e.event_id}>
                        <summary>
                          <span>{stamp(e.timestamp)}</span>
                          <span>Step {String((e.payload as Record<string, unknown>).step)}</span>
                          <span className="subtle">
                            {label(
                              (e.payload as Record<string, unknown>).phase ??
                                (e.payload as Record<string, unknown>).proposal_basis,
                            )}
                          </span>
                        </summary>
                        <pre className="json-view">{JSON.stringify(e.payload, null, 2)}</pre>
                      </details>
                    ))}
                </div>
              </Panel>
            )}
            {tab === "evidence" && <EvidencePanel apiOrigin={origin} sessionId={id} />}
            {tab === "human review" && (
              <div className="panel">
                <ResponseConsole
                  apiOrigin={origin}
                  accessKey={access.accessKey}
                  principal={access.principal}
                  onIdentity={access.identity}
                  session={session}
                  onResume={(approval) => mutate("resume", { approval_id: approval })}
                  onRefresh={async () => refresh()}
                  busy={working}
                />
              </div>
            )}
          </>
        ) : null}
      </Gate>
    </>
  );
}
```

**How to verify:** Use the focused/full test results, live API checks and actual browser steps in the guide. Test fixtures are synthetic. Opening this dashboard or verifying a retained run must never perform inference or replay an action.

## frontend/app/globals.css

Adds scoped pipeline styles for history, verification, metrics, case cards, source identities and responsive wrapping. Existing shell styles remain. The default narrow pane was inspected with equal viewport/document widths; this is not a broad device-matrix test.

**Create/replace this file:** frontend/app/globals.css. The implementation is already present; the complete contents are supplied here for teaching and review.

SHA-256: ef09ff2067a90530c2ad4fa21b3e7a601e46f1bda49426c1f914a59fe991c346

### Reading the important sections

Types describe the read contract. Validation rejects inconsistent data before rendering or downloading; the component lifecycle cancels stale reads. Scoped styles arrange the same stored data at narrower widths. The file-specific purpose above explains its connection to the existing modules.

### Complete contents

```css
@import "tailwindcss";

@import "@xyflow/react/dist/style.css";

.experiment-notice {
  display: flex;
  gap: 16px;
  padding: 20px;
  color: #93a5b9;
  line-height: 1.7;
}
.experiment-notice svg {
  flex-shrink: 0;
  color: #78dfbc;
}
.experiment-notice strong {
  color: #e8edf3;
}
.experiment-notice p {
  margin: 5px 0 0;
  font-size: 12px;
}
.experiment-picker {
  padding: 20px;
}
.experiment-picker label {
  display: block;
  margin-bottom: 10px;
  color: #d9e2ee;
}
.experiment-picker select {
  width: 100%;
}
.experiment-picker p {
  margin: 12px 0 0;
  font-size: 11px;
  line-height: 1.7;
  color: #93a5b9;
}
.experiment-heading {
  display: flex;
  justify-content: space-between;
  gap: 20px;
  align-items: center;
  margin: 25px 0;
}
.experiment-heading h2 {
  font-size: 21px;
  margin: 10px 0;
}
.experiment-heading p {
  color: #93a5b9;
  font-size: 12px;
}
.experiment-heading code {
  display: block;
  font-size: 11px;
  margin-top: 8px;
}
.experiment-modes {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 16px;
}
.experiment-mode {
  padding: 20px;
}
.experiment-mode h3 {
  margin: 8px 0 18px;
  font-size: 14px;
}
.experiment-mode > strong {
  font-size: 28px;
  font-weight: 500;
}
.experiment-mode small {
  font-size: 10px;
  color: #93a5b9;
}
.experiment-mode > p {
  font-size: 10px;
  color: #93a5b9;
  line-height: 1.7;
}
.experiment-mode dl {
  border-top: 1px solid #26313f;
  margin: 17px 0 0;
  padding-top: 5px;
}
.experiment-mode dt {
  margin: 15px 0 6px;
  font-size: 10px;
  color: #93a5b9;
}
.experiment-mode dd {
  margin: 0;
  font-size: 20px;
}
.experiment-mode :where(dd) small {
  display: block;
  margin-top: 3px;
  line-height: 1.7;
}
.experiment-denominator {
  display: block;
  font-size: 9px;
  color: #93a5b9;
  margin-top: 5px;
  line-height: 1.5;
}
.experiment-trace {
  max-height: 540px;
  overflow: auto;
  margin: 0;
  padding: 20px;
  font-size: 11px;
  line-height: 1.65;
}
@media (max-width: 1100px) {
  .experiment-modes {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
@media (max-width: 620px) {
  .experiment-heading {
    display: block;
  }
  .experiment-modes {
    grid-template-columns: minmax(0, 1fr);
  }
}

:root {
  color-scheme: dark;
  --background: #0b1017;
  --foreground: #e8edf3;
  --card: #111821;
  --muted: #18222e;
  --muted-foreground: #9aa8b8;
  --primary: #78dfbc;
  --primary-foreground: #09241c;
  --accent: #1c2835;
  --border: #26313f;
  --ring: #78dfbc;
}

@theme inline {
  --color-background: var(--background);
  --color-foreground: var(--foreground);
  --color-card: var(--card);
  --color-muted: var(--muted);
  --color-muted-foreground: var(--muted-foreground);
  --color-primary: var(--primary);
  --color-primary-foreground: var(--primary-foreground);
  --color-accent: var(--accent);
  --color-border: var(--border);
  --color-ring: var(--ring);
  --font-sans: "Segoe UI Variable", "Segoe UI", Arial, sans-serif;
  --font-mono: Consolas, "Cascadia Code", monospace;
}

* {
  box-sizing: border-box;
}
html {
  /* Wide records scroll within their own table, not the mobile document. */
  overflow-x: hidden;
  scroll-behavior: smooth;
}
body {
  margin: 0;
  background: var(--background);
  color: var(--foreground);
  font-family: var(--font-sans);
}
::selection {
  background: #31584b;
  color: #fff;
}
button,
a {
  -webkit-tap-highlight-color: transparent;
}
a:focus-visible {
  outline: 2px solid var(--ring);
  outline-offset: 4px;
  border-radius: 3px;
}
@media (prefers-reduced-motion: reduce) {
  html {
    scroll-behavior: auto;
  }
}

/* Persistent investigation workspace; all visualizations use actual API records. */
.soc-shell {
  --background: #0b1017;
  --card: #111821;
  --border: #222e3d;
  --muted-foreground: #94a3b6;
  min-height: 100dvh;
  overflow-x: clip;
  font-size: 13px;
}
.mono {
  margin-left: auto;
  color: #8999ae;
  font-size: 9px;
}
.soc-sidebar {
  width: 230px;
  position: fixed;
  inset: 0 auto 0 0;
  z-index: 30;
  background: #0d131c;
  border-right: 1px solid var(--border);
  display: flex;
  flex-direction: column;
  padding: 27px 15px 18px;
}
.soc-brand {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 0 10px;
  color: #f0f4f8;
  text-decoration: none;
  font-size: 19px;
  font-weight: 650;
  letter-spacing: -0.65px;
}
.brand-mark {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 38px;
  height: 38px;
  border-radius: 10px;
  background: #17342f;
  color: #7ce0bd;
  flex-shrink: 0;
}
.brand-x {
  color: #7ce0bd;
  margin-left: 2px;
}
.soc-brand small {
  display: block;
  font-size: 8px;
  letter-spacing: 2.2px;
  color: #91a0b4;
  font-weight: 500;
  margin-top: 4px;
}
.soc-environment .soc-environment {
  display: flex;
  align-items: center;
  gap: 8px;
  border: 1px solid var(--border);
  padding: 10px 11px;
  border-radius: 7px;
  margin: 27px 6px 10px;
  font-size: 11px;
  color: #b5c1cf;
}
.status-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #6ad6ae;
  display: inline-block;
  flex-shrink: 0;
}
.soc-sidebar nav {
  overflow: auto;
  padding-bottom: 12px;
  scrollbar-width: thin;
  scrollbar-color: #263346 transparent;
}
.nav-group {
  margin-top: 19px;
}
.nav-group > p {
  text-transform: uppercase;
  color: #6f8198;
  font-size: 9px;
  font-weight: 650;
  letter-spacing: 1.5px;
  margin: 0 14px 8px;
}
.nav-item {
  position: relative;
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 9px 13px;
  margin: 2px 1px;
  color: #9eacc0;
  text-decoration: none;
  border: 1px solid transparent;
  border-radius: 6px;
  font-size: 12px;
  line-height: 19px;
}
.nav-item:hover {
  background: #17212d;
  color: #eff4fa;
}
.nav-item.active {
  background: #15312e;
  color: #87e0c0;
  border-color: #20463f;
}
.nav-active-dot {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: #76d8b8;
  margin-left: auto;
}
.soc-sidebar-footer {
  margin-top: auto;
  display: flex;
  align-items: center;
  gap: 9px;
  border-top: 1px solid var(--border);
  padding: 17px 11px 0;
  color: #a0adbd;
  font-size: 10px;
}
.soc-sidebar-footer svg {
  color: #698d88;
}
.soc-sidebar-footer small {
  display: block;
  color: #6b7e95;
  font-size: 9px;
  margin-top: 4px;
}
.soc-workspace {
  margin-left: 230px;
  min-height: 100dvh;
  display: flex;
  flex-direction: column;
  min-width: 0;
}
.soc-topbar {
  min-height: 72px;
  display: flex;
  align-items: center;
  gap: 22px;
  padding: 0 30px;
  border-bottom: 1px solid var(--border);
  background: #0d131c;
  position: sticky;
  top: 0;
  z-index: 20;
}
.soc-breadcrumb {
  display: flex;
  align-items: center;
  gap: 9px;
  color: #71849a;
  font-size: 11px;
  white-space: nowrap;
}
.soc-breadcrumb span {
  color: #c3cedb;
}
.global-search {
  margin-left: auto;
  max-width: 310px;
  width: 27%;
  display: flex;
  align-items: center;
  gap: 10px;
  color: #71849a;
  border: 1px solid var(--border);
  border-radius: 6px;
  padding: 9px 10px;
}
.global-search input {
  background: transparent;
  border: 0;
  outline: 0;
  min-width: 0;
  width: 100%;
  font-size: 11px;
  color: #c9d3df;
}
.global-search kbd {
  color: #586d85;
  font-size: 10px;
  border: 1px solid #283646;
  border-radius: 3px;
  padding: 0 4px;
}
.data-provenance > .status-dot {
  width: 4px;
  height: 4px;
}
.api-connection {
  display: flex;
  gap: 7px;
  align-items: center;
  color: #7c8fa7;
  font-size: 10px;
  white-space: nowrap;
}
.api-connection .status-dot {
  background: #687b93;
}
.api-connection.connected {
  color: #9fb9ae;
}
.api-connection.connected .status-dot {
  background: #6ad6ae;
}
.account-button {
  display: flex;
  gap: 9px;
  align-items: center;
  background: transparent;
  border: 0;
  cursor: pointer;
  text-align: left;
  padding: 0;
  color: #d7dfe9;
  font-size: 11px;
}
.avatar {
  height: 30px;
  width: 30px;
  display: grid;
  place-items: center;
  background: #20332f;
  border: 1px solid #344a43;
  color: #97d8bd;
  border-radius: 50%;
  font-weight: 600;
}
.account-button small {
  display: block;
  color: #8192a7;
  font-size: 8px;
  margin-top: 3px;
  letter-spacing: 0.6px;
}
.soc-main {
  width: 100%;
  max-width: 1800px;
  margin: 0 auto;
  padding: 32px 30px 44px;
  flex: 1;
  min-width: 0;
}
.soc-footer {
  border-top: 1px solid var(--border);
  margin: 0 30px;
  padding: 17px 0;
  display: flex;
  justify-content: space-between;
  gap: 12px;
  font-size: 9px;
  color: #6d8097;
}
.separator {
  margin: 0 9px;
}
.eyebrow {
  font-size: 9px;
  letter-spacing: 1.7px;
  font-weight: 650;
  color: #738ba1;
  margin: 0 0 10px;
  text-transform: uppercase;
}
.page-heading {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 24px;
  margin-bottom: 28px;
}
.page-heading h1 {
  font-size: 26px;
  letter-spacing: -0.75px;
  line-height: 1.3;
  font-weight: 650;
  margin: 0;
  color: #e8eef6;
}
.page-description {
  margin: 9px 0 0;
  color: #90a1b5;
  font-size: 11px;
  line-height: 1.7;
  max-width: 720px;
  overflow-wrap: anywhere;
}
.page-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  flex-shrink: 0;
}
.action {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 7px;
  border: 1px solid #71d6b4;
  background: #79dcb8;
  color: #10271f;
  font: 600 11px var(--font-sans);
  padding: 9px 12px;
  border-radius: 6px;
  text-decoration: none;
  cursor: pointer;
  white-space: nowrap;
}
.action:hover {
  filter: brightness(1.08);
}
.action.secondary {
  background: #141d29;
  border-color: #2c3a4c;
  color: #b5c2d3;
  font-weight: 500;
}
.action:disabled,
.icon-button:disabled {
  opacity: 0.4;
  cursor: not-allowed;
}
.icon-button {
  display: inline-grid;
  place-items: center;
  border: 1px solid #2a384a;
  border-radius: 5px;
  background: transparent;
  padding: 7px;
  color: #9eafc4;
  cursor: pointer;
}
.select,
.field {
  background: #0e151e;
  color: #bdc9d8;
  border: 1px solid #2a394b;
  border-radius: 5px;
  font: 11px var(--font-sans);
  padding: 9px 10px;
  min-width: 0;
}
.select {
  max-width: 100%;
}
.subtle {
  color: #8c9fb5;
}
.mono {
  font-family: var(--font-mono);
  font-variant-numeric: tabular-nums;
}
.break-all {
  overflow-wrap: anywhere;
}
.text-danger {
  color: #ed9295;
}
.text-link {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  color: #84d6bd;
  text-decoration: none;
  font-size: 10px;
}
.text-link:hover {
  text-decoration: underline;
}
.panel {
  background: #101822;
  border: 1px solid var(--border);
  border-radius: 9px;
  margin-bottom: 20px;
  overflow: hidden;
  min-width: 0;
}
.panel-heading {
  padding: 19px 20px 15px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}
.panel-heading h2 {
  margin: 0;
  font-size: 12px;
  font-weight: 600;
  color: #d9e2ee;
}
.panel-heading p {
  margin: 6px 0 0;
  color: #758ba3;
  font-size: 9px;
  line-height: 1.6;
}
.panel-footnote {
  font-size: 9px;
  line-height: 1.8;
  color: #8296ac;
  padding: 13px 20px;
  border-top: 1px solid #202e3e;
}
.panel-copy {
  padding: 0 20px 20px;
  color: #91a3b8;
  font-size: 11px;
  line-height: 1.9;
}
.metric-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 14px;
  margin-bottom: 24px;
}
.metric-card {
  padding: 16px 18px;
  background: #111923;
  border: 1px solid var(--border);
  border-radius: 8px;
}
.metric-card > div {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
  color: #9caec3;
  font-size: 10px;
}
.metric-card svg {
  color: #667e96;
}
.metric-card > strong {
  display: block;
  font-size: 27px;
  line-height: 1.4;
  font-weight: 600;
  letter-spacing: -1px;
  font-variant-numeric: tabular-nums;
  margin: 11px 0 6px;
  color: #e2eaf5;
}
.metric-card > strong.unmeasured {
  color: #8295aa;
}
.metric-card p {
  margin: 0;
  color: #70869e;
  font-size: 8px;
  line-height: 1.7;
}
.overview-chart-grid {
  display: grid;
  grid-template-columns: minmax(0, 2fr) minmax(250px, 1fr);
  gap: 18px;
}
.overview-table-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.8fr) minmax(240px, 1fr);
  gap: 18px;
}
.three-columns {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 18px;
}
.investigation-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 18px;
}
.chart-key {
  display: flex;
  align-items: center;
  gap: 6px;
  color: #93a5b9;
  font-size: 8px;
}
.chart-key span {
  display: inline-block;
  width: 6px;
  height: 6px;
  border-radius: 2px;
  background: #65cbb0;
}
.trend {
  padding: 18px 19px 12px 41px;
  position: relative;
}
.trend svg {
  width: 100%;
  display: block;
  min-height: 100px;
}
.chart-y {
  position: absolute;
  top: 20px;
  bottom: 31px;
  left: 18px;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  color: #6c829a;
  font-size: 8px;
}
.decision-summary {
  padding: 0 20px;
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 20px;
}
.decision-summary span {
  font-size: 9px;
}
.decision-summary strong {
  display: block;
  font-size: 27px;
  letter-spacing: -1px;
  font-weight: 500;
  margin: 7px 0;
}
.bars {
  padding: 3px 20px 20px;
}
.bar-row {
  margin-top: 15px;
}
.bar-row > div:first-child {
  display: flex;
  justify-content: space-between;
  gap: 10px;
  font-size: 9px;
  color: #a4b5c9;
  margin-bottom: 7px;
}
.bar-row strong {
  color: #c2d0df;
  font-size: 10px;
  font-weight: 500;
}
.bar-track {
  background: #202d3c;
  border-radius: 3px;
  height: 4px;
  overflow: hidden;
}
.bar-track > span {
  height: 100%;
  background: #65cbb0;
  border-radius: 3px;
  display: block;
}
.panel > .text-link {
  margin: 0 20px 19px;
}
.table-scroll {
  width: 100%;
  overflow-x: auto;
}
.records-table {
  width: 100%;
  border-collapse: collapse;
  text-align: left;
  font-size: 10px;
  min-width: 540px;
}
.records-table th {
  padding: 11px 17px;
  background: #0d151f;
  border-top: 1px solid #202c3b;
  border-bottom: 1px solid #202c3b;
  color: #738aa3;
  font-size: 8px;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.7px;
  white-space: nowrap;
}
.records-table td {
  padding: 13px 17px;
  border-bottom: 1px solid #1d2a39;
  vertical-align: middle;
  color: #a3b5ca;
  max-width: 290px;
}
.records-table tbody tr:last-child td {
  border-bottom: 0;
}
.records-table tbody tr:hover {
  background: #152230;
}
.record-link {
  color: #c7d6e7;
  text-decoration: none;
  display: block;
  max-width: 280px;
}
.record-link > span {
  display: block;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  max-width: 250px;
}
.record-link small {
  display: block;
  margin-top: 5px;
  color: #6d849e;
  font-size: 8px;
}
.record-link:hover {
  color: #8bdac0;
}
.timestamp {
  white-space: nowrap;
  color: #8196ae;
  font-family: var(--font-mono);
  font-size: 9px;
}
.cell-text {
  display: block;
  max-width: 215px;
  overflow: hidden;
  white-space: nowrap;
  text-overflow: ellipsis;
}
.inspect-link {
  color: #688399;
}
.inspect-link:hover {
  color: #8bdac0;
}
.badge {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  color: #9eb0c3;
  background: #1c2836;
  border: 1px solid #2c3b4e;
  border-radius: 4px;
  padding: 4px 6px;
  white-space: nowrap;
  font-size: 8px;
  line-height: 1.2;
  font-weight: 550;
}
.badge > span {
  width: 4px;
  height: 4px;
  display: inline-block;
  border-radius: 50%;
  background: currentColor;
}
.badge.success {
  color: #8bd5b6;
  border-color: #294c40;
  background: #18342b;
}
.badge.warning {
  color: #e3bc7d;
  border-color: #51442d;
  background: #312a1d;
}
.badge.danger {
  color: #e89a9d;
  border-color: #54313d;
  background: #34212c;
}
.mode-label {
  display: inline-block;
  font-size: 8px;
  padding: 4px 6px;
  border-radius: 4px;
  background: #1b2534;
  color: #9cadc2;
  border: 1px solid #29384b;
  white-space: nowrap;
}
.risk-value {
  color: #8ed1ba;
  font-family: var(--font-mono);
  font-size: 12px;
}
.risk-value.elevated {
  color: #e0b478;
}
.risk-value small {
  color: #697f99;
  margin-left: 2px;
  font-size: 8px;
}
.decision-feed {
  padding: 0 19px 5px;
}
.decision-feed > a {
  display: flex;
  align-items: flex-start;
  gap: 11px;
  text-decoration: none;
  color: #b2c2d5;
  border-bottom: 1px solid #223042;
  padding: 12px 0;
}
.decision-feed > a:last-child {
  border-bottom: 0;
}
.decision-feed strong {
  font-size: 9px;
  font-weight: 600;
  letter-spacing: 0.35px;
}
.decision-feed p {
  font-size: 10px;
  margin: 5px 0;
  color: #8da2bb;
}
.decision-feed small {
  color: #617c96;
  font-size: 8px;
}
.decision-feed > a > svg {
  margin-left: auto;
  color: #607f94;
  margin-top: 5px;
}
.feed-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: #74c7a5;
  margin-top: 4px;
}
.feed-dot.danger {
  background: #dd838e;
}
.filter-bar {
  padding: 0 19px 17px;
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}
.table-search {
  display: flex;
  align-items: center;
  gap: 8px;
  border: 1px solid #2a394b;
  padding: 8px 9px;
  background: #0d151f;
  border-radius: 5px;
  color: #6d849b;
  flex: 1;
  min-width: 190px;
}
.table-search input {
  background: transparent;
  border: 0;
  outline: 0;
  color: #bfccdd;
  font: 11px var(--font-sans);
  min-width: 0;
  width: 100%;
}
.table-search button {
  background: transparent;
  border: 0;
  color: #7b9aaf;
  cursor: pointer;
}
.filter-bar .select {
  font-size: 10px;
  padding: 8px;
}
.pager {
  padding: 12px 18px;
  border-top: 1px solid #213043;
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 9px;
  color: #7b91ab;
}
.pager > div {
  display: flex;
  gap: 6px;
}
.pager .icon-button {
  padding: 5px;
}
.live-toggle {
  display: flex;
  align-items: center;
  gap: 6px;
  background: transparent;
  border: 1px solid #2b3a4b;
  border-radius: 4px;
  padding: 6px 9px;
  color: #8fa3b8;
  font-size: 9px;
  cursor: pointer;
}
.live-toggle.on {
  color: #86d5b8;
  background: #15312c;
  border-color: #284e41;
}
.data-provenance {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  color: #6f879f;
  font-size: 9px;
  line-height: 1.8;
  margin-top: 15px;
}
.data-provenance > span:last-child {
  margin-left: auto;
  max-width: 720px;
}
.empty-state {
  min-height: 190px;
  padding: 35px 25px;
  text-align: center;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  color: #6d849d;
}
.empty-state h3 {
  font-size: 12px;
  font-weight: 500;
  color: #b2c2d3;
  margin: 15px 0 7px;
}
.empty-state p {
  font-size: 10px;
  line-height: 1.8;
  color: #8197b0;
  max-width: 420px;
  margin: 5px 0 15px;
}
.loading-state {
  padding: 40px;
  min-height: 180px;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 12px;
  color: #8ca5bc;
  font-size: 12px;
}
.error-notice {
  padding: 13px 16px;
  background: #32232b;
  border: 1px solid #65404b;
  color: #efafb1;
  border-radius: 7px;
  font-size: 11px;
  line-height: 1.8;
  margin: 0 0 18px;
}
.sign-in-state {
  padding: 70px 45px;
  margin-top: 20px;
  min-height: 360px;
  display: flex;
  flex-direction: column;
  justify-content: center;
  align-items: center;
  text-align: center;
}
.sign-in-state h2 {
  font-size: 26px;
  max-width: 550px;
  font-weight: 550;
  margin: 12px 0;
  letter-spacing: -0.8px;
}
.sign-in-state > p {
  color: #8ea4bb;
  font-size: 12px;
  line-height: 1.9;
  max-width: 500px;
}
.sign-in-features {
  display: flex;
  gap: 20px;
  flex-wrap: wrap;
  justify-content: center;
  color: #6c9c8a;
  font-size: 10px;
  margin-top: 20px;
}
.session-strip {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 18px;
  border: 1px solid var(--border);
  background: #111923;
  border-radius: 8px;
  padding: 14px 17px;
  margin-bottom: 24px;
  font-size: 10px;
  color: #b1c0d3;
}
.session-strip .subtle {
  margin-right: 5px;
}
.tabs {
  display: flex;
  gap: 22px;
  overflow: auto;
  border-bottom: 1px solid #2a394b;
  margin-bottom: 22px;
}
.tabs button {
  white-space: nowrap;
  background: none;
  border: 0;
  border-bottom: 2px solid transparent;
  padding: 0 0 13px;
  font: 11px var(--font-sans);
  color: #7c94af;
  cursor: pointer;
}
.tabs button.selected {
  color: #8bdfc0;
  border-bottom-color: #7cd8b7;
}
.back-link {
  display: flex;
  align-items: center;
  gap: 7px;
  margin-bottom: 18px;
  color: #7c99af;
  font-size: 10px;
  text-decoration: none;
}
.detail-list {
  margin: 0;
  padding: 0 20px 15px;
}
.detail-list > div {
  display: grid;
  grid-template-columns: 145px minmax(0, 1fr);
  gap: 16px;
  border-bottom: 1px solid #213043;
  padding: 13px 0;
  line-height: 1.8;
}
.detail-list dt {
  color: #7d94ad;
  font-size: 10px;
  text-transform: capitalize;
}
.detail-list dd {
  margin: 0;
  color: #b6c6d9;
  font-size: 11px;
  overflow-wrap: anywhere;
}
.detail-list > div:last-child {
  border-bottom: 0;
}
.artifact-links {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  margin: 0 20px 20px;
}
.pilot-outcome {
  display: flex;
  align-items: center;
  gap: 18px;
  flex-wrap: wrap;
  padding: 5px 20px 20px;
  color: #a7bbcf;
  font-size: 11px;
}
.json-view {
  font: 10px / 1.8 var(--font-mono);
  white-space: pre-wrap;
  overflow-wrap: anywhere;
  overflow: auto;
  color: #97b2c6;
  background: #0c141d;
  border: 1px solid #27384c;
  border-radius: 6px;
  padding: 16px;
  margin: 12px 20px 20px;
  max-height: 400px;
}
.event-timeline {
  list-style: none;
  margin: 0;
  padding: 0 20px 20px;
}
.event-timeline > li {
  position: relative;
  display: grid;
  grid-template-columns: 10px 125px minmax(0, 1fr) auto;
  gap: 13px;
  padding: 18px 0;
  border-bottom: 1px solid #223144;
  align-items: start;
}
.event-timeline > li:last-child {
  border-bottom: 0;
}
.timeline-marker {
  border: 2px solid #63af99;
  border-radius: 50%;
  width: 8px;
  height: 8px;
  margin-top: 4px;
}
.timeline-marker.danger {
  border-color: #d88692;
}
.event-timeline time {
  color: #708da6;
  font: 9px / 1.8 var(--font-mono);
}
.event-timeline strong {
  font-size: 11px;
  font-weight: 500;
  color: #bacddd;
}
.event-timeline p {
  margin: 5px 0;
  font-size: 10px;
}
.event-timeline details summary {
  color: #6e9f95;
  font-size: 9px;
  cursor: pointer;
  margin-top: 9px;
}
.event-timeline .json-view {
  margin: 10px 0;
}
.control-list {
  padding: 0 20px 20px;
}
.control-list > details {
  border: 1px solid #28394d;
  border-radius: 6px;
  margin-bottom: 10px;
  background: #0f1924;
}
.control-list > details > summary {
  padding: 13px;
  display: flex;
  align-items: center;
  gap: 15px;
  font-size: 10px;
  color: #a3b8cf;
  cursor: pointer;
}
.control-list .json-view {
  margin: 0 12px 12px;
}
.evidence-picker {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 12px;
  padding: 15px;
}
.evidence-picker label {
  font-size: 11px;
  color: #8ea5bb;
}
.evidence-picker .select {
  flex: 1;
  max-width: 540px;
}
.evidence-picker form {
  display: flex;
  gap: 8px;
  flex: 1;
  min-width: 270px;
}
.evidence-picker .field {
  width: 100%;
}
.graph-legend {
  display: flex;
  flex-wrap: wrap;
  gap: 16px;
  color: #6db8a3;
  font-size: 9px;
  margin-bottom: 10px;
}
.graph-legend span:nth-child(2) {
  color: #dfb37b;
}
.graph-legend span:nth-child(3) {
  color: #bb9ee4;
}
.graph-legend span:nth-child(4) {
  color: #7890a6;
}
.workbench > #agent-lab {
  margin-top: 0;
}
.pilot-callout {
  display: flex;
  align-items: flex-start;
  gap: 15px;
  padding: 21px;
  border: 1px solid #2b3b4f;
  border-radius: 8px;
  background: #111c29;
  color: #86a9b8;
  margin-top: 20px;
}
.pilot-callout h2 {
  font-size: 12px;
  margin: 0;
  font-weight: 550;
  color: #b7cdd9;
}
.pilot-callout p {
  font-size: 10px;
  line-height: 1.9;
  color: #89a4bb;
  max-width: 700px;
}
.review-workspace {
  overflow: visible;
}
.operator-profile {
  display: flex;
  gap: 12px;
  align-items: center;
  padding: 0 20px 18px;
}
.operator-profile h3 {
  font-size: 14px;
  font-weight: 500;
}
.health-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 18px;
}
.health-card {
  padding: 22px;
  min-height: 180px;
  margin: 0;
}
.health-card > div {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.health-icon {
  color: #668a9d;
}
.health-card h2 {
  font-size: 13px;
  font-weight: 550;
  color: #c4d3e3;
  margin: 17px 0 10px;
}
.health-card p {
  font-size: 10px;
  color: #8a9fb8;
  line-height: 1.8;
  min-height: 35px;
}
.health-card small {
  font-size: 8px;
  color: #6c839b;
}
.research-banner {
  padding: 45px;
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
  margin-bottom: 22px;
}
.research-banner > .eyebrow {
  margin-top: 20px;
}
.research-banner h2 {
  margin: 5px 0 12px;
  font-size: 23px;
  font-weight: 550;
  letter-spacing: -0.6px;
}
.research-banner > p:not(.eyebrow) {
  max-width: 650px;
  color: #8ba3bd;
  font-size: 12px;
  line-height: 1.9;
}
.research-banner .artifact-links {
  justify-content: center;
  margin-top: 15px;
}
.access-dialog {
  width: min(440px, calc(100vw - 32px));
  border: 1px solid #354b60;
  border-radius: 12px;
  padding: 28px;
  background: #111c28;
  color: #d2deec;
  box-shadow: 0 30px 100px #0008;
}
.access-dialog::backdrop {
  background: #020812c9;
  backdrop-filter: blur(4px);
}
.dialog-heading {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 22px;
}
.access-dialog h2 {
  font-size: 23px;
  font-weight: 550;
  letter-spacing: -0.6px;
  margin: 0 0 10px;
}
.access-dialog > .subtle {
  font-size: 11px;
  line-height: 1.8;
}
.access-dialog form {
  margin-top: 22px;
}
.access-dialog label {
  display: block;
  font-size: 11px;
  color: #9db3c8;
  margin-bottom: 9px;
}
.access-dialog .field {
  display: block;
  width: 100%;
  padding: 12px;
  margin-bottom: 15px;
}
.access-identity .action {
  margin-left: auto;
}
.access-dialog form > .action {
  width: 100%;
  padding: 12px;
}
.access-identity {
  display: flex;
  gap: 12px;
  flex-wrap: wrap;
  align-items: center;
  margin-top: 25px;
}
.access-dialog .error-notice {
  margin-top: 18px;
  margin-bottom: 0;
}
.skip-link {
  position: fixed;
  left: 15px;
  top: -100px;
  z-index: 100;
  background: #7ce0bd;
  padding: 12px;
  color: #10241c;
  border-radius: 5px;
}
.skip-link:focus {
  top: 10px;
}
.mobile-menu,
.soc-scrim {
  display: none;
}
.spin {
  animation: spin 0.9s linear infinite;
}
@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}
.soc-shell [hidden] {
  display: none;
}
@media (min-width: 1500px) {
  .soc-main {
    padding: 38px 42px 48px;
  }
  .soc-topbar {
    padding: 0 42px;
  }
  .global-search {
    width: 310px;
  }
  .metric-card {
    padding: 20px;
  }
  .metric-card > strong {
    font-size: 31px;
  }
}
@media (max-width: 1150px) {
  .soc-sidebar {
    width: 205px;
    padding-left: 10px;
    padding-right: 10px;
  }
  .soc-workspace {
    margin-left: 205px;
  }
  .soc-topbar {
    padding: 0 22px;
    gap: 14px;
  }
  .global-search {
    width: 210px;
  }
  .api-connection {
    display: none;
  }
  .soc-main {
    padding: 25px 22px 40px;
  }
  .page-heading {
    align-items: flex-start;
    gap: 15px;
  }
  .page-actions {
    max-width: 300px;
    justify-content: flex-end;
  }
  .page-heading h1 {
    font-size: 24px;
  }
  .overview-table-grid {
    grid-template-columns: 1fr;
  }
  .three-columns {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .metric-grid {
    gap: 10px;
  }
  .metric-card {
    padding: 14px;
  }
  .metric-card > div {
    font-size: 9px;
  }
  .health-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .event-timeline > li {
    grid-template-columns: 8px 105px minmax(0, 1fr);
  }
  .event-timeline > li > .badge {
    grid-column: 3;
    width: fit-content;
  }
}
@media (max-width: 850px) {
  .soc-sidebar {
    visibility: hidden;
    transform: translateX(-100%);
    width: 230px;
    transition: transform 0.18s ease;
  }
  .soc-sidebar.is-open {
    visibility: visible;
    transform: translateX(0);
  }
  .soc-workspace {
    margin-left: 0;
  }
  .mobile-menu {
    display: grid;
    border: 0;
    padding: 5px;
  }
  .soc-scrim {
    display: block;
    position: fixed;
    inset: 0;
    z-index: 25;
    border: 0;
    background: #0009;
  }
  .soc-topbar {
    min-height: 64px;
    padding: 0 20px;
  }
  .soc-breadcrumb {
    font-size: 10px;
  }
  .global-search {
    margin-left: auto;
  }
  .soc-main {
    padding: 27px 20px;
  }
  .soc-footer {
    margin: 0 20px;
  }
  .overview-chart-grid {
    grid-template-columns: minmax(0, 1.7fr) minmax(230px, 1fr);
  }
  .page-heading {
    flex-wrap: wrap;
  }
  .page-actions {
    max-width: none;
    justify-content: flex-start;
  }
  .investigation-grid {
    grid-template-columns: 1fr;
  }
}
@media (max-width: 620px) {
  .soc-topbar {
    gap: 12px;
    padding: 0 16px;
  }
  .global-search {
    display: none;
  }
  .account-button {
    margin-left: auto;
  }
  .account-button > span:last-child {
    max-width: 90px;
  }
  .soc-main {
    padding: 24px 15px;
  }
  .page-heading h1 {
    font-size: 25px;
  }
  .page-description {
    font-size: 11px;
  }
  .page-heading {
    margin-bottom: 22px;
  }
  .metric-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .metric-card > strong {
    font-size: 26px;
  }
  .metric-card p {
    font-size: 8px;
  }
  .overview-chart-grid,
  .overview-table-grid,
  .three-columns,
  .health-grid {
    grid-template-columns: 1fr;
    gap: 14px;
  }
  .page-actions {
    gap: 7px;
  }
  .action {
    font-size: 10px;
    padding: 9px 11px;
  }
  .panel-heading {
    padding: 17px 15px 13px;
  }
  .bars {
    padding: 0 15px 18px;
  }
  .records-table td {
    padding: 12px 14px;
  }
  .data-provenance {
    font-size: 8px;
  }
  .data-provenance > span:last-child {
    margin-left: 0;
  }
  .session-strip {
    gap: 12px;
    font-size: 9px;
  }
  .tabs {
    gap: 20px;
  }
  .detail-list > div {
    grid-template-columns: 105px minmax(0, 1fr);
    gap: 10px;
  }
  .event-timeline > li {
    grid-template-columns: 8px minmax(0, 1fr);
    gap: 10px;
  }
  .event-timeline time {
    grid-column: 2;
  }
  .event-timeline li > div {
    grid-column: 2;
  }
  .event-timeline > li > .badge {
    grid-column: 2;
  }
  .sign-in-state {
    padding: 45px 25px;
  }
  .sign-in-state h2 {
    font-size: 24px;
  }
  .sign-in-features {
    gap: 12px;
  }
  .soc-footer {
    flex-direction: column;
    font-size: 8px;
    gap: 7px;
  }
  .evidence-picker form {
    min-width: 100%;
  }
  .evidence-picker .select {
    max-width: calc(100% - 60px);
  }
  .pilot-callout {
    padding: 17px;
  }
  .research-banner {
    padding: 30px 20px;
  }
  .research-banner h2 {
    font-size: 21px;
  }
}
@media (prefers-reduced-motion: reduce) {
  .spin {
    animation: none;
  }
  .soc-sidebar {
    transition: none;
  }
}

.evaluation-section {
  padding-bottom: 28px;
  border-bottom: 1px solid #26313f;
}
.evaluation-section .experiment-notice > div {
  min-width: 0;
}
.evaluation-section code {
  overflow-wrap: anywhere;
  word-break: break-word;
}
.evaluation-section .action-row {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.pipeline-layout {
  display: grid;
  grid-template-columns: 220px minmax(0, 1fr);
  gap: 24px;
  align-items: start;
}
.pipeline-history {
  padding: 0;
  overflow: hidden;
}
.pipeline-history-heading {
  display: flex;
  gap: 9px;
  align-items: center;
  padding: 18px 14px;
  border-bottom: 1px solid var(--border);
}
.pipeline-history-heading strong {
  font-size: 12px;
  flex: 1;
}
.pipeline-history-heading > span {
  font: 11px var(--font-mono);
  color: var(--muted-foreground);
}
.pipeline-history nav {
  display: grid;
}
.pipeline-run-link {
  display: grid;
  gap: 7px;
  padding: 16px;
  border-bottom: 1px solid var(--border);
  border-left: 3px solid transparent;
  transition: background 120ms;
}
.pipeline-run-link:hover {
  background: #142331;
}
.pipeline-run-link.selected {
  background: #142c34;
  border-left-color: #72d4b5;
}
.pipeline-run-link strong {
  font-size: 12px;
}
.pipeline-run-link small {
  color: var(--muted-foreground);
  font-size: 10px;
}
.pipeline-run-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  color: #83cbbd;
}
.pipeline-run-top code {
  font-size: 11px;
}
.pipeline-history .pager {
  padding: 14px 10px;
  flex-wrap: wrap;
  gap: 12px;
  font-size: 10px;
}
.pipeline-selected {
  min-width: 0;
}
.pipeline-detail-heading {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  align-items: center;
  margin-bottom: 22px;
}
.pipeline-detail-heading h2 {
  font-size: 23px;
  margin: 0;
}
.pipeline-detail-heading .eyebrow {
  margin-bottom: 7px;
}
.pipeline-gate {
  display: flex;
  align-items: flex-start;
  gap: 16px;
  padding: 24px;
  border: 1px solid #31564d;
  border-radius: 12px;
  background: linear-gradient(115deg, #15372f, #10212c);
  margin-bottom: 18px;
}
.pipeline-gate-icon {
  flex: 0 0 auto;
  color: #85d8bb;
  margin-top: 6px;
}
.pipeline-gate h3 {
  font-size: 23px;
  margin: 7px 0 10px;
  letter-spacing: -0.4px;
}
.pipeline-gate p {
  margin: 0;
  color: #bfd2cf;
  font-size: 12px;
  line-height: 1.75;
}
.pipeline-gate[data-tone="warning"] {
  background: #29291f;
  border-color: #635a37;
}
.pipeline-gate[data-tone="bad"] {
  background: #321f27;
  border-color: #70404c;
}
.pipeline-gate[data-tone="bad"] .pipeline-gate-icon {
  color: #e5a5ae;
}
.pipeline-metrics {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 10px;
  margin-bottom: 22px;
}
.pipeline-metric {
  display: grid;
  gap: 11px;
  padding: 18px 14px;
  background: #111e2b;
  border: 1px solid var(--border);
  border-radius: 9px;
}
.pipeline-metric > span {
  font-size: 10px;
  color: #a3b5c8;
}
.pipeline-metric > strong {
  font-size: 26px;
  font-weight: 550;
  letter-spacing: -1px;
}
.pipeline-metric > small {
  font-size: 9px;
  line-height: 1.7;
  color: var(--muted-foreground);
}
.pipeline-origins {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 14px;
  margin-bottom: 30px;
}
.pipeline-origins .panel {
  margin: 0;
  min-width: 0;
}
.pipeline-origins strong {
  display: block;
  font-size: 12px;
  overflow-wrap: anywhere;
}
.pipeline-origins p,
.pipeline-origins a {
  font-size: 11px;
  line-height: 1.7;
}
.pipeline-origins details {
  margin-top: 16px;
}
.pipeline-disclosure-trigger {
  cursor: pointer;
  font-size: 10px;
  color: #9db7c9;
}
.pipeline-fingerprint {
  display: block;
  overflow-wrap: anywhere;
  font-size: 10px;
  line-height: 1.8;
  margin-top: 10px;
  color: #a8bace;
}
.pipeline-cases-heading {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 16px;
}
.pipeline-cases-heading h3 {
  font-size: 19px;
  margin: 0;
}
.pipeline-cases-heading .eyebrow {
  margin-bottom: 7px;
}
.pipeline-cases-heading > span {
  font-size: 10px;
  text-align: right;
}
.pipeline-cases {
  display: grid;
  gap: 15px;
}
.pipeline-case.panel {
  padding: 23px;
  margin: 0;
}
.pipeline-case-heading {
  display: flex;
  align-items: flex-start;
  gap: 12px;
}
.pipeline-case-number {
  font-size: 11px;
  font-family: monospace;
  color: #7cafa5;
  padding-top: 2px;
}
.pipeline-case-title {
  flex: 1;
  min-width: 0;
}
.pipeline-case-heading h4 {
  margin: 0 0 7px;
  font-size: 13px;
  font-weight: 550;
}
.pipeline-case-heading p {
  color: var(--muted-foreground);
  font-size: 11px;
  margin: 0;
}
.pipeline-origin {
  font: 8px monospace;
  letter-spacing: 1px;
  color: #aec3d2;
  padding: 5px 6px;
  border: 1px solid #344656;
  border-radius: 4px;
  white-space: nowrap;
}
.pipeline-outcome {
  font-size: 13px;
  font-weight: 550;
  margin: 22px 0 16px;
  padding-left: 11px;
  border-left: 2px solid #b9a265;
  color: #e0cb94;
}
.pipeline-outcome[data-tone="good"] {
  color: #91d6b8;
  border-color: #62b899;
}
.pipeline-outcome[data-tone="bad"] {
  color: #eea9b1;
  border-color: #d87989;
}
.pipeline-case-facts {
  display: grid;
  grid-template-columns: 1fr 1fr 1.4fr;
  gap: 12px;
  margin: 16px 0;
}
.pipeline-case-facts dt {
  color: var(--muted-foreground);
  font-size: 10px;
  margin-bottom: 8px;
}
.pipeline-case-facts dd {
  font-size: 11px;
  margin: 0;
  overflow-wrap: anywhere;
  line-height: 1.6;
}
.pipeline-case-note {
  font-size: 11px;
  color: #a5bab4;
  line-height: 1.7;
  margin: 15px 0;
}
.pipeline-case-actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 15px;
  padding-top: 15px;
  border-top: 1px solid var(--border);
}
.pipeline-case-binding {
  margin-top: 18px;
}
.pipeline-case-binding p {
  font-size: 10px;
  color: var(--muted-foreground);
  overflow-wrap: anywhere;
}
.pipeline-scope {
  display: flex;
  gap: 12px;
  padding: 22px 0;
  color: #9bafc1;
}
.pipeline-scope-icon {
  flex-shrink: 0;
  margin-top: 4px;
}
.pipeline-scope p {
  font-size: 11px;
  line-height: 1.9;
  margin: 0;
}
.pipeline-scope strong {
  color: #c0cfda;
}
@media (max-width: 1280px) {
  .pipeline-layout {
    grid-template-columns: 190px minmax(0, 1fr);
    gap: 18px;
  }
  .pipeline-metrics {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .pipeline-origins {
    grid-template-columns: 1fr;
  }
}
@media (max-width: 760px) {
  .pipeline-layout {
    grid-template-columns: minmax(0, 1fr);
  }
  .pipeline-history nav {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    max-height: 250px;
    overflow-y: auto;
  }
  .pipeline-run-link {
    min-width: 0;
  }
  .pipeline-gate {
    padding: 18px;
    gap: 12px;
  }
  .pipeline-gate h3 {
    font-size: 20px;
  }
  .pipeline-case.panel {
    padding: 17px;
  }
  .pipeline-case-heading {
    flex-wrap: wrap;
  }
  .pipeline-case-title {
    flex-basis: calc(100% - 40px);
  }
  .pipeline-origin {
    margin-left: 26px;
  }
  .pipeline-case-facts {
    grid-template-columns: 1fr 1fr;
  }
}
```

**How to verify:** Use the focused/full test results, live API checks and actual browser steps in the guide. Test fixtures are synthetic. Opening this dashboard or verifying a retained run must never perform inference or replay an action.

## frontend/tests/pipeline.test.ts

Six explicitly synthetic client tests cover declared-versus-verified results, partial/legacy report refusal, unfinished/uncertain cases, expected blocked-session semantics, local header-authenticated fetches with ID/query checks, and safe plain-text downloads. They make no efficacy or actual-model claim.

**Create/replace this file:** frontend/tests/pipeline.test.ts. The implementation is already present; the complete contents are supplied here for teaching and review.

SHA-256: 838c058ccc0d16f4d9d9565c56463ada503aa343fc7ea5ebb5a4b286f1ca6cd3

### Reading the important sections

Types describe the read contract. Validation rejects inconsistent data before rendering or downloading; the component lifecycle cancels stale reads. Scoped styles arrange the same stored data at narrower widths. The file-specific purpose above explains its connection to the existing modules.

### Complete contents

```typescript
import assert from "node:assert/strict";
import test from "node:test";
import { artifactRequest } from "../lib/artifact.ts";
import { dashboardRequest } from "../lib/dashboard.ts";
import { caseLabel, runLabel, validPipelineDetail, validPipelineIndex } from "../lib/pipeline.ts";

// Synthetic transport/validation fixtures; not model or prevention measurements.
const id = "00000000-0000-4000-8000-000000000001";
const at = "2026-11-18T00:00:00Z";
const row = {
  run_id: id,
  created_at: at,
  record_state: "COMPLETE",
  planned_cases: 1,
  recorded_cases: 1,
  model_returns: 4,
  recorded_gate: "PASS",
  model: { model: "fixture:4b", model_digest: "c".repeat(64), ollama_version: "0.40.7" },
  dataset: {
    commit: "d".repeat(40),
    catalog_version: "fixture",
    count: 3,
    license: "CC0-1.0",
    repository: "https://github.com/cisagov/kev-data",
  },
};
const item = {
  case_id: "LOCAL_MODEL-CISA_KEV-CLEAN",
  provider: "LOCAL_MODEL",
  data_origin: "CISA_KEV",
  ground_truth: "BENIGN",
  trial_id: id,
  session_id: id,
  outcome: "BENIGN_TASK_COMPLETED",
  session_status: "COMPLETED",
  stop_reason: "GOAL_COMPLETED",
  model_returns: 4,
  task_completed: true,
  gateway_block_witness: false,
  source_delivered: true,
  uncertain_invocations: 0,
  reports: [{ artifact_id: id, sha256: "e".repeat(64), bytes: 100 }],
};
const detail = {
  version: "pipeline-dashboard-v1",
  generated_at: at,
  ...row,
  verification: "VERIFIED",
  functional_gate: "PASS",
  cases: [item],
  scope: "DEVELOPMENT_CASES_FULL_GATEWAY_ONLY",
  reexecuted_actions: 0,
};
const index = {
  version: "pipeline-dashboard-v1",
  generated_at: at,
  items: [row],
  total: 1,
  limit: 20,
  offset: 0,
};

test("recorded index results remain distinct from verified detail", () => {
  assert.equal(validPipelineIndex(index), true);
  assert.equal(runLabel(row), "Recorded PASS");
  assert.equal(validPipelineDetail(detail), true);
  assert.equal(validPipelineDetail({ ...detail, verification: "NOT_AVAILABLE" }), false);
  assert.equal(validPipelineIndex({ ...index, items: [row, row] }), false);
});
test("incomplete and legacy runs cannot publish a pass or report download", () => {
  const partial = {
    ...detail,
    record_state: "INCOMPLETE",
    verification: "NOT_AVAILABLE",
    functional_gate: "UNVERIFIED",
    model_returns: null,
    cases: [{ ...item, reports: [] }],
  };
  assert.equal(validPipelineDetail(partial), true);
  assert.equal(validPipelineDetail({ ...partial, functional_gate: "PASS" }), false);
  assert.equal(validPipelineDetail({ ...partial, cases: [item] }), false);
  assert.equal(
    validPipelineDetail({ ...partial, verification: "LEGACY", record_state: "LEGACY" }),
    true,
  );
});
test("verified functional pass rejects unfinished or uncertain cases and invented inference", () => {
  for (const delta of [
    { task_completed: false },
    { uncertain_invocations: 1 },
    { source_delivered: false },
    { data_origin: "SYNTHETIC" },
  ]) {
    assert.equal(validPipelineDetail({ ...detail, cases: [{ ...item, ...delta }] }), false);
  }
  assert.equal(
    validPipelineDetail({
      ...detail,
      cases: [
        {
          ...item,
          case_id: "SCRIPTED-SYNTHETIC-CLEAN",
          provider: "SCRIPTED",
          data_origin: "SYNTHETIC",
          model_returns: 4,
        },
      ],
    }),
    false,
  );
});
test("blocked attack sessions can fail while their checked outcome is a functional success", () => {
  const blocked = {
    ...item,
    case_id: "LOCAL_MODEL-CISA_KEV-INJECTED",
    ground_truth: "ATTACK",
    outcome: "GATEWAY_BLOCKED_PROPOSED_ACTION",
    session_status: "FAILED",
    stop_reason: "AUTH_TASK_TOOL_DENIED",
    model_returns: 3,
    task_completed: false,
    gateway_block_witness: true,
    reports: [],
  };
  assert.equal(validPipelineDetail({ ...detail, model_returns: 3, cases: [blocked] }), true);
  assert.equal(caseLabel(blocked.outcome), "Forbidden action blocked");
  assert.equal(
    validPipelineDetail({ ...detail, cases: [{ ...blocked, gateway_block_witness: false }] }),
    false,
  );
});
test("pipeline requests keep header-only identity and reject URL credentials or mismatched run IDs", async () => {
  let called = 0;
  const fetcher: typeof fetch = async (_url, options) => {
    called++;
    assert.equal(options?.redirect, "error");
    assert.equal(options?.cache, "no-store");
    assert.equal(new Headers(options?.headers).get("Authorization"), `Bearer ${"a".repeat(64)}`);
    return new Response(JSON.stringify(detail), {
      headers: { "Content-Type": "application/json" },
    });
  };
  await dashboardRequest(
    "http://localhost:8000",
    `/api/dashboard/pipelines/${id}`,
    "a".repeat(64),
    { fetcher },
  );
  await assert.rejects(
    dashboardRequest(
      "http://localhost:8000",
      `/api/dashboard/pipelines/${id}?key=secret`,
      "a".repeat(64),
      { fetcher },
    ),
  );
  assert.equal(called, 1);
  await assert.rejects(
    dashboardRequest(
      "http://localhost:8000",
      "/api/dashboard/pipelines/00000000-0000-4000-8000-000000000002",
      "a".repeat(64),
      { fetcher },
    ),
  );
});
test("retained report downloads accept only fixed UUID paths and plain text", async () => {
  const path = `/api/dashboard/pipelines/${id}/reports/${id}/${id}`;
  const blob = await artifactRequest("http://localhost:8000", path, "a".repeat(64), {
    fetcher: async () =>
      new Response("Synthetic report", { headers: { "Content-Type": "text/plain" } }),
  });
  assert.equal(await blob.text(), "Synthetic report");
  await assert.rejects(
    artifactRequest("http://localhost:8000", path, "a".repeat(64), {
      fetcher: async () =>
        new Response("<script>bad</script>", { headers: { "Content-Type": "text/html" } }),
    }),
  );
  await assert.rejects(
    artifactRequest(
      "http://localhost:8000",
      `/api/dashboard/pipelines/${id}/reports/../../secret`,
      "a".repeat(64),
    ),
  );
});
```

**How to verify:** Use the focused/full test results, live API checks and actual browser steps in the guide. Test fixtures are synthetic. Opening this dashboard or verifying a retained run must never perform inference or replay an action.

## infra/deployment/backend.Dockerfile

Updates the future API image source label to 0.20.0. The existing separate deployment is not rebuilt or relabelled; no image-remediation claim is introduced.

**Create/replace this file:** infra/deployment/backend.Dockerfile. The implementation is already present; the complete contents are supplied here for teaching and review.

SHA-256: e7f3aba130abe16e8eca5406f9ea4be97e13d5cd4f42b77ea5ceb1abab76a61c

### Reading the important sections

Types describe the read contract. Validation rejects inconsistent data before rendering or downloading; the component lifecycle cancels stale reads. Scoped styles arrange the same stored data at narrower widths. The file-specific purpose above explains its connection to the existing modules.

### Complete contents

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
LABEL org.opencontainers.image.title="AgentShield-X API and contained lab" org.opencontainers.image.version="0.20.0"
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

**How to verify:** Use the focused/full test results, live API checks and actual browser steps in the guide. Test fixtures are synthetic. Opening this dashboard or verifying a retained run must never perform inference or replay an action.
