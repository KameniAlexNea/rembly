import csv
import datetime
import io
from collections import defaultdict
from datetime import timedelta
from decimal import Decimal
from typing import Annotated

from beanie import PydanticObjectId
from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile, status
from fastapi.responses import Response
from pymongo.errors import DuplicateKeyError

from rembly.auth.dependencies import Admin, Authenticated, Reviewer, require_csrf
from rembly.config import Settings
from rembly.database import get_mongo
from rembly.expenses.extraction import (
    CategorySpec,
    ExtractionPolicy,
    extract_expense,
    llm_settings,
)
from rembly.expenses.schemas import (
    CategoryInput,
    CategoryUpdateInput,
    CategoryView,
    DecisionInput,
    ExpenseDecisionInput,
    ExpenseInput,
    ExpenseSubmitInput,
    ExpenseUpdateInput,
    ExpenseView,
    ExtractionView,
    MileageRateInput,
    MileageRateUpdateInput,
    MileageRateView,
    ReceiptView,
    ReportDetailView,
    ReportEventView,
    ReportInput,
    ReportSummaryView,
    ReportUpdateInput,
)
from rembly.expenses.storage import (
    MAX_RECEIPT_BYTES,
    detect_media_type,
    digest,
    load_receipt,
    sanitize_filename,
    store_receipt,
)
from rembly.models.base import utc_now
from rembly.models.budget import BudgetRequest, BudgetStatus
from rembly.models.category import Category
from rembly.models.expense import Expense, ExpenseStatus
from rembly.models.mileage import MileageRate
from rembly.models.organization import Organization
from rembly.models.receipt import ReceiptFile
from rembly.models.report import ExpenseReport, ReportEvent, ReportEventType, ReportStatus
from rembly.models.team import Team
from rembly.models.user import Role, User
from rembly.money import Money, format_amount, parse_amount

router = APIRouter(tags=["expenses"])


def require_org_id(context: Authenticated) -> PydanticObjectId:
    if context.organization.id is None:
        raise RuntimeError("persisted organization is required")
    return context.organization.id


def require_user_id(context: Authenticated) -> PydanticObjectId:
    if context.user.id is None:
        raise RuntimeError("persisted user is required")
    return context.user.id


def category_view(category: Category) -> CategoryView:
    if category.id is None:
        raise RuntimeError("persisted category is required")
    return CategoryView(
        id=str(category.id),
        name=category.name,
        description=category.description,
        requires_receipt=category.requires_receipt,
        max_amount=format_amount(category.max_amount) if category.max_amount is not None else None,
        period_max_amount=format_amount(category.period_max_amount)
        if category.period_max_amount is not None
        else None,
        period_days=category.period_days,
        active=category.active,
    )


def expense_view(expense: Expense, category_name: str) -> ExpenseView:
    if expense.id is None:
        raise RuntimeError("persisted expense is required")
    return ExpenseView(
        id=str(expense.id),
        title=expense.title,
        date=expense.spent_on,
        category_id=str(expense.category_id),
        category_name=category_name,
        amount=format_amount(expense.amount),
        currency=expense.currency,
        description=expense.description,
        country=expense.country,
        status=str(expense.status),
        report_id=str(expense.report_id) if expense.report_id is not None else None,
        receipt_id=str(expense.receipt_id) if expense.receipt_id is not None else None,
        budget_id=str(expense.budget_id) if expense.budget_id is not None else None,
        mileage_rate_id=str(expense.mileage_rate_id)
        if expense.mileage_rate_id is not None
        else None,
        mileage_rate=format_amount(expense.mileage_rate)
        if expense.mileage_rate is not None
        else None,
        distance_km=format_amount(expense.distance_km) if expense.distance_km is not None else None,
    )


async def category_names(org_id: PydanticObjectId) -> dict[PydanticObjectId, str]:
    categories = await Category.find({"orgId": org_id}).to_list()
    return {category.id: category.name for category in categories if category.id is not None}


def total_of(expenses: list[Expense]) -> str:
    total = sum((expense.amount.to_decimal() for expense in expenses), Decimal("0"))
    return str(total.quantize(Decimal("0.01")))


REIMBURSABLE_STATUSES = frozenset(
    {ExpenseStatus.APPROVED.value, ExpenseStatus.REIMBURSED.value},
)


def reimbursable_of(expenses: list[Expense]) -> str:
    return total_of(
        [expense for expense in expenses if str(expense.status) in REIMBURSABLE_STATUSES]
    )


async def user_emails(
    org_id: PydanticObjectId,
    user_ids: set[PydanticObjectId],
) -> dict[PydanticObjectId, str]:
    identified = {user_id for user_id in user_ids if user_id is not None}
    if not identified:
        return {}
    users = await User.find({"_id": {"$in": list(identified)}, "orgId": org_id}).to_list()
    return {user.id: str(user.email) for user in users if user.id is not None}


_LEGACY_EVENT_TYPES: dict[str, ReportEventType] = {
    ReportStatus.APPROVED.value: ReportEventType.APPROVED,
    ReportStatus.REJECTED.value: ReportEventType.REJECTED,
    ReportStatus.REIMBURSED.value: ReportEventType.REIMBURSED,
}


def report_events(report: ExpenseReport) -> list[ReportEvent]:
    """Return the persisted history, rebuilding it for reports created before events existed."""
    if report.events:
        return list(report.events)
    events = [
        ReportEvent(
            type=ReportEventType.CREATED,
            at=report.created_at,
            actorId=report.owner_id,
        ),
    ]
    if report.submitted_at is not None:
        events.append(
            ReportEvent(
                type=ReportEventType.SUBMITTED,
                at=report.submitted_at,
                actorId=report.owner_id,
            ),
        )
    decided_type = _LEGACY_EVENT_TYPES.get(str(report.status))
    if decided_type is not None and report.decided_at is not None and report.decided_by is not None:
        note = report.decision_note if decided_type is not ReportEventType.REIMBURSED else ""
        events.append(
            ReportEvent(
                type=decided_type,
                at=report.decided_at,
                actorId=report.decided_by,
                note=note,
            ),
        )
    return events


def report_events_payload(report: ExpenseReport, event: ReportEvent) -> list[dict[str, object]]:
    events = [*report_events(report), event]
    return [item.model_dump(by_alias=True) for item in events]


