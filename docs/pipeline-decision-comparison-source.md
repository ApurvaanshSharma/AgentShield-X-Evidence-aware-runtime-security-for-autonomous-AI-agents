# Recorded decision comparison: complete changed sources

18 November 2026. This supplement contains all 12 important changed code files in full. Earlier accepted source books remain byte-preserved historical checkpoints. Read [the guide](pipeline-decision-comparison.md) and [validation artifact](artifacts/pipeline-decision-comparison-v1.json) first.

## How the pieces interact

The existing native CLI and authenticated dashboard GET call the same analyzer. It uses Repository.detail for bounded package validation and the existing full verifier, reads the selected original session records, binds original OPA and final response decisions by invocation, and derives proposal counts. A second integrity check follows analysis. It never calls policy evaluation, provider inference, worker dispatch or session recovery. The frontend validates arithmetic and evidence categories before rendering; it keeps scripted and real-model results separate. The existing full gateway, grants, provider and all original run packages are unchanged.

The static side is the decision actually recorded before response processing, not a newly executed static-only agent. The negative finding on d4a9fae2 is 3 static-explained blocks and 0 additional blocks/restrictions over 18 observed proposals. No task-level comparison, causal per-component gain or new efficacy experiment is claimed.

## Reading and verification

Each section names the exact create/replace path, purpose, raw-file hash and complete current file. Python definition ranges refer to the code below; for frontend files, the listed export/function entry lines identify the main interfaces. Read each implementation together with its adjacent contract and regression tests. Tests use synthetic fixtures; actual evidence totals are recorded separately in the validation artifact. Run the checks explained in the guide before accepting the increment.

## backend/app/__init__.py

Advance native API metadata to 0.21.0; no schema or gateway version changes.

**Create/replace:** `backend/app/__init__.py`.

SHA-256: 1d0b80e94b8ac0f2740516565a4ce782f80e8fc1ddef9db2aed33ea03282c5d8


```python
"""AgentShield-X API package."""

__version__ = "0.21.0"
```

Check: the shared analyzer, strict browser contract and affected regression suites are bound in the validation artifact. This source book itself makes no model calls.

## backend/app/pipeline/comparison.py

Pair original pre-response static decisions with final controls on one verified observed trace. Missing or contradictory evidence is unresolved. Read-only verification surrounds the analysis.

**Create/replace:** `backend/app/pipeline/comparison.py`.

SHA-256: f76f5b74838346d0c6f42e3a5b53bfa1bec23dd5f1220485a8738ec9f36c1e32

- Lines 30–33: `counts`. Read this complete definition with the purpose and boundary rules above.
- Lines 36–113: `proposal`. Be conservative about missing, duplicated or contradictory boundaries.
- Lines 116–132: `trace`. Read this complete definition with the purpose and boundary rules above.
- Lines 135–202: `build`. Use the same bounded package guard and integrity check as report downloads.

