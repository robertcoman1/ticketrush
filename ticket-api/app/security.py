from dataclasses import dataclass

import jwt
from jwt import PyJWKClient, PyJWKClientConnectionError, PyJWKClientError

from app.models import Role

# Each role includes the rights of the roles after it.
ROLES_BY_RANK = (Role.ADMIN, Role.ORGANIZER, Role.CUSTOMER)


class AuthenticationError(Exception):
    pass


class IdentityProviderUnavailable(Exception):
    pass


@dataclass(frozen=True)
class Identity:
    subject: str
    username: str
    email: str | None
    roles: frozenset[str]

    @classmethod
    def from_claims(cls, claims: dict) -> "Identity":
        roles = claims.get("realm_access", {}).get("roles", [])
        return cls(
            subject=claims["sub"],
            username=claims.get("preferred_username") or claims["sub"],
            email=claims.get("email"),
            roles=frozenset(roles),
        )

    @property
    def role(self) -> Role | None:
        """The highest TicketRush role in the token; it becomes the role on the profile."""
        return next((role for role in ROLES_BY_RANK if role.value in self.roles), None)

    def has_at_least(self, required: Role) -> bool:
        return self.role is not None and ROLES_BY_RANK.index(self.role) <= ROLES_BY_RANK.index(required)


class TokenVerifier:
    """Checks Keycloak access tokens offline, with the realm's public keys (JWKS)."""

    def __init__(self, issuer: str, audience: str, jwks_url: str, jwks_cache_seconds: int = 300):
        self.issuer = issuer
        self.audience = audience
        # cache_keys keeps every key already seen, so known tokens stay valid while Keycloak is down.
        self.jwks = PyJWKClient(jwks_url, cache_keys=True, lifespan=jwks_cache_seconds, timeout=5)

    def verify(self, token: str) -> Identity:
        signing_key = self._signing_key(token)
        try:
            claims = jwt.decode(
                token,
                signing_key,
                algorithms=["RS256"],
                audience=self.audience,
                issuer=self.issuer,
                options={"require": ["exp", "iat", "iss", "aud", "sub"]},
                leeway=10,
            )
        except jwt.InvalidTokenError as error:
            raise AuthenticationError(str(error)) from error
        return Identity.from_claims(claims)

    def _signing_key(self, token: str):
        try:
            return self.jwks.get_signing_key_from_jwt(token).key
        except PyJWKClientConnectionError as error:
            raise IdentityProviderUnavailable("cannot load the identity provider keys") from error
        except (PyJWKClientError, jwt.DecodeError) as error:
            raise AuthenticationError(str(error)) from error
