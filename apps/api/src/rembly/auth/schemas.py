from typing import Literal

from beanie import PydanticObjectId
from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator, model_validator
from pydantic.networks import EmailStr

from rembly.models.organization import email_domain, validate_organization_domain, validate_siren
from rembly.models.user import Role


class StrictInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class LoginInput(StrictInput):
    email: EmailStr
    password: SecretStr = Field(min_length=12, max_length=1024)


class SelectTeamInput(StrictInput):
    team_id: PydanticObjectId = Field(alias="teamId")


class TeamOption(BaseModel):
    id: str
    name: str
    selected: bool = False


class RegisterInput(StrictInput):
    siren: str = Field(min_length=9, max_length=9, pattern=r"^[0-9]{9}$")
    organization_name: str = Field(alias="organizationName", min_length=1, max_length=120)
    domain: str = Field(min_length=3, max_length=253)
    email: EmailStr
    password: SecretStr = Field(min_length=12, max_length=1024)
    locale: Literal["en", "fr"] = "en"

    @field_validator("siren", mode="before")
    @classmethod
    def validate_siren_field(cls, value: object) -> str:
        if not isinstance(value, str):
            raise ValueError("Enter a valid 9-digit SIREN")
        return validate_siren(value)

    @field_validator("domain")
    @classmethod
    def validate_domain_field(cls, value: str) -> str:
        return validate_organization_domain(value)

    @model_validator(mode="after")
    def validate_email_domain(self) -> "RegisterInput":
        if email_domain(str(self.email)) != self.domain:
            raise ValueError("Email must use the company domain")
        return self


class UserView(BaseModel):
    id: str
    org_id: str = Field(serialization_alias="orgId")
    email: EmailStr
    roles: list[Role]
    team_ids: list[str] = Field(serialization_alias="teamIds")
    spending_limit: str | None = Field(serialization_alias="spendingLimit", default=None)
    spending_period_days: int | None = Field(
        serialization_alias="spendingPeriodDays",
        default=None,
    )
    allowed_category_ids: list[str] | None = Field(
        serialization_alias="allowedCategoryIds",
        default=None,
    )
    allow_foreign_currency: bool | None = Field(
        serialization_alias="allowForeignCurrency",
        default=None,
    )
    allow_international_expenses: bool | None = Field(
        serialization_alias="allowInternationalExpenses",
        default=None,
    )
    active: bool


class SessionView(BaseModel):
    user: UserView
    csrf_cookie: str = Field(serialization_alias="csrfCookie")
