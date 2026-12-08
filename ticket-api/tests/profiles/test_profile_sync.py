from app.models import Role, UserProfile
from app.profiles import upsert_profile
from app.security import Identity


def test_first_request_creates_the_profile_from_token_claims(client, make_token, bearer, profile_count):
    token = make_token(sub="sub-ana", username="ana", email="ana@x.ro", roles=["customer"])

    response = client.get("/api/v1/me", headers=bearer(token))

    assert response.status_code == 200
    body = response.json()
    assert (body["username"], body["email"], body["role"]) == ("ana", "ana@x.ro", "customer")
    assert profile_count() == 1


def test_later_requests_reuse_the_same_profile(client, make_token, bearer, profile_count):
    token = make_token(sub="sub-ana")

    first = client.get("/api/v1/me", headers=bearer(token)).json()
    second = client.get("/api/v1/me", headers=bearer(token)).json()

    assert first["id"] == second["id"]
    assert profile_count() == 1


def test_profile_follows_changes_in_the_token(client, make_token, bearer, profile_count):
    client.get("/api/v1/me", headers=bearer(make_token(sub="sub-ana", roles=["customer"])))

    changed = make_token(sub="sub-ana", email="ana@new.ro", roles=["organizer", "customer"])
    body = client.get("/api/v1/me", headers=bearer(changed)).json()

    assert (body["email"], body["role"]) == ("ana@new.ro", "organizer")
    assert profile_count() == 1


def test_upsert_on_existing_subject_updates_instead_of_duplicating(database, profile_count):
    # Simulates a parallel first request: the row already exists when this replica inserts.
    with database.sessions() as session:
        session.add(UserProfile(idp_sub="sub-race", username="old", email=None, role=Role.CUSTOMER))
        session.commit()

    identity = Identity(subject="sub-race", username="new", email="new@x.ro", roles=frozenset({"customer"}))
    with database.sessions() as session:
        profile = upsert_profile(session, identity)
        session.commit()

    assert (profile.username, profile.email) == ("new", "new@x.ro")
    assert profile_count() == 1
