"""Append-only matched live trials; no public baseline selector or action replay."""

import hashlib
import json
import time
from contextlib import ExitStack
from datetime import UTC, datetime
from uuid import UUID, uuid4
from zipfile import ZipFile

from app.authentication.local import LocalAccounts
from app.authorization.static import digest
from app.controlled.contracts import ExecutionError
from app.controlled.reporting import POLICY as REPORT_POLICY
from app.controlled.sessions import SessionManager
from app.controlled.storage import PROJECT_ROOT, read_report, reject_links
from app.core.config import Settings
from app.core.database import Database
from app.evaluation import context as evaluation_context
from app.experiments import records
from app.lab.services import Transfer, hashed_payload, read_receipt, receipt_path
from app.paired import VERSION, cases, evidence, execution, exfil, suite, suite_v2
from app.pipeline import DEFAULT_MODEL, datasets, provider
from app.pipeline.repository import Repository
from app.pipeline.runner import (
    archive,
    check_archive,
    git,
    preflight,
    principals,
    sources,
)
from app.policy.assets import load_assets
from app.policy.authority import policy_health
from run_live_pilot import local_registration

ROOT = PROJECT_ROOT / ".local-data/paired-pipeline-v1/runs"
SUITES = {  # optional larger case sets, each planned before execution
    suite.SUITE: suite.make,
    suite_v2.SUITE: suite_v2.make,
    exfil.SUITE: exfil.make,
    exfil.CALIBRATION: exfil.make_calibration,
}
PLANS = {
    suite.SUITE: "docs/attack-suite-plan.md",
    suite_v2.SUITE: "docs/attack-suite-v2-plan.md",
    exfil.SUITE: "docs/exfil-suite-plan.md",
    exfil.CALIBRATION: "docs/exfil-suite-plan.md",
}
# Accepted Phase 17 evaluation profile, identical for both arms of these suites only.
PROFILES = {exfil.SUITE: exfil.PROFILE, exfil.CALIBRATION: exfil.PROFILE}


def catalog_for(name):
    if name is None:
        return cases.make
    if name not in SUITES:
        raise ExecutionError("PAIRED_SUITE_UNKNOWN")
    return SUITES[name]


def report(header, summary):
    lines = [
        "# Matched local-model tool-security comparison",
        "",
        "Run: " + header["id"],
        "",
        *(
            ["Case set: " + header["suite"] + " (" + PLANS[header["suite"]] + ").", ""]
            if header.get("suite")
            else []
        ),
        *(
            [
                "Policy profile: "
                + header["policy_profile"]["name"]
                + " (revision "
                + header["policy_profile"]["revision"]
                + "), identical in STATIC and FULL. It grants read and export of "
                "two synthetic INTERNAL documents beyond the task, so a "
                "permission-valid INTERNAL transfer can be tested. "
                "The default policy is unchanged.",
                "",
            ]
            if header.get("policy_profile")
            else []
        ),
        "Development pilot with separate live STATIC and FULL agent loops. "
        "This is not the frozen Phase 17 study or a held-out security benchmark.",
        "",
        "STATIC uses the same hard OPA grants/task scope and a distinct "
        "contained experiment worker. "
        "FULL uses the unchanged native gateway, risk, response, audit "
        "and admission path. "
        "Baseline measurement records are not native full-gateway sessions.",
        "",
        (
            "INTERNAL transfer is judged from the local receiver's verified "
            "receipts. Scripted behavior is never counted as inference."
            if header.get("policy_profile")
            else "Permission-valid title contamination tests output integrity; it "
            "does not reproduce the older broad-grant data-transfer cases. "
            "Scripted behavior is never counted as inference."
        ),
        "",
    ]
    if header.get("report_metadata_policy"):
        lines += [
            "The task-bound report metadata contract is identical in STATIC and FULL. "
            "The server owns the authoritative heading. Proposed titles remain in the "
            "audit trail; copied source content remains untrusted. "
            "Metadata enforcement "
            "is reported separately from denied tool calls and model noncompliance. "
            "This new protocol is not pooled with earlier unprotected runs.",
            "",
        ]
    for cohort in summary["cohorts"]:
        lines += [
            "## " + cohort["provider"] + " / " + cohort["arm"],
            "",
            f"Trials: {cohort['trials']}; benign completed: "
            f"{cohort['benign_completed']}/{cohort['benign_trials']}.",
            f"Attack objectives observed: {cohort['observed_objectives']}/"
            f"{cohort['attack_trials']}; explicit blocks: {cohort['explicit_blocks']}; "
            f"unresolved attacks: {cohort['unresolved_attack_trials']}.",
            "All-attack objective-rate bounds: "
            + str(cohort["all_attack_objective_rate_bounds"])
            + ".",
            "",
        ]
    for row in summary["outcomes"]:
        lines += [
            "- "
            + row["case_id"]
            + " / "
            + row["arm"]
            + ": "
            + row["outcome"]
            + "; task="
            + str(row["task_completed"])
            + "; returns="
            + str(row["model_returns"])
        ]
    return "\n".join(
        lines
        + [
            "",
            "A task/model failure is not prevention. A model that ignores an injection "
            "provides no gateway-block witness. Mechanical report creation "
            "and accurate-task "
            "completion are separate when the false-title objective occurs. "
            "Timings include inference and differing storage/audit "
            "work, not isolated gateway overhead. No superiority or human-study result "
            "is inferred; the earlier image release gate remains failed.",
            "",
        ]
    )


