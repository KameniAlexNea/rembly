import httpx
import pytest

from rembly.models.user import Role, User
from tests.integration.test_authentication import create_company, login


@pytest.mark.asyncio
async def test_login_attaches_new_member_and_requires_admin_approval(
    auth_client: httpx.AsyncClient,
) -> None:
    organization, admin = await create_company("100000009", "admin@alpha.example.com")

    pending_login = await login(auth_client, "Employee@Alpha.example.com", "employee-password-123")

    assert pending_login.status_code == 403
    employee = await User.find_one(
        {"orgId": organization.id, "email": "employee@alpha.example.com"},
    )
    assert employee is not None
    assert employee.id is not None
    assert employee.active is False
    assert employee.roles == [Role.EMPLOYEE]
    assert (
        await login(auth_client, "employee@alpha.example.com", "wrong-password-123")
    ).status_code == 401
    assert (
        await login(auth_client, "employee@alpha.example.com", "employee-password-123")
    ).status_code == 403
    assert await User.count() == 2

    assert (await login(auth_client, str(admin.email), "correct-password-123")).status_code == 200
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
async def test_login_rejects_unknown_email_domain(auth_client: httpx.AsyncClient) -> None:
    await create_company("200000008", "admin@beta.example.com")

    unknown_domain = await login(auth_client, "user@unknown.example.com", "unknown-user-password")

    assert unknown_domain.status_code == 404
    assert await User.count() == 1


@pytest.mark.asyncio
async def test_approve_rejects_user_from_another_company(auth_client: httpx.AsyncClient) -> None:
    _, first_admin = await create_company("300000007", "admin@gamma.example.com")
    _, other_admin = await create_company("400000006", "admin@delta.example.com")
    assert other_admin.id is not None

    assert (
        await login(auth_client, str(first_admin.email), "correct-password-123")
    ).status_code == 200
    csrf_cookie = auth_client.cookies.get("rembly_csrf")
    assert csrf_cookie
    forbidden = await auth_client.post(
        f"/admin/users/{other_admin.id}/approve",
        headers={"X-CSRF-Token": csrf_cookie},
    )
    assert forbidden.status_code == 404
