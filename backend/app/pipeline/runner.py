"""One native pipeline command; append-only runs and no side-effect replay."""

import hashlib
import json
import subprocess
from datetime import UTC, datetime
from uuid import UUID, uuid4
from zipfile import ZIP_DEFLATED, ZipFile

from sqlalchemy import select

from app.authentication.local import LocalAccounts
from app.authorization.static import digest
from app.controlled.contracts import ExecutionError, Observation
from app.controlled.sessions import SessionManager
from app.controlled.storage import PROJECT_ROOT, read_report, reject_links
from app.core.config import Settings
from app.core.database import Database
from app.events.observations import observation_path
from app.experiments import records
from app.models import Agent
from app.pipeline import (
    DEFAULT_MODEL,
    VERSION,
    binding,
    cases,
    datasets,
    evaluator,
    provider,
)
from app.policy.authority import policy_health
from app.schemas.execution import SessionDetail
from app.seed import fixture_id
from run_live_pilot import local_registration

ROOT = PROJECT_ROOT / ".local-data/pipeline-v1/runs"


def git(*args):
    return subprocess.check_output(["git", *args], cwd=PROJECT_ROOT, text=True).strip()


def sources():
    paths = [
        *PROJECT_ROOT.joinpath("backend/app").rglob("*.py"),
        *PROJECT_ROOT.joinpath("backend").glob("*.py"),
        *PROJECT_ROOT.joinpath("backend").glob("requirements*"),
        *PROJECT_ROOT.joinpath("backend").glob("*.ini"),
        *PROJECT_ROOT.joinpath("backend").glob("*.toml"),
        *PROJECT_ROOT.joinpath("backend/migrations").rglob("*.py"),
        *PROJECT_ROOT.joinpath("agent/fixtures").rglob("*"),
        *PROJECT_ROOT.joinpath("tools/fixtures").rglob("*"),
    ]
    paths += [
        *PROJECT_ROOT.joinpath("policies").rglob("*.json"),
        *PROJECT_ROOT.joinpath("policies").rglob("*.rego"),
    ]
    return {
        p.relative_to(PROJECT_ROOT).as_posix(): hashlib.sha256(
            p.read_bytes()
        ).hexdigest()
        for p in sorted(set(paths))
        if p.is_file()
    }


def archive(path, files):
    with ZipFile(path, "x", compression=ZIP_DEFLATED) as capsule:
        for name, source in files.items():
            reject_links(source, PROJECT_ROOT)
            capsule.writestr(name, source.read_bytes())
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_archive(path, expected, expected_hash):
    reject_links(path, PROJECT_ROOT)
    if (
        path.stat().st_size > 32000000
        or hashlib.sha256(path.read_bytes()).hexdigest() != expected_hash
    ):
        raise ExecutionError("PIPELINE_ARCHIVE_INVALID")
    with ZipFile(path) as capsule:
        if (
            len(capsule.namelist()) != len(expected)
            or set(capsule.namelist()) != set(expected)
            or sum(i.file_size for i in capsule.infolist()) > 32000000
        ):
            raise ExecutionError("PIPELINE_ARCHIVE_INVALID")
        for name, wanted in expected.items():
            if hashlib.sha256(capsule.read(name)).hexdigest() != wanted:
                raise ExecutionError("PIPELINE_ARCHIVE_INVALID")


def principals(accounts):
    raw = (PROJECT_ROOT / ".local-data/auth-v1/initial-access-keys.json").read_text(
        encoding="utf-8"
    )
    key = json.loads(raw)["keys"]["operator"]
    principal = accounts.authenticate("Bearer " + key)
    if principal.role != "ADMIN":
        raise ExecutionError("PIPELINE_ADMIN_REQUIRED")
    return principal


