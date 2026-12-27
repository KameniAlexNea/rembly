from datetime import date, datetime
from enum import StrEnum

from beanie import PydanticObjectId
from pydantic import BaseModel, ConfigDict, Field
from pymongo import ASCENDING, IndexModel

from rembly.models.base import TenantDocument


class ReportStatus(StrEnum):
    DRAFT = "draft"
    SUBMITTED = "submitted"
    APPROVED = "approved"
    REJECTED = "rejected"
    REIMBURSED = "reimbursed"


class ReportEventType(StrEnum):
    CREATED = "created"
    SUBMITTED = "submitted"
    APPROVED = "approved"
    REJECTED = "rejected"
    REIMBURSED = "reimbursed"


class ReportEvent(BaseModel):
    type: ReportEventType
    at: datetime
    actor_id: PydanticObjectId | None = Field(default=None, alias="actorId")
    note: str = Field(default="", max_length=1000)

    model_config = ConfigDict(populate_by_name=True, use_enum_values=True)


class ExpenseReport(TenantDocument):
    owner_id: PydanticObjectId = Field(alias="ownerId")
    title: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=1000)
    period_start: date | None = Field(default=None, alias="periodStart")
    period_end: date | None = Field(default=None, alias="periodEnd")
    status: ReportStatus = ReportStatus.DRAFT
    validator_id: PydanticObjectId | None = Field(default=None, alias="validatorId")
    submitted_at: datetime | None = Field(default=None, alias="submittedAt")
    decided_at: datetime | None = Field(default=None, alias="decidedAt")
    decided_by: PydanticObjectId | None = Field(default=None, alias="decidedBy")
    decision_note: str = Field(default="", alias="decisionNote", max_length=1000)
    events: list[ReportEvent] = Field(default_factory=list)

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
            IndexModel(
                [("orgId", ASCENDING), ("validatorId", ASCENDING)],
                name="reports_org_validator",
            ),
        ]
