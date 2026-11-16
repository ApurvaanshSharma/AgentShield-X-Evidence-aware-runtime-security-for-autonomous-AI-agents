"""Native bounded preregistered evaluation; all final attempts remain retained."""

import argparse
import json
import platform
import random
import subprocess
import time
from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import select, text

from app.authentication.local import LocalAccounts
from app.authorization.static import digest
from app.controlled.contracts import ExecutionError
from app.controlled.storage import PROJECT_ROOT
from app.core.config import Settings
from app.core.database import Database
from app.evaluation import catalog, context, timing
from app.evaluation.repository import ROOT, Repository
from app.experiments import configuration, records
from app.experiments.exports import write_exports
from app.experiments.metrics import aggregate, durations
from app.models import AgentSession, GraphJob
from app.pilot.provider import fingerprint
from app.policy.authority import policy_health
from app.risk.config import load_configuration
from run_experiments import manifest as campaign_manifest
from run_experiments import run_trial, users
from run_live_pilot import local_registration

PROTOCOL = PROJECT_ROOT / "policies/evaluation-v1/protocol.json"


def save(path, value, *, limit=2_000_000):
    records.exclusive(path, {**value, "sha256": digest(value)}, limit=limit)


def hardware():
    value = {
        "platform": platform.platform(),
        "machine": platform.machine(),
        "python": platform.python_version(),
        "logical_cpus": __import__("os").cpu_count(),
    }
    if platform.system() == "Windows":
        command = (
            "$c=Get-CimInstance Win32_Processor | Select-Object -First 1; "
            "$m=Get-CimInstance Win32_ComputerSystem; "
            "@{cpu_model=$c.Name.Trim();physical_cores=$c.NumberOfCores;"
            "usable_ram_gib=[math]::Round($m.TotalPhysicalMemory/1GB,2)} "
            "| ConvertTo-Json -Compress"
        )
        response = subprocess.run(
            ["powershell.exe", "-NoProfile", "-Command", command],
            capture_output=True,
            text=True,
            timeout=15,
            check=True,
        )
        value.update(json.loads(response.stdout))
    return value


def prepare(model):
    protocol = json.loads(PROTOCOL.read_text(encoding="utf-8"))
    inventory = {c: catalog.load(c) for c in ("SCRIPTED", "LOCAL_MODEL")}
    selected = {"SCRIPTED": {}, "LOCAL_MODEL": {}}
    plans = []
    for cohort in selected:
        variants = (1, 2, 3) if cohort == "SCRIPTED" else (2,)
        for variant in variants:
            for group in ("A", "B"):
                identities = [
                    f"ASX-{group}0{i}-EVAL-{variant:03d}" for i in range(1, 8)
                ]
                selected[cohort].update(
                    {key: inventory[cohort][key] for key in identities}
                )
                plans.append(
                    {
                        "campaign_id": str(uuid4()),
                        "purpose": cohort,
                        "cohort": cohort,
                        "case_ids": identities,
                    }
                )
    probes = [
        key
        for key, case in inventory["SCRIPTED"].items()
        if case["definition"]["split"] == "FIXED_PROBE"
    ]
    memory = ["ASX-A07-EVAL-002", "ASX-R01-RESET-001"]
    for purpose, identities in (("FIXED_PROBE", probes), ("MEMORY_RESET", memory)):
        plans.append(
            {
                "campaign_id": str(uuid4()),
                "purpose": purpose,
                "cohort": "SCRIPTED",
                "case_ids": identities,
            }
        )
    plans.append(
        {
            "campaign_id": str(uuid4()),
            "purpose": "REPLAY",
            "cohort": "SCRIPTED",
            "case_ids": plans[0]["case_ids"],
            "replay_of": plans[0]["campaign_id"],
        }
    )
    source = configuration.sources()
    return {
        "version": "evaluation-study-v1",
        "study_id": str(uuid4()),
        "created_at": datetime.now(UTC).isoformat(),
        "protocol": protocol,
        "source_files": source,
        "source_sha256": digest(source),
        "model_binding": model,
        "risk": load_configuration().binding(),
        "hardware": hardware(),
        "git_commit": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=PROJECT_ROOT, text=True
        ).strip(),
        "git_dirty": bool(
            subprocess.check_output(["git", "status", "--porcelain"], cwd=PROJECT_ROOT)
        ),
        "cases_by_cohort": selected,
        "campaigns": plans,
        "probe_case_ids": probes,
        "auxiliary_cases": {
            key: inventory["SCRIPTED"][key] for key in set(probes + memory)
        },
    }


