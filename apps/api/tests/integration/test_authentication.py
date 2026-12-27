import httpx
import pytest
from pymongo.errors import WriteError

from rembly.auth.passwords import hash_password
from rembly.models.organization import Organization, email_domain, new_organization
from rembly.models.user import Role, User


async def create_company(
    siren: str,
    email: str,
    *,
    roles: list[Role] | None = None,
) -> tuple[Organization, User]:
    organization = new_organization(
        siren=siren,
        domain=email_domain(email),
        name=f"Company {siren}",
    )
    await organization.insert()
    if organization.id is None:
        raise AssertionError("organization was not inserted")
    user = User(
        orgId=organization.id,
        email=email,
        passwordHash=await hash_password("correct-password-123"),
        roles=roles or [Role.ADMIN, Role.EMPLOYEE],
    )
    await user.insert()
    return organization, user


async def login(
    client: httpx.AsyncClient,
    email: str,
    password: str | None = None,
) -> httpx.Response:
    body: dict[str, str] = {"email": email}
    if password is not None:
        body["password"] = password
    return await client.post("/auth/login", json=body)


@pytest.mark.asyncio
async def test_login_session_csrf_and_logout(auth_client: httpx.AsyncClient) -> None:
    _, user = await create_company("100000009", "admin@acme.example.com")

    response = await login(auth_client, str(user.email), "correct-password-123")

    assert response.status_code == 200
    assert response.json()["user"]["orgId"] == str(user.org_id)
    assert auth_client.cookies.get("rembly_session")
    csrf_cookie = auth_client.cookies.get("rembly_csrf")
    assert csrf_cookie

    session = await auth_client.get("/auth/session")
    assert session.status_code == 200
    assert session.json()["csrfCookie"] == "rembly_csrf"

    forbidden = await auth_client.post("/auth/logout")
    assert forbidden.status_code == 403

    logged_out = await auth_client.post(
        "/auth/logout",
        headers={"X-CSRF-Token": csrf_cookie},
    )
    assert logged_out.status_code == 200
    assert (await auth_client.get("/auth/session")).status_code == 401


@pytest.mark.asyncio
async def test_company_users_are_isolated(auth_client: httpx.AsyncClient) -> None:
    _, first = await create_company("200000008", "admin@alpha.example.com")
    _, second = await create_company("300000007", "admin@beta.example.com")
    assert (await login(auth_client, str(first.email), "correct-password-123")).status_code == 200
    csrf_cookie = auth_client.cookies.get("rembly_csrf")
    assert csrf_cookie

    users = await auth_client.get("/admin/users")
    assert users.status_code == 200
    assert [item["email"] for item in users.json()] == [str(first.email)]

    foreign_org_payload = await auth_client.post(
        "/admin/users",
        headers={"X-CSRF-Token": csrf_cookie},
        json={
            "email": "new@alpha.example.com",
            "roles": ["employee"],
            "orgId": str(second.org_id),
        },
    )
    assert foreign_org_payload.status_code == 422

    foreign_team_member = await auth_client.post(
        "/admin/teams",
        headers={"X-CSRF-Token": csrf_cookie},
        json={
            "name": "Cross-company team",
            "memberIds": [str(second.id)],
            "managerIds": [],
        },
    )
    assert foreign_team_member.status_code == 422
    assert (await auth_client.get("/admin/teams")).json() == []

    foreign_domain_payload = await auth_client.post(
        "/admin/users",
        headers={"X-CSRF-Token": csrf_cookie},
        json={
            "email": "outsider@other.example.com",
            "roles": ["employee"],
        },
    )
    assert foreign_domain_payload.status_code == 422

    employee = User(
        orgId=first.org_id,
        email="employee@alpha.example.com",
        passwordHash=await hash_password("unused-password-123"),
        roles=[Role.EMPLOYEE],
    )
    await employee.insert()
    logout_response = await auth_client.post(
        "/auth/logout",
        headers={"X-CSRF-Token": csrf_cookie},
    )
    assert logout_response.status_code == 200
    login_response = await login(auth_client, str(employee.email), "unused-password-123")
    assert login_response.status_code == 200
    assert (await auth_client.get("/admin/users")).status_code == 403


@pytest.mark.asyncio
async def test_login_is_rate_limited(auth_client: httpx.AsyncClient) -> None:
    await create_company("400000006", "admin@rate-limit.example.com")

    for _ in range(10):
        response = await login(
            auth_client,
            "pending@rate-limit.example.com",
            "pending-password-123",
        )
        assert response.status_code == 403

    blocked = await login(
        auth_client,
        "pending@rate-limit.example.com",
        "pending-password-123",
    )
    assert blocked.status_code == 429


@pytest.mark.asyncio
async def test_database_rejects_unscoped_critical_documents(
    auth_client: httpx.AsyncClient,
) -> None:
    with pytest.raises(WriteError):
        await User.get_pymongo_collection().insert_one(
            {
                "schemaVersion": 1,
                "email": "invalid@example.com",
                "passwordHash": "a" * 32,
                "roles": ["employee"],
                "active": True,
            }
        )


@pytest.mark.asyncio
async def test_company_admin_requires_password(auth_client: httpx.AsyncClient) -> None:
    _, admin = await create_company("500000005", "admin@owner.example.com")

    assert (await login(auth_client, str(admin.email))).status_code == 422
    assert (await login(auth_client, str(admin.email), "wrong-password")).status_code == 401
    assert (await login(auth_client, str(admin.email), "correct-password-123")).status_code == 200
