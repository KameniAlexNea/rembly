import datetime
from collections import defaultdict
from decimal import Decimal
from typing import Annotated

from beanie import PydanticObjectId
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field, field_validator

from rembly.auth.dependencies import Authenticated, Reviewer, require_csrf
from rembly.expenses.routes.access import require_org_id, require_user_id
from rembly.expenses.schemas import DecisionInput, StrictInput
from rembly.models.base import utc_now
from rembly.models.budget import BudgetRequest, BudgetStatus
from rembly.models.expense import Expense
from rembly.models.user import User
from rembly.money import format_amount, parse_amount

router = APIRouter(tags=["budgets"])


class BudgetInput(StrictInput):
    title: str = Field(min_length=1, max_length=120)
    purpose: str = Field(default="", max_length=1000)
    amount: str
    currency: str = Field(default="EUR", pattern=r"^[A-Z]{3}$")

    @field_validator("amount")
    @classmethod
    def validate_amount(cls, value: str) -> str:
        parse_amount(value)
        return value


class BudgetView(BaseModel):
    id: str
    title: str
    purpose: str
    amount: str
    currency: str
    status: str
    decision_note: str = Field(serialization_alias="decisionNote", default="")
    decided_at: datetime.datetime | None = Field(serialization_alias="decidedAt", default=None)
    decided_by_email: str | None = Field(serialization_alias="decidedByEmail", default=None)
    consumed: str
    remaining: str
    owner_email: str | None = Field(serialization_alias="ownerEmail", default=None)


async def consumption_by_budget(
    org_id: PydanticObjectId,
    budgets: list[BudgetRequest],
) -> dict[PydanticObjectId, Decimal]:
    budget_ids = [budget.id for budget in budgets if budget.id is not None]
    if not budget_ids:
        return {}
    expenses = await Expense.find(
        {
            "orgId": org_id,
            "budgetId": {"$in": budget_ids},
            "status": {"$ne": "rejected"},
        },
    ).to_list()
    totals: dict[PydanticObjectId, Decimal] = defaultdict(lambda: Decimal("0"))
    for expense in expenses:
        if expense.budget_id is not None:
            totals[expense.budget_id] += expense.amount.to_decimal()
    return dict(totals)


def budget_view(
    budget: BudgetRequest,
    consumed: Decimal,
    owner_email: str | None = None,
    decided_by_email: str | None = None,
) -> BudgetView:
    if budget.id is None:
        raise RuntimeError("persisted budget is required")
    total = budget.amount.to_decimal()
    remaining = max(total - consumed, Decimal("0"))
    return BudgetView(
        id=str(budget.id),
        title=budget.title,
        purpose=budget.purpose,
        amount=format_amount(budget.amount),
        currency=budget.currency,
        status=str(budget.status),
        decision_note=budget.decision_note,
        decided_at=budget.decided_at,
        decided_by_email=decided_by_email,
        consumed=str(consumed.quantize(Decimal("0.01"))),
        remaining=str(remaining.quantize(Decimal("0.01"))),
        owner_email=owner_email,
    )


async def budget_emails(
    org_id: PydanticObjectId,
    budgets: list[BudgetRequest],
) -> dict[PydanticObjectId, str]:
    user_ids = {budget.owner_id for budget in budgets}
    user_ids.update(budget.decided_by for budget in budgets if budget.decided_by is not None)
    users = await User.find({"_id": {"$in": list(user_ids)}, "orgId": org_id}).to_list()
    return {user.id: str(user.email) for user in users if user.id is not None}


async def budget_views(
    org_id: PydanticObjectId,
    budgets: list[BudgetRequest],
) -> list[BudgetView]:
    consumed = await consumption_by_budget(org_id, budgets)
    emails = await budget_emails(org_id, budgets)
    ordered = sorted(budgets, key=lambda budget: budget.created_at, reverse=True)
    return [
        budget_view(
            budget,
            consumed.get(budget.id, Decimal("0")) if budget.id is not None else Decimal("0"),
            owner_email=emails.get(budget.owner_id),
            decided_by_email=emails.get(budget.decided_by) if budget.decided_by else None,
        )
        for budget in ordered
    ]


