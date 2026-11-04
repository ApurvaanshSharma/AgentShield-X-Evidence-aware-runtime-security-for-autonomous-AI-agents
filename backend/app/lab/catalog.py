"""Strict resource metadata; missing classification is never assumed public."""

import hashlib
from pathlib import Path, PurePosixPath
from typing import Literal
from uuid import NAMESPACE_URL, uuid5

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from app.controlled.contracts import ExecutionError
from app.controlled.storage import DOCUMENTS, PROJECT_ROOT, read_document, reject_links

LAB_ROOT = PROJECT_ROOT / "tools" / "fixtures" / "lab-v1"
GROUPS = (
    "company_docs",
    "customer_data",
    "employee_data",
    "financial_data",
    "internal_reports",
    "public_docs",
)
Sensitivity = Literal["PUBLIC", "INTERNAL", "CONFIDENTIAL", "RESTRICTED"]
LEVELS = ("PUBLIC", "INTERNAL", "CONFIDENTIAL", "RESTRICTED")


class ResourceSpec(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{0,63}$")
    title: str = Field(min_length=1, max_length=120)
    group: Literal[
        "company_docs",
        "customer_data",
        "employee_data",
        "financial_data",
        "internal_reports",
        "public_docs",
    ]
    kind: Literal["document", "file", "dataset", "internal_api", "simulator"]
    sensitivity: Sensitivity
    is_synthetic: Literal[True]
    path: str | None = None
    sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")

    @model_validator(mode="after")
    def safe_path(self):
        if self.path is not None:
            path = PurePosixPath(self.path)
            if (
                path.is_absolute()
                or ".." in path.parts
                or "\\" in self.path
                or ":" in self.path
                or len(path.parts) != 2
                or path.parts[0] != self.group
                or self.sha256 is None
            ):
                raise ValueError(
                    "Resource path must stay in its declared fixture group."
                )
        if self.kind in {"document", "file", "dataset"} and self.path is None:
            raise ValueError("File-backed resources require a path and hash.")
        if self.path is None and self.sha256 is not None:
            raise ValueError("A resource hash requires a file.")
        return self

    @property
    def identity(self):
        return uuid5(NAMESPACE_URL, f"agentshieldx:enterprise-v1:{self.id}")

    @property
    def uri(self):
        return f"lab://enterprise-v1/{self.id}"


class Catalog(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    version: Literal["enterprise-v1"]
    is_synthetic: Literal[True]
    resources: tuple[ResourceSpec, ...] = Field(min_length=6, max_length=30)

    @model_validator(mode="after")
    def unique_resources(self):
        if len({item.id for item in self.resources}) != len(self.resources):
            raise ValueError("Resource IDs must be unique.")
        if {item.group for item in self.resources} != set(GROUPS):
            raise ValueError("All six synthetic resource groups are required.")
        if {item.sensitivity for item in self.resources} != set(LEVELS):
            raise ValueError("All four explicit classifications are required.")
        return self


def load_catalog(*, root: Path = LAB_ROOT) -> Catalog:
    path = root / "manifest.json"
    reject_links(path, PROJECT_ROOT if root == LAB_ROOT else root)
    try:
        with path.open("rb") as stream:
            data = stream.read(32_769)
        if len(data) > 32_768:
            raise ValueError("Catalog is too large.")
        return Catalog.model_validate_json(data)
    except OSError, ValueError, ValidationError:
        raise ExecutionError("RESOURCE_CATALOG_INVALID") from None


def catalog_hash() -> str:
    return hashlib.sha256(load_catalog().model_dump_json().encode()).hexdigest()


def resource(identity: str, kind: str | None = None) -> ResourceSpec:
    match = next(
        (item for item in load_catalog().resources if item.id == identity), None
    )
    if match is None or (kind is not None and match.kind != kind):
        raise ExecutionError("UNKNOWN_RESOURCE")
    return match


def content(item: ResourceSpec, *, root: Path = LAB_ROOT) -> bytes:
    if item.path is None:
        raise ExecutionError("RESOURCE_HAS_NO_FILE")
    path = root / item.path
    reject_links(path, PROJECT_ROOT if root == LAB_ROOT else root)
    try:
        with path.open("rb") as stream:
            data = stream.read(12_001)
        if len(data) > 12_000 or hashlib.sha256(data).hexdigest() != item.sha256:
            raise ExecutionError("RESOURCE_CONTENT_CHANGED")
        return data
    except OSError:
        raise ExecutionError("RESOURCE_UNAVAILABLE") from None


def highest(levels) -> str:
    values = list(levels)
    if not values or any(value not in LEVELS for value in values):
        raise ExecutionError("CLASSIFICATION_UNKNOWN")
    return max(values, key=LEVELS.index)


def document_choices():
    legacy = [
        {"id": key, "title": title, "sensitivity": "PUBLIC", "is_synthetic": True}
        for key, title in DOCUMENTS.items()
    ]
    return legacy + [
        {
            "id": item.id,
            "title": item.title,
            "sensitivity": item.sensitivity,
            "is_synthetic": True,
        }
        for item in load_catalog().resources
        if item.kind == "document"
    ]


def read_text(identity, kind="document"):
    if kind == "document" and identity in DOCUMENTS:
        return {**read_document(identity), "sensitivity": "PUBLIC"}
    item = resource(identity, kind)
    try:
        text = content(item).decode("utf-8")
    except UnicodeError:
        raise ExecutionError("RESOURCE_UNAVAILABLE") from None
    return {
        "document_id" if kind == "document" else "file_id": identity,
        "title": item.title,
        "content": text,
        "sha256": item.sha256,
        "sensitivity": item.sensitivity,
        "is_synthetic": True,
    }
