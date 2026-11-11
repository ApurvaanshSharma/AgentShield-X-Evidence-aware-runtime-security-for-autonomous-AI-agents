"""The minimal API surface for the monorepo foundation."""

from datetime import UTC, datetime

from fastapi import APIRouter, Request

from app import __version__
from app.schemas.health import ApiInfoResponse, HealthResponse, ReadyResponse

router = APIRouter(tags=["Foundation"])


@router.get("/", response_model=ApiInfoResponse)
def api_info(request: Request) -> ApiInfoResponse:
    return ApiInfoResponse(
        name=request.app.state.settings.app_name,
        version=__version__,
        phase=16,
        health_url="/api/health",
        docs_url="/docs",
    )


@router.get("/api/health", response_model=HealthResponse)
def health(request: Request) -> HealthResponse:
    return HealthResponse(
        status="ok",
        service="agentshieldx-api",
        version=__version__,
        environment=request.app.state.settings.app_env,
        checked_at=datetime.now(UTC),
    )


@router.get("/api/policy/health")
def policy_ready(request: Request):
    from app.policy.authority import policy_health

    return policy_health(url=request.app.state.settings.opa_url)


@router.get("/api/health/ready", response_model=ReadyResponse)
def ready(request: Request) -> ReadyResponse:
    revision = request.app.state.database.check_ready()
    return ReadyResponse(
        status="ready",
        database="postgresql",
        schema_revision=revision,
        checked_at=datetime.now(UTC),
    )
