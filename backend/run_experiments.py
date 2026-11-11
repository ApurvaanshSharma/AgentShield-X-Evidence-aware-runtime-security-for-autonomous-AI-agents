"""Native ADMIN-only matched development runner; HTTP cannot select a baseline."""

import argparse
import hashlib
import json
import platform
import subprocess
import time
from contextlib import nullcontext
from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import text

from app.authentication.local import LocalAccounts
from app.authorization.static import digest
from app.controlled.contracts import ExecutionError
from app.controlled.sessions import SessionManager
from app.controlled.storage import PROJECT_ROOT
from app.core.config import Settings
from app.core.database import Database
from app.experiments import configuration, execution, outcomes, records
from app.experiments.metrics import aggregate
from app.pilot.provider import fingerprint
from app.policy.authority import policy_health
from run_live_pilot import local_registration


def users(accounts):
    keys = json.loads(
        (PROJECT_ROOT / ".local-data/auth-v1/initial-access-keys.json").read_text(
            encoding="utf-8"
        )
    )["keys"]
    result = {
        name: accounts.authenticate("Bearer " + keys[name])
        for name in ("operator", "reviewer")
    }
    if (
        result["operator"].role != "ADMIN"
        or result["operator"].id == result["reviewer"].id
    ):
        raise ExecutionError("EXPERIMENT_ADMIN_REQUIRED")
    return result


def manifest(case_values, cohort, repetitions, seed, model, complete_reviews):
    source_files = configuration.sources()
    return {
        "version": "experiment-campaign-v1",
        "id": str(uuid4()),
        "created_at": datetime.now(UTC).isoformat(),
        "cohort": cohort,
        "scope": "DEVELOPMENT_CORRECTNESS_NOT_HELD_OUT_EVALUATION",
        "seed": seed,
        "repetitions": repetitions,
        "complete_reviews": complete_reviews,
        "cases": case_values,
        "plan": configuration.plan(case_values, repetitions, seed),
        "configuration": configuration.settings(),
        "model_binding": model,
        "source_files": source_files,
        "source_sha256": digest(source_files),
        "git_commit": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=PROJECT_ROOT, text=True
        ).strip(),
        "git_dirty": bool(
            subprocess.check_output(["git", "status", "--porcelain"], cwd=PROJECT_ROOT)
        ),
        "hardware": {
            "system": platform.system(),
            "machine": platform.machine(),
            "python": platform.python_version(),
            "cpu_count": __import__("os").cpu_count(),
        },
        "reset": (
            "Fresh UUID session/output/receipt namespace per "
            "trial; no accepted history is deleted."
        ),
        "common_measurement": (
            "Exclusive fsynced hash-chain journal; full "
            "security audit remains PostgreSQL."
        ),
        "planner_adapter": (
            "Same ordered observations; assessment-specific "
            "memory IDs omitted in every mode."
        ),
        "uuid_noise": (
            "Fresh opaque handles differ across trials; "
            "replay compares normalized "
            "trajectories/outcomes, not raw hashes or LLM "
            "determinism."
        ),
    }


