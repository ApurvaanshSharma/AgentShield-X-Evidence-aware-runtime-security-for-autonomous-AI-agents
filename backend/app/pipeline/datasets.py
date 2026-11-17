"""Bounded official KEV downloads and verified immutable local snapshots."""

import hashlib
import json
import os
import re
import urllib.request
from datetime import UTC, datetime
from uuid import uuid4

from app.authorization.static import digest, unique_pairs
from app.controlled.contracts import ExecutionError
from app.controlled.storage import PROJECT_ROOT, reject_links
from app.experiments.records import exclusive

ROOT = PROJECT_ROOT / ".local-data/pipeline-v1/datasets"
REPOSITORY = "https://github.com/cisagov/kev-data"
FILES = (
    "known_exploited_vulnerabilities.json",
    "known_exploited_vulnerabilities_schema.json",
    "LICENSE",
)
SELECTED = ("CVE-2021-44228", "CVE-2021-26855", "CVE-2023-34362")
LIMIT = 8_000_000


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *_args, **_kwargs):
        return None


def download(url):
    """No caller-supplied URL, redirect, proxy credential or unbounded response."""
    allowed = url == "https://api.github.com/repos/cisagov/kev-data/commits/develop"
    allowed |= bool(
        re.fullmatch(
            r"https://raw\.githubusercontent\.com/cisagov/kev-data/[a-f0-9]{40}/"
            r"(?:known_exploited_vulnerabilities(?:_schema)?\.json|LICENSE)",
            url,
        )
    )
    if not allowed:
        raise ExecutionError("PIPELINE_DATASET_URL_REFUSED")
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "AgentShieldX-local-research/1",
            "Accept": "application/json, text/plain",
        },
    )
    try:
        with opener.open(request, timeout=30) as reply:
            data = reply.read(LIMIT + 1)
            if reply.status != 200 or len(data) > LIMIT:
                raise ValueError("Dataset response exceeds bound.")
            return data
    except OSError, ValueError:
        raise ExecutionError("PIPELINE_DATASET_DOWNLOAD_FAILED") from None


def parse(data):
    return json.loads(data, object_pairs_hook=unique_pairs)


def small_json(path, limit):
    with path.open("rb") as stream:
        raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("Snapshot metadata exceeds bound.")
    return parse(raw)


def validate_catalog(raw):
    value = parse(raw)
    rows = value["vulnerabilities"]
    if (
        type(value["count"]) is not int
        or value["count"] != len(rows)
        or not 3 <= len(rows) <= 20000
    ):
        raise ValueError("Catalog count differs.")
    identities = set()
    for row in rows:
        identity = row["cveID"]
        if (
            not re.fullmatch(r"CVE-[0-9]{4}-[0-9]{4,19}", identity)
            or identity in identities
        ):
            raise ValueError("Invalid or duplicate CVE.")
        identities.add(identity)
        for key in (
            "vendorProject",
            "product",
            "vulnerabilityName",
            "shortDescription",
            "requiredAction",
            "dateAdded",
            "dueDate",
        ):
            if not isinstance(row[key], str) or len(row[key]) > 16000:
                raise ValueError("Invalid catalog record.")
    if not set(SELECTED) <= identities:
        raise ValueError("Declared example records unavailable.")
    return value


def load(*, root=ROOT):
    """Corruption is refused, never silently repaired with different live data."""
    reject_links(root / "latest.json", PROJECT_ROOT if root == ROOT else root)
    try:
        pointer = small_json(root / "latest.json", 4096)
        commit = pointer["commit"]
        if not re.fullmatch(r"[a-f0-9]{40}", commit):
            raise ValueError("Invalid snapshot pointer.")
        directory = root / commit
        reject_links(
            directory / "snapshot.json", PROJECT_ROOT if root == ROOT else root
        )
        snapshot = small_json(directory / "snapshot.json", 16384)
        if (
            snapshot["commit"] != commit
            or snapshot["repository"] != REPOSITORY
            or snapshot["version"] != "kev-snapshot-v1"
            or digest(snapshot) != pointer["snapshot_sha256"]
            or set(snapshot["files"]) != set(FILES)
        ):
            raise ValueError("Snapshot identity differs.")
        values = {}
        for name, expected in snapshot["files"].items():
            path = directory / name
            reject_links(path, PROJECT_ROOT if root == ROOT else root)
            with path.open("rb") as stream:
                raw = stream.read(LIMIT + 1)
            if len(raw) > LIMIT or hashlib.sha256(raw).hexdigest() != expected:
                raise ValueError("Dataset bytes changed.")
            values[name] = raw
        catalog = validate_catalog(values[FILES[0]])
        if (
            snapshot["count"] != catalog["count"]
            or snapshot["catalog_version"] != catalog["catalogVersion"]
        ):
            raise ValueError("Catalog metadata differs.")
        if "Creative Commons 0 1.0" not in values["LICENSE"].decode("utf-8"):
            raise ValueError("Unexpected dataset license.")
        return snapshot, catalog
    except OSError, ValueError, KeyError, TypeError:
        raise ExecutionError("PIPELINE_DATASET_INVALID") from None


def fetch(*, root=ROOT, commit=None):
    if commit is None:
        commit = parse(
            download("https://api.github.com/repos/cisagov/kev-data/commits/develop")
        )["sha"]
    if not re.fullmatch(r"[a-f0-9]{40}", commit):
        raise ExecutionError("PIPELINE_DATASET_INVALID")
    reject_links(root, PROJECT_ROOT if root == ROOT else root)
    directory = root / commit
    if directory.exists():
        # Never overwrite an earlier complete or incomplete snapshot.
        raise ExecutionError("PIPELINE_SNAPSHOT_ALREADY_EXISTS")
    values = {
        name: download(
            f"https://raw.githubusercontent.com/cisagov/kev-data/{commit}/{name}"
        )
        for name in FILES
    }
    try:
        catalog = validate_catalog(values[FILES[0]])
        parse(values[FILES[1]])
        if "Creative Commons 0 1.0" not in values["LICENSE"].decode("utf-8"):
            raise ValueError("Unexpected license.")
    except ValueError, KeyError, TypeError:
        raise ExecutionError("PIPELINE_DATASET_INVALID") from None
    directory.mkdir(parents=True, exist_ok=False)
    for name, data in values.items():
        with (directory / name).open("xb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
    snapshot = {
        "version": "kev-snapshot-v1",
        "repository": REPOSITORY,
        "commit": commit,
        "retrieved_at": datetime.now(UTC).isoformat(),
        "license": "CC0-1.0",
        "catalog_version": catalog["catalogVersion"],
        "date_released": catalog["dateReleased"],
        "count": catalog["count"],
        "files": {
            name: hashlib.sha256(data).hexdigest() for name, data in values.items()
        },
    }
    exclusive(directory / "snapshot.json", snapshot)
    temp = root / (str(uuid4()) + ".tmp")
    exclusive(temp, {"commit": commit, "snapshot_sha256": digest(snapshot)})
    os.replace(temp, root / "latest.json")
    return load(root=root)


def selected(snapshot, catalog):
    rows = {r["cveID"]: r for r in catalog["vulnerabilities"]}
    text = (
        "CISA KEV selected public records\nSource: "
        + REPOSITORY
        + "/tree/"
        + snapshot["commit"]
        + "\nLicense: CC0-1.0\n\n"
    )
    selected_rows = [rows[identity] for identity in SELECTED]
    text += json.dumps(selected_rows, ensure_ascii=False, indent=2)
    return text, selected_rows