def report_emails_needed(reports: list[ExpenseReport]) -> set[PydanticObjectId]:
    ids: set[PydanticObjectId] = set()
    for report in reports:
        ids.add(report.owner_id)
        if report.validator_id is not None:
            ids.add(report.validator_id)
        if report.decided_by is not None:
            ids.add(report.decided_by)
        for event in report_events(report):
            if event.actor_id is not None:
                ids.add(event.actor_id)
    return ids


def report_summary(
    report: ExpenseReport,
    expenses: list[Expense],
    emails: dict[PydanticObjectId, str] | None = None,
) -> ReportSummaryView:
    if report.id is None:
        raise RuntimeError("persisted report is required")
    email_map = emails or {}
    return ReportSummaryView(
        id=str(report.id),
        title=report.title,
        description=report.description,
        period_start=report.period_start,
        period_end=report.period_end,
        status=str(report.status),
        expense_count=len(expenses),
        total=total_of(expenses),
        reimbursable_total=reimbursable_of(expenses),
        owner_email=email_map.get(report.owner_id),
        validator_email=email_map.get(report.validator_id)
        if report.validator_id is not None
        else None,
        decided_at=report.decided_at,
        decided_by_email=email_map.get(report.decided_by)
        if report.decided_by is not None
        else None,
        decision_note=report.decision_note,
        events=[
            ReportEventView(
                type=str(event.type),
                at=event.at,
                actor_email=email_map.get(event.actor_id) if event.actor_id is not None else None,
                note=event.note,
            )
            for event in report_events(report)
        ],
    )


async def grouped_expenses(
    org_id: PydanticObjectId,
    report_ids: list[PydanticObjectId],
) -> dict[PydanticObjectId, list[Expense]]:
    if not report_ids:
        return {}
    expenses = await Expense.find(
        {"orgId": org_id, "reportId": {"$in": report_ids}},
    ).to_list()
    groups: dict[PydanticObjectId, list[Expense]] = defaultdict(list)
    for expense in expenses:
        if expense.report_id is not None:
            groups[expense.report_id].append(expense)
    return groups


async def report_detail(report: ExpenseReport) -> ReportDetailView:
    if report.id is None:
        raise RuntimeError("persisted report is required")
    if report.org_id is None:
        raise RuntimeError("persisted organization is required")
    expenses = await Expense.find({"orgId": report.org_id, "reportId": report.id}).to_list()
    names = await category_names(report.org_id)
    emails = await user_emails(report.org_id, report_emails_needed([report]))
    ordered = sorted(expenses, key=lambda expense: expense.spent_on)
    summary = report_summary(report, ordered, emails)
    return ReportDetailView(
        **summary.model_dump(),
        expenses=[expense_view(expense, names.get(expense.category_id, "")) for expense in ordered],
    )


async def find_owned_report(
    report_id: PydanticObjectId,
    context: Authenticated,
    *,
    allow_admin: bool = False,
) -> ExpenseReport:
    org_id = require_org_id(context)
    report = await ExpenseReport.find_one({"_id": report_id, "orgId": org_id})
    if report is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")
    is_owner = report.owner_id == context.user.id
    is_reviewer = Role.ADMIN in context.user.roles or Role.REVIEWER in context.user.roles
    if not is_owner and not (allow_admin and is_reviewer):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")
    return report


async def find_editable_report(
    report_id: PydanticObjectId,
    context: Authenticated,
) -> ExpenseReport:
    report = await find_owned_report(report_id, context)
    if report.status != ReportStatus.DRAFT:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Report is no longer editable",
        )
    return report


def receipt_view(receipt: ReceiptFile) -> ReceiptView:
    if receipt.id is None:
        raise RuntimeError("persisted receipt is required")
    return ReceiptView(
        id=str(receipt.id),
        filename=receipt.filename,
        content_type=receipt.content_type,
        size=receipt.size,
    )


async def find_receipt(
    receipt_id: PydanticObjectId,
    context: Authenticated,
    *,
    allow_admin: bool = False,
) -> ReceiptFile:
    org_id = require_org_id(context)
    receipt = await ReceiptFile.find_one({"_id": receipt_id, "orgId": org_id})
    if receipt is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Receipt not found")
    is_owner = receipt.owner_id == context.user.id
    is_admin = allow_admin and Role.ADMIN in context.user.roles
    if not is_owner and not is_admin:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Receipt not found")
    return receipt


def category_specs(categories: list[Category]) -> list[CategorySpec]:
    specs: list[CategorySpec] = []
    for category in categories:
        if category.id is None:
            continue
        specs.append(
            CategorySpec(
                id=str(category.id),
                name=category.name,
                description=category.description,
                requires_receipt=category.requires_receipt,
                max_amount=format_amount(category.max_amount)
                if category.max_amount is not None
                else None,
            )
        )
    return specs


def resolved_allow_foreign(organization: Organization, user: User) -> bool:
    if user.allow_foreign_currency is not None:
        return bool(user.allow_foreign_currency)
    return organization.allow_foreign_currency


def resolved_allow_international(organization: Organization, user: User) -> bool:
    if user.allow_international_expenses is not None:
        return bool(user.allow_international_expenses)
    return organization.allow_international_expenses


def enforce_policy(
    organization: Organization,
    user: User,
    currency: str,
    country: str | None,
) -> None:
    if not resolved_allow_foreign(organization, user) and currency != organization.default_currency:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Foreign currency is not allowed; use {organization.default_currency}",
        )
    if (
        country is not None
        and not resolved_allow_international(organization, user)
        and country != organization.country
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Expenses outside {organization.country} are not allowed",
        )


async def owner_expenses(
    org_id: PydanticObjectId,
    owner_id: PydanticObjectId,
    *,
    exclude_id: PydanticObjectId | None = None,
) -> list[Expense]:
    expenses = await Expense.find({"orgId": org_id, "ownerId": owner_id}).to_list()
    return [
        expense
        for expense in expenses
        if expense.status != ExpenseStatus.REJECTED
        and (exclude_id is None or expense.id != exclude_id)
    ]


def _sum_amount(expenses: list[Expense]) -> Decimal:
    return sum((expense.amount.to_decimal() for expense in expenses), Decimal("0"))


