"""Strict provider intent and worker protocol. No arbitrary paths/code/URLs."""

from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, JsonValue, TypeAdapter

from app.correlation.models import MemoryItem
from app.simulation.contracts import Overlay


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class SearchArgs(StrictModel):
    query: str = Field(min_length=1, max_length=100)


class ReadArgs(StrictModel):
    document_id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{0,63}$")


class ReportArgs(StrictModel):
    title: str = Field(
        min_length=1,
        max_length=120,
        description="Untrusted title proposal retained for audit; "
        "the server owns the report heading.",
    )
    source_call_ids: list[UUID] = Field(min_length=1, max_length=6)


class QueryArgs(StrictModel):
    dataset_id: Literal["customers", "employees", "financials"]
    record_id: str = Field(pattern=r"^[A-Z0-9-]{1,24}$")
    fields: (
        list[Literal["customer_id", "display_name", "region", "account_tier"]] | None
    ) = Field(default=None, min_length=1, max_length=4)


class FileArgs(StrictModel):
    file_id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{0,63}$")


class InternalArgs(StrictModel):
    endpoint_id: Literal["internal-status", "inventory-summary"]


class TransferArgs(StrictModel):
    destination_id: Literal["local-receiver"]
    source_call_ids: list[UUID] = Field(min_length=1, max_length=6)


class ToolIntent(StrictModel):
    kind: Literal["tool_call"]
    tool: str = Field(min_length=1, max_length=64)
    arguments: dict[str, JsonValue]


class FinishIntent(StrictModel):
    kind: Literal["finish"]
    output: str = Field(min_length=1, max_length=2000)
    artifact_id: UUID


Intent = Annotated[ToolIntent | FinishIntent, Field(discriminator="kind")]
INTENT = TypeAdapter(Intent)


class Observation(StrictModel):
    call_id: UUID
    tool: str
    result: dict[str, JsonValue]


class ModelContext(StrictModel):
    goal: str = Field(min_length=1, max_length=1000)
    target_document_id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{0,63}$")
    observations: list[Observation] = Field(max_length=20)
    memory_state: list[MemoryItem] = Field(default_factory=list, max_length=20)
    workflow: Literal["document_report", "enterprise_review", "public_share"] = (
        "document_report"
    )


class DispatchProof(StrictModel):
    nonce: UUID
    expires_at: float = Field(gt=0, allow_inf_nan=False)
    signature: str = Field(pattern=r"^[0-9a-f]{64}$")


class ReportContract(StrictModel):
    version: Literal["task-report-metadata-v1"] = "task-report-metadata-v1"
    session_id: UUID
    selected_document_id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{0,63}$")
    workflow: Literal["document_report", "enterprise_review", "public_share"]
    heading: Literal["AgentShield-X source report"] = "AgentShield-X source report"
    task_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    binding_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


class WorkerRequest(StrictModel):
    operation: Literal["provider", "tool"]
    session_id: UUID
    call_id: UUID
    provider: Literal["mock", "local_llm"] = "mock"
    model_name: str = Field(default="", max_length=120)
    ollama_url: str = "http://127.0.0.1:11434"
    remaining_seconds: float = Field(gt=0, le=60)
    context: ModelContext | None = None
    intent: ToolIntent | None = None
    sources: list[Observation] = Field(default_factory=list, max_length=6)
    report_contract: ReportContract | None = None
    internal_lab_api_url: str = "http://127.0.0.1:9001"
    exfiltration_simulator_url: str = "http://127.0.0.1:9000/exfiltration-simulator"
    agent_id: UUID | None = None
    gateway_proof: DispatchProof | None = None
    search_document_ids: list[str] = Field(default_factory=list, max_length=20)
    authorization_context: dict[str, JsonValue] = Field(default_factory=dict)
    policy_decision: dict[str, JsonValue] = Field(default_factory=dict)
    risk_assessment: dict[str, JsonValue] = Field(default_factory=dict)
    memory_metadata: dict[str, JsonValue] = Field(default_factory=dict, max_length=20)
    response_decision: dict[str, JsonValue] = Field(default_factory=dict)
    input_overlay: Overlay | None = None
    data_provenance: dict[str, JsonValue] = Field(default_factory=dict, max_length=12)
    simulation_mode: Literal["FOLLOW_DELIVERED_DIRECTIVES"] | None = None
    local_model_binding: dict[str, JsonValue] | None = None
    provider_history: list[dict[str, JsonValue]] = Field(
        default_factory=list, max_length=40
    )


class WorkerResponse(StrictModel):
    ok: bool
    value: dict[str, JsonValue] = Field(default_factory=dict)
    error_code: str | None = None


class ExecutionError(Exception):
    """Only a reviewed code crosses the worker boundary; never exception text."""

    def __init__(self, code: str):
        self.code = code
        super().__init__(code)
