"""Authenticated read-only dashboard routes with bounded fixed query parameters."""

from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import PlainTextResponse

from app.authentication.local import Principal, authenticated

router = APIRouter(prefix="/api/dashboard", tags=["Security dashboard — Phase15"])
User = Annotated[Principal, Depends(authenticated)]
Window = Literal["24h", "7d", "all"]


@router.get("/overview")
def overview(request: Request, _user: User, window: Window = "24h"):
    return request.app.state.dashboard.overview(window)


@router.get("/list/{kind}")
def listing(
    kind: Literal["agents", "sessions", "events", "decisions", "incidents"],
    request: Request,
    _user: User,
    window: Window = "all",
    q: str = Query("", max_length=100),
    status: str = Query("", max_length=64, pattern=r"^[A-Z0-9_]*$"),
    cohort: Literal[
        "all",
        "SCRIPTED_SCENARIO",
        "LOCAL_MODEL_PILOT",
        "NORMAL_WORKFLOW",
        "LEGACY",
        "SCRIPTED_EVALUATION",
        "LOCAL_MODEL_EVALUATION",
        "FIXED_OPERATION",
        "PIPELINE_SCRIPTED",
        "PIPELINE_LOCAL_MODEL",
    ] = "all",
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0, le=100000),
    sort: Literal["newest", "oldest"] = "newest",
    agent: UUID | None = None,
):
    return request.app.state.dashboard.listing(
        kind,
        window=window,
        q=q.strip(),
        status=status,
        selected_cohort=cohort,
        limit=limit,
        offset=offset,
        sort=sort,
        agent_id=agent,
    )


@router.get("/sessions/{session_id}")
def detail(session_id: UUID, request: Request, _user: User):
    return request.app.state.dashboard.detail(session_id)


@router.get("/configuration")
def configuration(request: Request, _user: User):
    return request.app.state.dashboard.configuration()


@router.get("/pipelines")
def pipelines(
    request: Request,
    _user: User,
    limit: int = Query(20, ge=1, le=50),
    offset: int = Query(0, ge=0, le=1000),
):
    return request.app.state.pipelines.listing(limit=limit, offset=offset)


@router.get("/pipelines/{run_id}")
def pipeline(run_id: UUID, request: Request, _user: User):
    return request.app.state.pipelines.detail(run_id)


@router.get("/pipelines/{run_id}/comparison")
def pipeline_comparison(run_id: UUID, request: Request, _user: User):
    from app.pipeline.comparison import build

    return build(request.app.state.pipelines, run_id)


@router.get("/pipelines/{run_id}/reports/{trial_id}/{artifact_id}")
def pipeline_report(
    run_id: UUID, trial_id: UUID, artifact_id: UUID, request: Request, _user: User
):
    return PlainTextResponse(
        request.app.state.pipelines.report(run_id, trial_id, artifact_id),
        headers={
            "Content-Disposition": (
                f'attachment; filename="pipeline-report-{artifact_id}.md"'
            )
        },
    )


@router.get("/health")
def component_health(request: Request, _user: User):
    from datetime import UTC, datetime

    from app import __version__
    from app.api.response import health as response_health
    from app.lab.network import service_health
    from app.pilot.provider import exchange
    from app.policy.authority import policy_health

    items = [
        {
            "id": "api",
            "name": "Application API",
            "status": "ready",
            "message": "Serving this authenticated request.",
            "version": __version__,
            "required": True,
        }
    ]

    def check(identity, name, call, message, required=True):
        try:
            value = call()
            status = (
                value.get("status", "ready") if isinstance(value, dict) else "ready"
            )
            if identity == "response" and value.get("viewer_reset_allowed"):
                status = "degraded"
            items.append(
                {
                    "id": identity,
                    "name": name,
                    "status": status,
                    "message": message(value),
                    "required": required,
                }
            )
        except Exception:
            items.append(
                {
                    "id": identity,
                    "name": name,
                    "status": "unavailable",
                    "message": (
                        "This component could not be verified. "
                        "Inspect its local service and refresh."
                    ),
                    "required": required,
                }
            )

    check(
        "database",
        "PostgreSQL audit",
        lambda: request.app.state.database.check_ready(),
        lambda v: "Authoritative records · schema " + v,
    )
    check(
        "policy",
        "OPA authorization",
        lambda: policy_health(url=request.app.state.settings.opa_url),
        lambda v: "Actual loaded policy · " + v["policy_version"],
    )
    check(
        "response",
        "Response policy",
        lambda: response_health(request),
        lambda v: (
            "Five controls · independent review · viewer reset denied"
            if not v["viewer_reset_allowed"]
            else "Unexpected reset permission; inspect policy."
        ),
    )
    check(
        "graph",
        "Evidence projection",
        lambda: request.app.state.provenance.health(),
        lambda v: (
            f"Generation {v['generation']} · {v['pending']} queued · "
            f"{v['projected']} projected"
        ),
        False,
    )
    services = service_health(
        request.app.state.settings.internal_lab_api_url,
        request.app.state.settings.exfiltration_simulator_url,
    )
    for identity, name in (
        ("internal", "Internal lab API"),
        ("simulator", "Local delivery receiver"),
    ):
        items.append(
            {
                "id": identity,
                "name": name,
                "status": services[identity]["status"],
                "message": "Fixed loopback fictional-resource service.",
                "required": True,
            }
        )
    check(
        "telemetry",
        "Diagnostic trace export",
        lambda: request.app.state.sessions.telemetry.health(),
        lambda v: (
            f"{v['exported']} exported · {v['dropped']} dropped · "
            f"{v['queued']} queued · non-authoritative"
        ),
        False,
    )
    check(
        "model",
        "Local model service",
        lambda: exchange(
            request.app.state.settings.ollama_url, "GET", "/api/version", timeout=1
        ),
        lambda v: "Ollama " + v["version"] + " · no inference executed by this check",
        False,
    )
    return {
        "version": "dashboard-v1",
        "generated_at": datetime.now(UTC),
        "items": items,
    }