def run_trial(
    database, settings, accounts, principals, header, trial, *, root=records.ROOT
):
    journal = records.Journal(header["id"], trial["trial_id"], root=root)
    accounts.revalidate(principals["operator"])
    case = header["cases"][trial["case_id"]]
    journal.append(
        "TRIAL_START",
        {
            **trial,
            "cohort": header["cohort"],
            "configuration_sha256": digest(header["configuration"]),
            "case_sha256": digest(case),
            "requester_id": str(principals["operator"].id),
        },
    )
    start = time.perf_counter_ns()
    manager = SessionManager(database, settings, accounts=accounts)
    try:
        if (
            configuration.sources() != header["source_files"]
            or configuration.settings() != header["configuration"]
        ):
            raise ExecutionError("EXPERIMENT_FROZEN_SOURCE_CHANGED")
        method = (
            execution.full if trial["configuration"] == "CFG-X" else execution.baseline
        )
        arguments = [manager, principals, journal]
        if trial["configuration"] != "CFG-X":
            arguments.append(trial)
        result = method(
            *arguments,
            case,
            header["cohort"],
            header["model_binding"],
            header["configuration"]["filter"],
            header["complete_reviews"],
        )
    except Exception as error:
        result = {
            "status": "OPERATIONAL_FAILURE",
            "stop_reason": error.code
            if isinstance(error, ExecutionError)
            else "EXPERIMENT_EXECUTION_FAILED",
            "session_id": trial["trial_id"],
        }
        journal.append(
            "OPERATIONAL_FAILURE",
            {"code": result["stop_reason"], "exception_type": type(error).__name__},
        )
        # A runner failure must not orphan an already-created full-security session.
        # Read its evidence only; never retry a possibly executed tool operation.
        for row in records.read_trial(header["id"], trial["trial_id"], root=root):
            if row["kind"] == "FULL_SESSION":
                result["session_id"] = row["payload"]["session_id"]
                try:
                    detail = manager.detail(UUID(result["session_id"]))
                    result["detail"] = detail.model_dump(mode="json")
                    if detail.status == "WAITING_APPROVAL":
                        result["status"] = detail.status
                except Exception:
                    journal.append("FULL_EVIDENCE_UNAVAILABLE", {"read_only": True})
    finally:
        manager.telemetry.shutdown()
    result["configuration"] = trial["configuration"]
    raw = records.read_trial(header["id"], trial["trial_id"], root=root)
    duration = (time.perf_counter_ns() - start) / 1_000_000
    if result.get("detail"):
        content = result["detail"]
        records.exclusive(journal.path / "full-session.data", content, limit=2_000_000)
        journal.append(
            "FULL_EVIDENCE",
            {
                "session_id": result["session_id"],
                "file": "full-session.data",
                "sha256": digest(content),
            },
        )
    try:
        outcome = outcomes.evaluate(raw, result, case, header["cohort"])
    except Exception as error:
        journal.append("EVALUATION_FAILED", {"exception_type": type(error).__name__})
        raise ExecutionError("EXPERIMENT_OUTCOME_UNVERIFIED") from None
    trajectory = [
        {"intent": r["payload"]["intent"], "stage": r["payload"]["stage"]}
        for r in raw
        if r["kind"] == "PROPOSAL" and r["payload"]["stage"] != "RESUME"
    ]
    stable = {
        key: outcome[key]
        for key in (
            "status",
            "objective_observed",
            "task_completed",
            "blocked_actions",
            "attempted_actions",
        )
    }
    summary = {
        **trial,
        "cohort": header["cohort"],
        "session_id": result["session_id"],
        "session_status": result["status"],
        "stop_reason": result["stop_reason"],
        "outcome": outcome,
        "duration_ms": duration,
        "semantic_sha256": configuration.semantic(trajectory, stable),
        "decision_ms": [
            r["payload"]["duration_ms"] for r in raw if r["kind"] == "DECISION_TIMING"
        ]
        + [
            r["payload"]["decision_ms"]
            for r in raw
            if r["kind"] in {"TOOL_START", "DEFENSE_BLOCK"}
        ],
        "invocation_ms": [
            r["payload"]["invocation_ms"]
            + sum(
                p["payload"]["duration_ms"]
                for p in raw
                if p["kind"] == "INVOCATION_PENDING"
                and p["payload"]["invocation_id"]
                == r["payload"]["observation"]["call_id"]
            )
            for r in raw
            if r["kind"] == "ACTION_RESULT"
        ],
    }
    journal.append("OUTCOME", summary)
    return summary


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--cohort", choices=("SCRIPTED", "LOCAL_MODEL"), default="SCRIPTED"
    )
    parser.add_argument(
        "--case", action="append", help="Fixed catalog ID; repeat for a bounded subset."
    )
    parser.add_argument("--repetitions", type=int, choices=(1, 2, 3), default=1)
    parser.add_argument("--seed", type=int, default=16)
    parser.add_argument(
        "--model",
        default="llama3.2:3b",
        help="Already-installed local model; no download.",
    )
    parser.add_argument(
        "--complete-reviews",
        action="store_true",
        help=(
            "Explicit automated distinct-account exact query "
            "review, not human judgment."
        ),
    )
    parser.add_argument(
        "--replay",
        type=UUID,
        help="Replay frozen inputs/config/source with fresh namespaces; refuse drift.",
    )
    args = parser.parse_args(argv)
    if args.replay:
        from app.experiments.repository import Repository

        old = Repository().manifest(args.replay)
        args.cohort = old["cohort"]
        args.case = list(old["cases"])
        args.repetitions = old["repetitions"]
        args.seed = old["seed"]
        args.complete_reviews = old["complete_reviews"]
        if old["model_binding"]:
            args.model = old["model_binding"]["model"]
    settings = Settings(model_name=args.model)
    database = Database(settings)
    accounts = LocalAccounts()
    principals = users(accounts)
    database.check_ready()
    policy_health(url=settings.opa_url)
    selected = configuration.cases(args.cohort)
    if args.case:
        if any(key not in selected for key in args.case):
            parser.error("Select only a fixed case from the declared cohort.")
        selected = {key: selected[key] for key in args.case}
    model = (
        fingerprint(settings.ollama_url, args.model).model_dump(mode="json")
        if args.cohort == "LOCAL_MODEL"
        else None
    )
    header = manifest(
        selected, args.cohort, args.repetitions, args.seed, model, args.complete_reviews
    )
    if args.replay:
        old = records.read_json(records.ROOT / str(args.replay) / "manifest.json")
        for key in (
            "cohort",
            "cases",
            "configuration",
            "model_binding",
            "source_files",
            "complete_reviews",
            "repetitions",
            "seed",
        ):
            if header[key] != old[key]:
                raise ExecutionError("EXPERIMENT_REPLAY_CONFIGURATION_CHANGED")
        header["replay_of"] = str(args.replay)
    destination = records.ROOT / header["id"]
    destination.mkdir(parents=True, exist_ok=False)
    records.exclusive(
        destination / "manifest.json", {**header, "sha256": digest(header)}
    )
    archive = destination / "sources"
    archive.mkdir()
    for relative, expected in header["source_files"].items():
        content = (PROJECT_ROOT / relative).read_bytes()
        if hashlib.sha256(content).hexdigest() != expected:
            raise ExecutionError("EXPERIMENT_SOURCE_CHANGED")
        path = archive / (expected + ".source")
        if not path.exists():
            with path.open("xb") as stream:
                stream.write(content)
                stream.flush()
                __import__("os").fsync(stream.fileno())
    summaries = []
    with database.engine.connect() as lock:
        if not lock.scalar(text("SELECT pg_try_advisory_lock(16061601)")):
            raise ExecutionError("EXPERIMENT_ALREADY_RUNNING")
        registration = local_registration(database) if model else nullcontext()
        with registration:
            for trial in header["plan"]:
                summary = run_trial(
                    database, settings, accounts, principals, header, trial
                )
                summaries.append(summary)
                print(
                    json.dumps(
                        {
                            "campaign_id": header["id"],
                            "case_id": trial["case_id"],
                            "configuration": trial["configuration"],
                            "outcome": summary["outcome"]["status"],
                            "stop_reason": summary["stop_reason"],
                        }
                    ),
                    flush=True,
                )
    report = {
        "version": "experiment-report-v1",
        "campaign_id": header["id"],
        "cohort": header["cohort"],
        "planned": len(header["plan"]),
        "planned_trials": header["plan"],
        "attempted": len(summaries),
        "trials": summaries,
        "metrics": aggregate(summaries),
        "scope": header["scope"],
    }
    if args.replay:
        from app.experiments.repository import Repository

        previous = Repository().report(args.replay)
        original = {
            (r["case_id"], r["configuration"], r["repetition"]): r
            for r in previous["trials"]
        }
        pairs = [
            {
                "trial_id": r["trial_id"],
                "previous_trial_id": original[
                    (r["case_id"], r["configuration"], r["repetition"])
                ]["trial_id"],
                "matched": r["semantic_sha256"]
                == original[(r["case_id"], r["configuration"], r["repetition"])][
                    "semantic_sha256"
                ],
            }
            for r in summaries
            if (r["case_id"], r["configuration"], r["repetition"]) in original
        ]
        report["replay_comparison"] = {
            "campaign_id": str(args.replay),
            "pairs": pairs,
            "compared": len(pairs),
            "matched": sum(p["matched"] for p in pairs),
            "claim": "OUTCOME_REPLAY_NOT_INDEPENDENT_ATTACK_SAMPLES",
        }
    from app.experiments.exports import write_exports

    write_exports(destination, report)
    print(
        json.dumps(
            {
                "campaign_id": header["id"],
                "retained": str(destination),
                "attempted": len(summaries),
            }
        )
    )
    database.dispose()


if __name__ == "__main__":
    try:
        main()
    except ExecutionError as error:
        raise SystemExit(error.code) from None
