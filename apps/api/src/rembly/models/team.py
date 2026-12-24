from beanie import PydanticObjectId
from pydantic import Field
from pymongo import ASCENDING, IndexModel

from rembly.models.base import TenantDocument


class Team(TenantDocument):
    name: str = Field(min_length=1, max_length=120)
    member_ids: list[PydanticObjectId] = Field(default_factory=list, alias="memberIds")
    manager_ids: list[PydanticObjectId] = Field(default_factory=list, alias="managerIds")
    active: bool = True

    class Settings:
        name = "teams"
        indexes = [
            IndexModel(
                [("orgId", ASCENDING), ("name", ASCENDING)],
                unique=True,
                name="teams_org_name_unique",
            ),
        ]
