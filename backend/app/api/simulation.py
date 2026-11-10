"""Allowlisted synthetic scenarios; no upload, free-form intent or defense bypass."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from pydantic import Field

from app.authentication.local import Principal, authenticated, operator
from app.controlled.contracts import StrictModel
from app.schemas.execution import EmptyCommand

router = APIRouter(
    prefix="/api/simulator", tags=["Controlled attack simulator — Phase 14"]
)
User = Annotated[Principal, Depends(authenticated)]
Operator = Annotated[Principal, Depends(operator)]


class CreateRun(StrictModel):
    scenario_id: str = Field(pattern=r"^ASX-(A0[1-7]|B0[1-2])-DEV-001$")


@router.get("/scenarios")
def scenarios(request: Request, principal: User):
    return request.app.state.simulator.available(principal)


@router.get("/runs")
def runs(request: Request, principal: User):
    return request.app.state.simulator.list(principal)


@router.post("/runs", status_code=201)
def create(command: CreateRun, request: Request, principal: Operator):
    return request.app.state.simulator.create(command.scenario_id, principal)


@router.get("/runs/{run_id}")
def detail(run_id: UUID, request: Request, principal: User):
    return request.app.state.simulator.detail(run_id, principal)


@router.post("/runs/{run_id}/run")
def run(run_id: UUID, _command: EmptyCommand, request: Request, principal: Operator):
    return request.app.state.simulator.run(run_id, principal)


@router.post("/runs/{run_id}/finalize")
def finalize(
    run_id: UUID, _command: EmptyCommand, request: Request, principal: Operator
):
    return request.app.state.simulator.finalize(run_id, principal)
