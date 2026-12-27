import datetime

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
    description: str = Field(default="", max_length=500)
    requires_receipt: bool = Field(default=True, alias="requiresReceipt")
    max_amount: str | None = Field(default=None, alias="maxAmount")

    @field_validator("max_amount")
    @classmethod
    def validate_max_amount(cls, value: str | None) -> str | None:
        return None if value is None else _validated_amount(value)


class CategoryUpdateInput(StrictInput):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    description: str | None = Field(default=None, max_length=500)
    requires_receipt: bool | None = Field(default=None, alias="requiresReceipt")
    max_amount: str | None = Field(default=None, alias="maxAmount")
    active: bool | None = None

    @field_validator("max_amount")
    @classmethod
    def validate_max_amount(cls, value: str | None) -> str | None:
        return None if value is None else _validated_amount(value)


class CategoryView(BaseModel):
    id: str
    name: str
    description: str
    requires_receipt: bool = Field(serialization_alias="requiresReceipt")
    max_amount: str | None = Field(serialization_alias="maxAmount", default=None)
    active: bool


class ExpenseInput(StrictInput):
    title: str = Field(min_length=1, max_length=120)
    date: datetime.date
    category_id: PydanticObjectId = Field(alias="categoryId")
    amount: str
    currency: str = Field(default="EUR", pattern=r"^[A-Z]{3}$")
    description: str = Field(default="", max_length=1000)
    report_id: PydanticObjectId | None = Field(default=None, alias="reportId")
    receipt_id: PydanticObjectId | None = Field(default=None, alias="receiptId")

    @field_validator("amount")
    @classmethod
    def validate_amount(cls, value: str) -> str:
        return _validated_amount(value)


class ExpenseUpdateInput(StrictInput):
    title: str | None = Field(default=None, min_length=1, max_length=120)
    date: datetime.date | None = None
    category_id: PydanticObjectId | None = Field(default=None, alias="categoryId")
    amount: str | None = None
    currency: str | None = Field(default=None, pattern=r"^[A-Z]{3}$")
    description: str | None = Field(default=None, max_length=1000)
    receipt_id: PydanticObjectId | None = Field(default=None, alias="receiptId")

    @field_validator("amount")
    @classmethod
    def validate_amount(cls, value: str | None) -> str | None:
        return None if value is None else _validated_amount(value)


class ExpenseView(BaseModel):
    id: str
    title: str
    date: datetime.date
    category_id: str = Field(serialization_alias="categoryId")
    category_name: str = Field(serialization_alias="categoryName")
    amount: str
    currency: str
    description: str
    status: str
    report_id: str | None = Field(serialization_alias="reportId", default=None)
    receipt_id: str | None = Field(serialization_alias="receiptId", default=None)


class ReportInput(StrictInput):
    title: str = Field(min_length=1, max_length=120)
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
    period_start: datetime.date | None = Field(default=None, alias="periodStart")
    period_end: datetime.date | None = Field(default=None, alias="periodEnd")


class DecisionInput(StrictInput):
    note: str = Field(default="", max_length=1000)


class ReportSummaryView(BaseModel):
    id: str
    title: str
    period_start: datetime.date | None = Field(serialization_alias="periodStart", default=None)
    period_end: datetime.date | None = Field(serialization_alias="periodEnd", default=None)
    status: str
    expense_count: int = Field(serialization_alias="expenseCount")
    total: str
    owner_email: str | None = Field(serialization_alias="ownerEmail", default=None)
    decision_note: str = Field(serialization_alias="decisionNote", default="")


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
    warnings: list[str] = Field(default_factory=list)
