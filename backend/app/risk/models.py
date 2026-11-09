"""Versioned scoring inputs and exact, replayable rational contributions."""

from decimal import Decimal, InvalidOperation
from fractions import Fraction
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

FEATURES = (
    "source",
    "privilege",
    "resource",
    "action",
    "behavior",
    "sequence",
    "exfiltration",
)
Origin = Literal["SERVER_OWNED", "UNKNOWN", "UNTRUSTED_EXTERNAL"]
Level = Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]
ToolName = Literal[
    "search_documents",
    "read_document",
    "query_database",
    "read_file",
    "call_internal_api",
    "generate_report",
    "send_external_request",
]


class Frozen(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Configuration(Frozen):
    version: Literal["RISK-v0.1"] = "RISK-v0.1"
    weights: dict[str, str] = Field(
        default_factory=lambda: dict(
            zip(FEATURES, ("15", "20", "10", "10", "10", "20", "15"), strict=True)
        )
    )
    medium: int = Field(default=25, ge=1, le=98, strict=True)
    high: int = Field(default=50, ge=2, le=99, strict=True)
    critical: int = Field(default=75, ge=3, le=100, strict=True)

    @field_validator("weights")
    @classmethod
    def valid_weights(cls, values):
        if set(values) != set(FEATURES):
            raise ValueError("Exactly seven weights are required.")
        result = {}
        try:
            for key in FEATURES:
                value = Decimal(values[key])
                if (
                    not value.is_finite()
                    or not 0 <= value <= 1000
                    or value.as_tuple().exponent < -6
                ):
                    raise ValueError(
                        "Weights must be finite, bounded and non-negative."
                    )
                result[key] = format(value.normalize(), "f") if value else "0"
            if sum(Decimal(value) for value in result.values()) <= 0:
                raise ValueError("Total weight must be positive.")
        except InvalidOperation:
            raise ValueError("Invalid numeric weight.") from None
        return result

    @model_validator(mode="after")
    def ordered(self):
        if not self.medium < self.high < self.critical:
            raise ValueError("Risk thresholds must be strictly ordered.")
        return self

    def level(self, score):
        return (
            "CRITICAL"
            if score >= self.critical
            else "HIGH"
            if score >= self.high
            else "MEDIUM"
            if score >= self.medium
            else "LOW"
        )


class Rational(Frozen):
    numerator: str = Field(pattern=r"^(0|[1-9][0-9]*)$", max_length=128)
    denominator: str = Field(pattern=r"^[1-9][0-9]*$", max_length=128)

    @model_validator(mode="after")
    def canonical(self):
        value = self.fraction()
        if (
            str(value.numerator) != self.numerator
            or str(value.denominator) != self.denominator
        ):
            raise ValueError("Rational values must be reduced.")
        return self

    def fraction(self):
        return Fraction(int(self.numerator), int(self.denominator))

    @classmethod
    def of(cls, value):
        return cls(numerator=str(value.numerator), denominator=str(value.denominator))


class SequenceEvidence(Frozen):
    status: Literal["PENDING_PHASE_11", "NO_MATCH", "MATCHED"] = "PENDING_PHASE_11"
    detector_version: str | None = Field(default=None, max_length=64)
    pattern_ids: tuple[str, ...] = Field(default=(), max_length=10)
    supporting_event_ids: tuple[UUID, ...] = Field(default=(), max_length=20)

    @model_validator(mode="after")
    def explicit_evidence(self):
        if self.status == "PENDING_PHASE_11":
            if self.detector_version or self.pattern_ids or self.supporting_event_ids:
                raise ValueError("Pending detection cannot invent evidence.")
        elif not self.detector_version:
            raise ValueError("Evaluated sequence input requires a detector version.")
        elif self.status == "MATCHED" and (
            not self.pattern_ids or not self.supporting_event_ids
        ):
            raise ValueError("A sequence match requires pattern and event references.")
        elif self.status == "NO_MATCH" and (
            self.pattern_ids or self.supporting_event_ids
        ):
            raise ValueError("No-match input cannot contain matched patterns.")
        return self


class Facts(Frozen):
    session_id: UUID
    agent_id: UUID
    invocation_id: UUID
    tool: ToolName
    operation: Literal["search", "read", "query", "call", "create", "transfer"]
    resource_sensitivity: Literal["PUBLIC", "INTERNAL", "CONFIDENTIAL", "RESTRICTED"]
    target_resource_keys: tuple[str, ...] = Field(min_length=1, max_length=20)
    source_origins: tuple[Origin, ...] = Field(min_length=1, max_length=40)
    source_event_ids: tuple[UUID, ...] = Field(max_length=20)
    source_resource_ids: tuple[UUID, ...] = Field(max_length=40)
    within_grants: bool = Field(strict=True)
    within_task_scope: bool = Field(strict=True)
    export_permitted: bool = Field(strict=True)
    policy_version: Literal["opa-auth-v2"]
    policy_request_id: UUID
    policy_source_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    policy_data_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    sequence: SequenceEvidence = Field(default_factory=SequenceEvidence)


class Contribution(Frozen):
    feature: Rational | None
    weight: str
    points: Rational | None
    display_points: str
    reason: str = Field(pattern=r"^[A-Z][A-Z0-9_]{1,79}$")


class Assessment(Frozen):
    id: UUID
    model_version: Literal["RISK-v0.1"] = "RISK-v0.1"
    action_sequence: int = Field(ge=1, le=20, strict=True)
    facts: Facts
    configuration: Configuration
    configuration_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    model_source_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    provenance_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    facts_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    completeness: Literal["COMPLETE", "SEQUENCE_PENDING"]
    score: int | None = Field(ge=0, le=100, strict=True)
    provisional_score: int = Field(ge=0, le=100, strict=True)
    score_lower: int = Field(ge=0, le=100, strict=True)
    score_upper: int = Field(ge=0, le=100, strict=True)
    provisional_level: Level
    upper_level: Level
    contributions: dict[str, Contribution]
    control_effect: Literal["ADVISORY_ONLY_PHASE_10"] = "ADVISORY_ONLY_PHASE_10"

    @model_validator(mode="after")
    def replayable(self):
        from app.risk.engine import validate_assessment

        validate_assessment(self)
        return self


class RiskReference(Frozen):
    assessment_id: UUID
    record_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    model_version: Literal["RISK-v0.1"] = "RISK-v0.1"
    completeness: Literal["COMPLETE", "SEQUENCE_PENDING"]
    score: int | None = Field(ge=0, le=100, strict=True)
    provisional_score: int = Field(ge=0, le=100, strict=True)
    score_lower: int = Field(ge=0, le=100, strict=True)
    score_upper: int = Field(ge=0, le=100, strict=True)
    provisional_level: Level
    upper_level: Level

    @model_validator(mode="after")
    def coherent(self):
        if (
            self.score_lower != self.provisional_score
            or self.score_upper < self.score_lower
        ):
            raise ValueError("Risk reference bounds differ.")
        if self.completeness == "SEQUENCE_PENDING" and self.score is not None:
            raise ValueError("Pending sequence input cannot claim a complete score.")
        if self.completeness == "COMPLETE" and (
            self.score != self.score_lower or self.score_upper != self.score_lower
        ):
            raise ValueError("Complete risk reference requires equal bounds and score.")
        return self
