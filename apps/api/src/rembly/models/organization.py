from beanie import PydanticObjectId
from pydantic import Field, field_validator
from pymongo import ASCENDING, IndexModel

from rembly.models.base import TenantDocument


def is_valid_siren(value: str) -> bool:
    if len(value) != 9 or not value.isdigit():
        return False
    total = 0
    for index, character in enumerate(reversed(value)):
        digit = int(character)
        if index % 2 == 1:
            digit *= 2
            if digit > 9:
                digit -= 9
        total += digit
    return total % 10 == 0


def validate_siren(value: str) -> str:
    if not is_valid_siren(value):
        raise ValueError("Enter a valid 9-digit SIREN")
    return value


class Organization(TenantDocument):
    siren: str = Field(min_length=9, max_length=9, pattern=r"^[0-9]{9}$")
    name: str = Field(min_length=1, max_length=120)
    locale: str = Field(default="en", pattern=r"^(en|fr)$")
    active: bool = True

    @field_validator("siren")
    @classmethod
    def validate_siren_field(cls, value: str) -> str:
        return validate_siren(value)

    class Settings:
        name = "organizations"
        indexes = [
            IndexModel([("siren", ASCENDING)], unique=True, name="organization_siren_unique"),
            IndexModel([("orgId", ASCENDING)], unique=True, name="organization_org_id_unique"),
        ]


def new_organization(*, siren: str, name: str, locale: str = "en") -> Organization:
    organization_id = PydanticObjectId()
    return Organization(
        id=organization_id,
        orgId=organization_id,
        siren=siren,
        name=name,
        locale=locale,
    )