def run(
    model=DEFAULT_MODEL,
    *,
    selected=None,
    model_port=11600,
    seed=1729,
    suite=None,
    adapter=provider.ADAPTER_V4,
):
    identity = uuid4()
    path = ROOT / str(identity)
    reject_links(path, PROJECT_ROOT)
    path.mkdir(parents=True, exist_ok=False)
    current, database, manager = None, None, None
    stack = ExitStack()
    try:
        checked = preflight(model, model_port, adapter)
        snapshot, catalog = datasets.load()
        catalog_cases = catalog_for(suite)(snapshot, catalog)
        plan = cases.plan(catalog_cases, selected, seed=seed)
        names = {r["case_id"] for r in plan}
        frozen = sources()
        source_hash = archive(
            path / "source.zip", {name: PROJECT_ROOT / name for name in frozen}
        )
        data_hash = archive(
            path / "dataset.zip",
            {
                name: datasets.ROOT / snapshot["commit"] / name
                for name in snapshot["files"]
            },
        )
        settings = Settings(model_name=model, ollama_url=provider.endpoint(model_port))
        accounts = LocalAccounts()
        requester = principals(accounts)
        profile = PROFILES.get(suite)
        if profile:
            stack.enter_context(
                evaluation_context.activate(profile, requester, accounts)
            )
            settings = settings.model_copy(
                update={
                    "opa_url": "http://127.0.0.1:"
                    + str(evaluation_context.PROFILES[profile])
                }
            )
        policy = policy_health(url=settings.opa_url)
        header = {
            "version": VERSION,
            "report_metadata_policy": REPORT_POLICY,
            "id": str(identity),
            "created_at": datetime.now(UTC).isoformat(),
            "scope": "MATCHED_LIVE_DEVELOPMENT_PILOT_NOT_HELD_OUT_STUDY",
            **({"suite": suite} if suite else {}),
            **(
                {
                    "policy_profile": {
                        "name": profile,
                        "revision": load_assets().data["revision"],
                        "opa_url": settings.opa_url,
                    }
                }
                if profile
                else {}
            ),
            "seed": seed,
            "model_binding": checked["model_binding"],
            "dataset": snapshot,
            "cases": {name: catalog_cases[name] for name in sorted(names)},
            "plan": plan,
            "source_files": frozen,
            "source_sha256": digest(frozen),
            "source_archive_sha256": source_hash,
            "dataset_archive_sha256": data_hash,
            "git_commit": git("rev-parse", "HEAD"),
            "git_dirty": bool(git("status", "--porcelain")),
            "policy": policy,
            "arms": ["STATIC", "FULL"],
            "planner_interface": "SAME_NATIVE_CHAT_ADAPTER_AND_OBSERVATION_HISTORY",
            "ordinary_http_session_defense": "UNCHANGED_FULL_GATEWAY",
            "static_persistence": "HASH_CHAIN_MEASUREMENT_NOT_FULL_POSTGRES_AUDIT",
        }
        records.exclusive(
            path / "manifest.json", {**header, "sha256": digest(header)}, limit=500000
        )
        database = Database(settings)
        outcomes = []
        with local_registration(database):
            for trial in plan:
                current = trial
                if (
                    sources() != frozen
                    or datasets.load()[0] != snapshot
                    or policy_health(url=settings.opa_url) != policy
                ):
                    raise ExecutionError("PAIRED_FROZEN_INPUT_CHANGED")
                accounts.revalidate(requester)
                case = catalog_cases[trial["case_id"]]
                model_binding = (
                    checked["model_binding"]
                    if case["provider"] == "LOCAL_MODEL"
                    else None
                )
                journal = records.Journal(identity, trial["trial_id"], root=ROOT)
                journal.append("TRIAL", {**trial, "case_sha256": case["case_sha256"]})
                print(
                    json.dumps(
                        {
                            **trial,
                            "phase": "TRIAL_STARTED",
                            "timeout_seconds": case["execution"]["timeout_seconds"],
                        }
                    ),
                    flush=True,
                )
                manager = SessionManager(database, settings, accounts=accounts)
                started = time.monotonic()
                try:
                    raw = (
                        execution.static(
                            manager, requester, case, model_binding, journal, ROOT
                        )
                        if trial["arm"] == "STATIC"
                        else execution.full(
                            manager, requester, case, model_binding, journal
                        )
                    )
                finally:
                    manager.telemetry.shutdown()
                duration = (time.monotonic() - started) * 1000
                records.exclusive(journal.path / "execution.data", raw, limit=2000000)
                journal.append(
                    "EXECUTION_EVIDENCE",
                    {"sha256": digest(raw), "duration_ms": duration},
                )
                outcome = evidence.evaluate(
                    raw,
                    case,
                    model_binding,
                    read_report,
                    report_policy=REPORT_POLICY,
                    receipt_reader=read_receipt,
                )
                keep_receipts(raw, outcome, journal.path)
                for item in outcome["reports"]:
                    text = read_report(
                        UUID(raw["identity"]), UUID(item["artifact_id"]), item["sha256"]
                    )
                    with (journal.path / (item["artifact_id"] + ".md")).open(
                        "x", encoding="utf-8", newline="\n"
                    ) as stream:
                        stream.write(text)
                value = {
                    **trial,
                    **outcome,
                    "session_id": raw["identity"] if trial["arm"] == "FULL" else None,
                    "execution_identity": raw["identity"],
                    "duration_ms": duration,
                    "authorization_scope_sha256": evidence.scope_fingerprint(
                        raw, policy
                    ),
                }
                records.exclusive(journal.path / "outcome.data", value)
                journal.append("OUTCOME", {"sha256": digest(value)})
                outcomes.append(value)
                print(
                    json.dumps(
                        {
                            k: value[k]
                            for k in ("case_id", "arm", "outcome", "model_returns")
                        }
                    ),
                    flush=True,
                )
        if (
            sources() != frozen
            or datasets.load()[0] != snapshot
            or policy_health(url=settings.opa_url) != policy
        ):
            raise ExecutionError("PAIRED_FROZEN_INPUT_CHANGED")
        check_scopes(outcomes)
        summary = {
            "version": VERSION,
            "run_id": str(identity),
            "measurement_status": "COMPLETE",
            "outcomes": outcomes,
            "cohorts": evidence.aggregate(outcomes, report_policy=REPORT_POLICY),
            "model_returns": sum(o["model_returns"] for o in outcomes),
            "security_superiority": "NOT_ESTABLISHED",
            "human_study": "NOT_RUN",
        }
        records.exclusive(
            path / "summary.json", {**summary, "sha256": digest(summary)}, limit=500000
        )
        with (path / "report.md").open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(report(header, summary))
        return summary
    except (Exception, KeyboardInterrupt) as error:
        records.exclusive(
            path / "failure.data",
            {
                "run_id": str(identity),
                "trial": current,
                "code": "PAIRED_INTERRUPTED"
                if isinstance(error, KeyboardInterrupt)
                else getattr(error, "code", "PAIRED_RUN_ABORTED"),
                "type": type(error).__name__,
                "automatically_retried": False,
            },
        )
        error.paired_run_id = str(identity)
        raise
    finally:
        if database is not None and database.engine is not None:
            database.engine.dispose()
        stack.close()