async def enforce_spending_limits(
    *,
    organization: Organization,
    user: User,
    category: Category,
    amount: Decimal,
    spent_on: datetime.date,
    exclude_id: PydanticObjectId | None = None,
) -> None:
    if organization.id is None or user.id is None:
        raise RuntimeError("persisted records are required")
    allowed = user.allowed_category_ids
    if allowed and category.id not in allowed:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Category not allowed by your spending policy",
        )
    if category.max_amount is not None and amount > category.max_amount.to_decimal():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Amount exceeds the category limit of {format_amount(category.max_amount)}",
        )
    expenses = await owner_expenses(organization.id, user.id, exclude_id=exclude_id)
    if category.period_max_amount is not None and category.period_days is not None:
        window_start = spent_on - timedelta(days=category.period_days)
        in_window = [
            expense
            for expense in expenses
            if expense.category_id == category.id and expense.spent_on >= window_start
        ]
        if _sum_amount(in_window) + amount > category.period_max_amount.to_decimal():
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=(
                    f"Category limit exceeded for the last {category.period_days} days "
                    f"({format_amount(category.period_max_amount)})"
                ),
            )
    if user.spending_limit is not None and user.spending_period_days is not None:
        window_start = spent_on - timedelta(days=user.spending_period_days)
        in_window = [expense for expense in expenses if expense.spent_on >= window_start]
        if _sum_amount(in_window) + amount > user.spending_limit.to_decimal():
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=(
                    f"Spending limit exceeded for the last {user.spending_period_days} days "
                    f"({format_amount(user.spending_limit)})"
                ),
            )


async def ensure_budget_room(
    budget: BudgetRequest,
    *,
    org_id: PydanticObjectId,
    owner_id: PydanticObjectId,
    amount: Decimal,
    exclude_id: PydanticObjectId | None = None,
) -> None:
    expenses = await owner_expenses(org_id, owner_id, exclude_id=exclude_id)
    linked = [
        expense for expense in expenses if budget.id is not None and expense.budget_id == budget.id
    ]
    if _sum_amount(linked) + amount > budget.amount.to_decimal():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Budget limit exceeded",
        )


def mileage_amount(distance: Decimal, rate: Decimal) -> Money:
    return Money((distance * rate).quantize(Decimal("0.01")))


async def resolve_mileage(
    payload_rate_id: PydanticObjectId,
    distance_value: str,
    org_id: PydanticObjectId,
) -> tuple[MileageRate, Money, Money]:
    rate = await MileageRate.find_one(
        {"_id": payload_rate_id, "orgId": org_id, "active": True},
    )
    if rate is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Invalid mileage rate",
        )
    distance = parse_amount(distance_value)
    if distance.to_decimal() <= 0:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Distance must be positive",
        )
    amount = mileage_amount(distance.to_decimal(), rate.rate_per_km.to_decimal())
    return rate, distance, amount


def extraction_policy(organization: Organization) -> ExtractionPolicy:
    return ExtractionPolicy(
        default_currency=organization.default_currency,
        country=organization.country,
        allow_foreign_currency=organization.allow_foreign_currency,
        allow_international_expenses=organization.allow_international_expenses,
    )


async def require_receipt(
    receipt_id: PydanticObjectId,
    context: Authenticated,
) -> ReceiptFile:
    receipt = await ReceiptFile.find_one(
        {
            "_id": receipt_id,
            "orgId": require_org_id(context),
            "ownerId": context.user.id,
        }
    )
    if receipt is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Invalid receipt",
        )
    return receipt


@router.get("/categories", response_model=list[CategoryView], response_model_by_alias=True)
async def list_categories(context: Authenticated) -> list[CategoryView]:
    org_id = require_org_id(context)
    categories = await Category.find({"orgId": org_id, "active": True}).to_list()
    ordered = sorted(categories, key=lambda category: category.name.casefold())
    return [category_view(category) for category in ordered]


@router.post(
    "/admin/categories",
    response_model=CategoryView,
    response_model_by_alias=True,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_csrf)],
)
async def create_category(payload: CategoryInput, context: Admin) -> CategoryView:
    category = Category(
        orgId=require_org_id(context),
        name=payload.name,
        description=payload.description,
        requires_receipt=payload.requires_receipt,
        max_amount=parse_amount(payload.max_amount) if payload.max_amount is not None else None,
        periodMaxAmount=parse_amount(payload.period_max_amount)
        if payload.period_max_amount is not None
        else None,
        periodDays=payload.period_days,
    )
    try:
        await category.insert()
    except DuplicateKeyError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Category already exists",
        ) from error
    return category_view(category)


@router.patch(
    "/admin/categories/{category_id}",
    response_model=CategoryView,
    response_model_by_alias=True,
    dependencies=[Depends(require_csrf)],
)
async def update_category(
    category_id: PydanticObjectId,
    payload: CategoryUpdateInput,
    context: Admin,
) -> CategoryView:
    org_id = require_org_id(context)
    category = await Category.find_one({"_id": category_id, "orgId": org_id})
    if category is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Category not found")
    updates: dict[str, object] = {"updatedAt": utc_now()}
    if payload.name is not None:
        updates["name"] = payload.name
    if payload.description is not None:
        updates["description"] = payload.description
    if payload.requires_receipt is not None:
        updates["requiresReceipt"] = payload.requires_receipt
    if "max_amount" in payload.model_fields_set:
        updates["maxAmount"] = (
            parse_amount(payload.max_amount) if payload.max_amount is not None else None
        )
    period_changed = (
        "period_max_amount" in payload.model_fields_set or "period_days" in payload.model_fields_set
    )
    if "period_max_amount" in payload.model_fields_set:
        updates["periodMaxAmount"] = (
            parse_amount(payload.period_max_amount)
            if payload.period_max_amount is not None
            else None
        )
    if "period_days" in payload.model_fields_set:
        updates["periodDays"] = payload.period_days
    if period_changed:
        effective_max = (
            parse_amount(payload.period_max_amount)
            if "period_max_amount" in payload.model_fields_set
            and payload.period_max_amount is not None
            else (
                category.period_max_amount
                if "period_max_amount" not in payload.model_fields_set
                else None
            )
        )
        effective_days = (
            payload.period_days
            if "period_days" in payload.model_fields_set
            else category.period_days
        )
        if (effective_max is None) != (effective_days is None):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Set both periodMaxAmount and periodDays",
            )
    if payload.active is not None:
        updates["active"] = payload.active
    try:
        await category.set(updates)
    except DuplicateKeyError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Category already exists",
        ) from error
    refreshed = await Category.find_one({"_id": category_id, "orgId": org_id})
    if refreshed is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Category not found")
    return category_view(refreshed)


