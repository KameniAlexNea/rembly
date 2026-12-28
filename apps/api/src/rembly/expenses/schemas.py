import datetime
from typing import Literal

from beanie import PydanticObjectId
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from rembly.money import parse_amount


class StrictInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


def _validated_amount(value: str) -> str:
    parse_amount(value)
    return value


class CategoryInput(StrictInput):
    name: str = Field(min_length=1, max_length=80)
    description: str = Field(default="", max_length=2000)
    requires_receipt: bool = Field(default=True, alias="requiresReceipt")
    max_amount: str | None = Field(default=None, alias="maxAmount")
    period_max_amount: str | None = Field(default=None, alias="periodMaxAmount")
    period_days: int | None = Field(default=None, alias="periodDays", ge=1, le=366)

    @field_validator("max_amount", "period_max_amount")
    @classmethod
    def validate_amounts(cls, value: str | None) -> str | None:
        return None if value is None else _validated_amount(value)

    @model_validator(mode="after")
    def validate_period_limit(self) -> "CategoryInput":
        if (self.period_max_amount is None) != (self.period_days is None):
            raise ValueError("Set both periodMaxAmount and periodDays")
        return self


class CategoryUpdateInput(StrictInput):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    description: str | None = Field(default=None, max_length=2000)
    requires_receipt: bool | None = Field(default=None, alias="requiresReceipt")
    max_amount: str | None = Field(default=None, alias="maxAmount")
    period_max_amount: str | None = Field(default=None, alias="periodMaxAmount")
    period_days: int | None = Field(default=None, alias="periodDays", ge=1, le=366)
    active: bool | None = None

    @field_validator("max_amount", "period_max_amount")
    @classmethod
    def validate_amounts(cls, value: str | None) -> str | None:
        return None if value is None else _validated_amount(value)


class CategoryView(BaseModel):
    id: str
    name: str
    description: str
    requires_receipt: bool = Field(serialization_alias="requiresReceipt")
    max_amount: str | None = Field(serialization_alias="maxAmount", default=None)
    period_max_amount: str | None = Field(serialization_alias="periodMaxAmount", default=None)
    period_days: int | None = Field(serialization_alias="periodDays", default=None)
    active: bool


class MileageInput(StrictInput):
    rate_id: PydanticObjectId = Field(alias="rateId")
    distance_km: str = Field(alias="distanceKm")

    @field_validator("distance_km")
    @classmethod
    def validate_distance(cls, value: str) -> str:
        return _validated_amount(value)


class MileageRateInput(StrictInput):
    name: str = Field(min_length=1, max_length=80)
    rate_per_km: str = Field(alias="ratePerKm")
    active: bool = True

    @field_validator("rate_per_km")
    @classmethod
    def validate_rate(cls, value: str) -> str:
        return _validated_amount(value)


class MileageRateUpdateInput(StrictInput):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    rate_per_km: str | None = Field(default=None, alias="ratePerKm")
    active: bool | None = None

    @field_validator("rate_per_km")
    @classmethod
    def validate_rate(cls, value: str | None) -> str | None:
        return None if value is None else _validated_amount(value)


class MileageRateView(BaseModel):
    id: str
    name: str
    rate_per_km: str = Field(serialization_alias="ratePerKm")
    active: bool


class ExpenseInput(StrictInput):
    title: str = Field(min_length=1, max_length=120)
    date: datetime.date
    category_id: PydanticObjectId = Field(alias="categoryId")
    amount: str | None = None
    currency: str = Field(default="EUR", pattern=r"^[A-Z]{3}$")
    description: str = Field(default="", max_length=1000)
    country: str | None = Field(default=None, pattern=r"^[A-Z]{2}$")
    report_id: PydanticObjectId | None = Field(default=None, alias="reportId")
    receipt_id: PydanticObjectId | None = Field(default=None, alias="receiptId")
    budget_id: PydanticObjectId | None = Field(default=None, alias="budgetId")
    mileage: MileageInput | None = None

    @field_validator("amount")
    @classmethod
    def validate_amount(cls, value: str | None) -> str | None:
        return None if value is None else _validated_amount(value)

    @model_validator(mode="after")
    def validate_amount_or_mileage(self) -> "ExpenseInput":
        if self.mileage is not None and self.amount is not None:
            raise ValueError("Provide either amount or mileage")
        if self.mileage is None and self.amount is None:
            raise ValueError("Amount is required")
        return self


