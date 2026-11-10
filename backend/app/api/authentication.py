"""Application identity read; no agent-controlled role or credential-write route."""

from typing import Annotated

from fastapi import APIRouter, Depends

from app.authentication.local import Principal, authenticated

router = APIRouter(prefix="/api/auth", tags=["Local application identity"])


@router.get("/me")
def me(principal: Annotated[Principal, Depends(authenticated)]):
    return {
        "id": str(principal.id),
        "username": principal.username,
        "role": principal.role,
        "can_run": principal.role in {"ADMIN", "ANALYST"},
        "can_review": principal.role in {"ADMIN", "ANALYST"},
        "can_reset": principal.role == "ADMIN",
    }
