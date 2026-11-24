"""Authenticated callers read bounded verified local experiment evidence only."""

import os
from pathlib import Path
from uuid import UUID

from app.authorization.static import digest
from app.controlled.contracts import ExecutionError
from app.experiments.metrics import aggregate
from app.experiments.records import ROOT, read_json, read_trial


class Repository:
    def __init__(self, root=ROOT):
        self.root = Path(root)
        self._index_cache = {}

    def manifest(self, identity):
        value = read_json(self.root / str(UUID(str(identity))) / "manifest.json")
        if (
            value.get("id") != str(identity)
            or value.get("version") != "experiment-campaign-v1"
            or value.get("sha256")
            != digest({k: v for k, v in value.items() if k != "sha256"})
        ):
            raise ExecutionError("EXPERIMENT_MANIFEST_INVALID")
        if not 1 <= len(value["plan"]) <= 108 or len(
            {v["trial_id"] for v in value["plan"]}
        ) != len(value["plan"]):
            raise ExecutionError("EXPERIMENT_PLAN_INVALID")
        return value

    def report(self, identity):
        header = self.manifest(identity)
        summaries = []
        unfinished = []
        heads = {}
        for trial in header["plan"]:
            path = self.root / str(identity) / trial["trial_id"]
            if not path.exists():
                continue
            raw = read_trial(identity, trial["trial_id"], root=self.root)
            heads[trial["trial_id"]] = raw[-1]["sha256"]
            if raw[0]["kind"] != "TRIAL_START" or any(
                raw[0]["payload"].get(k) != v for k, v in trial.items()
            ):
                raise ExecutionError("EXPERIMENT_TRIAL_BINDING_INVALID")
            if raw[-1]["kind"] != "OUTCOME":
                unfinished.append(trial["trial_id"])
                continue
            summary = raw[-1]["payload"]
            if any(summary.get(k) != v for k, v in trial.items()):
                raise ExecutionError("EXPERIMENT_TRIAL_BINDING_INVALID")
            for row in raw:
                if row["kind"] == "FULL_EVIDENCE":
                    full = read_json(path / "full-session.data", limit=2_000_000)
                    if (
                        digest(full) != row["payload"]["sha256"]
                        or full["id"] != summary["session_id"]
                    ):
                        raise ExecutionError("EXPERIMENT_FULL_SNAPSHOT_INVALID")
            summaries.append(summary)
        report = {
            "version": "experiment-report-v1",
            "campaign_id": str(identity),
            "cohort": header["cohort"],
            "planned": len(header["plan"]),
            "planned_trials": header["plan"],
            "attempted": len(heads),
            "completed_records": len(summaries),
            "unfinished": unfinished,
            "trials": summaries,
            "metrics": aggregate(summaries, evaluation=bool(header.get("study_id"))),
            "scope": header["scope"],
            "chain_heads": heads,
            "manifest_sha256": header["sha256"],
            "created_at": header["created_at"],
            "replay_of": header.get("replay_of"),
            "source_sha256": header["source_sha256"],
            **({"study_id": header["study_id"]} if header.get("study_id") else {}),
            "limits": (
                (
                    "Frozen lab evaluation campaign. "
                    if header.get("study_id")
                    else "Development correctness campaign. "
                )
                + "Missing/pending/operational failures remain "
                "explicit; no hypothesis verdict."
            ),
        }
        completed = self.root / str(identity) / "results.json"
        if completed.exists():
            stored = read_json(completed, limit=2_000_000)
            if (
                stored.get("sha256")
                != digest({k: v for k, v in stored.items() if k != "sha256"})
                or stored.get("trials") != summaries
            ):
                raise ExecutionError("EXPERIMENT_EXPORT_BINDING_INVALID")
            report["replay_comparison"] = stored.get("replay_comparison")
        return report

    def listing(self):
        if not self.root.exists():
            return {"version": "experiment-index-v1", "items": [], "limit": 20}
        paths = []
        for path in self.root.iterdir():
            if len(paths) >= 1000:
                raise ExecutionError("EXPERIMENT_INDEX_LIMIT")
            try:
                UUID(path.name)
            except ValueError:
                continue
            if path.is_dir():
                paths.append(path)
        items = []
        for path in sorted(paths, key=lambda p: p.stat().st_mtime, reverse=True)[:20]:
            items.append(self._listed(path))
        return {"version": "experiment-index-v1", "items": items, "limit": 20}

    def _listed(self, path):
        """One index row. A campaign is fully re-verified whenever any of its
        files is added, removed or changes size or modification time; otherwise
        the row verified last time is reused. Opening or exporting a campaign
        (report) always verifies it in full."""
        try:
            fingerprint = fingerprint_files(path)
        except OSError:
            fingerprint = None
        cached = self._index_cache.get(path.name)
        if fingerprint is not None and cached and cached[0] == fingerprint:
            return dict(cached[1])
        try:
            report = self.report(path.name)
            row = {key: report[key] for key in INDEX_KEYS}
        except ExecutionError, OSError, ValueError, KeyError, TypeError:
            row = {
                "campaign_id": path.name,
                "integrity": "UNVERIFIED",
                "status": "Inspect local campaign records; data cannot be verified.",
            }
        if fingerprint is not None:
            self._index_cache[path.name] = (fingerprint, row)
        return dict(row)


INDEX_KEYS = (
    "campaign_id",
    "cohort",
    "planned",
    "attempted",
    "completed_records",
    "unfinished",
    "created_at",
    "scope",
    "source_sha256",
)


def fingerprint_files(directory):
    """Names, sizes and modification times of every file under directory."""
    rows = []
    for current, _folders, files in os.walk(directory):
        for name in files:
            full = os.path.join(current, name)
            status = os.stat(full)
            rows.append(
                (
                    os.path.relpath(full, directory),
                    status.st_size,
                    status.st_mtime_ns,
                )
            )
    return tuple(sorted(rows))
