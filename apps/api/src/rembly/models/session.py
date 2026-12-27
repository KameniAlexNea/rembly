from datetime import datetime

from beanie import PydanticObjectId
from pydantic import Field
from pymongo import ASCENDING, IndexModel

from rembly.models.base import TenantDocument


class AuthSession(TenantDocument):
    user_id: PydanticObjectId = Field(alias="userId")
    session_hash: str = Field(alias="sessionHash", min_length=64, max_length=64)
    expires_at: datetime = Field(alias="expiresAt")
    last_seen_at: datetime = Field(alias="lastSeenAt")

    class Settings:
        name = "auth_sessions"
        indexes = [
            IndexModel(
                [("orgId", ASCENDING), ("sessionHash", ASCENDING)],
                unique=True,
                name="sessions_org_hash_unique",
            ),
            IndexModel(
                [("expiresAt", ASCENDING)],
                expireAfterSeconds=0,
                name="sessions_expiry_ttl",
            ),
        ]


class LoginAttempt(TenantDocument):
    attempt_key: str = Field(alias="attemptKey", min_length=64, max_length=64)
    attempt_count: int = Field(alias="count", ge=1)
    window_expires_at: datetime = Field(alias="windowExpiresAt")

    class Settings:
        name = "login_attempts"
        indexes = [
            IndexModel(
                [("orgId", ASCENDING), ("attemptKey", ASCENDING)],
                unique=True,
                name="login_attempts_org_key_unique",
            ),
            IndexModel(
                [("windowExpiresAt", ASCENDING)],
                expireAfterSeconds=0,
                name="login_attempts_window_ttl",
            ),
        ]
