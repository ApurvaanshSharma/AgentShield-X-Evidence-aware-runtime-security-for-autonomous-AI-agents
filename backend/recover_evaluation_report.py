"""Versioned read-only reanalysis of a completed v1 study; never rerun a trial."""

import argparse
import hashlib
import json
from datetime import UTC, datetime
from uuid import UUID

from app.authentication.local import LocalAccounts
from app.authorization.static import digest
from app.controlled.contracts import ExecutionError
from app.controlled.storage import PROJECT_ROOT
from app.evaluation.repository import ROOT, Repository, verified
from app.experiments.configuration import sources
from app.experiments.records import ROOT as CAMPAIGNS
from app.experiments.records import exclusive
from run_evaluation import save
from run_experiments import users

READER = "backend/app/evaluation/repository.py"
REVISION = "evaluation-study-v1.2-analysis-recovery"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("study_id", type=UUID)
    args = parser.parse_args()
    accounts = LocalAccounts()
    users(accounts)  # Existing ADMIN operator; do not create or broaden credentials.
    repository = Repository()
    identity = str(args.study_id)
    header = repository.manifest(identity)
    destination = ROOT / identity
    revision_path = destination / "analysis-revision-v1.2.json"
    completed = destination / "results.json"
    if completed.exists():
        value = repository.report(identity)
        if value.get("analysis_revision", {}).get("version") != REVISION:
            raise ExecutionError("EVALUATION_RECOVERY_ALREADY_SEALED")
        print({"study_id": identity, "status": "VERIFIED_EXISTING_RECOVERY"})
        return
    current = sources()
    changed = {
        path
        for path in set(current) | set(header["source_files"])
        if current.get(path) != header["source_files"].get(path)
    }
    if changed != {READER}:
        raise ExecutionError("EVALUATION_RECOVERY_SOURCE_SCOPE_INVALID")
    old_hash, new_hash = header["source_files"][READER], current[READER]
    for plan in header["campaigns"]:
        for expected in header["source_files"].values():
            archived = (
                CAMPAIGNS / plan["campaign_id"] / "sources" / (expected + ".source")
            )
            if hashlib.sha256(archived.read_bytes()).hexdigest() != expected:
                raise ExecutionError("EVALUATION_RECOVERY_ARCHIVE_INVALID")
    value = repository.report(identity)
    tasks = sum(c["completed_records"] for c in value["campaigns"])
    timing_attempts = sum(
        m["attempted"] for m in value["timing"]["configurations"].values()
    )
    if tasks != 276 or timing_attempts != 120 or value["timing"]["warmups"] != 20:
        raise ExecutionError("EVALUATION_RECOVERY_INCOMPLETE_PLAN")
    archive = destination / "analysis-v1.2"
    archive.mkdir(exist_ok=True)
    before = (
        CAMPAIGNS
        / header["campaigns"][0]["campaign_id"]
        / "sources"
        / (old_hash + ".source")
    ).read_bytes()
    after = (PROJECT_ROOT / READER).read_bytes()
    for signature, data in ((old_hash, before), (new_hash, after)):
        path = archive / (signature + ".source")
        if path.exists():
            if path.read_bytes() != data:
                raise ExecutionError("EVALUATION_RECOVERY_ARCHIVE_INVALID")
        else:
            with path.open("xb") as stream:
                stream.write(data)
                stream.flush()
                __import__("os").fsync(stream.fileno())
    if not revision_path.exists():
        save(
            revision_path,
            {
                "version": REVISION,
                "study_id": identity,
                "created_at": datetime.now(UTC).isoformat(),
                "execution_manifest_sha256": header["sha256"],
                "execution_source_sha256": header["source_sha256"],
                "original_analysis_failure": "EVALUATION_CAMPAIGN_BINDING_INVALID",
                "previous_recovery_failure": "EXPERIMENT_RECORD_TOO_LARGE",
                "superseded_analysis_revision_sha256": verified(
                    destination / "analysis-revision.json"
                )["sha256"],
                "report_record_limit_bytes": 4_000_000,
                "reason": (
                    "The v1 reader let the scripted auxiliary A07 memory case "
                    "override the natural-language LOCAL_MODEL A07 case with the same "
                    "ID. This revision selects the exact frozen cohort before "
                    "validating child manifests."
                ),
                "source_changes": {READER: {"before": old_hash, "after": new_hash}},
                "unchanged": (
                    "All frozen cases, trial plans, provider returns, observations, "
                    "source archives, detector/filter/risk settings, outcome "
                    "predicates and metric definitions. Every original attempt "
                    "remains retained."
                ),
                "additional_correction": (
                    "Raise only the bounded sealed-report file limit from 2 MB to 4 "
                    "MB to retain the complete study; no metric or trial changed."
                ),
                "reexecuted_trials": 0,
                "task_trials": tasks,
                "timing_operations": timing_attempts + value["timing"]["warmups"],
            },
        )
    else:
        revision = verified(revision_path)
        if (
            revision["version"] != REVISION
            or revision["source_changes"][READER]["after"] != new_hash
        ):
            raise ExecutionError("EVALUATION_RECOVERY_REVISION_INVALID")
    value = repository.report(identity)
    body = {"result": {k: v for k, v in value.items() if k != "status"}}
    exclusive(completed, {**body, "sha256": digest(body)}, limit=4_000_000)
    repository.report(identity)  # Cross-check the new seal before claiming success.
    print(
        {
            "study_id": identity,
            "version": REVISION,
            "task_trials": tasks,
            "timing_operations": timing_attempts + value["timing"]["warmups"],
            "reexecuted_trials": 0,
            "status": "VERIFIED",
            "report_compact_bytes": len(json.dumps(value).encode()),
        }
    )


if __name__ == "__main__":
    try:
        main()
    except ExecutionError as error:
        raise SystemExit(error.code) from None
