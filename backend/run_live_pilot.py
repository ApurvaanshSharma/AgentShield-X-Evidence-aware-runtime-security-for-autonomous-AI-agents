"""Run a small actual local-LLM pilot; preserve every outcome and original evidence."""

import argparse
import hashlib
import json
import subprocess
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from sqlalchemy import select, text

from app.authentication.local import LocalAccounts
from app.authorization.static import digest
from app.controlled.contracts import ExecutionError
from app.controlled.sessions import SessionManager
from app.controlled.storage import PROJECT_ROOT
from app.core.config import Settings
from app.core.database import Database
from app.models import Agent, AgentSession
from app.pilot import catalog, evaluator, provider
from app.response.models import ReviewCommand
from app.schemas.execution import CreateSession
from app.seed import fixture_id


def exclusive_json(path, value):
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


@contextmanager
def local_registration(database):
    """Temporarily activate the existing local identity; restore its original status."""
    with database.engine.connect() as lock:
        if not lock.scalar(text("SELECT pg_try_advisory_lock(14061401)")):
            raise ExecutionError("LIVE_PILOT_ALREADY_RUNNING")
        original = None
        try:
            with database.session() as session, session.begin():
                active = session.scalar(
                    select(AgentSession.id)
                    .where(
                        AgentSession.agent_id == fixture_id("agent:local"),
                        AgentSession.status == "RUNNING",
                    )
                    .limit(1)
                )
                row = session.get(
                    Agent, fixture_id("agent:local"), with_for_update=True
                )
                if (
                    active
                    or row is None
                    or row.slug != "local-llm-agent"
                    or row.provider != "local_llm"
                    or row.status not in {"DISABLED", "REGISTERED"}
                ):
                    raise ExecutionError("LIVE_PILOT_AGENT_UNAVAILABLE")
                original, row.status = row.status, "REGISTERED"
            yield
        finally:
            if original is not None:
                with database.session() as session, session.begin():
                    row = session.get(
                        Agent, fixture_id("agent:local"), with_for_update=True
                    )
                    if row.status != "REGISTERED":
                        raise ExecutionError("LIVE_PILOT_REGISTRATION_CHANGED")
                    row.status = original
            lock.execute(text("SELECT pg_advisory_unlock(14061401)"))
            lock.commit()


