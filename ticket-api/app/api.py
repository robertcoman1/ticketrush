from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import get_session
from app.dependencies import require_role
from app.models import Role, UserProfile
from app.schemas import ProfileOut, ProfilePage

router = APIRouter(prefix="/api/v1")


@router.get("/health", include_in_schema=False)
def health() -> dict:
    return {"status": "ok"}


@router.get("/me", response_model=ProfileOut)
def me(profile: Annotated[UserProfile, Depends(require_role(Role.CUSTOMER))]) -> UserProfile:
    return profile


@router.get("/users", response_model=ProfilePage)
def list_users(
    _: Annotated[UserProfile, Depends(require_role(Role.ADMIN))],
    session: Annotated[Session, Depends(get_session)],
    page: Annotated[int, Query(ge=1)] = 1,
    size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> ProfilePage:
    total = session.scalar(select(func.count()).select_from(UserProfile))
    profiles = session.scalars(
        select(UserProfile).order_by(UserProfile.id).offset((page - 1) * size).limit(size)
    ).all()
    return ProfilePage(
        items=[ProfileOut.model_validate(profile) for profile in profiles],
        page=page,
        size=size,
        total=total,
    )