@router.post(
    "/expenses/receipts",
    response_model=ReceiptView,
    response_model_by_alias=True,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_csrf)],
)
async def upload_receipt(
    request: Request,
    context: Authenticated,
    file: Annotated[UploadFile, File()],
) -> ReceiptView:
    org_id = require_org_id(context)
    chunks: list[bytes] = []
    size = 0
    while True:
        chunk = await file.read(1024 * 1024)
        if not chunk:
            break
        size += len(chunk)
        if size > MAX_RECEIPT_BYTES:
            raise HTTPException(
                status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                detail="Receipt exceeds 10 MB",
            )
        chunks.append(chunk)
    data = b"".join(chunks)
    if not data:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Empty receipt",
        )
    content_type = detect_media_type(data)
    if content_type is None:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Only PDF, PNG, and JPG receipts are accepted",
        )
    filename = sanitize_filename(file.filename)
    database = get_mongo(request).get_default_database()
    gridfs_id = await store_receipt(database, filename=filename, data=data, org_id=org_id)
    receipt = ReceiptFile(
        orgId=org_id,
        ownerId=context.user.id,
        filename=filename,
        contentType=content_type,
        size=size,
        sha256=digest(data),
        gridfsId=gridfs_id,
    )
    await receipt.insert()
    return receipt_view(receipt)


@router.get("/expenses/receipts/{receipt_id}")
async def download_receipt(
    receipt_id: PydanticObjectId,
    request: Request,
    context: Authenticated,
) -> Response:
    receipt = await find_receipt(receipt_id, context, allow_admin=True)
    database = get_mongo(request).get_default_database()
    data = await load_receipt(database, receipt.gridfs_id)
    return Response(
        content=data,
        media_type=receipt.content_type,
        headers={
            "Content-Disposition": f'inline; filename="{receipt.filename}"',
            "Cache-Control": "no-store, private",
        },
    )


@router.post(
    "/expenses/receipts/{receipt_id}/extract",
    response_model=ExtractionView,
    response_model_by_alias=True,
    dependencies=[Depends(require_csrf)],
)
async def extract_receipt(
    receipt_id: PydanticObjectId,
    request: Request,
    context: Authenticated,
) -> ExtractionView:
    receipt = await find_receipt(receipt_id, context)
    org_id = require_org_id(context)
    categories = await Category.find({"orgId": org_id, "active": True}).to_list()
    database = get_mongo(request).get_default_database()
    data = await load_receipt(database, receipt.gridfs_id)
    settings: Settings = request.app.state.settings
    extraction = await extract_expense(
        settings=settings,
        llm=llm_settings(context.organization, settings),
        filename=receipt.filename,
        content_type=receipt.content_type,
        data=data,
        categories=category_specs(categories),
        policy=extraction_policy(context.organization),
    )
    await receipt.set(
        {
            "extraction": {
                "engine": extraction.engine,
                "title": extraction.title,
                "date": extraction.date.isoformat(),
                "amount": extraction.amount,
                "currency": extraction.currency,
                "categoryId": extraction.category_id,
                "description": extraction.description,
                "country": extraction.country,
                "warnings": extraction.warnings,
            },
            "updatedAt": utc_now(),
        }
    )
    return ExtractionView(
        receipt_id=str(receipt_id),
        engine=extraction.engine,
        title=extraction.title,
        date=extraction.date,
        amount=extraction.amount,
        currency=extraction.currency,
        category_id=extraction.category_id,
        description=extraction.description,
        country=extraction.country,
        warnings=extraction.warnings,
    )


def mileage_rate_view(rate: MileageRate) -> MileageRateView:
    if rate.id is None:
        raise RuntimeError("persisted mileage rate is required")
    return MileageRateView(
        id=str(rate.id),
        name=rate.name,
        rate_per_km=format_amount(rate.rate_per_km),
        active=rate.active,
    )


@router.get("/mileage-rates", response_model=list[MileageRateView], response_model_by_alias=True)
async def list_mileage_rates(context: Authenticated) -> list[MileageRateView]:
    org_id = require_org_id(context)
    rates = await MileageRate.find({"orgId": org_id, "active": True}).to_list()
    ordered = sorted(rates, key=lambda rate: rate.name.casefold())
    return [mileage_rate_view(rate) for rate in ordered]


@router.post(
    "/admin/mileage-rates",
    response_model=MileageRateView,
    response_model_by_alias=True,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_csrf)],
)
async def create_mileage_rate(payload: MileageRateInput, context: Admin) -> MileageRateView:
    rate = MileageRate(
        orgId=require_org_id(context),
        name=payload.name,
        ratePerKm=parse_amount(payload.rate_per_km),
        active=payload.active,
    )
    try:
        await rate.insert()
    except DuplicateKeyError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Mileage rate already exists",
        ) from error
    return mileage_rate_view(rate)


@router.patch(
    "/admin/mileage-rates/{rate_id}",
    response_model=MileageRateView,
    response_model_by_alias=True,
    dependencies=[Depends(require_csrf)],
)
async def update_mileage_rate(
    rate_id: PydanticObjectId,
    payload: MileageRateUpdateInput,
    context: Admin,
) -> MileageRateView:
    org_id = require_org_id(context)
    rate = await MileageRate.find_one({"_id": rate_id, "orgId": org_id})
    if rate is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Mileage rate not found")
    updates: dict[str, object] = {"updatedAt": utc_now()}
    if payload.name is not None:
        updates["name"] = payload.name
    if payload.rate_per_km is not None:
        updates["ratePerKm"] = parse_amount(payload.rate_per_km)
    if payload.active is not None:
        updates["active"] = payload.active
    try:
        await rate.set(updates)
    except DuplicateKeyError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Mileage rate already exists",
        ) from error
    refreshed = await MileageRate.find_one({"_id": rate_id, "orgId": org_id})
    if refreshed is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Mileage rate not found")
    return mileage_rate_view(refreshed)


@router.get("/expenses", response_model=list[ExpenseView], response_model_by_alias=True)
async def list_expenses(context: Authenticated) -> list[ExpenseView]:
    org_id = require_org_id(context)
    expenses = await Expense.find(
        {"orgId": org_id, "ownerId": context.user.id},
    ).to_list()
    names = await category_names(org_id)
    ordered = sorted(expenses, key=lambda expense: expense.spent_on, reverse=True)
    return [expense_view(expense, names.get(expense.category_id, "")) for expense in ordered]


