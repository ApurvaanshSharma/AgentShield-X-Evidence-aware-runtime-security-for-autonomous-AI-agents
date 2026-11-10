"""Typed observed events, explicit missing-field reasons and integrity checks."""

from datetime import timedelta
from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

EVENT_TYPES = {
    "SESSION_CREATED",
    "SESSION_STARTED",
    "SESSION_CANCELLED",
    "SESSION_COMPLETED",
    "SESSION_FAILED",
    "PROVIDER_STEP",
    "GATEWAY_ALLOWED",
    "GATEWAY_REJECTED",
    "TOOL_REQUESTED",
    "TOOL_EXECUTION_STARTED",
    "TOOL_SUCCEEDED",
    "TOOL_FAILED",
}

CONTROL_EVENT_TYPES = {
    "RESPONSE_DECIDED",
    "APPROVAL_REVALIDATED",
    "ACTION_NARROWED",
    "APPROVAL_REQUESTED",
    "APPROVAL_DECIDED",
    "APPROVAL_EXPIRED",
    "APPROVAL_CONSUMED",
    "APPROVAL_CANCELLED",
    "SESSION_PAUSED",
    "SESSION_RESUMED",
    "CAPABILITIES_RESTRICTED",
    "CAPABILITIES_RESET",
    "MONITORING_COMPLETED",
}


class StrictEvidence(BaseModel):
    model_config = ConfigDict(extra="forbid", regex_engine="python-re")


class TraceReference(StrictEvidence):
    trace_id: str = Field(pattern=r"^(?!0{32}$)[0-9a-f]{32}$")
    span_id: str = Field(pattern=r"^(?!0{16}$)[0-9a-f]{16}$")
    parent_span_id: str | None = Field(
        default=None, pattern=r"^(?!0{16}$)[0-9a-f]{16}$"
    )


class Actor(StrictEvidence):
    kind: Literal["AGENT", "SYSTEM", "LOCAL_OPERATOR"]
    id: UUID | None
    component: Literal["runtime", "provider", "gateway", "tool"]


class Action(StrictEvidence):
    stage: Literal["LIFECYCLE", "PLAN", "DECISION", "REQUEST", "START", "OUTCOME"]
    invocation_id: UUID | None
    tool: str | None = Field(default=None, pattern=r"^[a-z_]{1,64}$")
    outcome: Literal[
        "NOT_APPLICABLE",
        "ADMITTED",
        "REQUESTED",
        "DISPATCH_ATTEMPTED",
        "NOT_EXECUTED",
        "SUCCEEDED",
        "UNKNOWN",
        "COMPLETED",
        "FAILED",
        "CANCELLED",
        "CREATED",
        "RUNNING",
    ]


class SourceReference(StrictEvidence):
    event_id: UUID
    invocation_id: UUID
    resource_ids: list[UUID] = Field(max_length=20)
    basis: Literal["OBSERVED_SUCCESSFUL_SOURCE_HANDLE"] = (
        "OBSERVED_SUCCESSFUL_SOURCE_HANDLE"
    )


class DecisionReference(StrictEvidence):
    gateway_decision_id: UUID
    policy_request_id: UUID
    policy_version: Literal["opa-auth-v1"]
    source_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    data_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    effect: Literal["ALLOW", "DENY", "APPROVAL_REQUIRED", "RESTRICT"]
    reason: str = Field(pattern=r"^[A-Z][A-Z0-9_]{1,79}$")