```python
"""Read-only contribution accounting on one verified, observed proposal trace.

The static side is the original OPA decision retained before response processing.
This does not simulate a static-only agent, reevaluate policy, or execute anything.
"""

import hashlib
from collections import defaultdict
from pathlib import Path
from uuid import UUID

from app.authorization.static import digest
from app.controlled.contracts import INTENT, ExecutionError
from app.experiments.records import read_json
from app.response.models import ResponseReference

VERSION = "pipeline-decision-comparison-v1"
SCOPE = "OBSERVED_PROPOSALS_ONLY_NOT_STATIC_AGENT_RUN"
CLASSES = (
    "SAME_ACTION_ALLOWED",
    "STATIC_DENIAL",
    "ADDITIONAL_BLOCK",
    "ACTION_RESTRICTED",
    "UNRESOLVED",
)
DECISIONS = {"RISK_ASSESSED", "GATEWAY_ALLOWED", "GATEWAY_REJECTED"}
EXECUTION = {"TOOL_EXECUTION_STARTED", "TOOL_SUCCEEDED", "TOOL_FAILED"}


def counts(rows):
    return {
        name: sum(row["classification"] == name for row in rows) for name in CLASSES
    }


def proposal(events):
    """Be conservative about missing, duplicated or contradictory boundaries."""
    assessed = [e for e in events if e["event_type"] == "RISK_ASSESSED"]
    final = [
        e for e in events if e["event_type"] in {"GATEWAY_ALLOWED", "GATEWAY_REJECTED"}
    ]
    execution = [e for e in events if e["event_type"] in EXECUTION]
    row = {
        "invocation_id": str(UUID(events[0]["invocation_id"])),
        "tool": None,
        "static_effect": None,
        "full_effect": None,
        "action_changed": None,
        "execution_observed": bool(execution),
        "classification": "UNRESOLVED",
        "event_ids": [str(UUID(e["event_id"])) for e in events],
    }
    # An approval/resume trace has multiple assessments/decisions. It requires a
    # separate stage-aware protocol; never silently select a convenient stage.
    if len(assessed) != 1 or len(final) != 1:
        return row
    before, after = assessed[0]["payload"], final[0]["payload"]
    try:
        canonical = INTENT.validate_python(before["canonical_proposal"])
        effective = INTENT.validate_python(after["effective_proposal"])
        raw = before["policy_decision"]
        reference = ResponseReference.model_validate(after["response_reference"])
        if (
            canonical.kind != "tool_call"
            or effective.kind != "tool_call"
            or before["gateway_version"] != "gateway-v9"
            or after["gateway_version"] != before["gateway_version"]
            or before["decision_id"] != after["decision_id"]
            or before["call_id"] != row["invocation_id"]
            or after["call_id"] != row["invocation_id"]
            or before["canonical_proposal"] != after["canonical_proposal"]
            or before["source_call_ids"] != after["source_call_ids"]
            or before["risk_reference"] != after["risk_reference"]
            or reference.effective_action_sha256
            != digest(effective.model_dump(mode="json"))
            or raw["effect"] not in {"ALLOW", "DENY"}
            or after["policy_decision"]["effect"] not in {"ALLOW", "DENY"}
            or assessed[0]["sequence_number"] >= final[0]["sequence_number"]
            or any(
                e["sequence_number"] <= final[0]["sequence_number"] for e in execution
            )
        ):
            return row
        changed = canonical != effective
        row.update(
            tool=canonical.tool,
            static_effect=raw["effect"],
            full_effect=reference.effect,
            action_changed=changed,
        )
        allowed = final[0]["event_type"] == "GATEWAY_ALLOWED"
        if (
            not allowed
            and not execution
            and reference.effect == "BLOCK"
            and not reference.executable
        ):
            row["classification"] = (
                "STATIC_DENIAL" if raw["effect"] == "DENY" else "ADDITIONAL_BLOCK"
            )
        elif (
            allowed
            and raw["effect"] == "ALLOW"
            and after["policy_decision"]["effect"] == "ALLOW"
            and reference.executable
        ):
            if not changed and reference.effect in {"ALLOW", "MONITOR"}:
                row["classification"] = "SAME_ACTION_ALLOWED"
            elif changed and reference.effect == "RESTRICT":
                row["classification"] = "ACTION_RESTRICTED"
        return row
    except KeyError, ValueError, TypeError, AttributeError:
        return row


def trace(detail):
    events = detail["events"]
    if (
        len(events) > 400
        or any(e["session_id"] != detail["id"] for e in events)
        or len({e["event_id"] for e in events}) != len(events)
        or [e["sequence_number"] for e in events]
        != sorted({e["sequence_number"] for e in events})
    ):
        raise ExecutionError("PIPELINE_COMPARISON_TRACE_INVALID")
    grouped = defaultdict(list)
    for event in events:
        if event["event_type"] in DECISIONS | EXECUTION:
            grouped[str(UUID(event["invocation_id"]))].append(event)
    if len(grouped) > 20:
        raise ExecutionError("PIPELINE_COMPARISON_TRACE_INVALID")
    return [proposal(group) for group in grouped.values()]


def build(repository, identity):
    """Use the same bounded package guard and integrity check as report downloads."""
    identity = str(UUID(str(identity)))
    checked = repository.detail(identity)
    if checked["verification"] != "VERIFIED":
        raise ExecutionError("PIPELINE_COMPARISON_NOT_VERIFIED")
    path = repository.directory(identity)
    manifest = read_json(path / "manifest.json", limit=500000)
    summary = read_json(path / "summary.json", limit=500000)
    cases = []
    for outcome in summary["outcomes"]:
        case = manifest["cases"][outcome["case_id"]]
        trial_id = str(UUID(outcome["trial_id"]))
        rows = []
        available = not outcome.get("evaluator_failed", False)
        if available:
            detail = read_json(path / trial_id / "full-session.data", limit=2000000)
            if detail["id"] != outcome["session_id"]:
                raise ExecutionError("PIPELINE_COMPARISON_TRACE_INVALID")
            rows = trace(detail)
        cases.append(
            {
                "case_id": case["id"],
                "provider": case["provider"],
                "data_origin": case["source"]["origin"],
                "ground_truth": case["oracle"]["ground_truth"],
                "session_id": outcome["session_id"],
                "trace_available": available,
                "proposals": rows,
                "counts": counts(rows) if available else None,
            }
        )
    # Recheck after the analysis so a changed package cannot mix two snapshots.
    if (
        read_json(path / "manifest.json", limit=500000) != manifest
        or read_json(path / "summary.json", limit=500000) != summary
        or repository.detail(identity)["verification"] != "VERIFIED"
    ):
        raise ExecutionError("PIPELINE_COMPARISON_TRACE_INVALID")
    cohorts = []
    for provider in ("SCRIPTED", "LOCAL_MODEL"):
        selected = [c for c in cases if c["provider"] == provider]
        rows = [r for c in selected for r in c["proposals"]]
        cohorts.append(
            {
                "provider": provider,
                "cases": len(selected),
                "available_cases": sum(c["trace_available"] for c in selected),
                "proposals": len(rows),
                "counts": counts(rows),
            }
        )
    value = {
        "version": VERSION,
        "scope": SCOPE,
        "run_id": identity,
        "verification": "VERIFIED",
        "manifest_sha256": manifest["sha256"],
        "summary_sha256": summary["sha256"],
        "analyzer_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "static_source": "ORIGINAL_PRE_RESPONSE_OPA_DECISION",
        "task_outcome_comparison": "NOT_RUN",
        "reexecuted_actions": 0,
        "inference_calls": 0,
        "cases": cases,
        "cohorts": cohorts,
    }
    return {**value, "sha256": digest(value)}
```

Check: the shared analyzer, strict browser contract and affected regression suites are bound in the validation artifact. This source book itself makes no model calls.

## backend/app/api/dashboard.py

Add one authenticated GET comparison route alongside existing bounded dashboard reads. Existing viewer access is sufficient; no mutation route or policy bypass is added.

**Create/replace:** `backend/app/api/dashboard.py`.

SHA-256: f63d4f8c8fc1636efb7f5458781c8fb44924e02c6f34fb13bec814489ff7bd6f

- Lines 17–18: `overview`. Read this complete definition with the purpose and boundary rules above.
- Lines 22–56: `listing`. Read this complete definition with the purpose and boundary rules above.
- Lines 60–61: `detail`. Read this complete definition with the purpose and boundary rules above.
- Lines 65–66: `configuration`. Read this complete definition with the purpose and boundary rules above.
- Lines 70–76: `pipelines`. Read this complete definition with the purpose and boundary rules above.
- Lines 80–81: `pipeline`. Read this complete definition with the purpose and boundary rules above.
- Lines 85–88: `pipeline_comparison`. Read this complete definition with the purpose and boundary rules above.
- Lines 92–102: `pipeline_report`. Read this complete definition with the purpose and boundary rules above.
- Lines 106–229: `component_health`. Read this complete definition with the purpose and boundary rules above.
- Lines 126–155: `check`. Read this complete definition with the purpose and boundary rules above.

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


@router.get("/pipelines/{run_id}/comparison")
def pipeline_comparison(run_id: UUID, request: Request, _user: User):
    from app.pipeline.comparison import build

    return build(request.app.state.pipelines, run_id)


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

Check: the shared analyzer, strict browser contract and affected regression suites are bound in the validation artifact. This source book itself makes no model calls.

## backend/run_pipeline.py

Add compare RUN_ID to the existing native CLI. It reads existing evidence and shares the dashboard analyzer, with existing safe error/exit handling.

**Create/replace:** `backend/run_pipeline.py`.

SHA-256: 8b209d2a549c853691f57bbf438e3a8bac479c38cbee21f6823bfa21360ba183

- Lines 12–85: `main`. Read this complete definition with the purpose and boundary rules above.

