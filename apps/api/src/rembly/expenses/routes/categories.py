from beanie import PydanticObjectId
from fastapi import APIRouter, Depends, HTTPException, status
from pymongo.errors import DuplicateKeyError

from rembly.auth.dependencies import Admin, Authenticated, require_csrf
from rembly.expenses.core.views import category_view, mileage_rate_view
from rembly.expenses.routes.access import require_org_id
from rembly.expenses.schemas import (
    CategoryInput,
    CategoryUpdateInput,
    CategoryView,
    MileageRateInput,
    MileageRateUpdateInput,
    MileageRateView,
)
from rembly.models.base import utc_now
from rembly.models.category import Category
from rembly.models.mileage import MileageRate
from rembly.money import parse_amount

router = APIRouter(tags=["expenses"])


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
