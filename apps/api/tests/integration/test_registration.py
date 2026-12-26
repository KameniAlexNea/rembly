import httpx
import pytest

from rembly.models.organization import Organization
from rembly.models.team import Team
from rembly.models.user import User


@pytest.mark.asyncio
async def test_register_creates_workspace_and_signs_in(auth_client: httpx.AsyncClient) -> None:
    response = await auth_client.post(
        "/auth/register",
        json={
            "siren": "100000009",
            "organizationName": "New Co",
            "email": "Owner@NewCo.example.com",
            "password": "long-enough-password",
            "locale": "fr",
        },
    )

    assert response.status_code == 201
    assert response.json()["user"]["email"] == "owner@newco.example.com"
    assert response.json()["user"]["roles"] == ["admin", "employee"]
    assert auth_client.cookies.get("rembly_session")
    csrf_cookie = auth_client.cookies.get("rembly_csrf")
    assert csrf_cookie

    organization = await Organization.find_one({"siren": "100000009"})
    assert organization is not None
    assert organization.name == "New Co"
    assert organization.locale == "fr"
    assert organization.id is not None

    user = await User.find_one({"orgId": organization.id, "email": "owner@newco.example.com"})
    assert user is not None
    assert user.id is not None
    team = await Team.find_one({"orgId": organization.id, "name": "Company"})
    assert team is not None
    assert team.id is not None
    assert team.member_ids == [user.id]
    assert team.manager_ids == [user.id]
    assert user.team_ids == [team.id]

    organization_response = await auth_client.get("/organizations/me")
    assert organization_response.status_code == 200
    assert organization_response.json()["siren"] == "100000009"

    users = await auth_client.get("/admin/users")
    assert users.status_code == 200
    assert [item["email"] for item in users.json()] == ["owner@newco.example.com"]

    logout = await auth_client.post("/auth/logout", headers={"X-CSRF-Token": csrf_cookie})
    assert logout.status_code == 200
    login = await auth_client.post(
        "/auth/login",
        json={
            "siren": "100000009",
            "email": "owner@newco.example.com",
            "password": "long-enough-password",
        },
    )
    assert login.status_code == 200


@pytest.mark.asyncio
async def test_register_rejects_taken_siren(auth_client: httpx.AsyncClient) -> None:
    payload = {
        "siren": "200000008",
        "organizationName": "First Co",
        "email": "first@example.com",
        "password": "long-enough-password",
    }
    assert (await auth_client.post("/auth/register", json=payload)).status_code == 201

    duplicate = await auth_client.post(
        "/auth/register",
        json={**payload, "organizationName": "Second Co", "email": "second@example.com"},
    )

    assert duplicate.status_code == 409
    assert await Organization.count() == 1
    assert await User.count() == 1
    assert await Team.count() == 1


@pytest.mark.asyncio
async def test_register_validates_input(auth_client: httpx.AsyncClient) -> None:
    valid = {
        "siren": "300000007",
        "organizationName": "Valid Co",
        "email": "valid@example.com",
        "password": "long-enough-password",
    }
    invalid_payloads = [
        {**valid, "siren": "123456789"},
        {**valid, "siren": "12345678"},
        {**valid, "siren": "abcdefghi"},
        {**valid, "password": "too-short"},
        {**valid, "email": "not-an-email"},
        {**valid, "organizationName": ""},
        {**valid, "unexpected": "field"},
    ]

    for payload in invalid_payloads:
        response = await auth_client.post("/auth/register", json=payload)
        assert response.status_code == 422

    assert await Organization.count() == 0
    assert await User.count() == 0
