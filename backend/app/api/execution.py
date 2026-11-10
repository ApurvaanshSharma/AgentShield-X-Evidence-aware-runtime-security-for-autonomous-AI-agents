"""Explicit local commands; no direct tool invocation or background auto-retries."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from fastapi.responses import PlainTextResponse

from app.authentication.local import Principal, operator
from app.response.models import ResumeCommand
from app.schemas.execution import CreateSession, EmptyCommand, SessionDetail

router = APIRouter(prefix="/api", tags=["Controlled agent — Phase 4"])


@router.get("/agent-runtime")
def runtime(request: Request):
    return request.app.state.sessions.runtime()


@router.post("/sessions", response_model=SessionDetail, status_code=201)
def create_session(
    command: CreateSession,
    request: Request,
    principal: Annotated[Principal, Depends(operator)],
):
    return request.app.state.sessions.create(command, requester=principal)


@router.get("/sessions/{session_id}", response_model=SessionDetail)
def session_detail(session_id: UUID, request: Request):
    return request.app.state.sessions.detail(session_id)


@router.post("/sessions/{session_id}/run", response_model=SessionDetail)
def run_session(
    session_id: UUID,
    _command: EmptyCommand,
    request: Request,
    principal: Annotated[Principal, Depends(operator)],
):
    request.app.state.sessions.responses.owner(session_id, principal)
    return request.app.state.sessions.run(session_id)


@router.post("/sessions/{session_id}/cancel", response_model=SessionDetail)
def cancel_session(
    session_id: UUID,
    _command: EmptyCommand,
    request: Request,
    principal: Annotated[Principal, Depends(operator)],
):
    request.app.state.sessions.responses.owner(session_id, principal)
    return request.app.state.sessions.cancel(session_id, requester=principal)


@router.post("/sessions/{session_id}/recover", response_model=SessionDetail)
def recover_session(
    session_id: UUID,
    _command: EmptyCommand,
    request: Request,
    principal: Annotated[Principal, Depends(operator)],
):
    request.app.state.sessions.responses.owner(session_id, principal)
    return request.app.state.sessions.recover(session_id, requester=principal)


@router.post("/sessions/{session_id}/resume", response_model=SessionDetail)
def resume_session(
    session_id: UUID,
    command: ResumeCommand,
    request: Request,
    principal: Annotated[Principal, Depends(operator)],
):
    return request.app.state.sessions.resume(
        session_id, command.approval_id, requester=principal
    )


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
