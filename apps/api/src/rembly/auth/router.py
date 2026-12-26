import hashlib
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError

from rembly.auth.dependencies import Authenticated, require_csrf
from rembly.auth.passwords import (
    hash_password,
    password_needs_rehash,
    verify_password,
    verify_without_user,
)
from rembly.auth.schemas import JoinInput, LoginInput, RegisterInput, SessionView, UserView
from rembly.auth.sessions import (
    CSRF_COOKIE,
    SESSION_COOKIE,
    create_session,
    hash_session_token,
    parse_session_cookie,
)
from rembly.models.base import utc_now
from rembly.models.organization import Organization, email_domain, new_organization
from rembly.models.session import AuthSession, LoginAttempt
from rembly.models.team import Team
from rembly.models.user import Role, User

router = APIRouter(prefix="/auth", tags=["authentication"])

LOGIN_WINDOW_MINUTES = 15
LOGIN_MAX_ATTEMPTS = 10


def user_view(user: User) -> UserView:
    if user.id is None:
        raise RuntimeError("persisted user is required")
    return UserView(
        id=str(user.id),
        org_id=str(user.org_id),
        email=user.email,
        roles=user.roles,
        team_ids=[str(team_id) for team_id in user.team_ids],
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
        await verify_without_user(payload.password.get_secret_value())
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")

    host = request.client.host if request.client else "unknown"
    attempts = await consume_login_attempt(organization, email, host)
    if attempts > LOGIN_MAX_ATTEMPTS:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many login attempts",
        )

    user = await User.find_one({"orgId": organization.id, "email": email})
    password = payload.password.get_secret_value()
    password_valid = (
        await verify_password(user.password_hash, password)
        if user is not None
        else await verify_without_user(password)
    )
    if user is None or not password_valid:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
    if not user.active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account awaiting administrator approval",
        )

    if password_needs_rehash(user.password_hash):
        await user.set({"passwordHash": await hash_password(password)})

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
            roles=[Role.ADMIN, Role.EMPLOYEE],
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
    except Exception:
        await organization.delete()
        raise

    cookie, csrf_token = await create_session(organization, user, request.app.state.settings)
    set_session_cookies(request, response, cookie, csrf_token)
    return SessionView(user=user_view(user), csrf_cookie=CSRF_COOKIE)


@router.post("/join", status_code=status.HTTP_201_CREATED)
async def join(payload: JoinInput) -> dict[str, str]:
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
    if await User.find_one({"orgId": organization.id, "email": email}) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Account already exists",
        )
    user = User(
        orgId=organization.id,
        email=email,
        passwordHash=await hash_password(payload.password.get_secret_value()),
        roles=[Role.EMPLOYEE],
        active=False,
    )
    try:
        await user.insert()
    except DuplicateKeyError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Account already exists",
        ) from error
    return {"status": "pending"}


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