class EvidenceV2(StrictEvidence):
    schema_version: Literal[2] = 2
    event_id: UUID
    session_id: UUID
    agent_id: UUID
    sequence_number: int = Field(ge=1, le=1000, strict=True)
    event_type: str
    timestamp: AwareDatetime
    capture: Literal["OBSERVED_RUNTIME"] = "OBSERVED_RUNTIME"
    trace: TraceReference
    session_trace_binding: Literal["CREATION", "LEGACY_OPERATION_ONLY"]
    actor: Actor
    action: Action
    target_resource_ids: list[UUID] = Field(max_length=20)
    sources: list[SourceReference] = Field(max_length=6)
    caused_by_event_ids: list[UUID] = Field(max_length=6)
    decision: DecisionReference | None
    risk: None = None
    absence_reasons: dict[str, str]
    payload_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    redacted_paths: list[str] = Field(max_length=200)

    @model_validator(mode="after")
    def coherent_observation(self):
        if self.event_type not in (
            EVENT_TYPES
            | ({"RISK_ASSESSED"} if self.schema_version >= 3 else set())
            | (CONTROL_EVENT_TYPES if self.schema_version == 4 else set())
        ) or self.timestamp.utcoffset() != timedelta(0):
            raise ValueError("Events require a known type and UTC time.")
        missing = {"risk"} if self.risk is None else set()
        if self.schema_version == 4 and getattr(self, "response", None) is None:
            missing.add("response")
        if self.decision is None:
            missing.add("decision")
        if not self.sources:
            missing.add("sources")
        if not self.target_resource_ids:
            missing.add("target")
        if self.actor.id is None:
            missing.add("actor")
        if self.action.invocation_id is None:
            missing.add("invocation")
        if set(self.absence_reasons) != missing or any(
            not value or len(value) > 80 for value in self.absence_reasons.values()
        ):
            raise ValueError("Every inapplicable field needs an explicit reason.")
        if self.actor.kind == "AGENT" and self.actor.id != self.agent_id:
            raise ValueError("Actor must match the registered agent.")
        if self.event_type.startswith(("TOOL_", "GATEWAY_")) and (
            self.action.invocation_id is None or self.action.tool is None
        ):
            raise ValueError("Tool lifecycle events require an invocation and tool.")
        if (
            self.event_type == "GATEWAY_REJECTED"
            and self.action.outcome != "NOT_EXECUTED"
        ):
            raise ValueError("A rejected proposal cannot claim completed access.")
        if self.event_type == "TOOL_SUCCEEDED" and self.action.outcome != "SUCCEEDED":
            raise ValueError("Successful access requires a successful outcome.")
        stage = (
            "CONTROL"
            if self.event_type == "RESPONSE_DECIDED"
            else "REVIEW"
            if self.event_type == "APPROVAL_REVALIDATED"
            else "NARROW"
            if self.event_type == "ACTION_NARROWED"
            else "ASSESSMENT"
            if self.event_type == "RISK_ASSESSED"
            else "DECISION"
            if self.event_type.startswith("GATEWAY_")
            else "PLAN"
            if self.event_type == "PROVIDER_STEP"
            else "REQUEST"
            if self.event_type == "TOOL_REQUESTED"
            else "START"
            if self.event_type == "TOOL_EXECUTION_STARTED"
            else "OUTCOME"
            if self.event_type.startswith("TOOL_")
            else "LIFECYCLE"
        )
        if self.action.stage != stage:
            raise ValueError("Event type and lifecycle stage differ.")
        if self.event_type in {
            "GATEWAY_ALLOWED",
            "TOOL_REQUESTED",
            "TOOL_EXECUTION_STARTED",
            "TOOL_SUCCEEDED",
            "TOOL_FAILED",
        } and (self.decision is None or self.decision.effect != "ALLOW"):
            raise ValueError(
                "An admitted lifecycle needs its recorded ALLOW reference."
            )
        if (
            self.actor.kind not in {"AGENT", "APPLICATION_USER"}
            and self.actor.id is not None
        ):
            raise ValueError("Local/system actors have no authenticated person UUID.")
        if self.event_id in self.caused_by_event_ids or len(
            set(self.caused_by_event_ids)
        ) != len(self.caused_by_event_ids):
            raise ValueError("Causal references must be distinct prior events.")
        if any(source.event_id == self.event_id for source in self.sources):
            raise ValueError("A result cannot be its own source.")
        return self


from app.risk.models import RiskReference  # noqa: E402


class ActorV3(Actor):
    component: Literal["runtime", "provider", "gateway", "tool", "risk"]


