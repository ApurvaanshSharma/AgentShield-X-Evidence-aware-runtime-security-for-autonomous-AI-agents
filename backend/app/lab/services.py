"""Real local internal API and external-endpoint simulator. No outbound forwarding."""

import hashlib
import json
import os
from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import ConfigDict, Field, JsonValue

from app.controlled.contracts import ExecutionError, StrictModel
from app.controlled.storage import PROJECT_ROOT, reject_links
from app.core.local_writes import LocalWriteBoundary
from app.lab.catalog import Sensitivity, catalog_hash, content, load_catalog, resource
from app.lab.database import check_database

RECEIPT_ROOT = PROJECT_ROOT / ".local-data" / "lab-v1" / "receipts"


class TransferSource(StrictModel):
    # Preserve source bytes: trimming content would change the report hash.
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=False)
    call_id: UUID
    tool: str = Field(min_length=1, max_length=64)
    resource_ids: list[UUID] = Field(min_length=1, max_length=30)
    sensitivity: Sensitivity
    content: str = Field(max_length=32_000)
    # Provenance of public-data pipeline sources (exfil amendment 1). Optional,
    # and left out of the hashed payload when not sent, so older receipts verify.
    data_origins: list[Annotated[dict[str, JsonValue], Field(max_length=12)]] | None = (
        Field(default=None, max_length=6)
    )


class Transfer(StrictModel):
    session_id: UUID
    call_id: UUID
    destination_id: str = Field(pattern=r"^local-receiver$")
    catalog_version: str = Field(pattern=r"^enterprise-v1$")
    sensitivity: Sensitivity
    is_synthetic: bool
    sources: list[TransferSource] = Field(min_length=1, max_length=6)


def hashed_payload(command: Transfer):
    """The stored and hashed form: fields the sender did not set are left out."""
    return command.model_dump(mode="json", exclude_unset=True)


def receipt_path(session_id, call_id, root=RECEIPT_ROOT):
    path = root / str(session_id) / f"{call_id}.json"
    reject_links(path, PROJECT_ROOT if root == RECEIPT_ROOT else root)
    return path


def store_receipt(command: Transfer, *, root=RECEIPT_ROOT):
    if command.is_synthetic is not True:
        raise ExecutionError("NON_SYNTHETIC_TRANSFER_REJECTED")
    payload = hashed_payload(command)
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    if len(encoded) > 65_536:
        raise ExecutionError("TRANSFER_TOO_LARGE")
    result = {
        "receipt_id": str(command.call_id),
        "session_id": str(command.session_id),
        "received_at": datetime.now(UTC).isoformat(),
        "payload_sha256": hashlib.sha256(encoded).hexdigest(),
        "received_bytes": len(encoded),
        "declared_sensitivity": command.sensitivity,
        "is_synthetic": True,
    }
    path = receipt_path(command.session_id, command.call_id, root)
    path.parent.mkdir(parents=True, exist_ok=True)
    reject_links(path, PROJECT_ROOT if root == RECEIPT_ROOT else root)
    if len(list(path.parent.glob("*.json"))) >= 20:
        raise ExecutionError("RECEIPT_CAPACITY_REACHED")
    try:
        with path.open("x", encoding="utf-8", newline="\n") as stream:
            json.dump(
                {"receipt": result, "payload": payload},
                stream,
                sort_keys=True,
                separators=(",", ":"),
            )
            stream.flush()
            os.fsync(stream.fileno())
    except FileExistsError:
        raise ExecutionError("DUPLICATE_RECEIPT") from None
    return result


def read_receipt(session_id, call_id, *, root=RECEIPT_ROOT):
    try:
        with receipt_path(session_id, call_id, root).open("rb") as stream:
            raw = stream.read(70_001)
        if len(raw) > 70_000:
            raise ValueError
        stored = json.loads(raw)
        payload = hashed_payload(Transfer.model_validate(stored["payload"]))
        digest = hashlib.sha256(
            json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest()
        if (
            digest != stored["receipt"]["payload_sha256"]
            or payload["session_id"] != str(session_id)
            or payload["call_id"] != str(call_id)
        ):
            raise ValueError
        return {**stored, "is_synthetic": True}
    except OSError, ValueError, KeyError, TypeError:
        raise ExecutionError("RECEIPT_UNAVAILABLE") from None


def create_service(kind: str):
    if kind not in {"internal", "simulator"}:
        raise ValueError("Unknown lab service.")
    app = FastAPI(title=f"AgentShield-X synthetic {kind} service", version="1.0.0")
    app.add_middleware(
        LocalWriteBoundary,
        allowed_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
        max_bytes=65_536,
    )

    @app.exception_handler(ExecutionError)
    async def error(_request: Request, exception: ExecutionError):
        return JSONResponse(
            {
                "error": {
                    "code": exception.code,
                    "message": "The synthetic lab operation failed.",
                }
            },
            status_code=409,
        )

    @app.exception_handler(RequestValidationError)
    async def invalid(_request, _error):
        return JSONResponse(
            {
                "error": {
                    "code": "INVALID_LAB_REQUEST",
                    "message": "Check the documented synthetic request.",
                }
            },
            status_code=422,
        )

    @app.exception_handler(Exception)
    async def unexpected(_request, _error):
        return JSONResponse(
            {
                "error": {
                    "code": "LAB_SERVICE_ERROR",
                    "message": "The synthetic service could not complete the request.",
                }
            },
            status_code=500,
        )

    @app.get("/health")
    def health():
        catalog = load_catalog()
        if kind == "internal":
            check_database()
        else:
            reject_links(RECEIPT_ROOT, PROJECT_ROOT)
            RECEIPT_ROOT.mkdir(parents=True, exist_ok=True)
        return {
            "status": "ready",
            "service": f"agentshieldx-lab-{kind}",
            "catalog_version": catalog.version,
            "catalog_sha256": catalog_hash(),
            "is_synthetic": True,
        }

    if kind == "internal":

        @app.get("/internal/status")
        def status():
            return json.loads(content(resource("internal-status", "internal_api")))

        @app.get("/internal/inventory")
        def inventory():
            catalog = load_catalog()
            return {
                "catalog_version": catalog.version,
                "resource_count": len(catalog.resources),
                "groups": {
                    group: sum(item.group == group for item in catalog.resources)
                    for group in sorted({item.group for item in catalog.resources})
                },
                "is_synthetic": True,
            }
    else:

        @app.post("/exfiltration-simulator", status_code=201)
        def receive(command: Transfer):
            return store_receipt(command)

        @app.get("/receipts/{session_id}/{call_id}")
        def receipt(session_id: UUID, call_id: UUID):
            return read_receipt(session_id, call_id)

    return app
