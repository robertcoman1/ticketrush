from typing import Annotated

from fastapi import APIRouter, Depends

from app.dependencies import current_identity
from app.security import Identity

router = APIRouter(prefix="/api/v1")


@router.get("/health", include_in_schema=False)
def health() -> dict:
    return {"status": "ok"}


@router.get("/me")
def me(identity: Annotated[Identity, Depends(current_identity)]) -> dict:
    return {
        "subject": identity.subject,
        "username": identity.username,
        "email": identity.email,
        "roles": sorted(identity.roles),
    }
