from beanie import PydanticObjectId
from pydantic import BaseModel, ConfigDict, Field, SecretStr
from pydantic.networks import EmailStr

from rembly.models.user import Role


class StrictInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class CreateUserInput(StrictInput):
    email: EmailStr
    password: SecretStr = Field(min_length=12, max_length=1024)
    roles: list[Role] = Field(default_factory=lambda: [Role.EMPLOYEE], min_length=1)
    active: bool = True


class CreateTeamInput(StrictInput):
    name: str = Field(min_length=1, max_length=120)
    member_ids: list[PydanticObjectId] = Field(default_factory=list, alias="memberIds")
    manager_ids: list[PydanticObjectId] = Field(default_factory=list, alias="managerIds")


class OrganizationView(BaseModel):
    id: str
    siren: str
    domain: str
    name: str
    locale: str
    active: bool


class TeamView(BaseModel):
    id: str
    name: str
    member_ids: list[str] = Field(serialization_alias="memberIds")
    manager_ids: list[str] = Field(serialization_alias="managerIds")
    active: bool