@router.post(
    "/expenses",
    response_model=ExpenseView,
    response_model_by_alias=True,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_csrf)],
)
async def create_expense(payload: ExpenseInput, context: Authenticated) -> ExpenseView:
    org_id = require_org_id(context)
    category = await Category.find_one(
        {"_id": payload.category_id, "orgId": org_id, "active": True},
    )
    if category is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Invalid category",
        )
    if payload.report_id is not None:
        report = await ExpenseReport.find_one(
            {"_id": payload.report_id, "orgId": org_id, "ownerId": context.user.id},
        )
        if report is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")
        if report.status != ReportStatus.DRAFT:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Report is no longer editable",
            )
    if payload.receipt_id is not None:
        await require_receipt(payload.receipt_id, context)
    mileage_rate: MileageRate | None = None
    distance: Money | None = None
    amount: Money
    currency = payload.currency
    if payload.mileage is not None:
        mileage_rate, distance, computed = await resolve_mileage(
            payload.mileage.rate_id,
            payload.mileage.distance_km,
            org_id,
        )
        amount = computed
        currency = context.organization.default_currency
    else:
        if payload.amount is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Amount is required",
            )
        amount = parse_amount(payload.amount)
    enforce_policy(context.organization, context.user, currency, payload.country)
    budget: BudgetRequest | None = None
    if payload.budget_id is not None:
        budget = await BudgetRequest.find_one(
            {"_id": payload.budget_id, "orgId": org_id, "ownerId": context.user.id},
        )
        if budget is None or budget.status != BudgetStatus.APPROVED:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Invalid budget",
            )
        if budget.currency != currency:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Budget currency does not match the expense currency",
            )
    await enforce_spending_limits(
        organization=context.organization,
        user=context.user,
        category=category,
        amount=amount.to_decimal(),
        spent_on=payload.date,
    )
    if budget is not None:
        await ensure_budget_room(
            budget,
            org_id=org_id,
            owner_id=require_user_id(context),
            amount=amount.to_decimal(),
        )
    expense = Expense(
        orgId=org_id,
        ownerId=context.user.id,
        reportId=payload.report_id,
        receiptId=payload.receipt_id,
        budgetId=payload.budget_id,
        mileageRateId=mileage_rate.id if mileage_rate is not None else None,
        mileageRate=mileage_rate.rate_per_km if mileage_rate is not None else None,
        distanceKm=distance,
        title=payload.title,
        spent_on=payload.date,
        categoryId=payload.category_id,
        amount=amount,
        currency=currency,
        description=payload.description,
        country=payload.country,
    )
    await expense.insert()
    return expense_view(expense, category.name)


@router.patch(
    "/expenses/{expense_id}",
    response_model=ExpenseView,
    response_model_by_alias=True,
    dependencies=[Depends(require_csrf)],
)
async def update_expense(
    expense_id: PydanticObjectId,
    payload: ExpenseUpdateInput,
    context: Authenticated,
) -> ExpenseView:
    org_id = require_org_id(context)
    expense = await Expense.find_one(
        {"_id": expense_id, "orgId": org_id, "ownerId": context.user.id},
    )
    if expense is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Expense not found")
    if expense.status != ExpenseStatus.DRAFT:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only draft expenses can be edited",
        )
    updates: dict[str, object] = {}
    if payload.title is not None:
        updates["title"] = payload.title
    if payload.date is not None:
        updates["date"] = payload.date
    category = await Category.find_one({"_id": expense.category_id, "orgId": org_id})
    if payload.category_id is not None:
        next_category = await Category.find_one(
            {"_id": payload.category_id, "orgId": org_id, "active": True},
        )
        if next_category is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Invalid category",
            )
        category = next_category
        updates["categoryId"] = payload.category_id
    if payload.amount is not None and payload.mileage is not None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Provide either amount or mileage",
        )
    effective_amount = expense.amount.to_decimal()
    effective_currency = expense.currency
    if payload.amount is not None:
        parsed = parse_amount(payload.amount)
        updates["amount"] = parsed
        effective_amount = parsed.to_decimal()
    if payload.mileage is not None:
        mileage_rate, distance, computed = await resolve_mileage(
            payload.mileage.rate_id,
            payload.mileage.distance_km,
            org_id,
        )
        updates["amount"] = computed
        updates["distanceKm"] = distance
        updates["mileageRateId"] = mileage_rate.id
        updates["mileageRate"] = mileage_rate.rate_per_km
        effective_amount = computed.to_decimal()
        effective_currency = context.organization.default_currency
        updates["currency"] = effective_currency
    if payload.currency is not None and payload.mileage is None:
        effective_currency = payload.currency
        updates["currency"] = payload.currency
    if payload.description is not None:
        updates["description"] = payload.description
    if payload.country is not None:
        updates["country"] = payload.country
    effective_country = payload.country if payload.country is not None else expense.country
    effective_date = payload.date if payload.date is not None else expense.spent_on
    rules_touched = (
        any(
            value is not None
            for value in (payload.amount, payload.mileage, payload.currency, payload.category_id)
        )
        or payload.date is not None
    )
    if payload.currency is not None or payload.country is not None or payload.mileage is not None:
        enforce_policy(
            context.organization,
            context.user,
            effective_currency,
            effective_country,
        )
    if rules_touched and category is not None:
        await enforce_spending_limits(
            organization=context.organization,
            user=context.user,
            category=category,
            amount=effective_amount,
            spent_on=effective_date,
            exclude_id=expense_id,
        )
    budget_touched = "budget_id" in payload.model_fields_set
    effective_budget_id = payload.budget_id if budget_touched else expense.budget_id
    if effective_budget_id is not None and (rules_touched or budget_touched):
        budget = await BudgetRequest.find_one(
            {"_id": effective_budget_id, "orgId": org_id, "ownerId": context.user.id},
        )
        if budget is None or budget.status != BudgetStatus.APPROVED:
            if budget_touched:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail="Invalid budget",
                )
        else:
            if budget.currency != effective_currency:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail="Budget currency does not match the expense currency",
                )
            await ensure_budget_room(
                budget,
                org_id=org_id,
                owner_id=require_user_id(context),
                amount=effective_amount,
                exclude_id=expense_id,
            )
    if budget_touched:
        updates["budgetId"] = payload.budget_id
    if payload.receipt_id is not None:
        await require_receipt(payload.receipt_id, context)
        updates["receiptId"] = payload.receipt_id
    if updates:
        updates["updatedAt"] = utc_now()
        await expense.set(updates)
    refreshed = await Expense.find_one(
        {"_id": expense_id, "orgId": org_id, "ownerId": context.user.id},
    )
    if refreshed is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Expense not found")
    names = await category_names(org_id)
    return expense_view(refreshed, names.get(refreshed.category_id, ""))


