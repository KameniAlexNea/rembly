from beanie import PydanticObjectId
from fastapi import APIRouter, Depends, HTTPException, Request, status
from pymongo.errors import DuplicateKeyError

from rembly.admin.schemas import (
    CreateTeamInput,
    CreateUserInput,
    LlmTestView,
    OrganizationView,
    PolicyInput,
    PolicyView,
    TeamView,
    UpdateRolesInput,
    UserPolicyInput,
)
from rembly.auth.dependencies import Admin, Authenticated, require_csrf
from rembly.auth.router import unusable_password_hash, user_view
from rembly.auth.schemas import UserView
from rembly.config import Settings
from rembly.expenses.services.extraction import check_llm, llm_settings
from rembly.models.base import utc_now
from rembly.models.category import Category
from rembly.models.organization import Organization, email_domain
from rembly.models.team import Team
from rembly.models.user import Role, User
from rembly.money import format_amount, parse_amount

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
        default_currency=organization.default_currency,
        active=organization.active,
    )


def api_key_hint(api_key: str | None) -> str | None:
    if not api_key:
        return None
    visible = api_key[-4:] if len(api_key) > 4 else api_key
    return f"••••{visible}"


def policy_view(organization: Organization) -> PolicyView:
    return PolicyView(
        default_currency=organization.default_currency,
        country=organization.country,
        allow_foreign_currency=organization.allow_foreign_currency,
        allow_international_expenses=organization.allow_international_expenses,
        llm_model=organization.llm_model,
        llm_api_key_set=bool(organization.llm_api_key),
        llm_api_key_hint=api_key_hint(organization.llm_api_key),
        llm_api_base=organization.llm_api_base,
    )


@router.get("/admin/settings", response_model=PolicyView, response_model_by_alias=True)
async def get_policy(context: Admin) -> PolicyView:
    return policy_view(context.organization)


@router.patch(
    "/admin/settings",
    response_model=PolicyView,
    response_model_by_alias=True,
    dependencies=[Depends(require_csrf)],
)
async def update_policy(payload: PolicyInput, context: Admin) -> PolicyView:
    if context.organization.id is None:
        raise RuntimeError("persisted organization is required")
    fields = payload.model_fields_set
    updates: dict[str, object] = {"updatedAt": utc_now()}
    if "default_currency" in fields and payload.default_currency is not None:
        updates["defaultCurrency"] = payload.default_currency
    if "country" in fields and payload.country is not None:
        updates["country"] = payload.country
    if "allow_foreign_currency" in fields and payload.allow_foreign_currency is not None:
        updates["allowForeignCurrency"] = payload.allow_foreign_currency
    if (
        "allow_international_expenses" in fields
        and payload.allow_international_expenses is not None
    ):
        updates["allowInternationalExpenses"] = payload.allow_international_expenses
    if "llm_model" in fields:
        updates["llmModel"] = (payload.llm_model or "").strip()
    if "llm_api_key" in fields:
        updates["llmApiKey"] = (payload.llm_api_key or "").strip() or None
    if "llm_api_base" in fields:
        updates["llmApiBase"] = (payload.llm_api_base or "").strip() or None
    await context.organization.set(updates)
    refreshed = await Organization.find_one({"_id": context.organization.id})
    if refreshed is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organization not found")
    return policy_view(refreshed)


@router.post(
    "/admin/settings/llm-test",
    response_model=LlmTestView,
    response_model_by_alias=True,
    dependencies=[Depends(require_csrf)],
)
async def test_llm_configuration(request: Request, context: Admin) -> LlmTestView:
    settings: Settings = request.app.state.settings
    llm = llm_settings(context.organization, settings)
    ok, detail = await check_llm(llm)
    return LlmTestView(ok=ok, model=llm.model, detail=detail)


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
        passwordHash=await unusable_password_hash(),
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


@router.patch(
    "/admin/users/{user_id}/roles",
    response_model=UserView,
    response_model_by_alias=True,
    dependencies=[Depends(require_csrf)],
)
async def update_user_roles(
    user_id: PydanticObjectId,
    payload: UpdateRolesInput,
    context: Admin,
) -> UserView:
    user = await User.find_one({"_id": user_id, "orgId": context.organization.id})
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    if Role.ADMIN in user.roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator roles cannot be changed",
        )
    await user.set(
        {
            "roles": [role.value for role in payload.roles],
            "updatedAt": utc_now(),
        }
    )
    refreshed = await User.find_one({"_id": user_id, "orgId": context.organization.id})
    if refreshed is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return user_view(refreshed)


@router.patch(
    "/admin/users/{user_id}/policy",
    response_model=UserView,
    response_model_by_alias=True,
    dependencies=[Depends(require_csrf)],
)
async def update_user_policy(
    user_id: PydanticObjectId,
    payload: UserPolicyInput,
    context: Admin,
) -> UserView:
    org_id = context.organization.id
    if org_id is None:
        raise RuntimeError("persisted organization is required")
    user = await User.find_one({"_id": user_id, "orgId": org_id})
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    if Role.ADMIN in user.roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator policies cannot be changed",
        )
    fields = payload.model_fields_set
    updates: dict[str, object] = {"updatedAt": utc_now()}
    if "spending_limit" in fields:
        updates["spendingLimit"] = (
            parse_amount(payload.spending_limit) if payload.spending_limit is not None else None
        )
    if "spending_period_days" in fields:
        updates["spendingPeriodDays"] = payload.spending_period_days
    effective_limit = (
        payload.spending_limit
        if "spending_limit" in fields
        else (format_amount(user.spending_limit) if user.spending_limit is not None else None)
    )
    effective_days = (
        payload.spending_period_days
        if "spending_period_days" in fields
        else user.spending_period_days
    )
    if (effective_limit is None) != (effective_days is None):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Set both spendingLimit and spendingPeriodDays",
        )
    if "allowed_category_ids" in fields:
        allowed = payload.allowed_category_ids
        if allowed:
            unique_ids = list(dict.fromkeys(allowed))
            found = await Category.find(
                {"orgId": org_id, "_id": {"$in": unique_ids}},
            ).to_list()
            if len(found) != len(unique_ids):
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail="Invalid categories",
                )
            updates["allowedCategoryIds"] = unique_ids
        else:
            updates["allowedCategoryIds"] = None
    if "allow_foreign_currency" in fields:
        updates["allowForeignCurrency"] = payload.allow_foreign_currency
    if "allow_international_expenses" in fields:
        updates["allowInternationalExpenses"] = payload.allow_international_expenses
    await user.set(updates)
    refreshed = await User.find_one({"_id": user_id, "orgId": org_id})
    if refreshed is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return user_view(refreshed)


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