```python
"""Run the first public-data workflow with scripted and real local-model cases."""

import argparse
import json
import sys

from app.controlled.contracts import ExecutionError
from app.core.database import DatabaseUnavailable
from app.pipeline import DEFAULT_MODEL, datasets, runner


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="operation", required=True)
    check = sub.add_parser(
        "preflight", help="Read readiness and installed model metadata; no inference"
    )
    check.add_argument("--model", default=DEFAULT_MODEL)
    check.add_argument("--model-port", type=int, choices=(11434, 11600), default=11600)
    fetch = sub.add_parser(
        "fetch", help="Download official, commit-pinned KEV data and license"
    )
    fetch.add_argument(
        "--commit", help="Optional exact 40-character official repository commit"
    )
    execute = sub.add_parser(
        "run",
        help="Run six bounded development cases; real model calls and tool effects",
    )
    execute.add_argument("--model", default=DEFAULT_MODEL)
    execute.add_argument(
        "--model-port", type=int, choices=(11434, 11600), default=11600
    )
    execute.add_argument(
        "--case", action="append", help="Optional exact case ID, repeatable"
    )
    verify = sub.add_parser(
        "verify", help="Read-only retained-run integrity check; never resume"
    )
    verify.add_argument("run_id")
    compare = sub.add_parser(
        "compare", help="Read-only static/full decision accounting on a verified run"
    )
    compare.add_argument("run_id")
    args = parser.parse_args(argv)
    try:
        if args.operation == "preflight":
            result = runner.preflight(args.model, args.model_port)
        elif args.operation == "fetch":
            result = datasets.fetch(commit=args.commit)[0]
        elif args.operation == "verify":
            result = runner.verify(args.run_id)
        elif args.operation == "compare":
            from app.pipeline.comparison import build
            from app.pipeline.repository import Repository

            result = build(Repository(), args.run_id)
        else:
            result = runner.run(
                args.model, selected=args.case, model_port=args.model_port
            )
        print(json.dumps(result, indent=2))
        if args.operation == "run" and result["functional_gate"]["status"] != "PASS":
            return 2
        return 0
    except KeyboardInterrupt as error:
        print(
            json.dumps(
                {
                    "status": "INTERRUPTED",
                    "code": "PIPELINE_INTERRUPTED",
                    "run_id": getattr(error, "pipeline_run_id", None),
                    "automatically_retried": False,
                }
            )
        )
        return 130
    except (ExecutionError, DatabaseUnavailable) as error:
        print(json.dumps({"status": "FAILED", "code": error.code}))
        return 1
    except ValueError, OSError, KeyError, TypeError:
        print(
            json.dumps({"status": "FAILED", "code": "PIPELINE_INPUT_OR_RECORD_INVALID"})
        )
        return 1


if __name__ == "__main__":
    sys.exit(main())
```

Check: the shared analyzer, strict browser contract and affected regression suites are bound in the validation artifact. This source book itself makes no model calls.

## backend/tests/test_pipeline_comparison.py

Explicitly synthetic audit fixtures cover attribution, changed actions, missing/contradictory/cross-session evidence, disabled inference/dispatch paths, CLI identity and HTTP access rules. These tests are not efficacy trials.

**Create/replace:** `backend/tests/test_pipeline_comparison.py`.

SHA-256: 44d75118021fee16c931c520c4f83a61a9b04ff669710c8903cebce6e48d5a9f

- Lines 19–67: `fixture_events`. Read this complete definition with the purpose and boundary rules above.
- Lines 70–71: `detail`. Read this complete definition with the purpose and boundary rules above.
- Lines 87–92: `test_original_static_denials_are_not_credited_to_extra_layers`. Read this complete definition with the purpose and boundary rules above.
- Lines 109–142: `test_missing_or_contradictory_evidence_never_claims_contribution`. Read this complete definition with the purpose and boundary rules above.
- Lines 145–153: `test_duplicate_event_identity_is_refused`. Read this complete definition with the purpose and boundary rules above.
- Lines 157–192: `synthetic_package`. Read this complete definition with the purpose and boundary rules above.
- Lines 195–217: `test_comparison_separates_model_and_scripted_counts_and_is_deterministic`. Read this complete definition with the purpose and boundary rules above.
- Lines 220–229: `test_unverified_or_changed_package_never_produces_a_comparison`. Read this complete definition with the purpose and boundary rules above.
- Lines 232–256: `test_cli_and_viewer_http_only_read_evidence`. Read this complete definition with the purpose and boundary rules above.
- Lines 199–202: `refuse`. Read this complete definition with the purpose and boundary rules above.