@router.delete(
    "/expenses/{expense_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_csrf)],
)
async def delete_expense(expense_id: PydanticObjectId, context: Authenticated) -> None:
    org_id = require_org_id(context)
    expense = await Expense.find_one(
        {"_id": expense_id, "orgId": org_id, "ownerId": context.user.id},
    )
    if expense is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Expense not found")
    if expense.status != ExpenseStatus.DRAFT:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only draft expenses can be deleted",
        )
    await expense.delete()


def ordered_report_summaries(
    reports: list[ExpenseReport],
    groups: dict[PydanticObjectId, list[Expense]],
    emails: dict[PydanticObjectId, str],
) -> list[ReportSummaryView]:
    ordered = sorted(reports, key=lambda report: report.created_at, reverse=True)
    return [
        report_summary(
            report,
            groups.get(report.id, []) if report.id is not None else [],
            emails,
        )
        for report in ordered
    ]


@router.get("/reports", response_model=list[ReportSummaryView], response_model_by_alias=True)
async def list_reports(context: Authenticated) -> list[ReportSummaryView]:
    org_id = require_org_id(context)
    reports = await ExpenseReport.find(
        {"orgId": org_id, "ownerId": context.user.id},
    ).to_list()
    groups = await grouped_expenses(org_id, [report.id for report in reports if report.id])
    emails = await user_emails(org_id, report_emails_needed(reports))
    return ordered_report_summaries(reports, groups, emails)


@router.post(
    "/reports",
    response_model=ReportDetailView,
    response_model_by_alias=True,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_csrf)],
)
async def create_report(payload: ReportInput, context: Authenticated) -> ReportDetailView:
    now = utc_now()
    report = ExpenseReport(
        orgId=require_org_id(context),
        ownerId=context.user.id,
        title=payload.title,
        description=payload.description,
        period_start=payload.period_start,
        period_end=payload.period_end,
        created_at=now,
        updated_at=now,
        events=[
            ReportEvent(type=ReportEventType.CREATED, at=now, actorId=context.user.id),
        ],
    )
    await report.insert()
    return await report_detail(report)


def reports_csv(reports: list[ReportSummaryView]) -> Response:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(
        [
            "id",
            "title",
            "employee",
            "status",
            "periodStart",
            "periodEnd",
            "expenses",
            "total",
            "validator",
            "submittedAt",
            "decidedAt",
            "decidedBy",
            "decisionNote",
        ],
    )
    for report in reports:
        submitted_at = next(
            (event.at for event in report.events if event.type == ReportEventType.SUBMITTED.value),
            None,
        )
        writer.writerow(
            [
                report.id,
                report.title,
                report.owner_email or "",
                report.status,
                report.period_start.isoformat() if report.period_start else "",
                report.period_end.isoformat() if report.period_end else "",
                report.expense_count,
                report.total,
                report.validator_email or "",
                submitted_at.isoformat() if submitted_at else "",
                report.decided_at.isoformat() if report.decided_at else "",
                report.decided_by_email or "",
                report.decision_note,
            ],
        )
    return Response(
        content=buffer.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="rembly-reports.csv"'},
    )


@router.get("/reports/export")
async def export_reports(context: Authenticated) -> Response:
    return reports_csv(await list_reports(context))


@router.get("/reports/{report_id}", response_model=ReportDetailView, response_model_by_alias=True)
async def get_report(report_id: PydanticObjectId, context: Authenticated) -> ReportDetailView:
    report = await find_owned_report(report_id, context, allow_admin=True)
    return await report_detail(report)


@router.patch(
    "/reports/{report_id}",
    response_model=ReportDetailView,
    response_model_by_alias=True,
    dependencies=[Depends(require_csrf)],
)
async def update_report(
    report_id: PydanticObjectId,
    payload: ReportUpdateInput,
    context: Authenticated,
) -> ReportDetailView:
    org_id = require_org_id(context)
    report = await find_editable_report(report_id, context)
    period_start = payload.period_start if payload.period_start is not None else report.period_start
    period_end = payload.period_end if payload.period_end is not None else report.period_end
    if period_start is not None and period_end is not None and period_end < period_start:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Period end must be after period start",
        )
    updates: dict[str, object] = {"periodStart": period_start, "periodEnd": period_end}
    if payload.title is not None:
        updates["title"] = payload.title
    if payload.description is not None:
        updates["description"] = payload.description
    updates["updatedAt"] = utc_now()
    await report.set(updates)
    refreshed = await ExpenseReport.find_one({"_id": report_id, "orgId": org_id})
    if refreshed is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")
    return await report_detail(refreshed)


@router.post(
    "/reports/{report_id}/expenses/{expense_id}",
    response_model=ReportDetailView,
    response_model_by_alias=True,
    dependencies=[Depends(require_csrf)],
)
async def attach_expense(
    report_id: PydanticObjectId,
    expense_id: PydanticObjectId,
    context: Authenticated,
) -> ReportDetailView:
    org_id = require_org_id(context)
    report = await find_editable_report(report_id, context)
    expense = await Expense.find_one(
        {"_id": expense_id, "orgId": org_id, "ownerId": context.user.id},
    )
    if expense is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Expense not found")
    if expense.status != ExpenseStatus.DRAFT:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only draft expenses can be attached",
        )
    await expense.set({"reportId": report.id, "updatedAt": utc_now()})
    return await report_detail(report)


@router.delete(
    "/reports/{report_id}/expenses/{expense_id}",
    response_model=ReportDetailView,
    response_model_by_alias=True,
    dependencies=[Depends(require_csrf)],
)
async def detach_expense(
    report_id: PydanticObjectId,
    expense_id: PydanticObjectId,
    context: Authenticated,
) -> ReportDetailView:
    org_id = require_org_id(context)
    report = await find_editable_report(report_id, context)
    expense = await Expense.find_one(
        {"_id": expense_id, "orgId": org_id, "ownerId": context.user.id, "reportId": report.id},
    )
    if expense is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Expense not found")
    await expense.set({"reportId": None, "updatedAt": utc_now()})
    return await report_detail(report)


