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
        "fastmail.com",
        "gmail.com",
        "googlemail.com",
        "gmx.com",
        "gmx.net",
        "hey.com",
        "hotmail.com",
        "icloud.com",
        "live.com",
        "mail.com",
        "me.com",
        "msn.com",
        "outlook.com",
        "proton.me",
        "protonmail.com",
        "tuta.com",
        "tutanota.com",
        "yahoo.co.uk",
        "yahoo.com",
        "yandex.com",
        "ymail.com",
    }
)
PUBLIC_EMAIL_PROVIDER_LABELS = frozenset(
    {
        "aol",
        "fastmail",
        "gmail",
        "googlemail",
        "gmx",
        "hey",
        "hotmail",
        "icloud",
        "live",
        "mail",
        "msn",
        "outlook",
        "proton",
        "protonmail",
        "tuta",
        "tutanota",
        "yahoo",
        "yandex",
        "ymail",
    }
)


def is_public_email_domain(domain: str) -> bool:
    return domain in PUBLIC_EMAIL_DOMAINS or domain.split(".", 1)[0] in PUBLIC_EMAIL_PROVIDER_LABELS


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


def normalize_siren(value: str) -> str:
    return re.sub(r"\s+", "", value)


def validate_siren(value: str) -> str:
    normalized = normalize_siren(value)
    if not is_valid_siren(normalized):
        raise ValueError("Enter a valid 9-digit SIREN")
    return normalized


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
    if is_public_email_domain(domain):
        raise ValueError(
            "Use your company's own domain (e.g. acme.com), "
            "not a public provider like Gmail or Yahoo"
        )
    return domain


class Organization(TenantDocument):
    siren: str = Field(min_length=9, max_length=9, pattern=r"^[0-9]{9}$")
    domain: str = Field(min_length=3, max_length=253)
    name: str = Field(min_length=1, max_length=120)
    locale: str = Field(default="en", pattern=r"^(en|fr)$")
    country: str = Field(default="FR", pattern=r"^[A-Z]{2}$")
    default_currency: str = Field(default="EUR", alias="defaultCurrency", pattern=r"^[A-Z]{3}$")
    allow_foreign_currency: bool = Field(default=True, alias="allowForeignCurrency")
    allow_international_expenses: bool = Field(default=True, alias="allowInternationalExpenses")
    llm_model: str = Field(default="", alias="llmModel", max_length=120)
    llm_api_key: str | None = Field(default=None, alias="llmApiKey", max_length=400)
    llm_api_base: str | None = Field(default=None, alias="llmApiBase", max_length=400)
    active: bool = True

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
