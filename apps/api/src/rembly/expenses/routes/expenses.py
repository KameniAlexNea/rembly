from beanie import PydanticObjectId
from fastapi import APIRouter, Depends, HTTPException, status

from rembly.auth.dependencies import Authenticated, require_csrf
from rembly.expenses.core.rules import (
    enforce_policy,
    enforce_spending_limits,
    ensure_budget_room,
    resolve_mileage,
)
from rembly.expenses.core.views import category_names, expense_view
from rembly.expenses.routes.access import require_org_id, require_user_id
from rembly.expenses.routes.receipts import require_receipt
from rembly.expenses.schemas import (
    ExpenseInput,
    ExpenseUpdateInput,
    ExpenseView,
)
from rembly.models.base import utc_now
from rembly.models.budget import BudgetRequest, BudgetStatus
from rembly.models.category import Category
from rembly.models.expense import Expense, ExpenseStatus
from rembly.models.mileage import MileageRate
from rembly.models.report import ExpenseReport, ReportStatus
from rembly.money import Money, parse_amount

router = APIRouter(tags=["expenses"])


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
