from enum import StrEnum

from beanie import PydanticObjectId
from pydantic import Field
from pydantic.networks import EmailStr
from pymongo import ASCENDING, IndexModel

from rembly.models.base import TenantDocument


class Role(StrEnum):
    EMPLOYEE = "employee"
    MANAGER = "manager"
    FINANCE = "finance"
    ADMIN = "admin"


class User(TenantDocument):
    email: EmailStr
    password_hash: str = Field(alias="passwordHash", min_length=20)
    roles: list[Role] = Field(default_factory=lambda: [Role.EMPLOYEE], min_length=1)
    team_ids: list[PydanticObjectId] = Field(default_factory=list, alias="teamIds")
    active: bool = True

    class Settings:
        name = "users"
        indexes = [
            IndexModel(
                [("orgId", ASCENDING), ("email", ASCENDING)],
                unique=True,
                name="users_org_email_unique",
            ),
            IndexModel([("orgId", ASCENDING), ("active", ASCENDING)], name="users_org_active"),
        ]
