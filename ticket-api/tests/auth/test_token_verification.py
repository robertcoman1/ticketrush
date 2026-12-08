import jwt
import pytest

from app.security import AuthenticationError, IdentityProviderUnavailable


def test_valid_token_gives_the_identity_from_its_claims(verifier, make_token):
    token = make_token(sub="sub-1", username="ana", email="ana@x.ro", roles=["customer", "offline_access"])

    identity = verifier.verify(token)

    assert identity.subject == "sub-1"
    assert identity.username == "ana"
    assert identity.email == "ana@x.ro"
    assert identity.roles == {"customer", "offline_access"}


@pytest.mark.parametrize(
    "token_options",
    [
        pytest.param({"expires_in": -60}, id="expired"),
        pytest.param({"audience": "another-api"}, id="wrong-audience"),
        pytest.param({"issuer": "http://evil.example/realms/tickets"}, id="wrong-issuer"),
    ],
)
def test_token_with_invalid_claims_is_rejected(verifier, make_token, token_options):
    with pytest.raises(AuthenticationError):
        verifier.verify(make_token(**token_options))


def test_token_signed_with_another_key_is_rejected(verifier, make_token, foreign_key):
    forged = make_token(key=foreign_key)

    with pytest.raises(AuthenticationError):
        verifier.verify(forged)


def test_token_with_unknown_key_id_is_rejected(verifier, make_token):
    with pytest.raises(AuthenticationError):
        verifier.verify(make_token(key_id="unknown-key"))


def test_token_signed_with_hs256_is_rejected(verifier):
    token = jwt.encode({"sub": "x"}, "shared-secret", algorithm="HS256", headers={"kid": "realm-key-1"})

    with pytest.raises(AuthenticationError):
        verifier.verify(token)


def test_malformed_token_is_rejected(verifier):
    with pytest.raises(AuthenticationError):
        verifier.verify("not-a-jwt")


def test_cached_keys_keep_tokens_valid_while_keycloak_is_down(verifier, make_token, jwks_endpoint):
    verifier.verify(make_token())
    jwks_endpoint.available = False

    identity = verifier.verify(make_token(username="customer2"))

    assert identity.username == "customer2"
    assert jwks_endpoint.calls == 1


def test_keycloak_down_without_cached_keys_is_reported(verifier, make_token, jwks_endpoint):
    jwks_endpoint.available = False

    with pytest.raises(IdentityProviderUnavailable):
        verifier.verify(make_token())


def test_missing_token_gives_401_with_bearer_challenge(client):
    response = client.get("/api/v1/me")

    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"].startswith("Bearer")


def test_invalid_token_gives_401_and_creates_no_profile(client, make_token, bearer, profile_count):
    response = client.get("/api/v1/me", headers=bearer(make_token(expires_in=-60)))

    assert response.status_code == 401
    assert profile_count() == 0


def test_keycloak_down_without_cached_keys_gives_503(client, make_token, bearer, jwks_endpoint):
    jwks_endpoint.available = False

    response = client.get("/api/v1/me", headers=bearer(make_token()))

    assert response.status_code == 503


def test_every_response_names_the_replica(client):
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.headers["X-Replica"]