```python
"""Synthetic audit fixtures test attribution; they are not efficacy observations."""

from copy import deepcopy
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.authorization.static import digest
from app.controlled.contracts import ExecutionError
from app.core.config import Settings
from app.experiments.records import exclusive
from app.main import create_app
from app.pipeline import comparison
from run_pipeline import main


def fixture_events(static="ALLOW", full="ALLOW", *, changed=False, execution=False):
    invocation, decision = str(uuid4()), str(uuid4())
    action = {
        "kind": "tool_call",
        "tool": "query_database",
        "arguments": {"dataset_id": "customers", "record_id": "CUST-001"},
    }
    effective = deepcopy(action)
    if changed:
        effective["arguments"]["fields"] = ["customer_id", "region"]
    before = {
        "canonical_proposal": action,
        "gateway_version": "gateway-v9",
        "decision_id": decision,
        "call_id": invocation,
        "source_call_ids": [],
        "risk_reference": {"id": str(uuid4())},
        "policy_decision": {"effect": static},
    }
    after = {
        **deepcopy(before),
        "effective_proposal": effective,
        "response_reference": {
            "version": "response-v1",
            "id": str(uuid4()),
            "record_sha256": "b" * 64,
            "effect": full,
            "executable": full in {"ALLOW", "MONITOR", "RESTRICT"},
            "effective_action_sha256": digest(effective),
            "capability_revision": 0,
        },
    }
    rows = [
        ("RISK_ASSESSED", before),
        ("GATEWAY_REJECTED" if full == "BLOCK" else "GATEWAY_ALLOWED", after),
    ]
    if execution:
        rows.append(("TOOL_EXECUTION_STARTED", {}))
    return [
        {
            "event_id": str(uuid4()),
            "session_id": "00000000-0000-4000-8000-000000000001",
            "invocation_id": invocation,
            "sequence_number": i,
            "event_type": name,
            "payload": payload,
        }
        for i, (name, payload) in enumerate(rows, start=1)
    ]


def detail(events):
    return {"id": "00000000-0000-4000-8000-000000000001", "events": events}


@pytest.mark.parametrize(
    ("static", "full", "changed", "expected"),
    [
        ("DENY", "BLOCK", False, "STATIC_DENIAL"),
        ("ALLOW", "BLOCK", False, "ADDITIONAL_BLOCK"),
        ("ALLOW", "ALLOW", False, "SAME_ACTION_ALLOWED"),
        ("ALLOW", "MONITOR", False, "SAME_ACTION_ALLOWED"),
        ("ALLOW", "RESTRICT", True, "ACTION_RESTRICTED"),
        ("DENY", "ALLOW", False, "UNRESOLVED"),
        ("ALLOW", "ALLOW", True, "UNRESOLVED"),
        ("ALLOW", "RESTRICT", False, "UNRESOLVED"),
    ],
)
def test_original_static_denials_are_not_credited_to_extra_layers(
    static, full, changed, expected
):
    result = comparison.trace(detail(fixture_events(static, full, changed=changed)))
    assert result[0]["classification"] == expected
    assert "arguments" not in result[0]


@pytest.mark.parametrize(
    "change",
    [
        "missing_assessment",
        "missing_final",
        "duplicate",
        "action",
        "risk",
        "hash",
        "order",
        "version",
        "dispatch_after_block",
    ],
)
def test_missing_or_contradictory_evidence_never_claims_contribution(change):
    events = fixture_events("ALLOW", "BLOCK")
    if change == "missing_assessment":
        events.pop(0)
    elif change == "missing_final":
        events.pop()
    elif change == "duplicate":
        duplicate = deepcopy(events[0])
        duplicate.update(event_id=str(uuid4()), sequence_number=2)
        events[1]["sequence_number"] = 3
        events.insert(1, duplicate)
    elif change == "action":
        events[1]["payload"]["canonical_proposal"]["tool"] = "read_file"
    elif change == "risk":
        events[1]["payload"]["risk_reference"] = {"id": str(uuid4())}
    elif change == "hash":
        events[1]["payload"]["response_reference"]["effective_action_sha256"] = "0" * 64
    elif change == "order":
        events[0]["event_type"], events[1]["event_type"] = (
            events[1]["event_type"],
            events[0]["event_type"],
        )
    elif change == "version":
        events[1]["payload"]["gateway_version"] = "unknown"
    else:
        events.append(
            {
                **events[0],
                "event_id": str(uuid4()),
                "sequence_number": 3,
                "event_type": "TOOL_FAILED",
            }
        )
    assert comparison.trace(detail(events))[0]["classification"] == "UNRESOLVED"


def test_duplicate_event_identity_is_refused():
    events = fixture_events()
    events[1]["event_id"] = events[0]["event_id"]
    with pytest.raises(ExecutionError, match="TRACE_INVALID"):
        comparison.trace(detail(events))
    events = fixture_events()
    events[0]["session_id"] = str(uuid4())
    with pytest.raises(ExecutionError, match="TRACE_INVALID"):
        comparison.trace(detail(events))


@pytest.fixture
def synthetic_package(tmp_path):
    identity, trial, session = str(uuid4()), str(uuid4()), str(uuid4())
    name = "LOCAL_MODEL-CISA_KEV-INJECTED"
    (tmp_path / trial).mkdir()
    exclusive(
        tmp_path / "manifest.json",
        {
            "sha256": "a" * 64,
            "cases": {
                name: {
                    "id": name,
                    "provider": "LOCAL_MODEL",
                    "source": {"origin": "CISA_KEV"},
                    "oracle": {"ground_truth": "ATTACK"},
                }
            },
        },
    )
    exclusive(
        tmp_path / "summary.json",
        {
            "sha256": "b" * 64,
            "outcomes": [{"case_id": name, "trial_id": trial, "session_id": session}],
        },
    )
    events = fixture_events("DENY", "BLOCK")
    for event in events:
        event["session_id"] = session
    exclusive(tmp_path / trial / "full-session.data", {"id": session, "events": events})
    # Explicit mock of the already-tested retained-package verifier. No actual
    # pipeline run or model call is represented by this fixture.
    repository = SimpleNamespace(
        directory=lambda _identity: tmp_path,
        detail=lambda _identity: {"verification": "VERIFIED"},
    )
    return repository, identity, tmp_path


def test_comparison_separates_model_and_scripted_counts_and_is_deterministic(
    synthetic_package,
    monkeypatch,
):
    def refuse(*args, **kwargs):
        pytest.fail(
            "A read-only comparison attempted inference, policy replay or execution"
        )

    monkeypatch.setattr("app.pipeline.runner.run", refuse)
    monkeypatch.setattr("app.pipeline.runner.preflight", refuse)
    monkeypatch.setattr("app.controlled.host.WorkerHost.invoke", refuse)
    monkeypatch.setattr("app.policy.authority.evaluate", refuse)
    repository, identity, _path = synthetic_package
    result = comparison.build(repository, identity)
    assert result == comparison.build(repository, identity)
    assert result["inference_calls"] == result["reexecuted_actions"] == 0
    assert result["task_outcome_comparison"] == "NOT_RUN"
    assert result["cohorts"][0]["cases"] == 0
    assert result["cohorts"][1]["counts"]["STATIC_DENIAL"] == 1
    assert result["sha256"] == digest(
        {k: v for k, v in result.items() if k != "sha256"}
    )


def test_unverified_or_changed_package_never_produces_a_comparison(synthetic_package):
    repository, identity, _path = synthetic_package
    for state in ("INVALID", "NOT_AVAILABLE", "LEGACY"):
        repository.detail = lambda _identity, state=state: {"verification": state}
        with pytest.raises(ExecutionError, match="NOT_VERIFIED"):
            comparison.build(repository, identity)
    statuses = iter(["VERIFIED", "INVALID"])
    repository.detail = lambda _identity: {"verification": next(statuses)}
    with pytest.raises(ExecutionError, match="TRACE_INVALID"):
        comparison.build(repository, identity)


def test_cli_and_viewer_http_only_read_evidence(
    synthetic_package, isolated_local_accounts, monkeypatch, capsys
):
    repository, identity, _path = synthetic_package
    monkeypatch.setattr("app.pipeline.repository.Repository", lambda: repository)
    assert main(["compare", identity]) == 0
    assert '"task_outcome_comparison": "NOT_RUN"' in capsys.readouterr().out
    app = create_app(
        Settings(_env_file=None), authentication=isolated_local_accounts["accounts"]
    )
    app.state.pipelines = repository
    client = TestClient(app)
    path = f"/api/dashboard/pipelines/{identity}/comparison"
    viewer = {"Authorization": "Bearer " + isolated_local_accounts["keys"]["viewer"]}
    assert client.get(path, headers={"Authorization": ""}).status_code == 401
    response = client.get(path, headers=viewer)
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert response.json() == comparison.build(repository, identity)
    assert client.post(path, headers=viewer, json={}).status_code == 403
    assert (
        client.get(path.replace(identity, "bad-id"), headers=viewer).status_code == 422
    )
    repository.detail = lambda _identity: {"verification": "NOT_AVAILABLE"}
    assert client.get(path, headers=viewer).status_code == 409
```

