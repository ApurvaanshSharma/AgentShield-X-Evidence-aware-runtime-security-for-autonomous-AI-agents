"""Bounded evidence reads and explicit local projection maintenance commands."""

from uuid import UUID

from fastapi import APIRouter, Query, Request

from app.schemas.execution import EmptyCommand

router = APIRouter(prefix="/api", tags=["Provenance — Phase 12"])


@router.get("/graph/health")
def health(request: Request):
    return request.app.state.provenance.health()


@router.get("/sessions/{session_id}/graph")
def graph(session_id: UUID, request: Request):
    return request.app.state.provenance.graph(session_id)


@router.get("/incidents")
def incidents(
    request: Request,
    session_id: UUID | None = None,
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0, le=100000),
):
    return request.app.state.provenance.incidents.list(
        session_id=session_id, limit=limit, offset=offset
    )


@router.get("/sessions/{session_id}/graph/path")
def path(
    session_id: UUID, source_event_id: UUID, invocation_id: UUID, request: Request
):
    return request.app.state.provenance.path(session_id, source_event_id, invocation_id)


@router.get("/incidents/{incident_id}")
def incident(incident_id: UUID, request: Request):
    return request.app.state.provenance.incidents.detail(incident_id)


@router.post("/graph/project")
def project(_command: EmptyCommand, request: Request):
    return {"projected": request.app.state.provenance.project_once()}


@router.post("/graph/rebuild")
def rebuild(_command: EmptyCommand, request: Request):
    return request.app.state.provenance.rebuild()