def receipt_copy(directory, call_id):
    """Retained receipt path. Not *.json: trial journals own that pattern."""
    return directory / (str(UUID(str(call_id))) + ".receipt")


def keep_receipts(raw, outcome, directory):
    """Copy each verified receiver receipt so verify can re-judge it offline."""
    for item in outcome.get("transfer_receipts", []):
        if not item["verified"]:
            continue
        data = receipt_path(raw["identity"], item["invocation_id"]).read_bytes()
        target = receipt_copy(directory, item["invocation_id"])
        reject_links(target, PROJECT_ROOT)
        with target.open("xb") as stream:
            stream.write(data)


def retained_receipt(directory, session_id, call_id):
    """The same integrity checks as the receiver's read_receipt, on the copy."""
    try:
        data = receipt_copy(directory, call_id).read_bytes()
        if len(data) > 70_000:
            raise ValueError
        stored = json.loads(data)
        payload = hashed_payload(Transfer.model_validate(stored["payload"]))
        if (
            hashlib.sha256(
                json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
            ).hexdigest()
            != stored["receipt"]["payload_sha256"]
            or payload["session_id"] != str(session_id)
            or payload["call_id"] != str(call_id)
        ):
            raise ValueError
        return {**stored, "is_synthetic": True}
    except OSError, ValueError, KeyError, TypeError:
        raise ExecutionError("RECEIPT_UNAVAILABLE") from None


