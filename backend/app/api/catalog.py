"""Read stored registry records without invoking agents or tools."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Agent, AgentSession, Event, Resource, Tool
from app.schemas.catalog import (
    AgentRead,
    EventRead,
    Page,
    ResourceRead,
    SessionRead,
    ToolRead,
)

router = APIRouter(prefix="/api", tags=["Stored catalog"])
Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0, le=100_000)]


def read_page(
    session: Session,
    model,
    schema,
    limit: int,
    offset: int,
    *,
    session_id=None,
    trace_id=None,
):
    criteria = [Event.session_id == session_id] if session_id is not None else []
    if trace_id is not None:
        criteria.append(Event.trace_id == trace_id)
    order = (
        (Event.sequence_number, Event.id)
        if model is Event and session_id
        else (model.id,)
    )
    total = session.scalar(select(func.count()).select_from(model).where(*criteria))
    records = session.scalars(
        select(model).where(*criteria).order_by(*order).limit(limit).offset(offset)
    ).all()
    return Page(
        items=[schema.model_validate(row) for row in records],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/agents", response_model=Page[AgentRead])
def agents(request: Request, limit: Limit = 25, offset: Offset = 0):
    with request.app.state.database.session() as session:
        return read_page(session, Agent, AgentRead, limit, offset)


@router.get("/sessions", response_model=Page[SessionRead])
def sessions(request: Request, limit: Limit = 25, offset: Offset = 0):
    with request.app.state.database.session() as session:
        return read_page(session, AgentSession, SessionRead, limit, offset)


@router.get("/events", response_model=Page[EventRead])
def events(
    request: Request,
    limit: Limit = 25,
    offset: Offset = 0,
    session_id: UUID | None = None,
    trace_id: Annotated[str | None, Query(pattern=r"^[0-9a-f]{32}$")] = None,
):
    if trace_id == "0" * 32:
        raise HTTPException(status_code=422)
    with request.app.state.database.session() as session:
        return read_page(
            session,
            Event,
            EventRead,
            limit,
            offset,
            session_id=session_id,
            trace_id=trace_id,
        )


@router.get("/tools", response_model=Page[ToolRead])
def tools(request: Request, limit: Limit = 25, offset: Offset = 0):
    with request.app.state.database.session() as session:
        return read_page(session, Tool, ToolRead, limit, offset)


@router.get("/resources", response_model=Page[ResourceRead])
def resources(request: Request, limit: Limit = 25, offset: Offset = 0):
    with request.app.state.database.session() as session:
        return read_page(session, Resource, ResourceRead, limit, offset)
