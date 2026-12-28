from beanie import PydanticObjectId
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import Response

from rembly.auth.dependencies import Authenticated, require_csrf
from rembly.expenses.core.views import (
    category_names,
    expense_view,
    grouped_expenses,
    ordered_report_summaries,
    report_detail,
    report_emails_needed,
    report_events_payload,
    reports_csv,
    user_emails,
)
from rembly.expenses.routes.access import require_org_id
from rembly.expenses.schemas import (
    ExpenseSubmitInput,
    ExpenseView,
    ReportDetailView,
    ReportInput,
    ReportSummaryView,
    ReportUpdateInput,
)
from rembly.models.base import utc_now
from rembly.models.expense import Expense, ExpenseStatus
from rembly.models.report import ExpenseReport, ReportEvent, ReportEventType, ReportStatus
from rembly.models.team import Team
from rembly.models.user import Role, User

router = APIRouter(tags=["expenses"])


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