class ExpenseUpdateInput(StrictInput):
    title: str | None = Field(default=None, min_length=1, max_length=120)
    date: datetime.date | None = None
    category_id: PydanticObjectId | None = Field(default=None, alias="categoryId")
    amount: str | None = None
    currency: str | None = Field(default=None, pattern=r"^[A-Z]{3}$")
    description: str | None = Field(default=None, max_length=1000)
    country: str | None = Field(default=None, pattern=r"^[A-Z]{2}$")
    receipt_id: PydanticObjectId | None = Field(default=None, alias="receiptId")
    budget_id: PydanticObjectId | None = Field(default=None, alias="budgetId")
    mileage: MileageInput | None = None

    @field_validator("amount")
    @classmethod
    def validate_amount(cls, value: str | None) -> str | None:
        return None if value is None else _validated_amount(value)


class ExpenseSubmitInput(StrictInput):
    expense_ids: list[PydanticObjectId] = Field(
        alias="expenseIds",
        min_length=1,
        max_length=200,
    )


class ExpenseView(BaseModel):
    id: str
    title: str
    date: datetime.date
    category_id: str = Field(serialization_alias="categoryId")
    category_name: str = Field(serialization_alias="categoryName")
    amount: str
    currency: str
    description: str
    country: str | None = None
    status: str
    report_id: str | None = Field(serialization_alias="reportId", default=None)
    receipt_id: str | None = Field(serialization_alias="receiptId", default=None)
    budget_id: str | None = Field(serialization_alias="budgetId", default=None)
    mileage_rate_id: str | None = Field(serialization_alias="mileageRateId", default=None)
    mileage_rate: str | None = Field(serialization_alias="mileageRate", default=None)
    distance_km: str | None = Field(serialization_alias="distanceKm", default=None)


class ReportInput(StrictInput):
    title: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=1000)
    period_start: datetime.date | None = Field(default=None, alias="periodStart")
    period_end: datetime.date | None = Field(default=None, alias="periodEnd")

    @model_validator(mode="after")
    def validate_period(self) -> "ReportInput":
        if (
            self.period_start is not None
            and self.period_end is not None
            and self.period_end < self.period_start
        ):
            raise ValueError("Period end must be after period start")
        return self


class ReportUpdateInput(StrictInput):
    title: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=1000)
    period_start: datetime.date | None = Field(default=None, alias="periodStart")
    period_end: datetime.date | None = Field(default=None, alias="periodEnd")


class DecisionInput(StrictInput):
    note: str = Field(default="", max_length=1000)


class ExpenseDecisionInput(StrictInput):
    decision: Literal["approve", "reject"]
    note: str = Field(default="", max_length=1000)


class ReportEventView(BaseModel):
    type: str
    at: datetime.datetime
    actor_email: str | None = Field(serialization_alias="actorEmail", default=None)
    note: str = ""


class ReportSummaryView(BaseModel):
    id: str
    title: str
    description: str = ""
    period_start: datetime.date | None = Field(serialization_alias="periodStart", default=None)
    period_end: datetime.date | None = Field(serialization_alias="periodEnd", default=None)
    status: str
    expense_count: int = Field(serialization_alias="expenseCount")
    total: str
    reimbursable_total: str = Field(serialization_alias="reimbursableTotal", default="0.00")
    owner_email: str | None = Field(serialization_alias="ownerEmail", default=None)
    validator_email: str | None = Field(serialization_alias="validatorEmail", default=None)
    decided_at: datetime.datetime | None = Field(serialization_alias="decidedAt", default=None)
    decided_by_email: str | None = Field(serialization_alias="decidedByEmail", default=None)
    decision_note: str = Field(serialization_alias="decisionNote", default="")
    events: list[ReportEventView] = Field(default_factory=list)


class ReportDetailView(ReportSummaryView):
    expenses: list[ExpenseView] = Field(default_factory=list)


class ReceiptView(BaseModel):
    id: str
    filename: str
    content_type: str = Field(serialization_alias="contentType")
    size: int


class ExtractionView(BaseModel):
    receipt_id: str = Field(serialization_alias="receiptId")
    engine: str
    title: str
    date: datetime.date
    amount: str | None = None
    currency: str
    category_id: str | None = Field(serialization_alias="categoryId", default=None)
    description: str
    country: str | None = None
    warnings: list[str] = Field(default_factory=list)
