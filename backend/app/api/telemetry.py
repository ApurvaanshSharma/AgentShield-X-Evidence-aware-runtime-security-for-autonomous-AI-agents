"""Bounded local diagnostic views; event APIs remain the authoritative audit."""

import json
from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, Request
from fastapi.responses import JSONResponse

from app.controlled.storage import PROJECT_ROOT, reject_links
from app.schemas.execution import EmptyCommand
from app.telemetry.runtime import MAX_BYTES, TRACE_ROOT, SpanRecord

router = APIRouter(prefix="/api/telemetry", tags=["Diagnostic telemetry"])
TraceID = Annotated[str, Path(pattern=r"^[0-9a-f]{32}$")]


@router.get("/health")
def telemetry_health(request: Request):
    # Exporter degradation is explicit, not application/security unreadiness.
    return request.app.state.sessions.telemetry.health()


@router.post("/flush")
def flush(_command: EmptyCommand, request: Request):
    telemetry = request.app.state.sessions.telemetry
    complete = telemetry.processor.force_flush() if telemetry.processor else True
    return {**telemetry.health(), "flush_complete": complete}


@router.get("/traces/{trace_id}")
def spans(trace_id: TraceID, request: Request):
    if trace_id == "0" * 32:
        raise HTTPException(status_code=422)
    root = getattr(request.app.state.sessions.telemetry.exporter, "root", TRACE_ROOT)
    path = root / "spans.jsonl"
    try:
        reject_links(path, PROJECT_ROOT if root == TRACE_ROOT else root)
        with path.open("rb") as stream:
            raw = stream.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise ValueError("Oversized trace storage.")
        rows = [
            SpanRecord.model_validate(json.loads(line)).model_dump()
            for line in raw.splitlines()
        ]
        # Parent-generated diagnostics contain only allowlisted metadata.
        matching = [row for row in rows if row["trace_id"] == trace_id]
        if len(matching) > 250:
            raise ValueError("Unexpected trace length.")
    except FileNotFoundError:
        matching = []
    except OSError, ValueError, KeyError, TypeError:
        return JSONResponse(
            {
                "status": "unavailable",
                "error_code": "TELEMETRY_READ_FAILED",
                "authoritative": False,
            },
            status_code=503,
        )
    return {
        "trace_id": trace_id,
        "spans": matching,
        "total": len(matching),
        "authoritative": False,
        "absence_reason": "NO_EXPORTED_SPANS_YET_OR_EXPORT_LOSS"
        if not matching
        else None,
    }