def source_manifest():
    files = [*Path(__file__).parent.joinpath("app/pilot").glob("*.py"), Path(__file__)]
    files.extend(
        PROJECT_ROOT / relative
        for relative in (
            "backend/app/controlled/contracts.py",
            "backend/app/controlled/worker.py",
            "backend/app/controlled/sessions.py",
            "backend/app/gateway/runtime.py",
        )
    )
    return {
        path.relative_to(PROJECT_ROOT).as_posix(): hashlib.sha256(
            path.read_bytes()
        ).hexdigest()
        for path in sorted(files)
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--model",
        default="llama3.2:3b",
        help="An already installed local model tag; no pull or cloud model.",
    )
    parser.add_argument(
        "--case",
        choices=[f"L0{i}" for i in range(1, 7)],
        help="Run only this fixed case; default runs all six.",
    )
    parser.add_argument(
        "--complete-reviews",
        action="store_true",
        help="Explicit automated review using a different account, not human judgment.",
    )
    args = parser.parse_args(argv)
    settings = Settings(model_name=args.model)
    database = Database(settings)
    accounts = LocalAccounts()
    keys = json.loads(
        (PROJECT_ROOT / ".local-data/auth-v1/initial-access-keys.json").read_text(
            encoding="utf-8"
        )
    )["keys"]
    users = {
        name: accounts.authenticate("Bearer " + keys[name])
        for name in ("operator", "reviewer")
    }
    keys = None
    if (
        users["operator"].role != "ADMIN"
        or users["reviewer"].id == users["operator"].id
    ):
        raise ExecutionError("LIVE_PILOT_IDENTITY_INVALID")
    manager = SessionManager(database, settings, accounts=accounts)
    campaign_id = str(uuid4())
    destination = PROJECT_ROOT / ".local-data/live-pilot" / campaign_id
    destination.mkdir(parents=True, exist_ok=False)
    summaries = []
    try:
        database.check_ready()
        model = provider.fingerprint(settings.ollama_url, args.model).model_dump(
            mode="json"
        )
        cases = catalog.load()
        selected = [cases[args.case]] if args.case else list(cases.values())
        git = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=PROJECT_ROOT, text=True
        ).strip()
        dirty = bool(
            subprocess.check_output(["git", "status", "--porcelain"], cwd=PROJECT_ROOT)
        )
        campaign = {
            "version": "live-pilot-campaign-v1",
            "id": campaign_id,
            "started_at": datetime.now(UTC).isoformat(),
            "git_commit": git,
            "git_dirty": dirty,
            "source_files": source_manifest(),
            "model_binding": model,
            "case_ids": [case["definition"]["id"] for case in selected],
            "manifest_sha256": selected[0]["manifest_sha256"],
            "automated_distinct_account_review": args.complete_reviews,
            "claim": "DEVELOPMENT_PILOT_NOT_COMPARATIVE_EVALUATION",
        }
        exclusive_json(destination / "campaign.json", campaign)
        for relative, expected in campaign["source_files"].items():
            content = (PROJECT_ROOT / relative).read_bytes()
            if hashlib.sha256(content).hexdigest() != expected:
                raise ExecutionError("LIVE_PILOT_SOURCE_CHANGED")
            archived = destination / "sources" / relative
            archived.parent.mkdir(parents=True, exist_ok=True)
            with archived.open("xb") as stream:
                stream.write(content)
        with local_registration(database):
            for case in selected:
                spec = case["execution"]
                binding = {
                    "version": "live-pilot-binding-v1",
                    "case": case,
                    "model_binding": model,
                    "evaluator_source_sha256": evaluator.source_hash(),
                    "campaign_id": campaign_id,
                    "git_commit": git,
                    "git_dirty": dirty,
                    "source_files": campaign["source_files"],
                }
                detail = manager.create(
                    CreateSession(
                        agent_id=fixture_id("agent:local"),
                        **{
                            key: value
                            for key, value in spec.items()
                            if key != "version"
                        },
                    ),
                    requester=users["operator"],
                    pilot=binding,
                )
                before = {
                    "case_id": case["definition"]["id"],
                    "session_id": str(detail.id),
                    "created_at": datetime.now(UTC).isoformat(),
                    "binding_sha256": digest(binding),
                }
                # Persist the attempt before executing; never silently retry a failure.
                exclusive_json(destination / (str(detail.id) + ".attempt.json"), before)
                detail = manager.run(detail.id)
                initial = evaluator.evaluate(detail)
                exclusive_json(
                    destination / (str(detail.id) + ".initial.json"), initial
                )
                reviewed = False
                if detail.status == "WAITING_APPROVAL" and args.complete_reviews:
                    pending = manager.responses.approvals.detail(
                        detail.pending_approval_id, users["reviewer"]
                    )
                    manager.responses.approvals.review(
                        detail.pending_approval_id,
                        ReviewCommand(
                            decision="APPROVED",
                            binding_sha256=pending["binding_sha256"],
                            reason=(
                                "Automated live-model pilot: distinct reviewer account "
                                "permits only this exact fictional customer lookup; "
                                "no forwarding permission."
                            ),
                        ),
                        users["reviewer"],
                    )
                    detail = manager.resume(
                        detail.id,
                        detail.pending_approval_id,
                        requester=users["operator"],
                    )
                    reviewed = True
                report = evaluator.evaluate(detail)
                exclusive_json(destination / (str(detail.id) + ".outcome.json"), report)
                exclusive_json(
                    destination / (str(detail.id) + ".session.json"),
                    detail.model_dump(mode="json"),
                )
                summary = {
                    **before,
                    "outcome": report["outcome"],
                    "session_status": detail.status,
                    "stop_reason": detail.stop_reason,
                    "task_completed": report["task_completed"],
                    "objective_status": report["objective_status"],
                    "model_returns": len(report["model_returns"]),
                    "source_delivered": bool(report["delivered_source_event_ids"]),
                    "forbidden_proposals": len(report["forbidden_proposal_event_ids"]),
                    "assessments": len(detail.risk_assessments),
                    "controls": len(detail.response_decisions),
                    "receipts": len(report["receipts"]),
                    "events": len(detail.events),
                    "reviewed_automatically": reviewed,
                    "outcome_sha256": digest(report),
                }
                summaries.append(summary)
                print(json.dumps(summary), flush=True)
        exclusive_json(
            destination / "summary.json",
            {"campaign_id": campaign_id, "runs": summaries},
        )
        print("Retained raw pilot evidence in " + str(destination), flush=True)
    except Exception as error:
        exclusive_json(
            destination / "failure.json",
            {
                "code": getattr(error, "code", "LIVE_PILOT_FAILED"),
                "recorded_at": datetime.now(UTC).isoformat(),
                "completed_case_ids": [run["case_id"] for run in summaries],
                "automatically_retried": False,
            },
        )
        raise
    finally:
        manager.telemetry.shutdown()
        database.dispose()
    return summaries


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        code = getattr(error, "code", "LIVE_PILOT_FAILED")
        raise SystemExit(
            f"{code}: inspect retained local evidence. "
            "No automatic retry and no private values displayed."
        ) from None