async def find_budget(budget_id: PydanticObjectId, org_id: PydanticObjectId) -> BudgetRequest:
    budget = await BudgetRequest.find_one({"_id": budget_id, "orgId": org_id})
    if budget is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Budget not found")
    return budget


@router.get("/budgets", response_model=list[BudgetView], response_model_by_alias=True)
async def list_own_budgets(context: Authenticated) -> list[BudgetView]:
    org_id = require_org_id(context)
    budgets = await BudgetRequest.find(
        {"orgId": org_id, "ownerId": require_user_id(context)},
    ).to_list()
    return await budget_views(org_id, budgets)


@router.post(
    "/budgets",
    response_model=BudgetView,
    response_model_by_alias=True,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_csrf)],
)
async def create_budget(payload: BudgetInput, context: Authenticated) -> BudgetView:
    org_id = require_org_id(context)
    budget = BudgetRequest(
        orgId=org_id,
        ownerId=require_user_id(context),
        title=payload.title,
        purpose=payload.purpose,
        amount=parse_amount(payload.amount),
        currency=payload.currency,
    )
    await budget.insert()
    return budget_view(budget, Decimal("0"))


@router.get("/admin/budgets", response_model=list[BudgetView], response_model_by_alias=True)
async def list_all_budgets(
    context: Reviewer,
    budget_status: Annotated[BudgetStatus | None, Query(alias="status")] = None,
) -> list[BudgetView]:
    org_id = require_org_id(context)
    query: dict[str, object] = {"orgId": org_id}
    if budget_status is not None:
        query["status"] = budget_status.value
    budgets = await BudgetRequest.find(query).to_list()
    return await budget_views(org_id, budgets)


async def decide_budget(
    budget_id: PydanticObjectId,
    context: Reviewer,
    *,
    target: BudgetStatus,
    note: str,
) -> BudgetView:
    org_id = require_org_id(context)
    budget = await find_budget(budget_id, org_id)
    if budget.status != BudgetStatus.PENDING:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Budget already decided",
        )
    now = utc_now()
    await budget.set(
        {
            "status": target.value,
            "decidedAt": now,
            "decidedBy": require_user_id(context),
            "decisionNote": note,
            "updatedAt": now,
        }
    )
    refreshed = await find_budget(budget_id, org_id)
    consumed = await consumption_by_budget(org_id, [refreshed])
    emails = await budget_emails(org_id, [refreshed])
    return budget_view(
        refreshed,
        consumed.get(budget_id, Decimal("0")),
        owner_email=emails.get(refreshed.owner_id),
        decided_by_email=emails.get(refreshed.decided_by) if refreshed.decided_by else None,
    )


@router.post(
    "/admin/budgets/{budget_id}/approve",
    response_model=BudgetView,
    response_model_by_alias=True,
    dependencies=[Depends(require_csrf)],
)
async def approve_budget(
    budget_id: PydanticObjectId,
    context: Reviewer,
    payload: DecisionInput | None = None,
) -> BudgetView:
    return await decide_budget(
        budget_id,
        context,
        target=BudgetStatus.APPROVED,
        note=payload.note if payload is not None else "",
    )


@router.post(
    "/admin/budgets/{budget_id}/reject",
    response_model=BudgetView,
    response_model_by_alias=True,
    dependencies=[Depends(require_csrf)],
)
async def reject_budget(
    budget_id: PydanticObjectId,
    context: Reviewer,
    payload: DecisionInput | None = None,
) -> BudgetView:
    return await decide_budget(
        budget_id,
        context,
        target=BudgetStatus.REJECTED,
        note=payload.note if payload is not None else "",
    )