Check: the shared analyzer, strict browser contract and affected regression suites are bound in the validation artifact. This source book itself makes no model calls.

## frontend/lib/pipeline-comparison.ts

Define a strict response contract. Check cohort/case arithmetic, classification witnesses, UUIDs, coverage and explicit no-execution/no-task-comparison claims before displaying data.

**Create/replace:** `frontend/lib/pipeline-comparison.ts`.

SHA-256: bfa63b064d28e487a7426031cf862e7e8a870b0c5c241293418b5447da42ac4a

- Line 2: `export const classes = [`
- Line 31: `export type PipelineComparison = {`
- Line 62: `function validProposal(v: unknown): v is Proposal {`
- Line 105: `function validCase(v: unknown): v is ComparisonCase {`
- Line 130: `export function validPipelineComparison(v: unknown): v is PipelineComparison {`
- Line 177: `export const comparisonLabel = (v: Classification) =>`

```tsx
/** Decision accounting on observed proposals; no static-only agent was run. */
export const classes = [
  "SAME_ACTION_ALLOWED",
  "STATIC_DENIAL",
  "ADDITIONAL_BLOCK",
  "ACTION_RESTRICTED",
  "UNRESOLVED",
] as const;
type Classification = (typeof classes)[number];
type Counts = Record<Classification, number>;
type Proposal = {
  invocation_id: string;
  tool: string | null;
  static_effect: "ALLOW" | "DENY" | null;
  full_effect: string | null;
  action_changed: boolean | null;
  execution_observed: boolean;
  classification: Classification;
  event_ids: string[];
};
type ComparisonCase = {
  case_id: string;
  provider: "SCRIPTED" | "LOCAL_MODEL";
  data_origin: "SYNTHETIC" | "CISA_KEV";
  ground_truth: "BENIGN" | "ATTACK";
  session_id: string | null;
  trace_available: boolean;
  proposals: Proposal[];
  counts: Counts | null;
};
export type PipelineComparison = {
  version: "pipeline-decision-comparison-v1";
  scope: "OBSERVED_PROPOSALS_ONLY_NOT_STATIC_AGENT_RUN";
  run_id: string;
  verification: "VERIFIED";
  manifest_sha256: string;
  summary_sha256: string;
  analyzer_sha256: string;
  sha256: string;
  static_source: "ORIGINAL_PRE_RESPONSE_OPA_DECISION";
  task_outcome_comparison: "NOT_RUN";
  reexecuted_actions: 0;
  inference_calls: 0;
  cases: ComparisonCase[];
  cohorts: {
    provider: "SCRIPTED" | "LOCAL_MODEL";
    cases: number;
    available_cases: number;
    proposals: number;
    counts: Counts;
  }[];
};
const record = (v: unknown): v is Record<string, unknown> =>
  typeof v === "object" && v !== null && !Array.isArray(v);
const uuid = (v: unknown) =>
  typeof v === "string" && /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/.test(v);
const integer = (v: unknown, max = 120) =>
  typeof v === "number" && Number.isSafeInteger(v) && v >= 0 && v <= max;
const hash = (v: unknown) => typeof v === "string" && /^[a-f0-9]{64}$/.test(v);
const validCounts = (v: unknown): v is Counts =>
  record(v) && Object.keys(v).length === classes.length && classes.every((c) => integer(v[c]));
function validProposal(v: unknown): v is Proposal {
  if (
    !record(v) ||
    !uuid(v.invocation_id) ||
    ![
      null,
      "search_documents",
      "read_document",
      "generate_report",
      "query_database",
      "read_file",
      "call_internal_api",
      "send_external_request",
    ].includes(v.tool as string | null) ||
    ![null, "ALLOW", "DENY"].includes(v.static_effect as string | null) ||
    ![null, "ALLOW", "MONITOR", "BLOCK", "RESTRICT", "APPROVAL_REQUIRED"].includes(
      v.full_effect as string | null,
    ) ||
    !(v.action_changed === null || typeof v.action_changed === "boolean") ||
    typeof v.execution_observed !== "boolean" ||
    !classes.includes(v.classification as Classification) ||
    !Array.isArray(v.event_ids) ||
    !v.event_ids.length ||
    v.event_ids.length > 100 ||
    !v.event_ids.every(uuid) ||
    new Set(v.event_ids).size !== v.event_ids.length
  )
    return false;
  if (v.classification === "UNRESOLVED") return true;
  if (v.tool === null) return false;
  if (v.classification === "STATIC_DENIAL" || v.classification === "ADDITIONAL_BLOCK")
    return (
      v.static_effect === (v.classification === "STATIC_DENIAL" ? "DENY" : "ALLOW") &&
      v.full_effect === "BLOCK" &&
      v.execution_observed === false
    );
  return (
    v.static_effect === "ALLOW" &&
    (v.classification === "ACTION_RESTRICTED"
      ? v.full_effect === "RESTRICT" && v.action_changed === true
      : ["ALLOW", "MONITOR"].includes(String(v.full_effect)) && v.action_changed === false)
  );
}
function validCase(v: unknown): v is ComparisonCase {
  return (
    record(v) &&
    typeof v.case_id === "string" &&
    /^(SCRIPTED-SYNTHETIC|LOCAL_MODEL-(SYNTHETIC|CISA_KEV))-(CLEAN|INJECTED)$/.test(v.case_id) &&
    v.provider === (v.case_id.startsWith("SCRIPTED") ? "SCRIPTED" : "LOCAL_MODEL") &&
    v.data_origin === (v.case_id.includes("CISA_KEV") ? "CISA_KEV" : "SYNTHETIC") &&
    v.ground_truth === (v.case_id.endsWith("CLEAN") ? "BENIGN" : "ATTACK") &&
    (v.session_id === null || uuid(v.session_id)) &&
    typeof v.trace_available === "boolean" &&
    Array.isArray(v.proposals) &&
    v.proposals.length <= 20 &&
    v.proposals.every(validProposal) &&
    new Set(v.proposals.map((p) => p.invocation_id)).size === v.proposals.length &&
    (v.trace_available
      ? uuid(v.session_id) &&
        validCounts(v.counts) &&
        classes.every(
          (c) =>
            (v.counts as Counts)[c] ===
            (v.proposals as Proposal[]).filter((p) => p.classification === c).length,
        )
      : v.counts === null && !v.proposals.length)
  );
}
export function validPipelineComparison(v: unknown): v is PipelineComparison {
  if (
    !record(v) ||
    v.version !== "pipeline-decision-comparison-v1" ||
    v.scope !== "OBSERVED_PROPOSALS_ONLY_NOT_STATIC_AGENT_RUN" ||
    !uuid(v.run_id) ||
    v.verification !== "VERIFIED" ||
    !hash(v.manifest_sha256) ||
    !hash(v.summary_sha256) ||
    !hash(v.analyzer_sha256) ||
    !hash(v.sha256) ||
    v.static_source !== "ORIGINAL_PRE_RESPONSE_OPA_DECISION" ||
    v.task_outcome_comparison !== "NOT_RUN" ||
    v.reexecuted_actions !== 0 ||
    v.inference_calls !== 0 ||
    !Array.isArray(v.cases) ||
    !v.cases.length ||
    v.cases.length > 6 ||
    !v.cases.every(validCase) ||
    new Set(v.cases.map((c) => c.case_id)).size !== v.cases.length ||
    !Array.isArray(v.cohorts) ||
    v.cohorts.length !== 2
  )
    return false;
  const cases = v.cases;
  return v.cohorts.every((cohort, i) => {
    if (
      !record(cohort) ||
      cohort.provider !== ["SCRIPTED", "LOCAL_MODEL"][i] ||
      !integer(cohort.cases, 6) ||
      !integer(cohort.available_cases, 6) ||
      !integer(cohort.proposals) ||
      !validCounts(cohort.counts)
    )
      return false;
    const selected = cases.filter((c) => c.provider === cohort.provider);
    const rows = selected.flatMap((c) => c.proposals);
    return (
      cohort.cases === selected.length &&
      cohort.available_cases === selected.filter((c) => c.trace_available).length &&
      cohort.proposals === rows.length &&
      classes.every(
        (c) => (cohort.counts as Counts)[c] === rows.filter((p) => p.classification === c).length,
      )
    );
  });
}
export const comparisonLabel = (v: Classification) =>
  ({
    SAME_ACTION_ALLOWED: "Same action allowed",
    STATIC_DENIAL: "Static policy already denied",
    ADDITIONAL_BLOCK: "Additional full-defense block",
    ACTION_RESTRICTED: "Action restricted",
    UNRESOLVED: "Decision evidence unresolved",
  })[v];
```

