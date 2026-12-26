import hashlib
import hmac
import secrets
from datetime import timedelta

from beanie import PydanticObjectId
from bson.errors import InvalidId

from rembly.config import Settings
from rembly.models.base import utc_now
from rembly.models.organization import Organization
from rembly.models.session import AuthSession
from rembly.models.user import User

SESSION_COOKIE = "rembly_session"
CSRF_COOKIE = "rembly_csrf"


def hash_session_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode()).hexdigest()


def _sign_session(org_id: PydanticObjectId, raw_token: str, secret: str) -> str:
    payload = f"{org_id}.{raw_token}"
    signature = hmac.digest(secret.encode(), payload.encode(), "sha256").hex()
    return f"{payload}.{signature}"


def parse_session_cookie(cookie: str, secret: str) -> tuple[PydanticObjectId, str]:
    try:
        org_value, raw_token, signature = cookie.split(".", 2)
        payload = f"{org_value}.{raw_token}"
    except ValueError as error:
        raise ValueError("invalid session cookie") from error

    expected = hmac.digest(secret.encode(), payload.encode(), "sha256").hex()
    if not hmac.compare_digest(signature, expected):
        raise ValueError("invalid session cookie")
    try:
        return PydanticObjectId(org_value), raw_token
    except InvalidId as error:
        raise ValueError("invalid session cookie") from error


async def create_session(
    organization: Organization,
    user: User,
    settings: Settings,
) -> tuple[str, str]:
    if organization.id is None or user.id is None:
        raise RuntimeError("persisted organization and user are required")

    raw_token = secrets.token_urlsafe(32)
    csrf_token = secrets.token_urlsafe(32)
    now = utc_now()
    await AuthSession(
        orgId=organization.id,
        userId=user.id,
        sessionHash=hash_session_token(raw_token),
        expiresAt=now + timedelta(hours=settings.session_ttl_hours),
        lastSeenAt=now,
    ).insert()
    return _sign_session(organization.id, raw_token, settings.session_secret), csrf_token


def csrf_cookie_matches(cookie: str | None, header: str | None) -> bool:
    return bool(cookie and header and hmac.compare_digest(cookie, header))
