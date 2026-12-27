import httpx
import pytest
from bson import ObjectId

from rembly.expenses.services.storage import MAX_RECEIPT_BYTES
from tests.integration.test_authentication import create_company, login
from tests.integration.test_expenses import register_employee

PDF_BYTES = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n"

PNG_BYTES = bytes.fromhex(
    "89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c489"
    "0000000a49444154789c6300010000050001a5f645400000000049454e44ae426082"
)


@pytest.mark.asyncio
async def test_receipt_upload_extraction_and_expense(auth_client: httpx.AsyncClient) -> None:
    organization, admin = await create_company("900000001", "admin@receipts.example.com")
    assert (await login(auth_client, str(admin.email), "correct-password-123")).status_code == 200
    admin_csrf = auth_client.cookies.get("rembly_csrf")
    assert admin_csrf
    created_category = await auth_client.post(
        "/admin/categories",
        headers={"X-CSRF-Token": admin_csrf},
        json={
            "name": "Meals",
            "description": "Restaurants, cafes and business lunches",
            "requiresReceipt": True,
        },
    )
    assert created_category.status_code == 201
    category = created_category.json()
    assert category["description"] == "Restaurants, cafes and business lunches"
    await auth_client.post("/auth/logout", headers={"X-CSRF-Token": admin_csrf})

    await register_employee(
        auth_client,
        organization,
        str(admin.email),
        "employee@receipts.example.com",
    )
    assert (
        await login(auth_client, "employee@receipts.example.com", "employee-password-123")
    ).status_code == 200
    csrf = auth_client.cookies.get("rembly_csrf")
    assert csrf

    missing_csrf = await auth_client.post(
        "/expenses/receipts",
        files={"file": ("meals-lunch.png", PNG_BYTES, "image/png")},
    )
    assert missing_csrf.status_code == 403

    unsupported = await auth_client.post(
        "/expenses/receipts",
        headers={"X-CSRF-Token": csrf},
        files={"file": ("notes.txt", b"plain text", "text/plain")},
    )
    assert unsupported.status_code == 415

    empty = await auth_client.post(
        "/expenses/receipts",
        headers={"X-CSRF-Token": csrf},
        files={"file": ("empty.png", b"", "image/png")},
    )
    assert empty.status_code == 422

    too_large = await auth_client.post(
        "/expenses/receipts",
        headers={"X-CSRF-Token": csrf},
        files={"file": ("huge.pdf", b"%PDF-" + b"0" * MAX_RECEIPT_BYTES, "application/pdf")},
    )
    assert too_large.status_code == 413

    uploaded = await auth_client.post(
        "/expenses/receipts",
        headers={"X-CSRF-Token": csrf},
        files={"file": ("meals-lunch.png", PNG_BYTES, "image/png")},
    )
    assert uploaded.status_code == 201
    receipt = uploaded.json()
    assert receipt["filename"] == "meals-lunch.png"
    assert receipt["contentType"] == "image/png"
    assert receipt["size"] == len(PNG_BYTES)

    downloaded = await auth_client.get(f"/expenses/receipts/{receipt['id']}")
    assert downloaded.status_code == 200
    assert downloaded.content == PNG_BYTES
    assert downloaded.headers["content-type"] == "image/png"
    assert downloaded.headers["cache-control"] == "no-store, private"

    extracted = await auth_client.post(
        f"/expenses/receipts/{receipt['id']}/extract",
        headers={"X-CSRF-Token": csrf},
    )
    assert extracted.status_code == 200
    suggestion = extracted.json()
    assert suggestion["engine"] == "fallback"
    assert suggestion["title"] == "meals lunch"
    assert suggestion["categoryId"] == category["id"]
    assert suggestion["currency"] == "EUR"
    assert "llm_not_configured" in suggestion["warnings"]

    expense = await auth_client.post(
        "/expenses",
        headers={"X-CSRF-Token": csrf},
        json={
            "title": suggestion["title"],
            "date": suggestion["date"],
            "categoryId": suggestion["categoryId"],
            "amount": "42.50",
            "currency": suggestion["currency"],
            "description": suggestion["description"],
            "receiptId": receipt["id"],
        },
    )
    assert expense.status_code == 201
    expense_body = expense.json()
    assert expense_body["receiptId"] == receipt["id"]
    assert expense_body["status"] == "draft"

    pdf_upload = await auth_client.post(
        "/expenses/receipts",
        headers={"X-CSRF-Token": csrf},
        files={"file": ("invoice-taxi.pdf", PDF_BYTES, "application/pdf")},
    )
    assert pdf_upload.status_code == 201
    pdf_receipt = pdf_upload.json()
    assert pdf_receipt["contentType"] == "application/pdf"
    pdf_extract = await auth_client.post(
        f"/expenses/receipts/{pdf_receipt['id']}/extract",
        headers={"X-CSRF-Token": csrf},
    )
    assert pdf_extract.status_code == 200
    assert pdf_extract.json()["engine"] == "fallback"
    assert pdf_extract.json()["title"] == "invoice taxi"

    unknown_receipt = await auth_client.post(
        "/expenses",
        headers={"X-CSRF-Token": csrf},
        json={
            "title": "No receipt",
            "date": "2026-12-20",
            "categoryId": category["id"],
            "amount": "10.00",
            "receiptId": str(ObjectId()),
        },
    )
    assert unknown_receipt.status_code == 422
    await auth_client.post("/auth/logout", headers={"X-CSRF-Token": csrf})

    _, other_admin = await create_company("910000009", "admin@other.example.com")
    other_login = await login(auth_client, str(other_admin.email), "correct-password-123")
    assert other_login.status_code == 200
    other_csrf = auth_client.cookies.get("rembly_csrf")
    assert other_csrf
    foreign_download = await auth_client.get(f"/expenses/receipts/{receipt['id']}")
    assert foreign_download.status_code == 404
    foreign_extract = await auth_client.post(
        f"/expenses/receipts/{receipt['id']}/extract",
        headers={"X-CSRF-Token": other_csrf},
    )
    assert foreign_extract.status_code == 404
