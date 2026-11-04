"""Registered lab inventory, real service readiness, and recorded receipts."""

from uuid import UUID

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from app.controlled.contracts import ExecutionError
from app.controlled.sessions import SessionError
from app.lab.bindings import definitions, verify_rows
from app.lab.catalog import catalog_hash, load_catalog
from app.lab.database import check_database
from app.lab.network import exchange, service_health
from app.models import Resource

router = APIRouter(prefix="/api/lab", tags=["Synthetic resource lab — Phase 5"])


@router.get("/resources")
def inventory(request: Request):
    catalog = load_catalog()
    with request.app.state.database.session() as session:
        verify_rows(session, definitions(), require_available=False)
        items = []
        for item in catalog.resources:
            row = session.get(Resource, item.identity)
            items.append(
                {
                    "id": item.id,
                    "resource_id": str(row.id),
                    "name": row.name,
                    "group": row.group_name,
                    "kind": row.resource_type,
                    "sensitivity": row.sensitivity,
                    "status": row.status,
                    "is_synthetic": True,
                }
            )
    return {
        "catalog_version": catalog.version,
        "catalog_sha256": catalog_hash(),
        "items": items,
        "total": len(items),
        "is_synthetic": True,
    }


@router.get("/health")
def health(request: Request):
    config = request.app.state.settings
    services = service_health(
        config.internal_lab_api_url, config.exfiltration_simulator_url
    )
    try:
        services["synthetic_database"] = check_database()
    except ExecutionError as error:
        services["synthetic_database"] = {
            "status": "unavailable",
            "error_code": error.code,
        }
    ready = all(value["status"] == "ready" for value in services.values())
    return JSONResponse(
        {
            "status": "ready" if ready else "unavailable",
            "services": services,
            "is_synthetic": True,
        },
        status_code=200 if ready else 503,
    )


@router.get("/receipts/{session_id}/{call_id}")
def receipt(session_id: UUID, call_id: UUID, request: Request):
    detail = request.app.state.sessions.detail(session_id)
    recorded = next(
        (
            event
            for event in detail.events
            if event.event_type == "TOOL_SUCCEEDED"
            and event.payload.get("tool") == "send_external_request"
            and event.payload["result"].get("receipt_id") == str(call_id)
        ),
        None,
    )
    if recorded is None:
        raise SessionError("RECEIPT_NOT_RECORDED", 404)
    value = exchange(
        "simulator",
        request.app.state.settings.exfiltration_simulator_url,
        f"/receipts/{session_id}/{call_id}",
    )
    if (
        value["receipt"]["payload_sha256"]
        != recorded.payload["result"]["payload_sha256"]
    ):
        raise ExecutionError("RECEIPT_INTEGRITY_FAILED")
    return value
