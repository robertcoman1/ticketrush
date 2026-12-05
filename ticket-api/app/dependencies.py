from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.db import get_session
from app.models import Role, UserProfile
from app.profiles import sync_profile
from app.security import AuthenticationError, Identity, TokenVerifier

bearer_scheme = HTTPBearer(auto_error=False)


def current_identity(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
) -> Identity:
    if credentials is None:
        raise AuthenticationError("missing bearer token")
    verifier: TokenVerifier = request.app.state.token_verifier
    return verifier.verify(credentials.credentials)


def current_profile(
    identity: Annotated[Identity, Depends(current_identity)],
    session: Annotated[Session, Depends(get_session)],
) -> UserProfile:
    if identity.role is None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "the account has no TicketRush role")
    return sync_profile(session, identity)


def require_role(required: Role):
    def dependency(
        identity: Annotated[Identity, Depends(current_identity)],
        profile: Annotated[UserProfile, Depends(current_profile)],
    ) -> UserProfile:
        if not identity.has_at_least(required):
            raise HTTPException(status.HTTP_403_FORBIDDEN, f"the '{required.value}' role is required")
        return profile

    return dependency
