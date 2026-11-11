"""Authenticated frozen evaluation results; never grants or execution mutation."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request

from app.api.experiments import safe
from app.authentication.local import Principal, authenticated

router = APIRouter(prefix="/api/evaluation", tags=["Research evaluation — Phase 17"])
User = Annotated[Principal, Depends(authenticated)]


@router.get("/studies")
def listing(request: Request, _user: User):
    return safe(request.app.state.evaluation.listing)


@router.get("/studies/{identity}")
def report(identity: UUID, request: Request, _user: User):
    return safe(lambda: request.app.state.evaluation.report(identity))
