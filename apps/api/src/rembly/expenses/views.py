import csv
import io
from collections import defaultdict
from decimal import Decimal

from beanie import PydanticObjectId
from fastapi.responses import Response

from rembly.expenses.schemas import (
    CategoryView,
    ExpenseView,
    MileageRateView,
    ReceiptView,
    ReportDetailView,
    ReportEventView,
    ReportSummaryView,
)
from rembly.models.category import Category
from rembly.models.expense import Expense, ExpenseStatus
from rembly.models.mileage import MileageRate
from rembly.models.receipt import ReceiptFile
from rembly.models.report import ExpenseReport, ReportEvent, ReportEventType, ReportStatus
from rembly.models.user import User
from rembly.money import format_amount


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


def receipt_view(receipt: ReceiptFile) -> ReceiptView:
    if receipt.id is None:
        raise RuntimeError("persisted receipt is required")
    return ReceiptView(
        id=str(receipt.id),
        filename=receipt.filename,
        content_type=receipt.content_type,
        size=receipt.size,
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
