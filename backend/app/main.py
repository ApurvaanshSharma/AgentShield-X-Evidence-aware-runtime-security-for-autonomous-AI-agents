"""Assemble the API, its development boundary, and safe error responses."""

import logging
import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app import __version__
from app.api.authentication import router as authentication_router
from app.api.catalog import router as catalog_router
from app.api.correlation import router as correlation_router
from app.api.dashboard import router as dashboard_router
from app.api.evaluation import router as evaluation_router
from app.api.execution import router as execution_router
from app.api.experiments import router as experiments_router
from app.api.health import router
from app.api.lab import router as lab_router
from app.api.mcp import router as mcp_router
from app.api.provenance import router as provenance_router
from app.api.response import router as response_router
from app.api.risk import router as risk_router
from app.api.simulation import router as simulation_router
from app.api.telemetry import router as telemetry_router
from app.authentication.local import AuthenticationError, LocalAccounts
from app.authorization.static import AuthorizationDenied
from app.controlled.contracts import ExecutionError
from app.controlled.sessions import SessionError, SessionManager
from app.core.config import Settings, get_settings
from app.core.database import Database, DatabaseUnavailable
from app.core.http_boundary import LocalHTTPBoundary
from app.core.local_writes import LocalWriteBoundary
from app.dashboard.service import Dashboard
from app.evaluation.repository import Repository as EvaluationRepository
from app.experiments.repository import Repository
from app.mcp.adapter import Adapter as McpAdapter
from app.pipeline.repository import Repository as PipelineRepository
from app.provenance.service import Provenance
from app.simulation.service import Simulator

logger = logging.getLogger(__name__)


def warm_experiment_index(repository):
    try:
        repository.listing()
    except Exception as error:  # a warm-up failure must never stop the API
        logger.warning("Experiment index warm-up skipped: %s", type(error).__name__)


def create_app(
    settings: Settings | None = None,
    *,
    database: Database | None = None,
    authentication=None,
) -> FastAPI:
    config = settings if settings is not None else get_settings()
    storage = database if database is not None else Database(config)

    @asynccontextmanager
    async def lifespan(_application: FastAPI):
        _application.state.provenance.start()
        # Verify stored experiment campaigns once in the background, so the
        # Experiments page's first load reuses that result instead of waiting.
        if config.experiment_index_warmup:
            threading.Thread(
                target=warm_experiment_index,
                args=(_application.state.experiments,),
                name="experiment-index-warmup",
                daemon=True,
            ).start()
        try:
            yield
        finally:
            _application.state.provenance.shutdown()
            _application.state.sessions.telemetry.shutdown()
            storage.dispose()

    application = FastAPI(
        title=config.app_name,
        version=__version__,
        description=(
            "Phase19 reproducible contained deployment and verified security checks. "
            "PostgreSQL audit and OPA remain required before tool execution."
        ),
        lifespan=lifespan,
    )
    application.state.settings = config
    application.state.database = storage
    application.state.authentication = (
        authentication if authentication is not None else LocalAccounts()
    )
    application.state.sessions = SessionManager(
        storage, config, accounts=application.state.authentication
    )
    application.state.provenance = Provenance(application.state.sessions)
    application.state.simulator = Simulator(application.state.sessions)
    application.state.dashboard = Dashboard(application.state.sessions)
    application.state.pipelines = PipelineRepository()
    application.state.experiments = Repository()
    application.state.evaluation = EvaluationRepository()
    application.state.mcp = McpAdapter(application.state.sessions)
    application.add_middleware(LocalWriteBoundary, allowed_origins=config.cors_origins)
    application.add_middleware(
        LocalHTTPBoundary, accounts=application.state.authentication
    )
    application.add_middleware(
        CORSMiddleware,
        allow_origins=config.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST"],
        allow_headers=["Accept", "Content-Type", "Authorization"],
    )
    application.include_router(router)
    application.include_router(catalog_router)
    application.include_router(execution_router)
    application.include_router(lab_router)
    application.include_router(telemetry_router)
    application.include_router(risk_router)
    application.include_router(correlation_router)
    application.include_router(provenance_router)
    application.include_router(authentication_router)
    application.include_router(response_router)
    application.include_router(mcp_router)
    application.include_router(simulation_router)
    application.include_router(dashboard_router)
    application.include_router(experiments_router)
    application.include_router(evaluation_router)

    @application.exception_handler(AuthenticationError)
    async def authentication_error(_request: Request, error: AuthenticationError):
        return JSONResponse(
            status_code=error.status,
            content={
                "error": {
                    "code": error.code,
                    "message": "Sign in with an authorized local account.",
                }
            },
        )

    @application.exception_handler(ExecutionError)
    async def lab_error(_request: Request, error: ExecutionError) -> JSONResponse:
        return JSONResponse(
            status_code=(
                403
                if isinstance(error, AuthorizationDenied)
                else 503
                if error.code.startswith(
                    (
                        "POLICY_",
                        "AUDIT_",
                        "OBSERVATION_",
                        "RISK_",
                        "CORRELATION_",
                        "MEMORY_",
                        "GRAPH_",
                        "RESPONSE_",
                        "SIMULATION_",
                    )
                )
                and error.code
                not in {"POLICY_APPROVAL_REQUIRED", "POLICY_RESTRICTION_REQUIRED"}
                else 409
            ),
            content={
                "error": {
                    "code": error.code,
                    "message": "The synthetic lab operation could not be completed.",
                }
            },
        )

    @application.exception_handler(SessionError)
    async def session_error(_request: Request, error: SessionError) -> JSONResponse:
        return JSONResponse(
            status_code=error.status,
            content={
                "error": {
                    "code": error.code,
                    "message": "The session operation could not be completed.",
                }
            },
        )

    @application.exception_handler(DatabaseUnavailable)
    async def database_error(
        _request: Request, error: DatabaseUnavailable
    ) -> JSONResponse:
        return JSONResponse(
            status_code=503,
            content={
                "error": {
                    "code": error.code,
                    "message": "The application database is not ready.",
                }
            },
        )

    @application.exception_handler(RequestValidationError)
    async def validation_error(
        _request: Request, _error: RequestValidationError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content={
                "error": {
                    "code": "INVALID_REQUEST",
                    "message": "Check the documented request parameters.",
                }
            },
        )

    @application.exception_handler(StarletteHTTPException)
    async def http_error(
        _request: Request, error: StarletteHTTPException
    ) -> JSONResponse:
        return JSONResponse(
            status_code=error.status_code,
            headers=error.headers,
            content={
                "error": {
                    "code": "NOT_FOUND" if error.status_code == 404 else "HTTP_ERROR",
                    "message": (
                        "The requested endpoint was not found."
                        if error.status_code == 404
                        else "The request could not be completed."
                    ),
                }
            },
        )

    @application.exception_handler(Exception)
    async def unexpected_error(_request: Request, _error: Exception) -> JSONResponse:
        logger.error("An unexpected API error occurred: %s", type(_error).__name__)
        return JSONResponse(
            status_code=500,
            headers={
                "Cache-Control": "no-store",
                "X-Content-Type-Options": "nosniff",
                "X-Frame-Options": "DENY",
                "Referrer-Policy": "no-referrer",
            },
            content={
                "error": {
                    "code": "INTERNAL_ERROR",
                    "message": "The service could not complete the request.",
                }
            },
        )

    return application


app = create_app()
