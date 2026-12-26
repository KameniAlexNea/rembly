from beanie import PydanticObjectId
from fastapi import APIRouter, Depends, HTTPException, status
from pymongo.errors import DuplicateKeyError

from rembly.admin.schemas import (
    CreateTeamInput,
    CreateUserInput,
    OrganizationView,
    TeamView,
)
from rembly.auth.dependencies import Admin, Authenticated, require_csrf
from rembly.auth.passwords import hash_password
from rembly.auth.router import user_view
from rembly.auth.schemas import UserView
from rembly.models.base import utc_now
from rembly.models.organization import email_domain
from rembly.models.team import Team
from rembly.models.user import User

router = APIRouter(tags=["company"])


@router.get("/organizations/me", response_model=OrganizationView)
async def get_organization(context: Authenticated) -> OrganizationView:
    organization = context.organization
    if organization.id is None:
        raise RuntimeError("persisted organization is required")
    return OrganizationView(
        id=str(organization.id),
        siren=organization.siren,
        domain=organization.domain,
        name=organization.name,
        locale=organization.locale,
        active=organization.active,
    )


@router.get("/admin/users", response_model=list[UserView], response_model_by_alias=True)
async def list_users(context: Admin) -> list[UserView]:
    users = await User.find({"orgId": context.organization.id}).to_list()
    return [user_view(user) for user in users]


@router.post(
    "/admin/users",
    response_model=UserView,
    response_model_by_alias=True,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_csrf)],
)
async def create_user(payload: CreateUserInput, context: Admin) -> UserView:
    if email_domain(str(payload.email)) != context.organization.domain:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Email must use the company domain",
        )
    user = User(
        orgId=context.organization.id,
        email=str(payload.email).casefold(),
        passwordHash=await hash_password(payload.password.get_secret_value()),
        roles=list(payload.roles),
        active=payload.active,
    )
    try:
        await user.insert()
    except DuplicateKeyError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email already exists",
        ) from error
    return user_view(user)


@router.post(
    "/admin/users/{user_id}/approve",
    response_model=UserView,
    response_model_by_alias=True,
    dependencies=[Depends(require_csrf)],
)
async def approve_user(user_id: PydanticObjectId, context: Admin) -> UserView:
    user = await User.find_one({"_id": user_id, "orgId": context.organization.id})
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    await user.set({"active": True, "updatedAt": utc_now()})
    user.active = True
    return user_view(user)


@router.get("/admin/teams", response_model=list[TeamView], response_model_by_alias=True)
async def list_teams(context: Admin) -> list[TeamView]:
    teams = await Team.find({"orgId": context.organization.id, "active": True}).to_list()
    return [team_view(team) for team in teams]


@router.post(
    "/admin/teams",
    response_model=TeamView,
    response_model_by_alias=True,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_csrf)],
)
async def create_team(payload: CreateTeamInput, context: Admin) -> TeamView:
    user_ids = set(payload.member_ids) | set(payload.manager_ids)
    matching_users: list[User] = []
    if user_ids:
        matching_users = await User.find(
            {
                "orgId": context.organization.id,
                "_id": {"$in": list(user_ids)},
                "active": True,
            }
        ).to_list()
        if {user.id for user in matching_users} != user_ids:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Invalid users",
            )

    team = Team(
        orgId=context.organization.id,
        name=payload.name,
        memberIds=list(payload.member_ids),
        managerIds=list(payload.manager_ids),
    )
    try:
        await team.insert()
    except DuplicateKeyError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Team already exists",
        ) from error

    if team.id is None:
        raise RuntimeError("persisted team is required")
    for user in matching_users:
        await user.set(
            {
                "teamIds": list(dict.fromkeys([*user.team_ids, team.id])),
                "updatedAt": utc_now(),
            }
        )
    return team_view(team)


def team_view(team: Team) -> TeamView:
    if team.id is None:
        raise RuntimeError("persisted team is required")
    return TeamView(
        id=str(team.id),
        name=team.name,
        member_ids=[str(user_id) for user_id in team.member_ids],
        manager_ids=[str(user_id) for user_id in team.manager_ids],
        active=team.active,
    )
