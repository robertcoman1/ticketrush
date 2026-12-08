import pytest

from app.models import Role
from app.security import Identity


def identity_with(*roles: str) -> Identity:
    return Identity(subject="s", username="u", email=None, roles=frozenset(roles))


@pytest.mark.parametrize(
    ("token_roles", "expected"),
    [
        (["customer"], Role.CUSTOMER),
        (["customer", "organizer"], Role.ORGANIZER),
        (["admin", "offline_access"], Role.ADMIN),
        (["offline_access", "uma_authorization"], None),
    ],
)
def test_profile_role_is_the_highest_role_in_the_token(token_roles, expected):
    assert identity_with(*token_roles).role == expected


@pytest.mark.parametrize(
    ("role", "required", "allowed"),
    [
        ("admin", Role.CUSTOMER, True),
        ("admin", Role.ADMIN, True),
        ("organizer", Role.CUSTOMER, True),
        ("organizer", Role.ADMIN, False),
        ("customer", Role.ORGANIZER, False),
    ],
)
def test_higher_roles_include_the_rights_of_lower_roles(role, required, allowed):
    assert identity_with(role).has_at_least(required) is allowed


def test_account_without_a_ticketrush_role_gets_403(client, make_token, bearer, profile_count):
    response = client.get("/api/v1/me", headers=bearer(make_token(roles=["offline_access"])))

    assert response.status_code == 403
    assert profile_count() == 0


@pytest.mark.parametrize("role", ["customer", "organizer"])
def test_non_admin_cannot_list_users(client, make_token, bearer, role):
    response = client.get("/api/v1/users", headers=bearer(make_token(roles=[role])))

    assert response.status_code == 403


def test_admin_lists_users_page_by_page(client, make_token, bearer):
    for index in range(3):
        client.get("/api/v1/me", headers=bearer(make_token(sub=f"sub-{index}", username=f"user{index}")))
    admin_token = make_token(sub="sub-admin", username="admin1", roles=["admin"])

    response = client.get("/api/v1/users?page=2&size=2", headers=bearer(admin_token))

    assert response.status_code == 200
    body = response.json()
    assert (body["page"], body["size"], body["total"]) == (2, 2, 4)
    assert [user["username"] for user in body["items"]] == ["user2", "admin1"]


def test_page_size_above_the_limit_gives_400(client, make_token, bearer):
    response = client.get("/api/v1/users?size=101", headers=bearer(make_token(roles=["admin"])))

    assert response.status_code == 400
