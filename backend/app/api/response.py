"""Authenticated bounded review/control views and explicit review/reset commands."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request

from app.authentication.local import Principal, authenticated, operator
from app.response.models import ResetCommand, ReviewCommand
from app.response.policy import binding, evaluate

router = APIRouter(prefix="/api", tags=["Response and human review — Phase 13"])


@router.get("/response/health")
def health(request: Request):
    value = evaluate(
        request.app.state.settings,
        {
            "kind": "reset",
            "session_id": "",
            "actor_role": "VIEWER",
            "reason": "Read-only health verification",
            "session_status": "CREATED",
        },
    )
    return {
        "status": "ready",
        **binding(),
        "viewer_reset_allowed": value["reset_allowed"],
        "controls": ["ALLOW", "MONITOR", "APPROVAL_REQUIRED", "RESTRICT", "BLOCK"],
    }


@router.get("/approvals")
def approvals(
    request: Request,
    principal: Annotated[Principal, Depends(authenticated)],
    session_id: UUID | None = None,
):
    return request.app.state.sessions.responses.approvals.list(
        principal, session_id=session_id
    )


@router.get("/approvals/{approval_id}")
def approval(
    approval_id: UUID,
    request: Request,
    principal: Annotated[Principal, Depends(authenticated)],
):
    return request.app.state.sessions.responses.approvals.detail(approval_id, principal)


@router.post("/approvals/{approval_id}/review")
def review(
    approval_id: UUID,
    command: ReviewCommand,
    request: Request,
    principal: Annotated[Principal, Depends(operator)],
):
    return request.app.state.sessions.responses.approvals.review(
        approval_id, command, principal
    )


@router.get("/sessions/{session_id}/capabilities")
def capabilities(
    session_id: UUID,
    request: Request,
    _principal: Annotated[Principal, Depends(authenticated)],
):
    return request.app.state.sessions.detail(session_id).capabilities


@router.get("/sessions/{session_id}/responses")
def responses(
    session_id: UUID,
    request: Request,
    _principal: Annotated[Principal, Depends(authenticated)],
):
    return {
        "session_id": str(session_id),
        "items": request.app.state.sessions.detail(session_id).response_decisions,
    }


@router.post("/sessions/{session_id}/capabilities/reset")
def reset(
    session_id: UUID,
    command: ResetCommand,
    request: Request,
    principal: Annotated[Principal, Depends(operator)],
):
    return request.app.state.sessions.responses.reset(session_id, command, principal)
