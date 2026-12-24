from beanie import PydanticObjectId
from pydantic import Field
from pymongo import ASCENDING, IndexModel

from rembly.models.base import TenantDocument


class Organization(TenantDocument):
    slug: str = Field(min_length=2, max_length=63, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
    name: str = Field(min_length=1, max_length=120)
    locale: str = Field(default="en", pattern=r"^(en|fr)$")
    active: bool = True

    class Settings:
        name = "organizations"
        indexes = [
            IndexModel([("slug", ASCENDING)], unique=True, name="organization_slug_unique"),
            IndexModel([("orgId", ASCENDING)], unique=True, name="organization_org_id_unique"),
        ]


def new_organization(*, slug: str, name: str, locale: str = "en") -> Organization:
    organization_id = PydanticObjectId()
    return Organization(
        id=organization_id,
        orgId=organization_id,
        slug=slug,
        name=name,
        locale=locale,
    )
