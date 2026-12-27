import httpx
import pytest

from rembly.models.organization import Organization
from rembly.models.team import Team
from rembly.models.user import User
from tests.integration.test_authentication import create_company, login


async def approve_employee(
    auth_client: httpx.AsyncClient,
    organization: Organization,
    admin_email: str,
    employee_email: str,
) -> User:
    pending = await login(auth_client, employee_email, "employee-password-123")
    assert pending.status_code == 403
    employee = await User.find_one({"orgId": organization.id, "email": employee_email})
    assert employee is not None
    assert employee.id is not None
    assert (
        await login(auth_client, admin_email, "correct-password-123")
    ).status_code == 200
    csrf_cookie = auth_client.cookies.get("rembly_csrf")
    assert csrf_cookie
    approved = await auth_client.post(
        f"/admin/users/{employee.id}/approve",
        headers={"X-CSRF-Token": csrf_cookie},
    )
    assert approved.status_code == 200
    logout = await auth_client.post("/auth/logout", headers={"X-CSRF-Token": csrf_cookie})
    assert logout.status_code == 200
    return employee


@pytest.mark.asyncio
async def test_member_lists_and_selects_company_team(auth_client: httpx.AsyncClient) -> None:
    organization, admin = await create_company("500000005", "admin@teams.example.com")
    assert organization.id is not None
    engineering = Team(orgId=organization.id, name="Engineering", memberIds=[], managerIds=[])
    finance = Team(orgId=organization.id, name="Finance", memberIds=[], managerIds=[])
    await engineering.insert()
    await finance.insert()
    assert engineering.id is not None
    assert finance.id is not None

    employee = await approve_employee(
        auth_client,
        organization,
        str(admin.email),
        "employee@teams.example.com",
    )
    assert employee.id is not None
    assert (
        await login(auth_client, "employee@teams.example.com", "employee-password-123")
    ).status_code == 200
    csrf_cookie = auth_client.cookies.get("rembly_csrf")
    assert csrf_cookie

    teams = await auth_client.get("/auth/teams")
    assert teams.status_code == 200
    assert [(item["name"], item["selected"]) for item in teams.json()] == [
        ("Engineering", False),
        ("Finance", False),
    ]

    missing_csrf = await auth_client.post("/auth/team", json={"teamId": str(engineering.id)})
    assert missing_csrf.status_code == 403

    selected = await auth_client.post(
        "/auth/team",
        headers={"X-CSRF-Token": csrf_cookie},
        json={"teamId": str(engineering.id)},
    )
    assert selected.status_code == 200
    assert selected.json()["teamId"] == str(engineering.id)

    raw_team = await Team.get_pymongo_collection().find_one({"_id": engineering.id})
    assert raw_team is not None
    assert employee.id in raw_team["memberIds"]
    raw_user = await User.get_pymongo_collection().find_one({"_id": employee.id})
    assert raw_user is not None
    assert raw_user["teamIds"] == [engineering.id]

    teams_after = await auth_client.get("/auth/teams")
    assert teams_after.status_code == 200
    assert [(item["name"], item["selected"]) for item in teams_after.json()] == [
        ("Engineering", True),
        ("Finance", False),
    ]

    switched = await auth_client.post(
        "/auth/team",
        headers={"X-CSRF-Token": csrf_cookie},
        json={"teamId": str(finance.id)},
    )
    assert switched.status_code == 200
    old_team = await Team.get_pymongo_collection().find_one({"_id": engineering.id})
    new_team = await Team.get_pymongo_collection().find_one({"_id": finance.id})
    assert old_team is not None
    assert new_team is not None
    assert employee.id not in old_team["memberIds"]
    assert employee.id in new_team["memberIds"]


@pytest.mark.asyncio
async def test_team_selection_requires_auth_and_company_scope(
    auth_client: httpx.AsyncClient,
) -> None:
    organization, admin = await create_company("600000004", "admin@scope.example.com")
    _, other_admin = await create_company("700000003", "admin@other.example.com")
    assert organization.id is not None
    assert await engineering_team(organization) is not None
    assert await engineering_team(other_admin) is not None

    assert (await auth_client.get("/auth/teams")).status_code == 401
    unauthenticated = await auth_client.post(
        "/auth/team",
        json={"teamId": str(organization.id)},
    )
    assert unauthenticated.status_code in (401, 403)

    assert (
        await login(auth_client, str(admin.email), "correct-password-123")
    ).status_code == 200
    csrf_cookie = auth_client.cookies.get("rembly_csrf")
    assert csrf_cookie
    assert other_admin.id is not None
    foreign_team = await Team.find_one({"orgId": other_admin.id, "name": "Engineering"})
    assert foreign_team is not None
    assert foreign_team.id is not None
    forbidden = await auth_client.post(
        "/auth/team",
        headers={"X-CSRF-Token": csrf_cookie},
        json={"teamId": str(foreign_team.id)},
    )
    assert forbidden.status_code == 404

    own_team = await Team.find_one({"orgId": organization.id, "name": "Engineering"})
    assert own_team is not None
    assert own_team.id is not None
    invalid_id = await auth_client.post(
        "/auth/team",
        headers={"X-CSRF-Token": csrf_cookie},
        json={"teamId": "not-an-object-id"},
    )
    assert invalid_id.status_code == 422


async def engineering_team(organization: Organization) -> Team:
    team = Team(orgId=organization.id, name="Engineering", memberIds=[], managerIds=[])
    await team.insert()
    return team
