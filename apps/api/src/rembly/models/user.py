from enum import StrEnum

from beanie import PydanticObjectId
from pydantic import Field
from pydantic.networks import EmailStr
from pymongo import ASCENDING, IndexModel

from rembly.models.base import TenantDocument
from rembly.money import Money


class Role(StrEnum):
    EMPLOYEE = "employee"
    REVIEWER = "reviewer"
    MANAGER = "manager"
    FINANCE = "finance"
    ADMIN = "admin"


class User(TenantDocument):
    email: EmailStr
    password_hash: str = Field(alias="passwordHash", min_length=20)
    roles: list[Role] = Field(default_factory=lambda: [Role.EMPLOYEE], min_length=1)
    team_ids: list[PydanticObjectId] = Field(default_factory=list, alias="teamIds")
    spending_limit: Money | None = Field(default=None, alias="spendingLimit")
    spending_period_days: int | None = Field(default=None, alias="spendingPeriodDays", ge=1, le=366)
    allowed_category_ids: list[PydanticObjectId] | None = Field(
        default=None,
        alias="allowedCategoryIds",
    )
    allow_foreign_currency: bool | None = Field(default=None, alias="allowForeignCurrency")
    allow_international_expenses: bool | None = Field(
        default=None,
        alias="allowInternationalExpenses",
    )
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
