"""Read-only, bounded access to reproducible action risk evidence."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, Request

from app.risk.service import health

router = APIRouter(prefix="/api", tags=["Action risk"])


@router.get("/risk/health")
def risk_health():
    return health()


@router.get("/risk-assessments")
def assessments(
    request: Request,
    session_id: UUID,
    limit: Annotated[int, Query(ge=1, le=20)] = 20,
    offset: Annotated[int, Query(ge=0, le=20)] = 0,
):
    rows = request.app.state.sessions.detail(session_id).risk_assessments
    return {"items": rows[offset : offset + limit], "limit": limit, "offset": offset}
