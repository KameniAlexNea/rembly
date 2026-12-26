import re

from beanie import PydanticObjectId
from pydantic import Field, field_validator
from pymongo import ASCENDING, IndexModel

from rembly.models.base import TenantDocument

DOMAIN_PATTERN = re.compile(
    r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)+$"
)
PUBLIC_EMAIL_DOMAINS = frozenset(
    {
        "aol.com",
        "gmail.com",
        "googlemail.com",
        "gmx.com",
        "hotmail.com",
        "icloud.com",
        "live.com",
        "mail.com",
        "outlook.com",
        "proton.me",
        "protonmail.com",
        "yahoo.com",
        "yandex.com",
    }
)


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


def email_domain(email: str) -> str:
    _, separator, domain = email.strip().rpartition("@")
    return domain.casefold() if separator else ""


def validate_organization_domain(value: str) -> str:
    domain = value.strip().casefold()
    if domain.startswith("@"):
        domain = domain[1:]
    if len(domain) > 253 or not DOMAIN_PATTERN.fullmatch(domain):
        raise ValueError("Enter a valid company email domain")
    tld = domain.rsplit(".", 1)[-1]
    if len(tld) < 2 or not tld.isalpha():
        raise ValueError("Enter a valid company email domain")
    if domain in PUBLIC_EMAIL_DOMAINS:
        raise ValueError("Use your company email domain, not a public email provider")
    return domain


class Organization(TenantDocument):
    siren: str = Field(min_length=9, max_length=9, pattern=r"^[0-9]{9}$")
    domain: str = Field(min_length=3, max_length=253)
    name: str = Field(min_length=1, max_length=120)
    locale: str = Field(default="en", pattern=r"^(en|fr)$")
    active: bool = True

    @field_validator("siren")
    @classmethod
    def validate_siren_field(cls, value: str) -> str:
        return validate_siren(value)

    @field_validator("domain")
    @classmethod
    def validate_domain_field(cls, value: str) -> str:
        return validate_organization_domain(value)

    class Settings:
        name = "organizations"
        indexes = [
            IndexModel([("siren", ASCENDING)], unique=True, name="organization_siren_unique"),
            IndexModel([("domain", ASCENDING)], unique=True, name="organization_domain_unique"),
            IndexModel([("orgId", ASCENDING)], unique=True, name="organization_org_id_unique"),
        ]


def new_organization(*, siren: str, name: str, domain: str, locale: str = "en") -> Organization:
    organization_id = PydanticObjectId()
    return Organization(
        id=organization_id,
        orgId=organization_id,
        siren=siren,
        domain=domain,
        name=name,
        locale=locale,
    )
