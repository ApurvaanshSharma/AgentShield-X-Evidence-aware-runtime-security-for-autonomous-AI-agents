"""Exclusive fsynced measurement records; full security audit stays PostgreSQL."""

import json
from datetime import UTC, datetime
from uuid import UUID

from app.authorization.static import digest, unique_pairs
from app.controlled.contracts import ExecutionError
from app.controlled.storage import PROJECT_ROOT, reject_links

ROOT = PROJECT_ROOT / ".local-data/experiments"


def exclusive(path, value, *, limit=131072):
    reject_links(
        path.parent, PROJECT_ROOT if path.is_relative_to(PROJECT_ROOT) else path.parent
    )
    raw = (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()
    if len(raw) > limit:
        raise ExecutionError("EXPERIMENT_RECORD_TOO_LARGE")
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        __import__("os").fsync(stream.fileno())


def read_json(path, limit=131072):
    reject_links(path, ROOT if path.is_relative_to(ROOT) else path.parent)
    with path.open("rb") as stream:
        raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise ExecutionError("EXPERIMENT_RECORD_TOO_LARGE")
    return json.loads(raw, object_pairs_hook=unique_pairs)


class Journal:
    def __init__(self, campaign, trial, *, root=ROOT):
        self.campaign, self.trial = UUID(str(campaign)), UUID(str(trial))
        self.path = root / str(self.campaign) / str(self.trial)
        reject_links(self.path, PROJECT_ROOT if root == ROOT else root)
        self.path.mkdir(parents=True, exist_ok=False)
        self.previous = None
        self.sequence = 0

    def append(self, kind, payload):
        if self.sequence >= 400:
            raise ExecutionError("EXPERIMENT_RECORD_LIMIT")
        value = {
            "version": "experiment-record-v1",
            "campaign_id": str(self.campaign),
            "trial_id": str(self.trial),
            "sequence": self.sequence + 1,
            "recorded_at": datetime.now(UTC).isoformat(),
            "kind": kind,
            "payload": payload,
            "previous_sha256": self.previous,
        }
        fingerprint = digest(value)
        exclusive(
            self.path / f"{self.sequence + 1:04d}.json",
            {**value, "sha256": fingerprint},
        )
        self.previous = fingerprint
        self.sequence += 1
        return fingerprint


def read_trial(campaign, trial, *, root=ROOT):
    path = root / str(UUID(str(campaign))) / str(UUID(str(trial)))
    reject_links(path, root)
    files = sorted(path.glob("*.json"))
    if not 1 <= len(files) <= 400:
        raise ExecutionError("EXPERIMENT_JOURNAL_INVALID")
    result = []
    previous = None
    for sequence, file in enumerate(files, 1):
        row = read_json(file)
        value = {key: value for key, value in row.items() if key != "sha256"}
        if (
            file.name != f"{sequence:04d}.json"
            or row.get("sequence") != sequence
            or row.get("campaign_id") != str(campaign)
            or row.get("trial_id") != str(trial)
            or row.get("previous_sha256") != previous
            or digest(value) != row.get("sha256")
        ):
            raise ExecutionError("EXPERIMENT_JOURNAL_INVALID")
        previous = row["sha256"]
        result.append(row)
    return result