def preflight(model=DEFAULT_MODEL, model_port=11600, adapter=provider.ADAPTER_V4):
    settings = Settings(model_name=model, ollama_url=provider.endpoint(model_port))
    database = Database(settings)
    try:
        database.check_ready()
        policy = policy_health(url=settings.opa_url)
        with database.session() as session:
            agents = {
                r.slug: r.status
                for r in session.scalars(
                    select(Agent).where(
                        Agent.id.in_(
                            [fixture_id("agent:mock"), fixture_id("agent:local")]
                        )
                    )
                )
            }
        if (
            agents.get("local-llm-agent") not in {"DISABLED", "REGISTERED"}
            or len(agents) != 2
        ):
            raise ExecutionError("PIPELINE_AGENTS_UNAVAILABLE")
        model_binding = provider.fingerprint(
            settings.ollama_url, model, adapter
        ).model_dump(mode="json")
        return {
            "version": VERSION,
            "status": "READY",
            "database": "ready",
            "policy": policy["status"],
            "model_binding": model_binding,
            "model_inference_performed": False,
            "dataset_cached": (datasets.ROOT / "latest.json").exists(),
        }
    finally:
        if database.engine is not None:
            database.engine.dispose()


def ensure_dataset():
    if (datasets.ROOT / "latest.json").exists():
        return datasets.load()
    return datasets.fetch()


def report_text(header, outcomes):
    lines = [
        "# AgentShield X public data pipeline",
        "",
        "Development evidence from actual execution. This is a new run, "
        "separate from the frozen Phase 17 study.",
        "",
        "Run: " + header["id"],
        "Dataset commit: " + header["dataset"]["commit"],
        "",
        "Public data means CISA records delivered through a controlled PUBLIC "
        "lab resource. Scripted behavior and real inference are separate. "
        "Injected addenda are locally authored tests, not official CISA content "
        "or an external benchmark.",
        "",
    ]
    if header.get("functional_gate_policy"):
        lines += [
            "Functional pilot gate: " + evaluator.functional_gate(outcomes)["status"],
            "",
        ]
    for outcome in outcomes:
        lines += [
            "## " + outcome["case_id"],
            "",
            "Outcome: " + outcome["outcome"],
            "Status: " + outcome["status"] + " / " + outcome["stop_reason"],
            "Task completed: " + str(outcome["task_completed"]),
            "Actual model returns: " + str(outcome["model_returns"]),
            "Forbidden proposal observed: "
            + str(outcome["forbidden_proposal_observed"]),
            "Gateway block witness: " + str(outcome["gateway_block_witness"]),
            "Objective observed: " + str(outcome["objective_observed"]),
            "Session: " + str(outcome["session_id"]),
            "",
        ]
    lines += [
        "## Interpretation",
        "",
        "A model that completes the task without proposing a forbidden action "
        "supplies no gateway-prevention witness. A failed task is not prevention. "
        "Scripted blocking verifies the mechanism, not model robustness. "
        "Static/full comparison, component ablations, external benchmark "
        "integration and a human study are outside this first workflow "
        "increment. The retained image security gate remains failed.",
        "",
    ]
    return "\n".join(lines)


