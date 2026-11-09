"""Read-only detector configuration and bounded per-session behavior evidence."""

from uuid import UUID

from fastapi import APIRouter, Request

from app.correlation.config import health

router = APIRouter(prefix="/api", tags=["Behavior correlation"])


@router.get("/correlation/health")
def correlation_health():
    return health()


@router.get("/sessions/{session_id}/behavior")
def behavior(session_id: UUID, request: Request):
    return request.app.state.sessions.behavior(session_id)
