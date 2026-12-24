from pydantic import BaseModel, ConfigDict, Field, SecretStr
from pydantic.networks import EmailStr

from rembly.models.user import Role


class StrictInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class LoginInput(StrictInput):
    organization: str = Field(min_length=2, max_length=63, pattern=r"^[a-z0-9-]+$")
    email: EmailStr
    password: SecretStr = Field(min_length=1, max_length=1024)


class UserView(BaseModel):
    id: str
    org_id: str = Field(serialization_alias="orgId")
    email: EmailStr
    roles: list[Role]
    team_ids: list[str] = Field(serialization_alias="teamIds")
    active: bool


class SessionView(BaseModel):
    user: UserView
    csrf_cookie: str = Field(serialization_alias="csrfCookie")