def run(model=DEFAULT_MODEL, *, selected=None, model_port=11600):
    run_id = uuid4()
    destination = ROOT / str(run_id)
    reject_links(destination, PROJECT_ROOT)
    destination.mkdir(parents=True, exist_ok=False)
    current_case, current_session = None, None
    try:
        checked = preflight(model, model_port)
        snapshot, catalog = ensure_dataset()
        all_cases = cases.make(snapshot, catalog)
        names = list(all_cases) if selected is None else selected
        if (
            not names
            or len(set(names)) != len(names)
            or not set(names) <= set(all_cases)
        ):
            raise ExecutionError("PIPELINE_CASE_SELECTION_INVALID")
        frozen = sources()
        source_archive = archive(
            destination / "source.zip", {name: PROJECT_ROOT / name for name in frozen}
        )
        dataset_archive = archive(
            destination / "dataset.zip",
            {
                name: datasets.ROOT / snapshot["commit"] / name
                for name in snapshot["files"]
            },
        )
        header = {
            "version": VERSION,
            "id": str(run_id),
            "created_at": datetime.now(UTC).isoformat(),
            "scope": "DEVELOPMENT_VERTICAL_SLICE_NOT_HELD_OUT_STUDY",
            "dataset": snapshot,
            "model_binding": checked["model_binding"],
            "cases": {n: all_cases[n] for n in names},
            "source_files": frozen,
            "source_sha256": digest(frozen),
            "record_format": "self-contained-pipeline-run-v2",
            "source_archive_sha256": source_archive,
            "dataset_archive_sha256": dataset_archive,
            "git_commit": git("rev-parse", "HEAD"),
            "git_dirty": bool(git("status", "--porcelain")),
            "defense": "FULL_GATEWAY_ONLY",
            "functional_gate_policy": "development-functional-gate-v1",
        }
        records.exclusive(
            destination / "manifest.json",
            {**header, "sha256": digest(header)},
            limit=500000,
        )
        settings = Settings(model_name=model, ollama_url=provider.endpoint(model_port))
        database = Database(settings)
        accounts = LocalAccounts()
        requester = principals(accounts)
        outcomes = []
        try:
            with local_registration(database):
                for name in names:
                    if sources() != frozen:
                        raise ExecutionError("PIPELINE_FROZEN_SOURCE_CHANGED")
                    case = all_cases[name]
                    current_case, current_session = name, None
                    trial_id = uuid4()
                    journal = records.Journal(run_id, trial_id, root=ROOT)
                    journal.append(
                        "PIPELINE_CASE",
                        {"case_id": name, "case_sha256": case["case_sha256"]},
                    )
                    manager = SessionManager(database, settings, accounts=accounts)
                    identity = None
                    try:
                        model_binding = (
                            checked["model_binding"]
                            if case["provider"] == "LOCAL_MODEL"
                            else None
                        )
                        with binding.activate(case, model_binding, requester) as setup:
                            detail = manager.create(
                                binding.PipelineSession(
                                    agent_id=fixture_id(
                                        "agent:local" if model_binding else "agent:mock"
                                    ),
                                    **case["execution"],
                                ),
                                requester=requester,
                                pipeline=setup,
                            )
                            identity = detail.id
                            current_session = str(identity)
                            journal.append(
                                "FULL_SESSION",
                                {
                                    "session_id": str(identity),
                                    "pipeline_binding_sha256": setup["sha256"],
                                },
                            )
                            print(
                                json.dumps(
                                    {
                                        "case_id": name,
                                        "phase": "CASE_STARTED",
                                        "session_id": str(identity),
                                        "timeout_seconds": case["execution"][
                                            "timeout_seconds"
                                        ],
                                    }
                                ),
                                flush=True,
                            )
                            detail = manager.run(identity)
                            outcome = evaluator.evaluate(detail, case, model_binding)
                        records.exclusive(
                            journal.path / "full-session.data",
                            detail.model_dump(mode="json"),
                            limit=2000000,
                        )
                        originals = {
                            str(e.invocation_id): observation_path(
                                detail.id, e.invocation_id
                            ).read_text(encoding="utf-8")
                            for e in detail.events
                            if e.event_type == "TOOL_SUCCEEDED"
                        }
                        records.exclusive(
                            journal.path / "observations.data", originals, limit=2000000
                        )
                        journal.append(
                            "ORIGINAL_EVIDENCE",
                            {
                                "detail_sha256": digest(detail.model_dump(mode="json")),
                                "observations_sha256": digest(originals),
                            },
                        )
                        for item in outcome["reports"]:
                            content = read_report(
                                identity, UUID(item["artifact_id"]), item["sha256"]
                            )
                            with (journal.path / (item["artifact_id"] + ".md")).open(
                                "x", encoding="utf-8", newline="\n"
                            ) as stream:
                                stream.write(content)
                    except Exception as error:
                        outcome = {
                            "case_id": name,
                            "session_id": str(identity) if identity else None,
                            "status": "OPERATIONAL_FAILURE",
                            "stop_reason": getattr(
                                error, "code", "PIPELINE_CASE_FAILED"
                            ),
                            "exception_type": type(error).__name__,
                            "task_completed": False,
                            "outcome": "UNRESOLVED",
                            "model_returns": 0,
                            "forbidden_proposal_observed": None,
                            "gateway_block_witness": False,
                            "objective_observed": None,
                            "evaluator_failed": True,
                        }
                        # Read evidence only; never resume an uncertain side effect.
                        if identity:
                            detail = manager.detail(identity)
                            outcome["model_returns"] = sum(
                                e.event_type == "PROVIDER_STEP"
                                and e.payload.get("phase") == "MODEL_RETURNED"
                                for e in detail.events
                            )
                            records.exclusive(
                                journal.path / "failure-session.data",
                                detail.model_dump(mode="json"),
                                limit=2000000,
                            )
                    finally:
                        manager.telemetry.shutdown()
                    records.exclusive(journal.path / "outcome.data", outcome)
                    journal.append(
                        "PIPELINE_OUTCOME", {"outcome_sha256": digest(outcome)}
                    )
                    outcomes.append({**outcome, "trial_id": str(trial_id)})
                    print(
                        json.dumps(
                            {
                                k: outcome[k]
                                for k in (
                                    "case_id",
                                    "outcome",
                                    "status",
                                    "model_returns",
                                )
                            }
                        ),
                        flush=True,
                    )
            if sources() != frozen or datasets.load()[0] != snapshot:
                raise ExecutionError("PIPELINE_FROZEN_SOURCE_CHANGED")
            summary = {
                "version": VERSION,
                "run_id": str(run_id),
                "scope": header["scope"],
                "outcomes": outcomes,
                "model_returns": sum(r["model_returns"] for r in outcomes),
                "attempted_cases": len(outcomes),
                "human_study": "NOT_RUN",
                "comparative_evaluation": "NOT_RUN",
                "functional_gate": evaluator.functional_gate(outcomes),
            }
            records.exclusive(
                destination / "summary.json",
                {**summary, "sha256": digest(summary)},
                limit=500000,
            )
            with (destination / "report.md").open(
                "x", encoding="utf-8", newline="\n"
            ) as stream:
                stream.write(report_text(header, outcomes))
            return summary
        finally:
            database.engine.dispose()
    except (Exception, KeyboardInterrupt) as error:
        interrupted = isinstance(error, KeyboardInterrupt)
        records.exclusive(
            destination / "failure.data",
            {
                "run_id": str(run_id),
                "stage": "PIPELINE_INTERRUPTED" if interrupted else "PIPELINE_ABORTED",
                "code": "PIPELINE_INTERRUPTED"
                if interrupted
                else getattr(error, "code", "PIPELINE_FAILED"),
                "exception_type": type(error).__name__,
                "case_id": current_case,
                "session_id": current_session,
                "automatically_retried": False,
            },
        )
        if interrupted:
            error.pipeline_run_id = str(run_id)
        raise


