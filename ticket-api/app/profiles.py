from sqlalchemy import select
from sqlalchemy.dialects import postgresql, sqlite
from sqlalchemy.orm import Session

from app.models import UserProfile
from app.security import Identity

_UPSERT_DIALECTS = {"postgresql": postgresql.insert, "sqlite": sqlite.insert}


def sync_profile(session: Session, identity: Identity) -> UserProfile:
    """Returns the profile for the token owner; creates it or copies the token data when they differ."""
    profile = session.scalar(select(UserProfile).where(UserProfile.idp_sub == identity.subject))
    if profile is not None and _matches(profile, identity):
        return profile
    profile = upsert_profile(session, identity)
    session.commit()
    return profile


def _matches(profile: UserProfile, identity: Identity) -> bool:
    return (profile.username, profile.email, profile.role) == (identity.username, identity.email, identity.role)


def upsert_profile(session: Session, identity: Identity) -> UserProfile:
    # ON CONFLICT turns a parallel first request on another replica into an update, never a duplicate.
    insert = _UPSERT_DIALECTS[session.get_bind().dialect.name]
    statement = insert(UserProfile).values(
        idp_sub=identity.subject,
        username=identity.username,
        email=identity.email,
        role=identity.role,
    )
    statement = statement.on_conflict_do_update(
        index_elements=[UserProfile.idp_sub],
        set_={
            "username": statement.excluded.username,
            "email": statement.excluded.email,
            "role": statement.excluded.role,
        },
    ).returning(UserProfile)
    return session.scalars(statement, execution_options={"populate_existing": True}).one()
