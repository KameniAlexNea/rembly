from typing import Any

from beanie import PydanticObjectId
from pydantic import Field
from pymongo import ASCENDING, IndexModel

from rembly.models.base import TenantDocument


class ReceiptFile(TenantDocument):
    owner_id: PydanticObjectId = Field(alias="ownerId")
    filename: str = Field(min_length=1, max_length=255)
    content_type: str = Field(alias="contentType")
    size: int = Field(ge=1)
    sha256: str = Field(min_length=64, max_length=64)
    gridfs_id: PydanticObjectId = Field(alias="gridfsId")
    extraction: dict[str, Any] | None = None

    class Settings:
        name = "receipts"
        indexes = [
            IndexModel(
                [("orgId", ASCENDING), ("ownerId", ASCENDING)],
                name="receipts_org_owner",
            ),
        ]