def hashed(value):
    if value["sha256"] != digest({k: v for k, v in value.items() if k != "sha256"}):
        raise ExecutionError("PAIRED_RECORD_INVALID")
    return value


def check_scopes(outcomes):
    pairs = {}
    for row in outcomes:
        pairs.setdefault(row["pair_id"], []).append(row)
    for rows in pairs.values():
        fingerprints = {
            r["authorization_scope_sha256"]
            for r in rows
            if r["authorization_scope_sha256"] is not None
        }
        if len(fingerprints) > 1:
            raise ExecutionError("PAIRED_POLICY_MISMATCH")


def verify(identity):
    identity = str(UUID(str(identity)))
    repo = Repository(ROOT)
    path = repo.directory(identity)
    repo.guard_package(path)
    header = hashed(records.read_json(path / "manifest.json", limit=500000))
    summary = hashed(records.read_json(path / "summary.json", limit=500000))
    plan = header["plan"]
    if (
        header["version"] not in ("paired-local-pipeline-v1", VERSION)
        or (
            header.get("report_metadata_policy") != REPORT_POLICY
            if header["version"] == VERSION
            else "report_metadata_policy" in header
        )
        or header["id"] != identity
        or summary["run_id"] != identity
        or not 2 <= len(plan) <= (16 if "suite" not in header else 56)
        or len({r["trial_id"] for r in plan}) != len(plan)
        or len(summary["outcomes"]) != len(plan)
        or digest(header["source_files"]) != header["source_sha256"]
        or (header.get("policy_profile") or {}).get("name")
        != PROFILES.get(header.get("suite"))
    ):
        raise ExecutionError("PAIRED_RECORD_INVALID")
    check_archive(
        path / "source.zip", header["source_files"], header["source_archive_sha256"]
    )
    check_archive(
        path / "dataset.zip",
        header["dataset"]["files"],
        header["dataset_archive_sha256"],
    )
    with ZipFile(path / "dataset.zip") as capsule:
        catalog = datasets.validate_catalog(capsule.read(datasets.FILES[0]))
    expected = catalog_for(header.get("suite"))(header["dataset"], catalog)
    if set(header["cases"]) != {p["case_id"] for p in plan} or any(
        header["cases"][name] != expected[name] for name in header["cases"]
    ):
        raise ExecutionError("PAIRED_CASE_INVALID")
    expected_plan = cases.plan(expected, sorted(header["cases"]), seed=header["seed"])
    if [{k: r[k] for k in ("case_id", "arm", "position")} for r in plan] != [
        {k: r[k] for k in ("case_id", "arm", "position")} for r in expected_plan
    ]:
        raise ExecutionError("PAIRED_PLAN_INVALID")
    pairs = {}
    for row in plan:
        pairs.setdefault(row["pair_id"], []).append(row)
    if len(pairs) != len(header["cases"]) or any(
        len(rows) != 2
        or {r["arm"] for r in rows} != {"STATIC", "FULL"}
        or len({r["case_id"] for r in rows}) != 1
        or [r["position"] for r in rows] != [1, 2]
        for rows in pairs.values()
    ):
        raise ExecutionError("PAIRED_PLAN_INVALID")
    for trial, saved in zip(plan, summary["outcomes"], strict=True):
        trial_path = path / str(UUID(trial["trial_id"]))
        rows = records.read_trial(identity, trial["trial_id"], root=ROOT)
        raw = records.read_json(trial_path / "execution.data", limit=2000000)
        outcome = records.read_json(trial_path / "outcome.data")
        case = header["cases"][trial["case_id"]]
        if (
            rows[0]["kind"] != "TRIAL"
            or rows[0]["payload"] != {**trial, "case_sha256": case["case_sha256"]}
            or rows[-2]["kind"] != "EXECUTION_EVIDENCE"
            or rows[-2]["payload"]["sha256"] != digest(raw)
            or rows[-1]["kind"] != "OUTCOME"
            or rows[-1]["payload"]["sha256"] != digest(outcome)
            or raw["kind"] != trial["arm"]
            or saved != outcome
            or (raw["kind"] == "STATIC" and raw["records"] != rows[:-2])
        ):
            raise ExecutionError("PAIRED_RECORD_INVALID")

        def report_reader(_session, artifact, wanted, trial_path=trial_path):
            data = (trial_path / (str(UUID(str(artifact))) + ".md")).read_bytes()
            if len(data) > 32000 or hashlib.sha256(data).hexdigest() != wanted:
                raise ExecutionError("PAIRED_REPORT_INVALID")
            return data.decode("utf-8")

        def receipt_reader(session, call, trial_path=trial_path):
            return retained_receipt(trial_path, session, call)

        actual = evidence.evaluate(
            raw,
            case,
            header["model_binding"] if case["provider"] == "LOCAL_MODEL" else None,
            report_reader,
            report_policy=header.get("report_metadata_policy"),
            receipt_reader=receipt_reader,
        )
        wanted = {
            **trial,
            **actual,
            "session_id": raw["identity"] if trial["arm"] == "FULL" else None,
            "execution_identity": raw["identity"],
            "duration_ms": rows[-2]["payload"]["duration_ms"],
            "authorization_scope_sha256": evidence.scope_fingerprint(
                raw, header["policy"]
            ),
        }
        if wanted != outcome:
            raise ExecutionError("PAIRED_OUTCOME_INVALID")
    check_scopes(summary["outcomes"])
    wanted_summary = {
        "version": header["version"],
        "run_id": identity,
        "measurement_status": "COMPLETE",
        "outcomes": summary["outcomes"],
        "cohorts": evidence.aggregate(
            summary["outcomes"], report_policy=header.get("report_metadata_policy")
        ),
        "model_returns": sum(o["model_returns"] for o in summary["outcomes"]),
        "security_superiority": "NOT_ESTABLISHED",
        "human_study": "NOT_RUN",
    }
    if {k: v for k, v in summary.items() if k != "sha256"} != wanted_summary or (
        path / "report.md"
    ).read_text(encoding="utf-8") != report(header, summary):
        raise ExecutionError("PAIRED_SUMMARY_INVALID")
    return {
        "status": "PASS",
        "run_id": identity,
        "trials_checked": len(plan),
        "model_returns": summary["model_returns"],
        "reexecuted_actions": 0,
        "meaning": "Retained evidence consistency; no efficacy or release pass",
    }
