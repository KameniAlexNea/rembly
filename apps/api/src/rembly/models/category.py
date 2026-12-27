from pydantic import Field
from pymongo import ASCENDING, IndexModel

from rembly.models.base import TenantDocument
from rembly.money import Money


class Category(TenantDocument):
    name: str = Field(min_length=1, max_length=80)
    description: str = Field(default="", max_length=500)
    requires_receipt: bool = Field(default=True, alias="requiresReceipt")
    max_amount: Money | None = Field(default=None, alias="maxAmount")
    active: bool = True

    class Settings:
        name = "categories"
        indexes = [
            IndexModel(
                [("orgId", ASCENDING), ("name", ASCENDING)],
                unique=True,
                name="categories_org_name_unique",
            ),
        ]