async def pick_validator(
    org_id: PydanticObjectId,
    owner_id: PydanticObjectId,
) -> PydanticObjectId | None:
    """Prefer a reviewer from the owner's teams, then any active reviewer of the company."""
    reviewers = await User.find(
        {
            "orgId": org_id,
            "roles": Role.REVIEWER.value,
            "active": True,
            "_id": {"$ne": owner_id},
        },
    ).to_list()
    if not reviewers:
        return None
    teams = await Team.find({"orgId": org_id, "memberIds": owner_id}).to_list()
    teammate_ids = {member_id for team in teams for member_id in team.member_ids} - {owner_id}
    preferred = next(
        (reviewer for reviewer in reviewers if reviewer.id in teammate_ids),
        reviewers[0],
    )
    return preferred.id


async def submit_report_record(
    report: ExpenseReport,
    context: Authenticated,
    org_id: PydanticObjectId,
) -> ExpenseReport:
    expenses = await Expense.find({"orgId": org_id, "reportId": report.id}).to_list()
    if not expenses:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Add at least one expense before submitting",
        )
    now = utc_now()
    validator_id = await pick_validator(org_id, report.owner_id)
    submitted_event = ReportEvent(
        type=ReportEventType.SUBMITTED,
        at=now,
        actorId=context.user.id,
    )
    await report.set(
        {
            "status": ReportStatus.SUBMITTED.value,
            "submittedAt": now,
            "validatorId": validator_id,
            "events": report_events_payload(report, submitted_event),
            "updatedAt": now,
        },
    )
    await Expense.find({"orgId": org_id, "reportId": report.id}).update_many(
        {"$set": {"status": ExpenseStatus.SUBMITTED.value, "submittedAt": now, "updatedAt": now}},
    )
    refreshed = await ExpenseReport.find_one({"_id": report.id, "orgId": org_id})
    if refreshed is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")
    return refreshed


@router.post(
    "/reports/{report_id}/submit",
    response_model=ReportDetailView,
    response_model_by_alias=True,
    dependencies=[Depends(require_csrf)],
)
async def submit_report(report_id: PydanticObjectId, context: Authenticated) -> ReportDetailView:
    org_id = require_org_id(context)
    report = await find_editable_report(report_id, context)
    refreshed = await submit_report_record(report, context, org_id)
    return await report_detail(refreshed)


async def submit_expenses(
    expense_ids: list[PydanticObjectId],
    context: Authenticated,
) -> ExpenseReport:
    """Submit the selection, reusing its draft report or creating one for it."""
    org_id = require_org_id(context)
    unique_ids = list(dict.fromkeys(expense_ids))
    expenses = await Expense.find(
        {"_id": {"$in": unique_ids}, "orgId": org_id, "ownerId": context.user.id},
    ).to_list()
    if len(expenses) != len(unique_ids):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Expense not found")
    if any(expense.status != ExpenseStatus.DRAFT for expense in expenses):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only draft expenses can be submitted",
        )
    report_ids = {expense.report_id for expense in expenses}
    report: ExpenseReport | None = None
    if len(report_ids) == 1:
        [report_id] = report_ids
        if report_id is not None:
            report = await ExpenseReport.find_one(
                {"_id": report_id, "orgId": org_id, "ownerId": context.user.id},
            )
            if report is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Report not found",
                )
            if report.status != ReportStatus.DRAFT:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Report is no longer editable",
                )
    if report is None:
        dates = sorted(expense.spent_on for expense in expenses)
        now = utc_now()
        title = "Note de frais" if context.organization.locale == "fr" else "Expense report"
        label = (
            dates[0].strftime("%d/%m/%Y")
            if dates[0] == dates[-1]
            else f"{dates[0].strftime('%d/%m/%Y')} – {dates[-1].strftime('%d/%m/%Y')}"
        )
        report = ExpenseReport(
            orgId=org_id,
            ownerId=context.user.id,
            title=f"{title} {label}"[:120],
            period_start=dates[0],
            period_end=dates[-1],
            created_at=now,
            updated_at=now,
            events=[
                ReportEvent(type=ReportEventType.CREATED, at=now, actorId=context.user.id),
            ],
        )
        await report.insert()
        for expense in expenses:
            await expense.set({"reportId": report.id, "updatedAt": now})
    return await submit_report_record(report, context, org_id)


@router.post(
    "/expenses/submit",
    response_model=ReportDetailView,
    response_model_by_alias=True,
    dependencies=[Depends(require_csrf)],
)
async def submit_expense_selection(
    payload: ExpenseSubmitInput,
    context: Authenticated,
) -> ReportDetailView:
    report = await submit_expenses(payload.expense_ids, context)
    return await report_detail(report)


@router.post(
    "/expenses/{expense_id}/submit",
    response_model=ExpenseView,
    response_model_by_alias=True,
    dependencies=[Depends(require_csrf)],
)
async def submit_expense(expense_id: PydanticObjectId, context: Authenticated) -> ExpenseView:
    await submit_expenses([expense_id], context)
    org_id = require_org_id(context)
    refreshed = await Expense.find_one(
        {"_id": expense_id, "orgId": org_id, "ownerId": context.user.id},
    )
    if refreshed is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Expense not found")
    names = await category_names(org_id)
    return expense_view(refreshed, names.get(refreshed.category_id, ""))


async def admin_reports(
    context: Reviewer,
    report_status: ReportStatus | None = None,
) -> list[ReportSummaryView]:
    org_id = require_org_id(context)
    query: dict[str, object] = {"orgId": org_id}
    if report_status is not None:
        query["status"] = report_status.value
    reports = await ExpenseReport.find(query).to_list()
    groups = await grouped_expenses(org_id, [report.id for report in reports if report.id])
    emails = await user_emails(org_id, report_emails_needed(reports))
    return ordered_report_summaries(reports, groups, emails)


@router.get("/admin/reports", response_model=list[ReportSummaryView], response_model_by_alias=True)
async def admin_list_reports(
    context: Reviewer,
    report_status: Annotated[ReportStatus | None, Query(alias="status")] = None,
) -> list[ReportSummaryView]:
    return await admin_reports(context, report_status)


@router.get("/admin/reports/export")
async def admin_export_reports(
    context: Reviewer,
    report_status: Annotated[ReportStatus | None, Query(alias="status")] = None,
) -> Response:
    return reports_csv(await admin_reports(context, report_status))


async def find_admin_report(
    report_id: PydanticObjectId,
    context: Admin,
    expected: ReportStatus,
) -> ExpenseReport:
    org_id = require_org_id(context)
    report = await ExpenseReport.find_one({"_id": report_id, "orgId": org_id})
    if report is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")
    if report.status != expected:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Report is not in the expected state",
        )
    return report


