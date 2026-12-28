import datetime
from datetime import timedelta
from decimal import Decimal

from beanie import PydanticObjectId
from fastapi import HTTPException, status

from rembly.expenses.services.extraction import (
    CategorySpec,
    ExtractionPolicy,
)
from rembly.models.budget import BudgetRequest
from rembly.models.category import Category
from rembly.models.expense import Expense, ExpenseStatus
from rembly.models.mileage import MileageRate
from rembly.models.organization import Organization
from rembly.models.user import User
from rembly.money import Money, format_amount, parse_amount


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
