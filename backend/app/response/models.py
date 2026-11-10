"""Typed response decisions, dispatch references and local review commands."""

from typing import Literal
from uuid import UUID

from pydantic import ConfigDict, Field, model_validator

from app.risk.models import Frozen, ToolName

Effect = Literal["ALLOW", "MONITOR", "APPROVAL_REQUIRED", "RESTRICT", "BLOCK"]


class Narrowing(Frozen):
    tool: Literal["query_database"]
    dataset: Literal["customers"]
    fields: tuple[Literal["customer_id", "region"], ...]

    @model_validator(mode="after")
    def exact(self):
        if self.fields != ("customer_id", "region"):
            raise ValueError(
                "Only the reviewed customer-summary transformation exists."
            )
        return self


class ResponseConfiguration(Frozen):
    version: Literal["response-v1"]
    revision: str = Field(min_length=1, max_length=64)
    approval_ttl_seconds: int = Field(ge=1, le=600, strict=True)
    approval_tools: tuple[ToolName, ...] = Field(min_length=1, max_length=7)
    narrowing: Narrowing
    high_revocations: tuple[ToolName, ...] = Field(max_length=7)
    critical_revocations: tuple[ToolName, ...] = Field(min_length=1, max_length=7)

    @model_validator(mode="after")
    def reviewed_operations(self):
        if self.approval_tools != ("query_database",):
            raise ValueError("Only exact customer queries support human review.")
        for tools in (self.high_revocations, self.critical_revocations):
            if len(set(tools)) != len(tools):
                raise ValueError("Duplicate revocations.")
        if not set(self.high_revocations) <= set(self.critical_revocations):
            raise ValueError("Critical restrictions must include high restrictions.")
        return self


class ResponseResult(Frozen):
    version: Literal["response-v1"]
    request_id: UUID
    input_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    data_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    effect: Effect
    reason: str = Field(pattern=r"^[A-Z][A-Z0-9_]{1,79}$")
    executable: bool = Field(strict=True)
    obligations: dict[str, list[str]] = Field(max_length=1)
    revocations: tuple[ToolName, ...] = Field(max_length=7)
    approval_ttl_seconds: int = Field(ge=1, le=600, strict=True)
    reset_allowed: bool = Field(strict=True)


class ResponseReference(Frozen):
    version: Literal["response-v1"] = "response-v1"
    id: UUID
    record_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    effect: Effect
    executable: bool = Field(strict=True)
    effective_action_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    capability_revision: int = Field(ge=0, strict=True)
    approval_id: UUID | None = None


class ReviewCommand(Frozen):
    model_config = ConfigDict(extra="forbid", frozen=True, str_strip_whitespace=True)
    decision: Literal["APPROVED", "DENIED"]
    binding_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    reason: str = Field(min_length=8, max_length=1000)


class ResetCommand(Frozen):
    model_config = ConfigDict(extra="forbid", frozen=True, str_strip_whitespace=True)
    expected_revision: int = Field(ge=0, strict=True)
    reason: str = Field(min_length=8, max_length=1000)


class ResumeCommand(Frozen):
    approval_id: UUID


class AwaitingApproval:
    """No dispatch handle has been issued; the current exact proposal is retained."""

    def __init__(self, identity):
        self.id = identity
