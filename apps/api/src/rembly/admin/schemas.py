from beanie import PydanticObjectId
from pydantic import BaseModel, ConfigDict, Field, field_validator
from pydantic.networks import EmailStr

from rembly.models.user import Role
from rembly.money import parse_amount


class StrictInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class CreateUserInput(StrictInput):
    email: EmailStr
    roles: list[Role] = Field(default_factory=lambda: [Role.EMPLOYEE], min_length=1)
    active: bool = True


class UpdateRolesInput(StrictInput):
    roles: list[Role] = Field(min_length=1)

    @field_validator("roles")
    @classmethod
    def validate_roles(cls, value: list[Role]) -> list[Role]:
        allowed = {Role.EMPLOYEE, Role.REVIEWER}
        if any(role not in allowed for role in value):
            raise ValueError("Only employee and reviewer roles can be assigned")
        return list(dict.fromkeys(value))


class UserPolicyInput(StrictInput):
    spending_limit: str | None = Field(default=None, alias="spendingLimit")
    spending_period_days: int | None = Field(
        default=None,
        alias="spendingPeriodDays",
        ge=1,
        le=366,
    )
    allowed_category_ids: list[PydanticObjectId] | None = Field(
        default=None,
        alias="allowedCategoryIds",
    )
    allow_foreign_currency: bool | None = Field(default=None, alias="allowForeignCurrency")
    allow_international_expenses: bool | None = Field(
        default=None,
        alias="allowInternationalExpenses",
    )

    @field_validator("spending_limit")
    @classmethod
    def validate_limit(cls, value: str | None) -> str | None:
        if value is not None:
            parse_amount(value)
        return value


class CreateTeamInput(StrictInput):
    name: str = Field(min_length=1, max_length=120)
    member_ids: list[PydanticObjectId] = Field(default_factory=list, alias="memberIds")
    manager_ids: list[PydanticObjectId] = Field(default_factory=list, alias="managerIds")


class PolicyInput(StrictInput):
    default_currency: str | None = Field(
        default=None,
        alias="defaultCurrency",
        pattern=r"^[A-Z]{3}$",
    )
    country: str | None = Field(default=None, pattern=r"^[A-Z]{2}$")
    allow_foreign_currency: bool | None = Field(default=None, alias="allowForeignCurrency")
    allow_international_expenses: bool | None = Field(
        default=None,
        alias="allowInternationalExpenses",
    )
    llm_model: str | None = Field(default=None, alias="llmModel", max_length=120)
    llm_api_key: str | None = Field(default=None, alias="llmApiKey", max_length=400)
    llm_api_base: str | None = Field(default=None, alias="llmApiBase", max_length=400)


class PolicyView(BaseModel):
    default_currency: str = Field(serialization_alias="defaultCurrency")
    country: str
    allow_foreign_currency: bool = Field(serialization_alias="allowForeignCurrency")
    allow_international_expenses: bool = Field(serialization_alias="allowInternationalExpenses")
    llm_model: str = Field(serialization_alias="llmModel", default="")
    llm_api_key_set: bool = Field(serialization_alias="llmApiKeySet", default=False)
    llm_api_key_hint: str | None = Field(serialization_alias="llmApiKeyHint", default=None)
    llm_api_base: str | None = Field(serialization_alias="llmApiBase", default=None)


class LlmTestView(BaseModel):
    ok: bool
    model: str
    detail: str


class OrganizationView(BaseModel):
    id: str
    siren: str
    domain: str
    name: str
    locale: str
    default_currency: str = Field(serialization_alias="defaultCurrency")
    active: bool


class TeamView(BaseModel):
    id: str
    name: str
    member_ids: list[str] = Field(serialization_alias="memberIds")
    manager_ids: list[str] = Field(serialization_alias="managerIds")
    active: bool
