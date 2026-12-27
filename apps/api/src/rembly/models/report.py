from datetime import date, datetime
from enum import StrEnum

from beanie import PydanticObjectId
from pydantic import Field
from pymongo import ASCENDING, IndexModel

from rembly.models.base import TenantDocument


class ReportStatus(StrEnum):
    DRAFT = "draft"
    SUBMITTED = "submitted"
    APPROVED = "approved"
    REJECTED = "rejected"
    REIMBURSED = "reimbursed"


class ExpenseReport(TenantDocument):
    owner_id: PydanticObjectId = Field(alias="ownerId")
    title: str = Field(min_length=1, max_length=120)
    period_start: date | None = Field(default=None, alias="periodStart")
    period_end: date | None = Field(default=None, alias="periodEnd")
    status: ReportStatus = ReportStatus.DRAFT
    submitted_at: datetime | None = Field(default=None, alias="submittedAt")
    decided_at: datetime | None = Field(default=None, alias="decidedAt")
    decided_by: PydanticObjectId | None = Field(default=None, alias="decidedBy")
    decision_note: str = Field(default="", alias="decisionNote", max_length=1000)

    class Settings:
        name = "expense_reports"
        indexes = [
            IndexModel(
                [("orgId", ASCENDING), ("ownerId", ASCENDING)],
                name="reports_org_owner",
            ),
            IndexModel(
                [("orgId", ASCENDING), ("status", ASCENDING)],
                name="reports_org_status",
            ),
        ]
