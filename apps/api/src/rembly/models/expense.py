from datetime import date, datetime
from enum import StrEnum

from beanie import PydanticObjectId
from pydantic import Field
from pymongo import ASCENDING, IndexModel

from rembly.models.base import TenantDocument
from rembly.money import Money


class ExpenseStatus(StrEnum):
    DRAFT = "draft"
    SUBMITTED = "submitted"
    APPROVED = "approved"
    REJECTED = "rejected"
    REIMBURSED = "reimbursed"


class Expense(TenantDocument):
    owner_id: PydanticObjectId = Field(alias="ownerId")
    report_id: PydanticObjectId | None = Field(default=None, alias="reportId")
    receipt_id: PydanticObjectId | None = Field(default=None, alias="receiptId")
    title: str = Field(min_length=1, max_length=120)
    spent_on: date = Field(alias="date")
    category_id: PydanticObjectId = Field(alias="categoryId")
    amount: Money
    currency: str = Field(default="EUR", pattern=r"^[A-Z]{3}$")
    description: str = Field(default="", max_length=1000)
    status: ExpenseStatus = ExpenseStatus.DRAFT
    submitted_at: datetime | None = Field(default=None, alias="submittedAt")
    decided_at: datetime | None = Field(default=None, alias="decidedAt")
    decided_by: PydanticObjectId | None = Field(default=None, alias="decidedBy")

    class Settings:
        name = "expenses"
        indexes = [
            IndexModel(
                [("orgId", ASCENDING), ("ownerId", ASCENDING), ("date", ASCENDING)],
                name="expenses_org_owner_date",
            ),
            IndexModel(
                [("orgId", ASCENDING), ("reportId", ASCENDING)],
                name="expenses_org_report",
            ),
        ]
