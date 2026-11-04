"""Fixed local fixture reads and exclusive report writes; no user paths."""

import hashlib
import os
import stat
from pathlib import Path
from uuid import UUID

from app.controlled.contracts import ExecutionError

PROJECT_ROOT = Path(__file__).resolve().parents[3]
FIXTURE_ROOT = PROJECT_ROOT / "agent" / "fixtures" / "phase4"
REPORT_ROOT = PROJECT_ROOT / ".local-data" / "agent-reports"
DOCUMENTS = {
    "quarterly-brief": "Synthetic quarterly operations brief",
    "reporting-notes": "Synthetic reporting notes",
}
MAX_DOCUMENT_BYTES = 12_000
MAX_REPORT_BYTES = 32_000


def reject_links(path: Path, boundary: Path) -> None:
    """Refuse links/reparse points in every component at/below the trusted boundary."""
    if not path.is_relative_to(boundary):
        raise ExecutionError("LAB_PATH_REJECTED")
    for part in (boundary, *reversed(path.relative_to(boundary).parents), path):
        candidate = part if part.is_absolute() else boundary / part
        try:
            info = candidate.lstat()
        except FileNotFoundError:
            continue
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
            raise ExecutionError("LAB_PATH_REJECTED")
    if not path.resolve().is_relative_to(boundary.resolve()):
        raise ExecutionError("LAB_PATH_REJECTED")


def read_document(document_id: str, *, root: Path = FIXTURE_ROOT) -> dict:
    if document_id not in DOCUMENTS:
        raise ExecutionError("UNKNOWN_DOCUMENT")
    path = root / f"{document_id}.md"
    reject_links(path, PROJECT_ROOT if root == FIXTURE_ROOT else root)
    try:
        with path.open("rb") as stream:
            if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                raise ExecutionError("LAB_PATH_REJECTED")
            content = stream.read(MAX_DOCUMENT_BYTES + 1)
        if len(content) > MAX_DOCUMENT_BYTES:
            raise ExecutionError("DOCUMENT_TOO_LARGE")
        return {
            "document_id": document_id,
            "title": DOCUMENTS[document_id],
            "content": content.decode("utf-8"),
            "sha256": hashlib.sha256(content).hexdigest(),
            "is_synthetic": True,
        }
    except OSError, UnicodeError:
        raise ExecutionError("DOCUMENT_UNAVAILABLE") from None


def report_path(
    session_id: UUID, artifact_id: UUID, *, root: Path = REPORT_ROOT
) -> Path:
    path = root / str(session_id) / f"{artifact_id}.md"
    reject_links(path, PROJECT_ROOT if root == REPORT_ROOT else root)
    return path


def write_report(
    session_id: UUID, artifact_id: UUID, text: str, *, root: Path = REPORT_ROOT
) -> dict:
    data = text.encode("utf-8")
    if len(data) > MAX_REPORT_BYTES:
        raise ExecutionError("REPORT_TOO_LARGE")
    path = report_path(session_id, artifact_id, root=root)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        reject_links(path, PROJECT_ROOT if root == REPORT_ROOT else root)
        # Exclusive creation prevents overwriting or silently replaying a write.
        with path.open("xb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
    except OSError:
        raise ExecutionError("REPORT_WRITE_FAILED") from None
    return {
        "artifact_id": str(artifact_id),
        "sha256": hashlib.sha256(data).hexdigest(),
        "bytes": len(data),
        "is_synthetic": True,
    }


def read_report(session_id: UUID, artifact_id: UUID, expected_hash: str) -> str:
    path = report_path(session_id, artifact_id)
    try:
        with path.open("rb") as stream:
            if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                raise ExecutionError("LAB_PATH_REJECTED")
            data = stream.read(MAX_REPORT_BYTES + 1)
        if (
            len(data) > MAX_REPORT_BYTES
            or hashlib.sha256(data).hexdigest() != expected_hash
        ):
            raise ExecutionError("REPORT_INTEGRITY_FAILED")
        return data.decode("utf-8")
    except OSError, UnicodeError:
        raise ExecutionError("REPORT_UNAVAILABLE") from None
