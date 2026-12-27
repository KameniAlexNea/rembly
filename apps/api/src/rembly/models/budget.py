from datetime import datetime
from enum import StrEnum

from beanie import PydanticObjectId
from pydantic import Field
from pymongo import ASCENDING, IndexModel

from rembly.models.base import TenantDocument
from rembly.money import Money


class BudgetStatus(StrEnum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class BudgetRequest(TenantDocument):
    owner_id: PydanticObjectId = Field(alias="ownerId")
    title: str = Field(min_length=1, max_length=120)
    purpose: str = Field(default="", max_length=1000)
    amount: Money
    currency: str = Field(default="EUR", pattern=r"^[A-Z]{3}$")
    status: BudgetStatus = BudgetStatus.PENDING
    decided_at: datetime | None = Field(default=None, alias="decidedAt")
    decided_by: PydanticObjectId | None = Field(default=None, alias="decidedBy")
    decision_note: str = Field(default="", alias="decisionNote")

    class Settings:
        name = "budgets"
        indexes = [
            IndexModel(
                [("orgId", ASCENDING), ("ownerId", ASCENDING)],
                name="budgets_org_owner",
            ),
            IndexModel(
                [("orgId", ASCENDING), ("status", ASCENDING)],
                name="budgets_org_status",
            ),
        ]
