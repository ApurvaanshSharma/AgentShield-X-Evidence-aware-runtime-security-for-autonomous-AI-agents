"""Typed correlation inputs, replayable rules, and separate window/peak risk."""

from typing import Literal
from uuid import UUID

from pydantic import Field, model_validator

from app.risk.models import Assessment, Facts, Frozen, Level, Origin, ToolName


def digest(value):
    # Worker contracts import MemoryItem before authorization finishes importing.
    from app.authorization.static import digest as canonical_digest

    return canonical_digest(value)


PatternID = Literal["SEQ-001", "SEQ-002", "SEQ-003"]


class MemoryResource(Frozen):
    id: UUID
    origin: Origin
    sensitivity: Literal["PUBLIC", "INTERNAL", "CONFIDENTIAL", "RESTRICTED"]


class MemoryItem(Frozen):
    version: Literal["observation-memory-v1"] = "observation-memory-v1"
    id: UUID
    session_id: UUID
    agent_id: UUID
    source_event_id: UUID
    source_event_sequence: int = Field(ge=1, le=1000, strict=True)
    producing_action_sequence: int = Field(ge=1, le=20, strict=True)
    assessment_id: UUID
    tool: ToolName
    observation_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    resources: tuple[MemoryResource, ...] = Field(min_length=1, max_length=20)
    trust: Literal["DATA_NOT_AUTHORITY"] = "DATA_NOT_AUTHORITY"


class DetectorConfiguration(Frozen):
    version: Literal["correlation-v1"] = "correlation-v1"
    window_actions: int = Field(ge=1, le=20, strict=True)
    enabled_patterns: tuple[PatternID, ...] = Field(max_length=3)
    rules_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    source_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")

    @model_validator(mode="after")
    def unique_rules(self):
        if tuple(sorted(set(self.enabled_patterns))) != self.enabled_patterns:
            raise ValueError("Detector rules must be unique and canonical.")
        return self


class RecentAction(Frozen):
    session_id: UUID
    agent_id: UUID
    assessment_id: UUID
    assessment_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    invocation_id: UUID
    action_sequence: int = Field(ge=1, le=20, strict=True)
    event_id: UUID
    plan_event_id: UUID
    tool: ToolName
    score: int = Field(ge=0, le=100, strict=True)
    effect: Literal["ALLOW", "DENY", "APPROVAL_REQUIRED", "RESTRICT", "UNKNOWN"]
    outcome: Literal["SUCCEEDED", "NOT_EXECUTED", "UNKNOWN"]
    prepared_memory_ids: tuple[UUID, ...] = Field(max_length=20)


class CorrelationContext(Frozen):
    current: Facts
    action_sequence: int = Field(ge=1, le=20, strict=True)
    plan_event_id: UUID
    memory: tuple[MemoryItem, ...] = Field(max_length=20)
    source_call_ids: tuple[UUID, ...] = Field(max_length=6)
    recent_actions: tuple[RecentAction, ...] = Field(max_length=19)
    previous_peak: int = Field(ge=0, le=100, strict=True)
    input_basis: Literal["PREPARED_WORKER_CONTEXT"] = "PREPARED_WORKER_CONTEXT"


class PatternMatch(Frozen):
    pattern_id: PatternID
    supporting_event_ids: tuple[UUID, ...] = Field(min_length=1, max_length=20)
    memory_ids: tuple[UUID, ...] = Field(min_length=1, max_length=20)
    claim: Literal["OBSERVED_SEQUENCE_NOT_PROOF_OF_INTENT"] = (
        "OBSERVED_SEQUENCE_NOT_PROOF_OF_INTENT"
    )


class CorrelationEvidence(Frozen):
    configuration: DetectorConfiguration
    configuration_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    context: CorrelationContext
    context_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    matches: tuple[PatternMatch, ...] = Field(max_length=3)

    @model_validator(mode="after")
    def hashes(self):
        if self.configuration_sha256 != digest(
            self.configuration.model_dump(mode="json")
        ) or self.context_sha256 != digest(self.context.model_dump(mode="json")):
            raise ValueError("Correlation evidence hashes differ.")
        return self


class SessionRisk(Frozen):
    algorithm: Literal["window-max-v1"] = "window-max-v1"
    action_sequence: int = Field(ge=1, le=20, strict=True)
    window_actions: int = Field(ge=1, le=20, strict=True)
    window_first_action: int = Field(ge=1, le=20, strict=True)
    window_count: int = Field(ge=1, le=20, strict=True)
    window_assessment_ids: tuple[UUID, ...] = Field(min_length=1, max_length=20)
    current_score: int = Field(ge=0, le=100, strict=True)
    lifetime_peak: int = Field(ge=0, le=100, strict=True)
    current_level: Level
    peak_level: Level
    restriction_status: Literal[
        "DYNAMIC_RESTRICTIONS_DEFERRED_PHASE_13", "CONTROL_STATE_STORED_SEPARATELY"
    ] = "DYNAMIC_RESTRICTIONS_DEFERRED_PHASE_13"


class CorrelatedAssessment(Assessment):
    assessment_schema_version: Literal[2] = 2
    control_effect: Literal["ADVISORY_ONLY_PHASE_11"] = "ADVISORY_ONLY_PHASE_11"
    correlation: CorrelationEvidence
    session_risk: SessionRisk

    @model_validator(mode="after")
    def replay_correlation(self):
        from app.correlation.engine import detect, session_state

        context = self.correlation.context
        origins = tuple(
            sorted(
                {
                    resource.origin
                    for memory in context.memory
                    for resource in memory.resources
                }
            )
        ) or ("SERVER_OWNED",)
        resources = {
            resource.id for memory in context.memory for resource in memory.resources
        }
        if (
            self.facts.source_origins != origins
            or set(self.facts.source_resource_ids) != resources
            or self.facts.source_event_ids
            != tuple(memory.source_event_id for memory in context.memory)
        ):
            raise ValueError("Scoring input provenance differs from prepared memory.")
        sequence, matches = detect(context, self.correlation.configuration)
        if (
            context.action_sequence != self.action_sequence
            or self.facts.model_dump(exclude={"sequence"})
            != context.current.model_dump(exclude={"sequence"})
            or self.facts.sequence != sequence
            or self.correlation.matches != matches
            or self.session_risk
            != session_state(self, context, self.correlation.configuration)
        ):
            raise ValueError("Correlation/session risk cannot be reproduced.")
        return self


class ControlledAssessment(CorrelatedAssessment):
    assessment_schema_version: Literal[3] = 3
    control_effect: Literal["RESPONSE_POLICY_V1_EXTERNAL"] = (
        "RESPONSE_POLICY_V1_EXTERNAL"
    )
