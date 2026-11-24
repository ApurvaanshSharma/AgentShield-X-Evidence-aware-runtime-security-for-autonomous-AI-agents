"""Select public checkout files without walking private/cache directories."""

import hashlib
import json
import os
import re
import stat
import subprocess
from pathlib import Path
from uuid import uuid4

PRIVATE_PARTS = {
    ".git",
    ".local-data",
    ".venv",
    "venv",
    "node_modules",
    ".next",
    "__pycache__",
    ".pytest_cache",
    ".ruff_cache",
    ".secrets",
    "secrets",
    "private",
}
PRIVATE_NAMES = {"accounts.json", "initial-access-keys.json", "credentials.json"}
ROOT_FILES = {".gitignore", ".dockerignore", "ruff.toml"}


class SourceError(ValueError):
    pass


def safe_path(root, relative):
    path = root / relative
    if ".." in Path(relative).parts or not path.is_relative_to(root):
        raise SourceError("Source path escaped the checkout.")
    for item in (root, *reversed(path.relative_to(root).parents), path):
        candidate = item if item.is_absolute() else root / item
        try:
            info = candidate.lstat()
        except FileNotFoundError:
            continue
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
            raise SourceError("Linked source/configuration path refused.")
    return path


def private_name(relative):
    parts = Path(relative).parts
    name = parts[-1].lower()
    return (
        any(part.lower() in PRIVATE_PARTS for part in parts)
        or name in PRIVATE_NAMES
        or (name.startswith(".env") and name != ".env.example")
        or name.endswith((".key", ".pem", ".p12", ".pfx", ".pyc", ".log"))
    )


def build_file(relative):
    return (
        relative in ROOT_FILES
        or relative == "docs/figures/phase-17/study-results.json"
        or relative.startswith(
            (
                "backend/",
                "frontend/",
                "agent/fixtures/",
                "agent/mcp-client/",
                "tools/fixtures/",
                "policies/",
                "attacks/",
                "infra/deployment/",
                ".github/workflows/",
            )
        )
        or (relative.startswith("scripts/") and relative.endswith(".py"))
    )


def known_values(root):
    """Compare active local secrets without printing or copying their values."""
    values = set()
    environment = safe_path(root, ".env")
    if environment.exists():
        for line in environment.read_text(encoding="utf-8").splitlines():
            key, separator, value = line.partition("=")
            if separator and any(
                word in key.upper() for word in ("PASSWORD", "TOKEN", "SECRET")
            ):
                value = value.strip().strip("\"'")
                if len(value) >= 16:
                    values.add(value.encode())
    keys = safe_path(root, ".local-data/auth-v1/initial-access-keys.json")
    if keys.exists():
        values.update(
            value.encode() for value in json.loads(keys.read_text())["keys"].values()
        )
    for folder in ("deployment-v1", "deployment-ci-v1"):
        for name in (
            "postgres_password",
            "database_password",
            "test_database_password",
            "neo4j_password",
        ):
            path = safe_path(root, f".local-data/{folder}/{name}")
            if path.exists():
                values.add(path.read_bytes().strip())
    for name, value in os.environ.items():
        if len(value) >= 16 and any(
            word in name.upper() for word in ("PASSWORD", "TOKEN", "SECRET")
        ):
            values.add(value.encode())
    return {value for value in values if len(value) >= 16}


def public_files(root, *, build=False):
    process = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
        cwd=root,
        capture_output=True,
        check=True,
    )
    private = known_values(root)
    files = {}
    for raw in sorted(set(process.stdout.split(b"\0")) - {b""}):
        relative = raw.decode("utf-8")
        if private_name(relative):
            raise SourceError(
                "A private/generated file is included by Git; stop publication."
            )
        if build and not build_file(relative):
            continue
        path = safe_path(root, relative)
        if not path.exists():
            continue
        if not path.is_file() or path.stat().st_size > 16_000_000:
            raise SourceError("Unexpected or oversized published source file.")
        data = path.read_bytes()
        if any(value in data for value in private):
            raise SourceError(
                "An active private value appears in included source; stop publication."
            )
        for token in re.findall(rb"(?i)Bearer[ \t]+([0-9a-f]{64})", data):
            if len(set(token.lower())) >= 8:
                raise SourceError("A literal bearer credential appears in source.")
        files[relative] = data
    if not files:
        raise SourceError("No public checkout files were selected.")
    return files


def fingerprint(files):
    hashes = {
        name: hashlib.sha256(data).hexdigest() for name, data in sorted(files.items())
    }
    signature = hashlib.sha256(
        json.dumps(hashes, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    return signature, hashes


def snapshot(root, directory):
    files = public_files(root, build=True)
    signature, hashes = fingerprint(files)
    destination = directory / "contexts" / uuid4().hex
    safe_path(root, destination.relative_to(root))
    destination.mkdir(parents=True, mode=0o700)
    for relative, data in files.items():
        path = destination / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        path.chmod(0o644)
    commit = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=root,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    if not re.fullmatch(r"[0-9a-f]{40,64}", commit):
        raise SourceError("Invalid source checkpoint.")
    dirty = bool(
        subprocess.run(
            ["git", "status", "--porcelain"], cwd=root, capture_output=True, check=True
        ).stdout
    )
    receipt = {
        "version": "deployment-source-v1",
        "source_sha256": signature,
        "files": hashes,
        "git_commit": commit,
        "git_dirty": dirty,
        "scope": "Selected current checkout bytes; no host Git history, "
        "credentials, cache or generated evidence.",
    }
    (destination / ".build-source.json").write_text(
        json.dumps(receipt, indent=2) + "\n", encoding="utf-8"
    )
    return destination, signature
