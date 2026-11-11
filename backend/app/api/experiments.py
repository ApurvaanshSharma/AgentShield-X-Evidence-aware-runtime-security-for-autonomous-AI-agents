"""Authenticated experiment reads; baseline execution has no HTTP entry point."""

import json
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, Response

from app.authentication.local import Principal, authenticated
from app.controlled.contracts import ExecutionError
from app.experiments.records import read_trial
from app.experiments.repository import Repository

router = APIRouter(
    prefix="/api/experiments", tags=["Controlled experiments — Phase 16"]
)
User = Annotated[Principal, Depends(authenticated)]


def safe(call):
    try:
        return call()
    except FileNotFoundError:
        raise HTTPException(404, "Experiment evidence not found.") from None
    except ExecutionError, OSError, ValueError, KeyError, TypeError:
        raise HTTPException(503, "Experiment evidence could not be verified.") from None


@router.get("/campaigns")
def campaigns(request: Request, _user: User):
    return safe(request.app.state.experiments.listing)


@router.get("/campaigns/{campaign_id}")
def report(campaign_id: UUID, request: Request, _user: User):
    return safe(lambda: request.app.state.experiments.report(campaign_id))


@router.get("/campaigns/{campaign_id}/trials/{trial_id}")
def trial(campaign_id: UUID, trial_id: UUID, request: Request, _user: User):
    repository: Repository = request.app.state.experiments

    def read():
        header = repository.manifest(campaign_id)
        if not any(t["trial_id"] == str(trial_id) for t in header["plan"]):
            raise FileNotFoundError()
        value = {
            "version": "experiment-trace-v1",
            "campaign_id": str(campaign_id),
            "trial_id": str(trial_id),
            "records": read_trial(campaign_id, trial_id, root=repository.root),
        }
        if len(json.dumps(value, ensure_ascii=False).encode()) > 2_000_000:
            raise ExecutionError("EXPERIMENT_TRACE_EXPORT_TOO_LARGE")
        return value

    return safe(read)


@router.get("/campaigns/{campaign_id}/export/{format}")
def export(campaign_id: UUID, format: str, request: Request, _user: User):
    from app.experiments.exports import count_svg, csv_text

    if format not in {"csv", "svg"}:
        raise HTTPException(404, "Unknown export format.")
    value = safe(lambda: request.app.state.experiments.report(campaign_id))
    return Response(
        csv_text(value) if format == "csv" else count_svg(value),
        media_type="text/csv" if format == "csv" else "image/svg+xml",
        headers={
            "Content-Disposition": (
                f'attachment; filename="experiment-{campaign_id}.{format}"'
            )
        },
    )
