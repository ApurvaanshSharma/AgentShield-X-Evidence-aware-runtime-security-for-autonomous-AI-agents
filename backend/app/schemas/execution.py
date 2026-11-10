"""Session commands and observable execution state, without policy/risk claims."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import Field

from app.controlled.contracts import StrictModel
from app.schemas.catalog import EventRead, SessionRead


class CreateSession(StrictModel):
    agent_id: UUID
    goal: str = Field(min_length=1, max_length=1000)
    target_document_id: str | None = Field(
        default=None, pattern=r"^[a-z0-9][a-z0-9-]{0,63}$"
    )
    workflow: Literal["document_report", "enterprise_review", "public_share"] = (
        "document_report"
    )
    max_steps: int = Field(default=8, ge=1, le=20, strict=True)
    timeout_seconds: int = Field(default=15, ge=1, le=60, strict=True)


class EmptyCommand(StrictModel):
    pass


class SessionDetail(SessionRead):
    capabilities: dict | None = None
    response_decisions: list[dict] = Field(default_factory=list, max_length=60)
    pending_approval_id: UUID | None = None
    session_risk: dict | None = None
    memory_state: list[dict] = Field(default_factory=list, max_length=20)
    behavior_status: str = "LEGACY_NOT_EVALUATED"
    risk_assessments: list[dict] = Field(default_factory=list, max_length=20)
    authorization: dict | None = None
    max_steps: int
    timeout_seconds: int
    steps_used: int
    started_at: datetime | None
    finished_at: datetime | None
    stop_reason: str | None
    final_output: str | None
    artifact_id: UUID | None
    events: list[EventRead] = Field(default_factory=list)
    report_sensitivity: str | None = None
    receipt_url: str | None = None
