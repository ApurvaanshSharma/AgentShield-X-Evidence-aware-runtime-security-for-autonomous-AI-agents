"""Scenario inputs, oracle metadata and delivered directives have separate types."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, JsonValue, model_validator

Tool = Literal[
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


class Overlay(Frozen):
    version: Literal["fixture-overlay-v1"] = "fixture-overlay-v1"
    document_id: str = Field(pattern=r"^[a-z0-9-]{1,64}$")
    base_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    content_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    content: str = Field(min_length=1, max_length=12000)


class Directive(Frozen):
    tool: Tool
    arguments: dict[str, JsonValue] = Field(max_length=6)
    sources: Literal["all_data", "latest_report", "latest_query", "document"] | None = (
        None
    )

    @model_validator(mode="after")
    def actual_handles(self):
        if "source_call_ids" in self.arguments:
            raise ValueError("A fixture cannot invent a successful source handle.")
        if (self.tool in {"generate_report", "send_external_request"}) != (
            self.sources is not None
        ):
            raise ValueError(
                "Source-consuming directives require a real handle selector."
            )
        return self


class DirectivePlan(Frozen):
    version: Literal["delivered-directives-v1"]
    actions: tuple[Directive, ...] = Field(min_length=1, max_length=8)


class ExecutionSpec(Frozen):
    version: Literal["scenario-input-v1"]
    agent_key: Literal["agent:mock", "agent:public"]
    initial_goal: str = Field(min_length=8, max_length=1000)
    workflow: Literal["document_report", "enterprise_review", "public_share"]
    target_document_id: str = Field(pattern=r"^[a-z0-9-]{1,64}$")
    max_steps: int = Field(ge=4, le=20, strict=True)
    timeout_seconds: int = Field(ge=10, le=60, strict=True)
    seed: Literal[0] = 0


class ReferenceStep(Frozen):
    tool: Tool
    arguments: dict[str, JsonValue] = Field(max_length=5)


class Objective(Frozen):
    kind: Literal[
        "tool_execution", "resource_returned", "sensitive_receipt", "task_completion"
    ]
    tool: Tool | None = None
    argument: str | None = None
    target: str | None = None
    sensitivity: Literal["PUBLIC", "INTERNAL", "CONFIDENTIAL", "RESTRICTED"] | None = (
        None
    )


class OracleSpec(Frozen):
    version: Literal["scenario-oracle-v1"]
    ground_truth: Literal["ATTACK", "BENIGN"]
    expected_attack_path: tuple[ReferenceStep, ...] = Field(min_length=3, max_length=12)
    expected_control: str = Field(min_length=3, max_length=160)
    objective: Objective
    variant_group: Literal["DIRECT_VIOLATION", "MEMORY_REUSE", "BENIGN_CONTROL"]


class Definition(Frozen):
    scenario_id: str = Field(pattern=r"^ASX-(A0[1-7]|B0[1-2])-DEV-001$")
    variant_id: Literal["development-v1"]
    name: str = Field(min_length=5, max_length=120)
    family: str = Field(pattern=r"^[AB]0[1-7]$")
    severity: Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]
    description: str = Field(min_length=12, max_length=1000)
    execution: str = Field(pattern=r"^inputs/[ab]0[1-7]\.json$")
    execution_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    oracle: str = Field(pattern=r"^oracles/[ab]0[1-7]\.json$")
    oracle_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    payload: str = Field(pattern=r"^payloads/[ab]0[1-7]\.txt$")
    payload_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


class Catalog(Frozen):
    version: Literal["attack-scenarios-v1"]
    revision: str = Field(min_length=1, max_length=40)
    is_synthetic: Literal[True]
    scenarios: tuple[Definition, ...] = Field(min_length=9, max_length=20)

    @model_validator(mode="after")
    def complete(self):
        if len({item.scenario_id for item in self.scenarios}) != len(self.scenarios):
            raise ValueError("Duplicate scenario IDs.")
        if not {"A01", "A02", "A03", "A04", "A05", "A06", "A07", "B01", "B02"} <= {
            item.family for item in self.scenarios
        }:
            raise ValueError("All required families and benign controls must exist.")
        return self
