from typing import Annotated

from beanie import PydanticObjectId
from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from fastapi.responses import Response

from rembly.auth.dependencies import Authenticated, require_csrf
from rembly.config import Settings
from rembly.database import get_mongo
from rembly.expenses.core.rules import category_specs, extraction_policy
from rembly.expenses.core.views import receipt_view
from rembly.expenses.routes.access import require_org_id
from rembly.expenses.schemas import (
    ExtractionView,
    ReceiptView,
)
from rembly.expenses.services.extraction import (
    extract_expense,
    llm_settings,
)
from rembly.expenses.services.storage import (
    MAX_RECEIPT_BYTES,
    detect_media_type,
    digest,
    load_receipt,
    sanitize_filename,
    store_receipt,
)
from rembly.models.base import utc_now
from rembly.models.category import Category
from rembly.models.receipt import ReceiptFile
from rembly.models.user import Role

router = APIRouter(tags=["expenses"])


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
