"""Health describes this process, not unimplemented security services."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: Literal["ok"]
    service: Literal["agentshieldx-api"]
    version: str
    environment: Literal["development"]
    checked_at: datetime


class ApiInfoResponse(BaseModel):
    name: str
    version: str
    phase: Literal[14]
    health_url: Literal["/api/health"]
    docs_url: Literal["/docs"]


class ReadyResponse(BaseModel):
    status: Literal["ready"]
    database: Literal["postgresql"]
    schema_revision: str
    checked_at: datetime
