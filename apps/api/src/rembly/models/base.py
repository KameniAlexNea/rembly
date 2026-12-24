from datetime import UTC, datetime

from beanie import Document, PydanticObjectId
from pydantic import ConfigDict, Field


def utc_now() -> datetime:
    return datetime.now(UTC)


class TenantDocument(Document):
    org_id: PydanticObjectId = Field(alias="orgId")
    schema_version: int = Field(default=1, ge=1, alias="schemaVersion")
    created_at: datetime = Field(default_factory=utc_now, alias="createdAt")
    updated_at: datetime = Field(default_factory=utc_now, alias="updatedAt")

    model_config = ConfigDict(populate_by_name=True, use_enum_values=True)