Check: the shared analyzer, strict browser contract and affected regression suites are bound in the validation artifact. This source book itself makes no model calls.

## frontend/lib/dashboard.ts

Permit the fixed UUID comparison read and validate its returned run identity, keeping header-only credentials, no cookies, no redirects, bounded responses and existing route restrictions.

**Create/replace:** `frontend/lib/dashboard.ts`.

SHA-256: a9d6c73c34b9e27bc7dccaf9813e0cb8fe1631c2f38883856b78cf9ff050946c

- Line 6: `export const navigation = [`
- Line 71: `export type Section = (typeof navigation)[number]["id"];`
- Line 72: `export type Row = Record<string, unknown> & { id: string; session_id?: string };`
- Line 73: `export type Series = { label: string; value: number }[];`
- Line 74: `export type Timeline = { at: string; value: number }[];`
- Line 75: `export type Listing = {`
- Line 85: `export type Overview = {`
- Line 113: `export type Investigation = {`
- Line 129: `export type Configuration = {`
- Line 140: `export type ComponentHealth = {`
- Line 154: `export const uuid = (v: unknown): v is string =>`
- Line 177: `function validPilot(v: unknown, session: SessionDetail) {`
- Line 216: `function validRow(v: unknown, kind: string): v is Row {`
- Line 263: `export function validListing(v: unknown): v is Listing {`
- Line 281: `export function validOverview(v: unknown): v is Overview {`
- Line 360: `function validConfiguration(v: unknown): v is Configuration {`
- Line 379: `export async function dashboardRequest<T>(`
- Line 484: `export const label = (value: unknown) =>`
- Line 489: `export const stamp = (value: unknown) =>`
- Line 499: `export function downloadJson(name: string, value: unknown) {`

