import hashlib
import secrets
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError

from rembly.auth.dependencies import Authenticated, require_csrf
from rembly.auth.passwords import hash_password, verify_password
from rembly.auth.schemas import (
    LoginInput,
    RegisterInput,
    SelectTeamInput,
    SessionView,
    TeamOption,
    UserView,
)
from rembly.auth.sessions import (
    CSRF_COOKIE,
    SESSION_COOKIE,
    create_session,
    hash_session_token,
    parse_session_cookie,
)
from rembly.expenses.services.defaults import seed_default_categories, seed_default_mileage_rates
from rembly.models.base import utc_now
from rembly.models.organization import Organization, email_domain, new_organization
from rembly.models.session import AuthSession, LoginAttempt
from rembly.models.team import Team
from rembly.models.user import Role, User
from rembly.money import format_amount

router = APIRouter(prefix="/auth", tags=["authentication"])

LOGIN_WINDOW_MINUTES = 15
LOGIN_MAX_ATTEMPTS = 10


async def unusable_password_hash() -> str:
    return await hash_password(secrets.token_urlsafe(32))


def user_view(user: User) -> UserView:
    if user.id is None:
        raise RuntimeError("persisted user is required")
    allowed_categories = user.allowed_category_ids
    return UserView(
        id=str(user.id),
        org_id=str(user.org_id),
        email=user.email,
        roles=user.roles,
        team_ids=[str(team_id) for team_id in user.team_ids],
        spending_limit=format_amount(user.spending_limit)
        if user.spending_limit is not None
        else None,
        spending_period_days=user.spending_period_days,
        allowed_category_ids=[str(category_id) for category_id in allowed_categories]
        if allowed_categories is not None
        else None,
        allow_foreign_currency=user.allow_foreign_currency,
        allow_international_expenses=user.allow_international_expenses,
        active=user.active,
    )


def set_session_cookies(
    request: Request,
    response: Response,
    cookie: str,
    csrf_token: str,
) -> None:
    settings = request.app.state.settings
    secure = settings.environment == "production"
    max_age = settings.session_ttl_hours * 3600
    response.set_cookie(
        SESSION_COOKIE,
        cookie,
        httponly=True,
        secure=secure,
        samesite="strict",
        path="/",
        max_age=max_age,
    )
    response.set_cookie(
        CSRF_COOKIE,
        csrf_token,
        httponly=False,
        secure=secure,
        samesite="strict",
        path="/",
        max_age=max_age,
    )


def attempt_key(organization: Organization, email: str, host: str) -> str:
    value = f"{organization.id}:{email.casefold()}:{host}"
    return hashlib.sha256(value.encode()).hexdigest()


async def consume_login_attempt(organization: Organization, email: str, host: str) -> int:
    now = utc_now()
    expires = now + timedelta(minutes=LOGIN_WINDOW_MINUTES)
    key = attempt_key(organization, email, host)
    document = await LoginAttempt.get_pymongo_collection().find_one_and_update(
        {"orgId": organization.id, "attemptKey": key},
        [
            {
                "$set": {
                    "orgId": organization.id,
                    "attemptKey": key,
                    "schemaVersion": 1,
                    "createdAt": {
                        "$ifNull": ["$createdAt", now],
                    },
                    "updatedAt": now,
                    "count": {
                        "$cond": [
                            {
                                "$lte": [
                                    {"$ifNull": ["$windowExpiresAt", now]},
                                    now,
                                ],
                            },
                            1,
                            {"$add": [{"$ifNull": ["$count", 0]}, 1]},
                        ],
                    },
                    "windowExpiresAt": {
                        "$cond": [
                            {
                                "$lte": [
                                    {"$ifNull": ["$windowExpiresAt", now]},
                                    now,
                                ],
                            },
                            expires,
                            "$windowExpiresAt",
                        ],
                    },
                },
            },
        ],
        upsert=True,
        return_document=ReturnDocument.AFTER,
    )
    if document is None:
        raise RuntimeError("login attempt counter failed")
    return int(document["count"])


@router.post("/login", response_model=SessionView, response_model_by_alias=True)
async def login(payload: LoginInput, request: Request, response: Response) -> SessionView:
    email = str(payload.email).casefold()
    organization = await Organization.find_one(
        {"domain": email_domain(email), "active": True},
    )
    if organization is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No company found for this email domain",
        )
    if organization.id is None:
        raise RuntimeError("persisted organization is required")

    host = request.client.host if request.client else "unknown"
    attempts = await consume_login_attempt(organization, email, host)
    if attempts > LOGIN_MAX_ATTEMPTS:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many login attempts",
        )

    password = payload.password.get_secret_value()
    user = await User.find_one({"orgId": organization.id, "email": email})
    created = False
    if user is None:
        user = User(
            orgId=organization.id,
            email=email,
            passwordHash=await hash_password(password),
            roles=[Role.EMPLOYEE],
            active=False,
        )
        try:
            await user.insert()
            created = True
        except DuplicateKeyError:
            user = await User.find_one({"orgId": organization.id, "email": email})
            if user is None:
                raise RuntimeError("user lookup after duplicate failed") from None

    if not created and not await verify_password(user.password_hash, password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
        )

    if not user.active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account awaiting administrator approval",
        )

    await LoginAttempt.get_pymongo_collection().delete_one(
        {"orgId": organization.id, "attemptKey": attempt_key(organization, email, host)},
    )
    cookie, csrf_token = await create_session(organization, user, request.app.state.settings)
    set_session_cookies(request, response, cookie, csrf_token)
    return SessionView(user=user_view(user), csrf_cookie=CSRF_COOKIE)