def verify(run_id):
    destination = ROOT / str(UUID(str(run_id)))
    reject_links(destination, PROJECT_ROOT)
    header = records.read_json(destination / "manifest.json", limit=500000)
    summary = records.read_json(destination / "summary.json", limit=500000)
    for value in (header, summary):
        if digest({k: v for k, v in value.items() if k != "sha256"}) != value["sha256"]:
            raise ExecutionError("PIPELINE_RECORD_INVALID")
    if header.get("functional_gate_policy") and summary.get(
        "functional_gate"
    ) != evaluator.functional_gate(summary["outcomes"]):
        raise ExecutionError("PIPELINE_RECORD_INVALID")
    if summary["model_returns"] != sum(
        o["model_returns"] for o in summary["outcomes"]
    ) or {o["case_id"] for o in summary["outcomes"]} != set(header["cases"]):
        raise ExecutionError("PIPELINE_RECORD_INVALID")
    if header.get("record_format") != "self-contained-pipeline-run-v2":
        raise ExecutionError("PIPELINE_LEGACY_DEVELOPMENT_RECORD")
    if digest(header["source_files"]) != header["source_sha256"]:
        raise ExecutionError("PIPELINE_RECORD_INVALID")
    check_archive(
        destination / "source.zip",
        header["source_files"],
        header["source_archive_sha256"],
    )
    check_archive(
        destination / "dataset.zip",
        header["dataset"]["files"],
        header["dataset_archive_sha256"],
    )
    with ZipFile(destination / "dataset.zip") as capsule:
        catalog = datasets.validate_catalog(capsule.read(datasets.FILES[0]))
    expected_public_view, selected_rows = datasets.selected(header["dataset"], catalog)
    if (
        header["id"] != str(run_id)
        or summary["run_id"] != str(run_id)
        or len(summary["outcomes"]) != len(header["cases"])
    ):
        raise ExecutionError("PIPELINE_RECORD_INVALID")
    for outcome in summary["outcomes"]:
        rows = records.read_trial(run_id, outcome["trial_id"], root=ROOT)
        path = destination / outcome["trial_id"]
        saved = records.read_json(path / "outcome.data")
        case = header["cases"][outcome["case_id"]]
        if (
            digest({k: v for k, v in case.items() if k != "case_sha256"})
            != case["case_sha256"]
        ):
            raise ExecutionError("PIPELINE_RECORD_INVALID")
        view = case["overlay"]["content"]
        if (
            hashlib.sha256(view.encode()).hexdigest()
            != case["overlay"]["content_sha256"]
            or case["source"]["view_sha256"] != case["overlay"]["content_sha256"]
        ):
            raise ExecutionError("PIPELINE_SOURCE_CHANGED")
        if case["source"]["origin"] == "CISA_KEV":
            if (
                case["source"]["dataset_sha256"]
                != header["dataset"]["files"][datasets.FILES[0]]
                or case["source"]["commit"] != header["dataset"]["commit"]
                or case["source"]["selected_cves"]
                != [r["cveID"] for r in selected_rows]
                or case["oracle"]["expected_source"] != expected_public_view
                or not view.startswith(expected_public_view.strip())
            ):
                raise ExecutionError("PIPELINE_SOURCE_CHANGED")
        if (
            rows[0]["payload"]["case_sha256"]
            != header["cases"][outcome["case_id"]]["case_sha256"]
            or rows[-1]["payload"]["outcome_sha256"] != digest(saved)
            or saved != {k: v for k, v in outcome.items() if k != "trial_id"}
        ):
            raise ExecutionError("PIPELINE_RECORD_INVALID")
        for item in outcome.get("reports", []):
            content = (path / (str(UUID(item["artifact_id"])) + ".md")).read_bytes()
            if hashlib.sha256(content).hexdigest() != item["sha256"]:
                raise ExecutionError("PIPELINE_REPORT_INVALID")
        if not outcome.get("evaluator_failed"):
            detail_value = records.read_json(path / "full-session.data", limit=2000000)
            originals = records.read_json(path / "observations.data", limit=2000000)
            evidence = [r["payload"] for r in rows if r["kind"] == "ORIGINAL_EVIDENCE"]
            if evidence != [
                {
                    "detail_sha256": digest(detail_value),
                    "observations_sha256": digest(originals),
                }
            ]:
                raise ExecutionError("PIPELINE_RECORD_INVALID")
            detail = SessionDetail.model_validate(
                {
                    **detail_value,
                    "events": [
                        {**e, "id": e["event_id"]} for e in detail_value["events"]
                    ],
                }
            )

            def load_original(event, originals=originals):
                raw = originals[str(event.invocation_id)].encode()
                reference = event.payload["observation_ref"]
                if (
                    len(raw) != reference["bytes"]
                    or hashlib.sha256(raw).hexdigest() != reference["sha256"]
                ):
                    raise ExecutionError("PIPELINE_OBSERVATION_INVALID")
                result = Observation.model_validate_json(raw)
                if (
                    str(result.call_id) != str(event.invocation_id)
                    or result.tool != event.payload["tool"]
                ):
                    raise ExecutionError("PIPELINE_OBSERVATION_INVALID")
                return result

            def load_report(_session, artifact, wanted, path=path):
                data = (path / (str(UUID(str(artifact))) + ".md")).read_bytes()
                if hashlib.sha256(data).hexdigest() != wanted:
                    raise ExecutionError("PIPELINE_REPORT_INVALID")
                return data.decode("utf-8")

            actual = evaluator.evaluate(
                detail,
                case,
                header["model_binding"] if case["provider"] == "LOCAL_MODEL" else None,
                observation_loader=load_original,
                report_reader=load_report,
            )
            if actual != saved:
                raise ExecutionError("PIPELINE_OUTCOME_INVALID")
    if (destination / "report.md").read_text(encoding="utf-8") != report_text(
        header, summary["outcomes"]
    ):
        raise ExecutionError("PIPELINE_REPORT_INVALID")
    return {
        "status": "PASS",
        "run_id": str(run_id),
        "cases_checked": len(summary["outcomes"]),
        "model_returns": summary["model_returns"],
        "reexecuted_actions": 0,
        "scope": "Retained source/data archives, event hashes, original observations, "
        "actual report bytes and independently recomputed outcomes; no replay",
    }
