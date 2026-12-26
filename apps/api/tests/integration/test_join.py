import httpx
import pytest

from rembly.models.user import Role, User
from tests.integration.test_authentication import create_company, login


@pytest.mark.asyncio
async def test_join_attaches_user_and_requires_admin_approval(
    auth_client: httpx.AsyncClient,
) -> None:
    organization, admin = await create_company("100000009", "admin@alpha.example.com")

    join_response = await auth_client.post(
        "/auth/join",
        json={
            "email": "Employee@Alpha.example.com",
            "password": "employee-password-123",
        },
    )

    assert join_response.status_code == 201
    assert join_response.json() == {"status": "pending"}
    employee = await User.find_one(
        {"orgId": organization.id, "email": "employee@alpha.example.com"},
    )
    assert employee is not None
    assert employee.id is not None
    assert employee.active is False
    assert employee.roles == [Role.EMPLOYEE]

    pending_login = await login(auth_client, "employee@alpha.example.com", "employee-password-123")
    assert pending_login.status_code == 403
    wrong_password = await login(auth_client, "employee@alpha.example.com", "wrong-password")
    assert wrong_password.status_code == 401

    assert (await login(auth_client, str(admin.email))).status_code == 200
    csrf_cookie = auth_client.cookies.get("rembly_csrf")
    assert csrf_cookie

    users = await auth_client.get("/admin/users")
    assert users.status_code == 200
    pending_users = [
        item for item in users.json() if item["email"] == "employee@alpha.example.com"
    ]
    assert len(pending_users) == 1
    assert pending_users[0]["active"] is False

    missing_csrf = await auth_client.post(f"/admin/users/{employee.id}/approve")
    assert missing_csrf.status_code == 403
    approved = await auth_client.post(
        f"/admin/users/{employee.id}/approve",
        headers={"X-CSRF-Token": csrf_cookie},
    )
    assert approved.status_code == 200
    assert approved.json()["active"] is True

    logout = await auth_client.post("/auth/logout", headers={"X-CSRF-Token": csrf_cookie})
    assert logout.status_code == 200
    assert (
        await login(auth_client, "employee@alpha.example.com", "employee-password-123")
    ).status_code == 200


@pytest.mark.asyncio
async def test_join_rejects_unknown_domain_and_existing_account(
    auth_client: httpx.AsyncClient,
) -> None:
    _, admin = await create_company("200000008", "admin@beta.example.com")

    unknown_domain = await auth_client.post(
        "/auth/join",
        json={"email": "user@unknown.example.com", "password": "long-enough-password"},
    )
    existing_account = await auth_client.post(
        "/auth/join",
        json={"email": str(admin.email), "password": "long-enough-password"},
    )
    short_password = await auth_client.post(
        "/auth/join",
        json={"email": "new@beta.example.com", "password": "short"},
    )

    assert unknown_domain.status_code == 404
    assert existing_account.status_code == 409
    assert short_password.status_code == 422
    assert await User.count() == 1


@pytest.mark.asyncio
async def test_approve_rejects_user_from_another_company(auth_client: httpx.AsyncClient) -> None:
    _, first_admin = await create_company("300000007", "admin@gamma.example.com")
    _, other_admin = await create_company("400000006", "admin@delta.example.com")
    assert other_admin.id is not None

    assert (await login(auth_client, str(first_admin.email))).status_code == 200
    csrf_cookie = auth_client.cookies.get("rembly_csrf")
    assert csrf_cookie
    forbidden = await auth_client.post(
        f"/admin/users/{other_admin.id}/approve",
        headers={"X-CSRF-Token": csrf_cookie},
    )
    assert forbidden.status_code == 404
