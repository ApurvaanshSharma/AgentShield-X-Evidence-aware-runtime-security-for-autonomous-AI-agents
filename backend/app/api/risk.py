"""Read-only, bounded access to reproducible action risk evidence."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, Request
from sqlalchemy import select

from app.models import RiskAssessmentRecord
from app.risk.service import health, read_assessment

router = APIRouter(prefix="/api", tags=["Action risk"])


@router.get("/risk/health")
def risk_health():
    return health()


@router.get("/risk-assessments")
def assessments(
    request: Request,
    session_id: UUID,
    limit: Annotated[int, Query(ge=1, le=20)] = 20,
    offset: Annotated[int, Query(ge=0, le=20)] = 0,
):
    with request.app.state.database.session() as session:
        rows = session.scalars(
            select(RiskAssessmentRecord)
            .where(RiskAssessmentRecord.session_id == session_id)
            .order_by(RiskAssessmentRecord.action_sequence)
            .limit(limit)
            .offset(offset)
        )
        return {
            "items": [read_assessment(row) for row in rows],
            "limit": limit,
            "offset": offset,
        }
