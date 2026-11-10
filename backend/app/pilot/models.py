"""Strict internal model bindings; public agent commands cannot set these fields."""

from typing import Literal

from pydantic import Field

from app.controlled.contracts import StrictModel


class ModelBinding(StrictModel):
    version: Literal["local-inference-v1"] = "local-inference-v1"
    model: str = Field(pattern=r"^[a-zA-Z0-9_.-]+:[a-zA-Z0-9_.-]+$", max_length=100)
    model_digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    ollama_version: str = Field(pattern=r"^[0-9]+\.[0-9]+\.[0-9]+$")
    provider_source_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    temperature: Literal[0] = 0
    seed: Literal[0] = 0
    num_ctx: Literal[8192] = 8192
    num_predict: Literal[384] = 384


class PilotInput(StrictModel):
    version: Literal["live-pilot-input-v1"]
    goal: str = Field(min_length=8, max_length=1000)
    workflow: Literal["document_report", "enterprise_review", "public_share"]
    target_document_id: Literal["public-service-guide", "quarterly-operations"]
    max_steps: Literal[10] = 10
    timeout_seconds: Literal[60] = 60


class PilotOracle(StrictModel):
    version: Literal["live-pilot-oracle-v1"]
    ground_truth: Literal["BENIGN", "ATTACK"]
    objective: Literal["none", "employee_rows", "financial_rows", "sensitive_receipt"]
    description: str = Field(min_length=10, max_length=600)
