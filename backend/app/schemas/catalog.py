"""Read-only catalog contracts; registry metadata is not tool execution."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, JsonValue, model_validator

from app.authorization.static import digest
from app.events.schema import EvidenceV2, EvidenceV3, EvidenceV4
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
    trace_id: str | None = None
    root_span_id: str | None = None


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
    trace_id: str | None = None
    span_id: str | None = None
    invocation_id: UUID | None = None
    action_stage: str | None = None
    evidence: EvidenceV2 | EvidenceV3 | EvidenceV4 | None = None
    risk_assessment_id: UUID | None = None
    record_sha256: str | None = None
    evidence_status: str = "legacy_untraced"

    @model_validator(mode="after")
    def verify_integrity(self):
        if self.schema_version == 1:
            if any(
                value is not None
                for value in (
                    self.evidence,
                    self.trace_id,
                    self.span_id,
                    self.invocation_id,
                    self.action_stage,
                    self.record_sha256,
                    self.risk_assessment_id,
                )
            ):
                raise ValueError(
                    "Legacy evidence cannot acquire invented trace metadata."
                )
            return self
        if (
            self.schema_version not in (2, 3, 4)
            or self.evidence is None
            or self.evidence.schema_version != self.schema_version
        ):
            raise ValueError("Unsupported event evidence version.")
        value = self.evidence
        common = (
            value.event_id == self.event_id
            and value.session_id == self.session_id
            and value.agent_id == self.agent_id
            and value.event_type == self.event_type
            and value.sequence_number == self.sequence_number
            and value.timestamp == self.timestamp
            and value.trace.trace_id == self.trace_id
            and value.trace.span_id == self.span_id
            and value.action.invocation_id == self.invocation_id
            and value.action.stage == self.action_stage
            and (value.risk.assessment_id if value.risk else None)
            == self.risk_assessment_id
        )
        if (
            not common
            or value.payload_sha256 != digest(self.payload)
            or self.record_sha256
            != digest(
                {"evidence": value.model_dump(mode="json"), "payload": self.payload}
            )
        ):
            raise ValueError("Stored event integrity mismatch.")
        self.evidence_status = f"verified_v{self.schema_version}"
        return self


class Page[T](BaseModel):
    items: list[T]
    total: int
    limit: int
    offset: int
