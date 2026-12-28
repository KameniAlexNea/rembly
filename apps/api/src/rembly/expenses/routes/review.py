from typing import Annotated

from beanie import PydanticObjectId
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import Response

from rembly.auth.dependencies import Admin, Reviewer, require_csrf
from rembly.expenses.core.views import (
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
    DecisionInput,
    ExpenseDecisionInput,
    ReportDetailView,
    ReportSummaryView,
)
from rembly.models.base import utc_now
from rembly.models.expense import Expense, ExpenseStatus
from rembly.models.report import ExpenseReport, ReportEvent, ReportEventType, ReportStatus
from rembly.models.user import Role

router = APIRouter(tags=["expenses"])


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
