"""Explicit local commands; no direct tool invocation or background auto-retries."""

from uuid import UUID

from fastapi import APIRouter, Request
from fastapi.responses import PlainTextResponse

from app.schemas.execution import CreateSession, EmptyCommand, SessionDetail

router = APIRouter(prefix="/api", tags=["Controlled agent — Phase 4"])


@router.get("/agent-runtime")
def runtime(request: Request):
    return request.app.state.sessions.runtime()


@router.post("/sessions", response_model=SessionDetail, status_code=201)
def create_session(command: CreateSession, request: Request):
    return request.app.state.sessions.create(command)


@router.get("/sessions/{session_id}", response_model=SessionDetail)
def session_detail(session_id: UUID, request: Request):
    return request.app.state.sessions.detail(session_id)


@router.post("/sessions/{session_id}/run", response_model=SessionDetail)
def run_session(session_id: UUID, _command: EmptyCommand, request: Request):
    return request.app.state.sessions.run(session_id)


@router.post("/sessions/{session_id}/cancel", response_model=SessionDetail)
def cancel_session(session_id: UUID, _command: EmptyCommand, request: Request):
    return request.app.state.sessions.cancel(session_id)


@router.post("/sessions/{session_id}/recover", response_model=SessionDetail)
def recover_session(session_id: UUID, _command: EmptyCommand, request: Request):
    return request.app.state.sessions.recover(session_id)


@router.get("/sessions/{session_id}/report", response_class=PlainTextResponse)
def report(session_id: UUID, request: Request, download: bool = False):
    return PlainTextResponse(
        request.app.state.sessions.report(session_id),
        headers={
            "Content-Disposition": (
                f"{'attachment' if download else 'inline'}; "
                f'filename="report-{session_id}.md"'
            ),
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "no-store",
        },
    )