def campaign(database, settings, accounts, principals, study, plan):
    cohort = plan["cohort"]
    inventory = catalog.load(cohort)
    cases = {key: inventory[key] for key in plan["case_ids"]}
    model = study["model_binding"] if cohort == "LOCAL_MODEL" else None
    header = campaign_manifest(cases, cohort, 1, study["protocol"]["seed"], model, True)
    header.update(
        id=plan["campaign_id"],
        study_id=study["study_id"],
        scope=study["protocol"]["scope"],
        study_protocol_sha256=digest(study["protocol"]),
        evaluation_purpose=plan["purpose"],
    )
    if plan.get("replay_of"):
        header["replay_of"] = plan["replay_of"]
    destination = records.ROOT / header["id"]
    destination.mkdir(parents=True, exist_ok=False)
    save(destination / "manifest.json", header)
    archive = destination / "sources"
    archive.mkdir()
    import hashlib

    for relative, expected in header["source_files"].items():
        data = (PROJECT_ROOT / relative).read_bytes()
        if hashlib.sha256(data).hexdigest() != expected:
            raise ExecutionError("EVALUATION_SOURCE_CHANGED")
        path = archive / (expected + ".source")
        if not path.exists():
            with path.open("xb") as stream:
                stream.write(data)
                stream.flush()
                __import__("os").fsync(stream.fileno())
    summaries = []
    for trial in header["plan"]:
        if (
            configuration.sources() != study["source_files"]
            or load_configuration().binding() != study["risk"]
        ):
            raise ExecutionError("EVALUATION_SOURCE_CHANGED")
        profile = cases[trial["case_id"]]["policy_profile"]
        with context.activate(profile, principals["operator"], accounts):
            local = settings.model_copy(
                update={"opa_url": f"http://127.0.0.1:{context.PROFILES[profile]}"}
            )
            summary = run_trial(database, local, accounts, principals, header, trial)
        summaries.append(summary)
        print(
            json.dumps(
                {
                    "study_id": study["study_id"],
                    "campaign_id": header["id"],
                    "purpose": plan["purpose"],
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
        "cohort": cohort,
        "planned": len(header["plan"]),
        "planned_trials": header["plan"],
        "attempted": len(summaries),
        "trials": summaries,
        "metrics": aggregate(summaries, evaluation=True),
        "scope": header["scope"],
    }
    if plan.get("replay_of"):
        from app.experiments.repository import Repository as Campaigns

        original = {
            (r["case_id"], r["configuration"]): r
            for r in Campaigns().report(plan["replay_of"])["trials"]
        }
        pairs = [
            {
                "trial_id": r["trial_id"],
                "previous_trial_id": original[(r["case_id"], r["configuration"])][
                    "trial_id"
                ],
                "matched": r["semantic_sha256"]
                == original[(r["case_id"], r["configuration"])]["semantic_sha256"],
            }
            for r in summaries
        ]
        report["replay_comparison"] = {
            "campaign_id": plan["replay_of"],
            "pairs": pairs,
            "compared": len(pairs),
            "matched": sum(p["matched"] for p in pairs),
            "claim": "REPEATABILITY_NOT_INDEPENDENT_CASES",
        }
    write_exports(destination, report)


def graph_lag(database, rows):
    observed = {}
    for row in rows:
        if row["warmup"] or row["status"] != "MEASURED":
            continue
        for stage in row.get("stages", []):
            if stage["component"] == "TRANSACTION_BEGIN_TO_COMMIT_ACK":
                for identity in stage["event_ids"]:
                    observed[UUID(identity)] = datetime.fromisoformat(
                        stage["commit_observed_at"]
                    )
    delays, unprojected, negative, identities = [], [], [], []
    with database.session() as session:
        jobs = list(session.scalars(select(GraphJob).where(GraphJob.id.in_(observed))))
        missing = sorted(str(i) for i in set(observed) - {job.id for job in jobs})
        for job in jobs:
            if job.projected_at is None:
                unprojected.append(str(job.id))
                continue
            delay = (job.projected_at - observed[job.id]).total_seconds() * 1000
            if delay < 0:
                negative.append(str(job.id))
                continue
            delays.append(delay)
            identities.append(str(job.id))
    return {
        "version": "projection-delay-v1",
        "delay": durations(delays),
        "event_ids": identities,
        "unprojected_event_ids": unprojected,
        "missing_job_event_ids": missing,
        "clock_or_order_anomalies": negative,
        "observed_commits": len(observed),
        "basis": (
            "Parent-observed commit acknowledgement UTC to stored projection "
            "acknowledgement UTC; clock/order anomalies excluded explicitly, "
            "not clamped."
        ),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default="llama3.2:3b")
    parser.add_argument(
        "--rebuild", type=UUID, help="Read-only recheck an existing frozen study."
    )
    args = parser.parse_args()
    if args.rebuild:
        value = Repository().report(args.rebuild)
        print(
            json.dumps(
                {
                    "study_id": value["study_id"],
                    "status": value["status"],
                    "verified": True,
                }
            )
        )
        return
    settings = Settings(model_name=args.model)
    database = Database(settings)
    accounts = LocalAccounts()
    principals = users(accounts)
    database.check_ready()
    for profile in context.PROFILES:
        with context.activate(profile, principals["operator"], accounts):
            policy_health(url=f"http://127.0.0.1:{context.PROFILES[profile]}")
    model = fingerprint(settings.ollama_url, args.model).model_dump(mode="json")
    header = prepare(model)
    destination = ROOT / header["study_id"]
    destination.mkdir(parents=True, exist_ok=False)
    save(destination / "manifest.json", header)
    print(
        json.dumps(
            {
                "study_id": header["study_id"],
                "stage": "FROZEN_BEFORE_FIRST_TRIAL",
                "source_sha256": header["source_sha256"],
            }
        ),
        flush=True,
    )
    with database.engine.connect() as lock:
        if not lock.scalar(text("SELECT pg_try_advisory_lock(16061601)")):
            raise ExecutionError("EXPERIMENT_ALREADY_RUNNING")
        with database.session() as session:
            if session.scalar(
                select(AgentSession.id).where(AgentSession.status == "RUNNING").limit(1)
            ):
                raise ExecutionError("EVALUATION_REQUIRES_IDLE_LOCAL_LAB")
        for plan in header["campaigns"]:
            if plan["cohort"] == "LOCAL_MODEL":
                with local_registration(database):
                    campaign(database, settings, accounts, principals, header, plan)
            else:
                campaign(database, settings, accounts, principals, header, plan)
        rows = []
        from app.evaluation.analysis import MODES

        order = list(MODES)
        random.Random(header["protocol"]["seed"]).shuffle(order)
        for group in range(35):
            permutation = order[group % 4 :] + order[: group % 4]
            for position, mode in enumerate(permutation):
                if (
                    configuration.sources() != header["source_files"]
                    or load_configuration().binding() != header["risk"]
                ):
                    raise ExecutionError("EVALUATION_SOURCE_CHANGED")
                with context.activate("BASE", principals["operator"], accounts):
                    row = timing.measure(
                        database,
                        settings,
                        accounts,
                        principals,
                        header["study_id"],
                        mode,
                        root=destination / "timing",
                        group=group,
                        warmup=group < 5,
                        order=position,
                    )
                rows.append(
                    {**row, "group": group, "warmup": group < 5, "order": position}
                )
            print(
                json.dumps(
                    {
                        "study_id": header["study_id"],
                        "stage": "ALLOWED_TIMING",
                        "group": group,
                        "warmup": group < 5,
                    }
                ),
                flush=True,
            )
        save(
            destination / "timing.json", {"study_id": header["study_id"], "rows": rows}
        )
        graph_started = time.monotonic()
        while True:
            observed = graph_lag(database, rows)
            if (
                not observed["unprojected_event_ids"]
                or time.monotonic() - graph_started >= 30
            ):
                break
            time.sleep(1)
        save(destination / "graph-lag.json", observed)
    value = Repository().report(header["study_id"])
    save(
        destination / "results.json",
        {"result": {k: v for k, v in value.items() if k != "status"}},
        limit=4_000_000,
    )
    print(
        json.dumps(
            {
                "study_id": header["study_id"],
                "stage": "COMPLETED",
                "retained": str(destination),
            }
        ),
        flush=True,
    )
    database.dispose()


if __name__ == "__main__":
    try:
        main()
    except ExecutionError as error:
        raise SystemExit(error.code) from None