class ActionV3(StrictEvidence):
    stage: Literal[
        "LIFECYCLE", "PLAN", "ASSESSMENT", "DECISION", "REQUEST", "START", "OUTCOME"
    ]
    invocation_id: UUID | None
    tool: str | None = Field(default=None, pattern=r"^[a-z_]{1,64}$")
    outcome: Literal[
        "ASSESSED",
        "NOT_APPLICABLE",
        "ADMITTED",
        "REQUESTED",
        "DISPATCH_ATTEMPTED",
        "NOT_EXECUTED",
        "SUCCEEDED",
        "UNKNOWN",
        "COMPLETED",
        "FAILED",
        "CANCELLED",
        "CREATED",
        "RUNNING",
    ]


class DecisionReferenceV3(DecisionReference):
    policy_version: Literal["opa-auth-v2"]


class EvidenceV3(EvidenceV2):
    schema_version: Literal[3] = 3
    actor: ActorV3
    action: ActionV3
    decision: DecisionReferenceV3 | None
    risk: RiskReference | None = None

    @model_validator(mode="after")
    def assessment_link(self):
        if (
            self.event_type
            in {
                "GATEWAY_ALLOWED",
                "TOOL_REQUESTED",
                "TOOL_EXECUTION_STARTED",
                "TOOL_SUCCEEDED",
                "TOOL_FAILED",
            }
            and self.risk is None
        ):
            raise ValueError(
                "Current admitted actions require a risk record reference."
            )
        if self.event_type == "RISK_ASSESSED" and (
            self.risk is None
            or self.decision is None
            or self.action.invocation_id is None
            or self.action.tool is None
            or self.action.outcome != "ASSESSED"
        ):
            raise ValueError(
                "An assessment requires recorded risk and policy references."
            )
        return self


from app.response.models import ResponseReference  # noqa: E402


class ActorV4(ActorV3):
    kind: Literal["AGENT", "SYSTEM", "LOCAL_OPERATOR", "APPLICATION_USER"]
    component: Literal["runtime", "provider", "gateway", "tool", "risk", "review"]
    role: Literal["ADMIN", "ANALYST", "VIEWER"] | None = None

    @model_validator(mode="after")
    def authenticated_user(self):
        if self.kind == "APPLICATION_USER":
            if self.id is None or self.role is None:
                raise ValueError(
                    "Application actors require authenticated identity and role."
                )
        elif self.role is not None:
            raise ValueError("Agent/system actors cannot invent an application role.")
        return self


class ActionV4(StrictEvidence):
    stage: Literal[
        "LIFECYCLE",
        "PLAN",
        "ASSESSMENT",
        "DECISION",
        "REQUEST",
        "START",
        "OUTCOME",
        "CONTROL",
        "REVIEW",
        "NARROW",
    ]
    invocation_id: UUID | None
    tool: str | None = Field(default=None, pattern=r"^[a-z_]{1,64}$")
    outcome: Literal[
        "ASSESSED",
        "CONTROLLED",
        "NOT_APPLICABLE",
        "ADMITTED",
        "REQUESTED",
        "DISPATCH_ATTEMPTED",
        "NOT_EXECUTED",
        "SUCCEEDED",
        "UNKNOWN",
        "COMPLETED",
        "FAILED",
        "CANCELLED",
        "CREATED",
        "RUNNING",
        "WAITING_APPROVAL",
    ]


class EvidenceV4(EvidenceV3):
    schema_version: Literal[4] = 4
    actor: ActorV4
    action: ActionV4
    response: ResponseReference | None = None

    @model_validator(mode="after")
    def executable_reference(self):
        if (
            self.action.stage in {"CONTROL", "REVIEW", "NARROW"}
            and self.response is None
        ):
            raise ValueError(
                "A control event requires its immutable response reference."
            )
        if self.event_type in {
            "GATEWAY_ALLOWED",
            "TOOL_REQUESTED",
            "TOOL_EXECUTION_STARTED",
            "TOOL_SUCCEEDED",
            "TOOL_FAILED",
        } and (
            self.response is None
            or not self.response.executable
            or self.response.effect not in {"ALLOW", "MONITOR", "RESTRICT"}
        ):
            raise ValueError("Executable events require an executable current control.")
        return self
