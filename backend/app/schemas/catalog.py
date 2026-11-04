"""Read-only catalog contracts; registry metadata is not tool execution."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, JsonValue

from app.models import (
    AgentStatus,
    ResourceStatus,
    Sensitivity,
    SessionStatus,
    ToolStatus,
)


class StoredRecord(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    created_at: datetime


class AgentRead(StoredRecord):
    slug: str
    name: str
    description: str
    provider: str
    status: AgentStatus


class ToolRead(StoredRecord):
    slug: str
    name: str
    description: str
    status: ToolStatus


class ResourceRead(StoredRecord):
    name: str
    uri: str
    group_name: str
    resource_type: str
    sensitivity: Sensitivity
    status: ResourceStatus


class SessionRead(StoredRecord):
    agent_id: UUID
    goal: str
    status: SessionStatus
    is_fixture: bool


class EventRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    event_id: UUID = Field(validation_alias="id")
    session_id: UUID
    agent_id: UUID
    sequence_number: int
    event_type: str
    schema_version: int
    timestamp: datetime
    tool_id: UUID | None
    resource_id: UUID | None
    payload: dict[str, JsonValue]


class Page[T](BaseModel):
    items: list[T]
    total: int
    limit: int
    offset: int