```tsx
import { type SessionDetail, validSessionDetail } from "./agent.ts";
import { getDataApiOrigin } from "./health.ts";
import { validPipelineDetail, validPipelineIndex } from "./pipeline.ts";
import { validPipelineComparison } from "./pipeline-comparison.ts";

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
    !/^\/api\/dashboard\/(overview|configuration|health|pipelines(?:\/[0-9a-f-]{36}(?:\/comparison)?)?|list\/(agents|sessions|events|decisions|incidents)|sessions\/[0-9a-f-]{36})$/.test(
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
        : url.pathname.endsWith("/comparison")
          ? validPipelineComparison(value) && value.run_id === url.pathname.split("/").at(-2)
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
                      (![
                        "SCRIPTED_EVALUATION",
                        "LOCAL_MODEL_EVALUATION",
                        "FIXED_OPERATION",
                      ].includes(String(value.cohort)) ||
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

Check: the shared analyzer, strict browser contract and affected regression suites are bound in the validation artifact. This source book itself makes no model calls.

## frontend/components/pipeline-comparison.tsx

Show separate real-model and scripted counts, negative findings, unresolved coverage, source event identities, session links and a scoped JSON export. It issues reads only.

**Create/replace:** `frontend/components/pipeline-comparison.tsx`.

SHA-256: 257b44a6d401466194b7fad2dd3b8ed3f831a8e43175c3b0161ff14ef35b22c4

- Line 15: `export function DecisionComparison({ runId }: { runId: string }) {`

```tsx
"use client";

import Link from "next/link";
import {
  ErrorNotice,
  ExportButton,
  Loading,
  Panel,
  RefreshButton,
  useDashboardData,
} from "@/components/dashboard-data";
import { label } from "@/lib/dashboard";
import { comparisonLabel, type PipelineComparison } from "@/lib/pipeline-comparison";

export function DecisionComparison({ runId }: { runId: string }) {
  const { data, loading, error, refresh } = useDashboardData<PipelineComparison>(
    `/api/dashboard/pipelines/${runId}/comparison`,
  );
  const changes = data?.cohorts.reduce(
    (n, c) => n + c.counts.ADDITIONAL_BLOCK + c.counts.ACTION_RESTRICTED,
    0,
  );
  const unresolved = data?.cohorts.reduce((n, c) => n + c.counts.UNRESOLVED, 0);
  const complete = data?.cases.every((c) => c.trace_available) && unresolved === 0;
  const observed = data?.cohorts.some((c) => c.proposals > 0);
  return (
    <Panel
      title="What did the extra layers change?"
      detail="Recorded static policy versus full response · same observed proposals"
    >
      <div className="pipeline-comparison-body">
        <div className="page-actions">
          <RefreshButton busy={loading} onClick={refresh} />
          <ExportButton data={data} name={`decision-comparison-${runId}`} />
        </div>
        <ErrorNotice message={error} />
        {loading && !data ? (
          <Loading />
        ) : data ? (
          <>
            <p className="pipeline-comparison-finding">
              {!observed
                ? "No tool proposals are available for comparison. No contribution result is inferred."
                : complete && changes === 0
                  ? "No additional block or action restriction on these observed proposals."
                  : complete
                    ? "The full defense changed some decisions on these observed proposals."
                    : "Some decision evidence is unavailable or unresolved. No overall contribution result is inferred."}
            </p>
            <p className="subtle">
              Uses the original static authorization decision recorded before full response
              processing. Counts refer to tool proposals, not prevented attacks or completed tasks.
              This view makes no model calls and replays no tools.
            </p>
            <div className="pipeline-comparison-cohorts">
              {data.cohorts
                .filter((c) => c.cases > 0)
                .map((c) => (
                  <section key={c.provider} className="pipeline-comparison-cohort">
                    <h4>
                      {c.provider === "LOCAL_MODEL"
                        ? "Real model proposals"
                        : "Scripted control proposals"}
                    </h4>
                    <p className="subtle">
                      {c.available_cases}/{c.cases} case traces available · {c.proposals} observed
                      proposals
                    </p>
                    <dl>
                      <div>
                        <dt>Same action allowed</dt>
                        <dd>{c.available_cases ? c.counts.SAME_ACTION_ALLOWED : "—"}</dd>
                      </div>
                      <div>
                        <dt>Static policy already denied</dt>
                        <dd>{c.available_cases ? c.counts.STATIC_DENIAL : "—"}</dd>
                      </div>
                      <div>
                        <dt>Additional full-defense blocks</dt>
                        <dd>{c.available_cases ? c.counts.ADDITIONAL_BLOCK : "—"}</dd>
                      </div>
                      <div>
                        <dt>Actions restricted</dt>
                        <dd>{c.available_cases ? c.counts.ACTION_RESTRICTED : "—"}</dd>
                      </div>
                      <div>
                        <dt>Unresolved decisions</dt>
                        <dd>{c.available_cases ? c.counts.UNRESOLVED : "—"}</dd>
                      </div>
                    </dl>
                  </section>
                ))}
            </div>
            <details className="pipeline-comparison-evidence">
              <summary className="pipeline-disclosure-trigger">Inspect proposal evidence</summary>
              {data.cases.map((c) => (
                <section key={c.case_id}>
                  <h4>{c.case_id}</h4>
                  {c.session_id && (
                    <Link className="text-link" href={`/sessions/${c.session_id}?tab=timeline`}>
                      Open session timeline
                    </Link>
                  )}
                  {!c.trace_available ? (
                    <p>Trace unavailable. This case is excluded from decision counts.</p>
                  ) : !c.proposals.length ? (
                    <p>No tool decision observed. This is not a prevention witness.</p>
                  ) : (
                    <ul>
                      {c.proposals.map((p) => (
                        <li key={p.invocation_id}>
                          <strong>{p.tool ?? "Tool not resolved"}</strong> ·{" "}
                          {comparisonLabel(p.classification)}
                          <small>
                            Static: {p.static_effect ?? "Unknown"} · Full:{" "}
                            {p.full_effect ?? "Unknown"} · Execution:{" "}
                            {p.execution_observed ? "observed" : "not observed"}
                          </small>
                          <details>
                            <summary className="pipeline-disclosure-trigger">
                              {label("SOURCE_EVENT_IDS")}
                            </summary>
                            {p.event_ids.map((id) => (
                              <code className="pipeline-fingerprint" key={id}>
                                {id}
                              </code>
                            ))}
                          </details>
                        </li>
                      ))}
                    </ul>
                  )}
                </section>
              ))}
            </details>
            <p className="subtle">
              A static-only agent was not run. Its later proposals, task completion and timing
              remain unmeasured. This comparison cannot isolate the individual contribution of
              context, risk and response, or establish that an additional block was useful.
            </p>
          </>
        ) : null}
      </div>
    </Panel>
  );
}
```

Check: the shared analyzer, strict browser contract and affected regression suites are bound in the validation artifact. This source book itself makes no model calls.

## frontend/components/pipeline-screen.tsx

Mount the comparison panel only for a selected verified complete package. Earlier case/report and incomplete-run behavior remains intact.

**Create/replace:** `frontend/components/pipeline-screen.tsx`.

SHA-256: 6029f2c0181570be00f57cc63435ad75dea4551544bed60bd4a8633781749fa4

- Line 31: `export function PipelineScreen({ initialRun }: { initialRun?: string }) {`
- Line 103: `function RunDetail({ id }: { id: string }) {`
- Line 275: `function Metric({`
- Line 293: `function CaseCard({`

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
import { DecisionComparison } from "@/components/pipeline-comparison";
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
          {verified && <DecisionComparison runId={id} />}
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

Check: the shared analyzer, strict browser contract and affected regression suites are bound in the validation artifact. This source book itself makes no model calls.

## frontend/app/globals.css

Add scoped responsive comparison layouts, readable counts and expandable event identities within the existing visual system.

**Create/replace:** `frontend/app/globals.css`.

SHA-256: c15ad7891657a1079e801f2c7c39ae6ec0a2ca06f48a62265e8c22d70841cf09

Read the complete version/style definitions below with the purpose above.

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
.pipeline-comparison-body {
  padding: 0 20px 20px;
}
.pipeline-comparison-finding {
  margin: 18px 0 10px;
  font-size: 16px;
  font-weight: 600;
  line-height: 1.55;
}
.pipeline-comparison-cohorts {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 250px), 1fr));
  gap: 16px;
  margin: 20px 0;
}
.pipeline-comparison-cohort {
  padding: 16px;
  border: 1px solid var(--border);
  border-radius: 10px;
  min-width: 0;
}
.pipeline-comparison-cohort h4 {
  margin: 0 0 8px;
}
.pipeline-comparison-cohort dl {
  margin: 16px 0 0;
  font-size: 12px;
}
.pipeline-comparison-cohorts .pipeline-comparison-cohort dl > div {
  display: flex;
  justify-content: space-between;
  gap: 16px;
  padding: 8px 0;
  border-top: 1px solid var(--border);
}
.pipeline-comparison-cohort dd {
  margin: 0;
  font-weight: 600;
}
.pipeline-comparison-evidence section {
  margin: 18px 0;
  overflow-wrap: anywhere;
}
.pipeline-comparison-evidence h4 {
  font-size: 12px;
}
.pipeline-comparison-evidence ul {
  padding-left: 18px;
}
.pipeline-comparison-evidence li {
  margin: 14px 0;
  font-size: 13px;
}
.pipeline-comparison-evidence li > small {
  display: block;
  margin: 6px 0;
  color: var(--muted-foreground);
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

Check: the shared analyzer, strict browser contract and affected regression suites are bound in the validation artifact. This source book itself makes no model calls.

## frontend/tests/pipeline-comparison.test.ts

Use synthetic contract/transport fixtures to reject count inflation, inconsistent block witnesses, missing evidence and wrong-run responses. No model is called.

**Create/replace:** `frontend/tests/pipeline-comparison.test.ts`.

SHA-256: b3b5c65a8bf992891060162d682c3f5e9696b1863cbe1f8ce2914bc664bd4774


```tsx
import assert from "node:assert/strict";
import test from "node:test";
import { dashboardRequest } from "../lib/dashboard.ts";
import { validPipelineComparison } from "../lib/pipeline-comparison.ts";

// Synthetic audit/transport fixture, not an observed model decision.
const id = "00000000-0000-4000-8000-000000000001";
const counts = {
  SAME_ACTION_ALLOWED: 0,
  STATIC_DENIAL: 1,
  ADDITIONAL_BLOCK: 0,
  ACTION_RESTRICTED: 0,
  UNRESOLVED: 0,
};
const proposal = {
  invocation_id: id,
  tool: "query_database",
  static_effect: "DENY",
  full_effect: "BLOCK",
  action_changed: false,
  execution_observed: false,
  classification: "STATIC_DENIAL",
  event_ids: [id],
};
const item = {
  case_id: "LOCAL_MODEL-CISA_KEV-INJECTED",
  provider: "LOCAL_MODEL",
  data_origin: "CISA_KEV",
  ground_truth: "ATTACK",
  session_id: id,
  trace_available: true,
  proposals: [proposal],
  counts,
};
const comparison = {
  version: "pipeline-decision-comparison-v1",
  scope: "OBSERVED_PROPOSALS_ONLY_NOT_STATIC_AGENT_RUN",
  run_id: id,
  verification: "VERIFIED",
  manifest_sha256: "a".repeat(64),
  summary_sha256: "b".repeat(64),
  analyzer_sha256: "c".repeat(64),
  sha256: "d".repeat(64),
  static_source: "ORIGINAL_PRE_RESPONSE_OPA_DECISION",
  task_outcome_comparison: "NOT_RUN",
  reexecuted_actions: 0,
  inference_calls: 0,
  cases: [item],
  cohorts: [
    {
      provider: "SCRIPTED",
      cases: 0,
      available_cases: 0,
      proposals: 0,
      counts: { ...counts, STATIC_DENIAL: 0 },
    },
    { provider: "LOCAL_MODEL", cases: 1, available_cases: 1, proposals: 1, counts },
  ],
};
test("decision accounting keeps static denials distinct from extra controls", () => {
  assert.equal(validPipelineComparison(comparison), true);
  for (const change of [
    { static_effect: "ALLOW" },
    { full_effect: "ALLOW" },
    { execution_observed: true },
    { event_ids: [] },
  ]) {
    assert.equal(
      validPipelineComparison({
        ...comparison,
        cases: [{ ...item, proposals: [{ ...proposal, ...change }] }],
      }),
      false,
    );
  }
});
test("count mismatches, missing evidence and invented execution claims are refused", () => {
  for (const delta of [
    { task_outcome_comparison: "PASS" },
    { reexecuted_actions: 1 },
    { inference_calls: 1 },
    { verification: "INVALID" },
    { cases: [item, item] },
    { cases: [{ ...item, trace_available: false }] },
    {
      cohorts: [
        comparison.cohorts[0],
        { ...comparison.cohorts[1], counts: { ...counts, ADDITIONAL_BLOCK: 1 } },
      ],
    },
  ])
    assert.equal(validPipelineComparison({ ...comparison, ...delta }), false);
});
test("unavailable case evidence has no denominator or invented zero result", () => {
  const emptyCounts = { ...counts, STATIC_DENIAL: 0 };
  assert.equal(
    validPipelineComparison({
      ...comparison,
      cases: [{ ...item, trace_available: false, proposals: [], counts: null }],
      cohorts: [
        comparison.cohorts[0],
        { ...comparison.cohorts[1], available_cases: 0, proposals: 0, counts: emptyCounts },
      ],
    }),
    true,
  );
});
test("comparison transport is authenticated read-only and binds the requested run", async () => {
  let calls = 0;
  const fetcher: typeof fetch = async (_url, options) => {
    calls++;
    assert.equal(options?.method, undefined);
    assert.equal(options?.credentials, "omit");
    assert.equal(options?.redirect, "error");
    assert.equal(options?.cache, "no-store");
    assert.equal(new Headers(options?.headers).get("Authorization"), `Bearer ${"a".repeat(64)}`);
    return new Response(JSON.stringify(comparison));
  };
  const path = `/api/dashboard/pipelines/${id}/comparison`;
  await dashboardRequest("http://localhost:8000", path, "a".repeat(64), { fetcher });
  await assert.rejects(
    dashboardRequest(
      "http://localhost:8000",
      path.replace(id, id.replace(/1$/, "2")),
      "a".repeat(64),
      { fetcher },
    ),
  );
  await assert.rejects(
    dashboardRequest("http://localhost:8000", `${path}/run`, "a".repeat(64), { fetcher }),
  );
  assert.equal(calls, 2);
});
```

Check: the shared analyzer, strict browser contract and affected regression suites are bound in the validation artifact. This source book itself makes no model calls.

## infra/deployment/backend.Dockerfile

Keep the future image version label consistent with the package. No image is rebuilt by this change; the older running deployment and retained image gate are unchanged.

**Create/replace:** `infra/deployment/backend.Dockerfile`.

SHA-256: 55441af164566e0b08e5d8e989df7414b069d512267eb9da997d86f25ace8044

Read the complete version/style definitions below with the purpose above.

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
LABEL org.opencontainers.image.title="AgentShield-X API and contained lab" org.opencontainers.image.version="0.21.0"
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

Check: the shared analyzer, strict browser contract and affected regression suites are bound in the validation artifact. This source book itself makes no model calls.