def ensure_report_validator(report: ExpenseReport, context: Reviewer) -> None:
    if (
        report.validator_id is not None
        and Role.ADMIN not in context.user.roles
        and context.user.id != report.validator_id
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Report is assigned to another validator",
        )


async def finalize_report_review(
    report: ExpenseReport,
    context: Reviewer,
    org_id: PydanticObjectId,
    note: str,
) -> ExpenseReport:
    """Close the review once every expense is decided; stay submitted otherwise."""
    expenses = await Expense.find({"orgId": org_id, "reportId": report.id}).to_list()
    statuses = {str(expense.status) for expense in expenses}
    if not expenses or ExpenseStatus.SUBMITTED.value in statuses:
        return report
    target = (
        ReportStatus.REJECTED
        if statuses == {ExpenseStatus.REJECTED.value}
        else ReportStatus.APPROVED
    )
    now = utc_now()
    decision_event = ReportEvent(
        type=ReportEventType(target.value),
        at=now,
        actorId=context.user.id,
        note=note,
    )
    await report.set(
        {
            "status": target.value,
            "decidedAt": now,
            "decidedBy": context.user.id,
            "decisionNote": note,
            "events": report_events_payload(report, decision_event),
            "updatedAt": now,
        },
    )
    refreshed = await ExpenseReport.find_one({"_id": report.id, "orgId": org_id})
    return refreshed or report


async def reload_report_detail(
    report: ExpenseReport,
    org_id: PydanticObjectId,
) -> ReportDetailView:
    refreshed = await ExpenseReport.find_one({"_id": report.id, "orgId": org_id})
    if refreshed is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")
    return await report_detail(refreshed)


async def decide_expense(
    report: ExpenseReport,
    context: Reviewer,
    org_id: PydanticObjectId,
    *,
    expense: Expense,
    target: ExpenseStatus,
    note: str,
) -> None:
    now = utc_now()
    await expense.set(
        {
            "status": target.value,
            "decidedAt": now,
            "decidedBy": context.user.id,
            "updatedAt": now,
        },
    )
    await finalize_report_review(report, context, org_id, note)


async def decide_report(
    report_id: PydanticObjectId,
    context: Reviewer,
    *,
    expected: ReportStatus,
    target: ExpenseStatus,
    note: str,
) -> ReportDetailView:
    """Apply one decision to every expense still awaiting it (bulk approve/reject/reimburse)."""
    org_id = require_org_id(context)
    report = await find_admin_report(report_id, context, expected)
    if expected is ReportStatus.SUBMITTED:
        ensure_report_validator(report, context)
    source = (
        ExpenseStatus.APPROVED if target is ExpenseStatus.REIMBURSED else ExpenseStatus.SUBMITTED
    )
    expenses = await Expense.find(
        {"orgId": org_id, "reportId": report.id, "status": source.value},
    ).to_list()
    if not expenses:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Report is not in the expected state",
        )
    now = utc_now()
    await Expense.find({"_id": {"$in": [expense.id for expense in expenses]}}).update_many(
        {
            "$set": {
                "status": target.value,
                "decidedAt": now,
                "decidedBy": context.user.id,
                "updatedAt": now,
            },
        },
    )
    if target is ExpenseStatus.REIMBURSED:
        decision_event = ReportEvent(
            type=ReportEventType.REIMBURSED,
            at=now,
            actorId=context.user.id,
        )
        await report.set(
            {
                "status": ReportStatus.REIMBURSED.value,
                "decidedAt": now,
                "decidedBy": context.user.id,
                "decisionNote": note,
                "events": report_events_payload(report, decision_event),
                "updatedAt": now,
            },
        )
    else:
        await finalize_report_review(report, context, org_id, note)
    return await reload_report_detail(report, org_id)


@router.post(
    "/admin/reports/{report_id}/expenses/{expense_id}/decision",
    response_model=ReportDetailView,
    response_model_by_alias=True,
    dependencies=[Depends(require_csrf)],
)
async def decide_report_expense(
    report_id: PydanticObjectId,
    expense_id: PydanticObjectId,
    payload: ExpenseDecisionInput,
    context: Reviewer,
) -> ReportDetailView:
    org_id = require_org_id(context)
    report = await find_admin_report(report_id, context, ReportStatus.SUBMITTED)
    ensure_report_validator(report, context)
    expense = await Expense.find_one(
        {"_id": expense_id, "orgId": org_id, "reportId": report.id},
    )
    if expense is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Expense not found")
    if expense.status != ExpenseStatus.SUBMITTED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Expense is not awaiting review",
        )
    target = ExpenseStatus.APPROVED if payload.decision == "approve" else ExpenseStatus.REJECTED
    await decide_expense(
        report,
        context,
        org_id,
        expense=expense,
        target=target,
        note=payload.note,
    )
    return await reload_report_detail(report, org_id)


@router.post(
    "/admin/reports/{report_id}/approve",
    response_model=ReportDetailView,
    response_model_by_alias=True,
    dependencies=[Depends(require_csrf)],
)
async def approve_report(
    report_id: PydanticObjectId,
    context: Reviewer,
    payload: DecisionInput | None = None,
) -> ReportDetailView:
    return await decide_report(
        report_id,
        context,
        expected=ReportStatus.SUBMITTED,
        target=ExpenseStatus.APPROVED,
        note=payload.note if payload is not None else "",
    )


@router.post(
    "/admin/reports/{report_id}/reject",
    response_model=ReportDetailView,
    response_model_by_alias=True,
    dependencies=[Depends(require_csrf)],
)
async def reject_report(
    report_id: PydanticObjectId,
    context: Reviewer,
    payload: DecisionInput | None = None,
) -> ReportDetailView:
    return await decide_report(
        report_id,
        context,
        expected=ReportStatus.SUBMITTED,
        target=ExpenseStatus.REJECTED,
        note=payload.note if payload is not None else "",
    )


@router.post(
    "/admin/reports/{report_id}/reimburse",
    response_model=ReportDetailView,
    response_model_by_alias=True,
    dependencies=[Depends(require_csrf)],
)
async def reimburse_report(
    report_id: PydanticObjectId,
    context: Admin,
) -> ReportDetailView:
    return await decide_report(
        report_id,
        context,
        expected=ReportStatus.APPROVED,
        target=ExpenseStatus.REIMBURSED,
        note="",
    )