@router.post(
    "/register",
    response_model=SessionView,
    response_model_by_alias=True,
    status_code=status.HTTP_201_CREATED,
)
async def register(payload: RegisterInput, request: Request, response: Response) -> SessionView:
    if await Organization.find_one({"siren": payload.siren}) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Organization SIREN already exists",
        )
    if await Organization.find_one({"domain": payload.domain}) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Organization domain already exists",
        )
    organization = new_organization(
        siren=payload.siren,
        domain=payload.domain,
        name=payload.organization_name,
        locale=payload.locale,
    )
    try:
        await organization.insert()
    except DuplicateKeyError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Organization SIREN or domain already exists",
        ) from error
    if organization.id is None:
        raise RuntimeError("persisted organization is required")

    try:
        user = User(
            orgId=organization.id,
            email=str(payload.email).casefold(),
            passwordHash=await hash_password(payload.password.get_secret_value()),
            roles=[Role.ADMIN],
        )
        await user.insert()
        if user.id is None:
            raise RuntimeError("persisted user is required")
        team = Team(
            orgId=organization.id,
            name="Company",
            memberIds=[user.id],
            managerIds=[user.id],
        )
        await team.insert()
        if team.id is None:
            raise RuntimeError("persisted team is required")
        await user.set({"teamIds": [team.id]})
        user.team_ids = [team.id]
        await seed_default_categories(organization.id, organization.locale)
        await seed_default_mileage_rates(organization.id, organization.locale)
    except Exception:
        await organization.delete()
        raise

    cookie, csrf_token = await create_session(organization, user, request.app.state.settings)
    set_session_cookies(request, response, cookie, csrf_token)
    return SessionView(user=user_view(user), csrf_cookie=CSRF_COOKIE)


@router.get("/teams", response_model=list[TeamOption])
async def list_company_teams(context: Authenticated) -> list[TeamOption]:
    teams = (
        await Team.find({"orgId": context.organization.id, "active": True}).sort("+name").to_list()
    )
    selected_ids = set(context.user.team_ids)
    return [
        TeamOption(id=str(team.id), name=team.name, selected=team.id in selected_ids)
        for team in teams
        if team.id is not None
    ]


@router.post("/team", dependencies=[Depends(require_csrf)])
async def select_team(payload: SelectTeamInput, context: Authenticated) -> dict[str, str]:
    if context.organization.id is None or context.user.id is None:
        raise RuntimeError("persisted organization and user are required")
    team = await Team.find_one(
        {
            "_id": payload.team_id,
            "orgId": context.organization.id,
            "active": True,
        }
    )
    if team is None or team.id is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Team not found")

    teams = await Team.find({"orgId": context.organization.id, "active": True}).to_list()
    for other in teams:
        if other.id is None or other.id == team.id:
            continue
        if context.user.id in other.member_ids:
            await other.set(
                {
                    "memberIds": [
                        member_id for member_id in other.member_ids if member_id != context.user.id
                    ],
                    "updatedAt": utc_now(),
                }
            )
    if context.user.id not in team.member_ids:
        await team.set(
            {
                "memberIds": [*team.member_ids, context.user.id],
                "updatedAt": utc_now(),
            }
        )
    await context.user.set({"teamIds": [team.id], "updatedAt": utc_now()})
    return {"teamId": str(team.id)}


@router.get("/session", response_model=SessionView, response_model_by_alias=True)
async def get_session(context: Authenticated, request: Request) -> SessionView:
    csrf_token = request.cookies.get(CSRF_COOKIE)
    if csrf_token is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")
    return SessionView(user=user_view(context.user), csrf_cookie=CSRF_COOKIE)


@router.post("/logout", dependencies=[Depends(require_csrf)])
async def logout(context: Authenticated, request: Request, response: Response) -> dict[str, bool]:
    cookie = request.cookies.get(SESSION_COOKIE)
    if cookie is None or context.organization.id is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")
    try:
        org_id, raw_token = parse_session_cookie(cookie, request.app.state.settings.session_secret)
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
        ) from error
    await AuthSession.find_one(
        {"orgId": org_id, "sessionHash": hash_session_token(raw_token)}
    ).delete()
    response.delete_cookie(SESSION_COOKIE, path="/")
    response.delete_cookie(CSRF_COOKIE, path="/")
    return {"ok": True}
