from collections.abc import Awaitable, Callable
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status

from rembly.auth.context import AuthContext
from rembly.auth.sessions import (
    CSRF_COOKIE,
    SESSION_COOKIE,
    csrf_cookie_matches,
    hash_session_token,
    parse_session_cookie,
)
from rembly.models.base import utc_now
from rembly.models.organization import Organization
from rembly.models.session import AuthSession
from rembly.models.user import Role, User


async def get_auth_context(request: Request) -> AuthContext:
    cookie = request.cookies.get(SESSION_COOKIE)
    if not cookie:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")

    try:
        org_id, raw_token = parse_session_cookie(cookie, request.app.state.settings.session_secret)
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
        ) from error

    session = await AuthSession.find_one(
        {
            "orgId": org_id,
            "sessionHash": hash_session_token(raw_token),
            "expiresAt": {"$gt": utc_now()},
        }
    )
    if session is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")

    user = await User.find_one({"_id": session.user_id, "orgId": org_id, "active": True})
    organization = await Organization.find_one({"_id": org_id, "orgId": org_id, "active": True})
    if user is None or organization is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")

    return AuthContext(organization=organization, user=user)


def require_roles(*roles: Role) -> Callable[[AuthContext], Awaitable[AuthContext]]:
    async def dependency(context: Annotated[AuthContext, Depends(get_auth_context)]) -> AuthContext:
        if not roles or not any(role in context.user.roles for role in roles):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden")
        return context

    return dependency


async def require_csrf(request: Request) -> None:
    if not csrf_cookie_matches(
        request.cookies.get(CSRF_COOKIE),
        request.headers.get("X-CSRF-Token"),
    ):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid CSRF token")


Authenticated = Annotated[AuthContext, Depends(get_auth_context)]
Admin = Annotated[AuthContext, Depends(require_roles(Role.ADMIN))]
Reviewer = Annotated[AuthContext, Depends(require_roles(Role.ADMIN, Role.REVIEWER))]
