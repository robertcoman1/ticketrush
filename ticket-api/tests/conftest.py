import json
import time
import uuid

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
from jwt import PyJWKClientConnectionError
from jwt.algorithms import RSAAlgorithm
from sqlalchemy import create_engine, func, select
from sqlalchemy.pool import StaticPool

from app.config import Settings
from app.db import Base, Database
from app.main import create_app
from app.models import UserProfile
from app.security import TokenVerifier

ISSUER = "http://localhost/auth/realms/tickets"
AUDIENCE = "ticket-api"
JWKS_URL = "http://keycloak.invalid/auth/realms/tickets/protocol/openid-connect/certs"
KEY_ID = "realm-key-1"


def new_rsa_key():
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


class FakeJwksEndpoint:
    """Stands in for Keycloak's JWKS endpoint; it can be switched off to simulate an outage."""

    def __init__(self, signing_key):
        public_jwk = json.loads(RSAAlgorithm.to_jwk(signing_key.public_key()))
        public_jwk.update(kid=KEY_ID, use="sig", alg="RS256")
        self.jwks = {"keys": [public_jwk]}
        self.available = True
        self.calls = 0

    def __call__(self):
        self.calls += 1
        if not self.available:
            raise PyJWKClientConnectionError("keycloak is down")
        return self.jwks


@pytest.fixture(scope="session")
def signing_key():
    return new_rsa_key()


@pytest.fixture(scope="session")
def foreign_key():
    return new_rsa_key()


@pytest.fixture
def jwks_endpoint(signing_key):
    return FakeJwksEndpoint(signing_key)


@pytest.fixture
def verifier(jwks_endpoint):
    token_verifier = TokenVerifier(issuer=ISSUER, audience=AUDIENCE, jwks_url=JWKS_URL)
    token_verifier.jwks.fetch_data = jwks_endpoint
    return token_verifier


@pytest.fixture
def make_token(signing_key):
    def make(
        sub=None,
        username="customer1",
        email="customer1@ticketrush.local",
        roles=("customer",),
        issuer=ISSUER,
        audience=AUDIENCE,
        expires_in=300,
        key=None,
        key_id=KEY_ID,
    ):
        now = int(time.time())
        claims = {
            "iss": issuer,
            "aud": audience,
            "sub": sub or str(uuid.uuid4()),
            "iat": now,
            "exp": now + expires_in,
            "preferred_username": username,
            "email": email,
            "realm_access": {"roles": list(roles)},
        }
        return jwt.encode(claims, key or signing_key, algorithm="RS256", headers={"kid": key_id})

    return make


@pytest.fixture
def database():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    return Database(engine)


@pytest.fixture
def client(database, verifier):
    settings = Settings(database_url="sqlite://", oidc_issuer=ISSUER, oidc_jwks_url=JWKS_URL)
    return TestClient(create_app(settings, database, verifier))


@pytest.fixture
def bearer():
    return lambda token: {"Authorization": f"Bearer {token}"}


@pytest.fixture
def profile_count(database):
    def count() -> int:
        with database.sessions() as session:
            return session.scalar(select(func.count()).select_from(UserProfile))

    return count
