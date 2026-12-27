import httpx
import pytest

from rembly.models.organization import Organization
from rembly.models.user import User
from tests.integration.test_authentication import create_company, login


async def register_employee(
    auth_client: httpx.AsyncClient,
    organization: Organization,
    admin_email: str,
    employee_email: str,
) -> None:
    pending = await login(auth_client, employee_email, "employee-password-123")
    assert pending.status_code == 403
    employee = await User.find_one({"orgId": organization.id, "email": employee_email})
    assert employee is not None
    assert employee.id is not None
    assert (await login(auth_client, admin_email, "correct-password-123")).status_code == 200
    csrf_cookie = auth_client.cookies.get("rembly_csrf")
    assert csrf_cookie
    approved = await auth_client.post(
        f"/admin/users/{employee.id}/approve",
        headers={"X-CSRF-Token": csrf_cookie},
    )
    assert approved.status_code == 200
    logout = await auth_client.post("/auth/logout", headers={"X-CSRF-Token": csrf_cookie})
    assert logout.status_code == 200


@pytest.mark.asyncio
async def test_expense_report_lifecycle(auth_client: httpx.AsyncClient) -> None:
    organization, admin = await create_company("800000002", "admin@expenses.example.com")
    assert (await login(auth_client, str(admin.email), "correct-password-123")).status_code == 200
    admin_csrf = auth_client.cookies.get("rembly_csrf")
    assert admin_csrf
    category_response = await auth_client.post(
        "/admin/categories",
        headers={"X-CSRF-Token": admin_csrf},
        json={"name": "Meals", "requiresReceipt": True, "maxAmount": "50.00"},
    )
    assert category_response.status_code == 201
    category = category_response.json()
    assert category["name"] == "Meals"
    assert category["maxAmount"] == "50.00"
    await auth_client.post("/auth/logout", headers={"X-CSRF-Token": admin_csrf})

    await register_employee(
        auth_client,
        organization,
        str(admin.email),
        "employee@expenses.example.com",
    )
    assert (
        await login(auth_client, "employee@expenses.example.com", "employee-password-123")
    ).status_code == 200
    csrf_cookie = auth_client.cookies.get("rembly_csrf")
    assert csrf_cookie

    categories = await auth_client.get("/categories")
    assert categories.status_code == 200
    assert [item["name"] for item in categories.json()] == ["Meals"]

    missing_csrf = await auth_client.post(
        "/expenses",
        json={
            "title": "Lunch",
            "date": "2026-12-20",
            "categoryId": category["id"],
            "amount": "12.50",
        },
    )
    assert missing_csrf.status_code == 403

    expense_response = await auth_client.post(
        "/expenses",
        headers={"X-CSRF-Token": csrf_cookie},
        json={
            "title": "Lunch",
            "date": "2026-12-20",
            "categoryId": category["id"],
            "amount": "12.50",
            "description": "Team lunch",
        },
    )
    assert expense_response.status_code == 201
    expense = expense_response.json()
    assert expense["amount"] == "12.50"
    assert expense["status"] == "draft"
    assert expense["categoryName"] == "Meals"
    assert expense["reportId"] is None

    report_response = await auth_client.post(
        "/reports",
        headers={"X-CSRF-Token": csrf_cookie},
        json={"title": "December 2026", "periodStart": "2026-12-01", "periodEnd": "2026-12-31"},
    )
    assert report_response.status_code == 201
    report = report_response.json()
    assert report["status"] == "draft"
    assert report["expenseCount"] == 0

    attached = await auth_client.post(
        f"/reports/{report['id']}/expenses/{expense['id']}",
        headers={"X-CSRF-Token": csrf_cookie},
    )
    assert attached.status_code == 200
    assert attached.json()["expenseCount"] == 1
    assert attached.json()["total"] == "12.50"
    assert attached.json()["expenses"][0]["reportId"] == report["id"]

    submitted = await auth_client.post(
        f"/reports/{report['id']}/submit",
        headers={"X-CSRF-Token": csrf_cookie},
    )
    assert submitted.status_code == 200
    assert submitted.json()["status"] == "submitted"
    assert submitted.json()["expenses"][0]["status"] == "submitted"

    locked_edit = await auth_client.patch(
        f"/expenses/{expense['id']}",
        headers={"X-CSRF-Token": csrf_cookie},
        json={"title": "Changed"},
    )
    assert locked_edit.status_code == 409
    locked_delete = await auth_client.delete(
        f"/expenses/{expense['id']}",
        headers={"X-CSRF-Token": csrf_cookie},
    )
    assert locked_delete.status_code == 409

    forbidden_queue = await auth_client.get("/admin/reports")
    assert forbidden_queue.status_code == 403
    await auth_client.post("/auth/logout", headers={"X-CSRF-Token": csrf_cookie})

    assert (await login(auth_client, str(admin.email), "correct-password-123")).status_code == 200
    admin_csrf = auth_client.cookies.get("rembly_csrf")
    assert admin_csrf
    queue = await auth_client.get("/admin/reports", params={"status": "submitted"})
    assert queue.status_code == 200
    assert len(queue.json()) == 1
    assert queue.json()[0]["ownerEmail"] == "employee@expenses.example.com"
    assert queue.json()[0]["total"] == "12.50"

    approved = await auth_client.post(
        f"/admin/reports/{report['id']}/approve",
        headers={"X-CSRF-Token": admin_csrf},
        json={"note": "Looks good"},
    )
    assert approved.status_code == 200
    assert approved.json()["status"] == "approved"
    assert approved.json()["decisionNote"] == "Looks good"
    assert approved.json()["expenses"][0]["status"] == "approved"

    reimbursed = await auth_client.post(
        f"/admin/reports/{report['id']}/reimburse",
        headers={"X-CSRF-Token": admin_csrf},
    )
    assert reimbursed.status_code == 200
    assert reimbursed.json()["status"] == "reimbursed"
    assert reimbursed.json()["expenses"][0]["status"] == "reimbursed"


@pytest.mark.asyncio
async def test_expense_validation_and_tenant_isolation(auth_client: httpx.AsyncClient) -> None:
    organization, admin = await create_company("900000001", "admin@first.example.com")
    other_org, other_admin = await create_company("700000003", "admin@second.example.com")
    assert (await login(auth_client, str(admin.email), "correct-password-123")).status_code == 200
    admin_csrf = auth_client.cookies.get("rembly_csrf")
    assert admin_csrf
    first_category = (
        await auth_client.post(
            "/admin/categories",
            headers={"X-CSRF-Token": admin_csrf},
            json={"name": "Travel"},
        )
    ).json()
    await auth_client.post("/auth/logout", headers={"X-CSRF-Token": admin_csrf})
    assert (
        await login(auth_client, str(other_admin.email), "correct-password-123")
    ).status_code == 200
    other_csrf = auth_client.cookies.get("rembly_csrf")
    assert other_csrf
    other_category = (
        await auth_client.post(
            "/admin/categories",
            headers={"X-CSRF-Token": other_csrf},
            json={"name": "Other travel"},
        )
    ).json()
    await auth_client.post("/auth/logout", headers={"X-CSRF-Token": other_csrf})

    await register_employee(
        auth_client,
        organization,
        str(admin.email),
        "employee@first.example.com",
    )
    assert (
        await login(auth_client, "employee@first.example.com", "employee-password-123")
    ).status_code == 200
    csrf_cookie = auth_client.cookies.get("rembly_csrf")
    assert csrf_cookie

    bad_amounts = ["-1.00", "12.345", "abc", ""]
    for amount in bad_amounts:
        response = await auth_client.post(
            "/expenses",
            headers={"X-CSRF-Token": csrf_cookie},
            json={
                "title": "Travel",
                "date": "2026-12-20",
                "categoryId": first_category["id"],
                "amount": amount,
            },
        )
        assert response.status_code == 422

    foreign_category = await auth_client.post(
        "/expenses",
        headers={"X-CSRF-Token": csrf_cookie},
        json={
            "title": "Travel",
            "date": "2026-12-20",
            "categoryId": other_category["id"],
            "amount": "10.00",
        },
    )
    assert foreign_category.status_code == 422

    expense = (
        await auth_client.post(
            "/expenses",
            headers={"X-CSRF-Token": csrf_cookie},
            json={
                "title": "Train",
                "date": "2026-12-20",
                "categoryId": first_category["id"],
                "amount": "10.00",
            },
        )
    ).json()
    report = (
        await auth_client.post(
            "/reports",
            headers={"X-CSRF-Token": csrf_cookie},
            json={"title": "Trip"},
        )
    ).json()

    empty_submit = await auth_client.post(
        f"/reports/{report['id']}/submit",
        headers={"X-CSRF-Token": csrf_cookie},
    )
    assert empty_submit.status_code == 422

    assert (
        await auth_client.post(
            f"/reports/{report['id']}/expenses/{expense['id']}",
            headers={"X-CSRF-Token": csrf_cookie},
        )
    ).status_code == 200
    detached = await auth_client.delete(
        f"/reports/{report['id']}/expenses/{expense['id']}",
        headers={"X-CSRF-Token": csrf_cookie},
    )
    assert detached.status_code == 200
    assert detached.json()["expenseCount"] == 0
    await auth_client.post("/auth/logout", headers={"X-CSRF-Token": csrf_cookie})

    assert (
        await login(auth_client, str(other_admin.email), "correct-password-123")
    ).status_code == 200
    other_csrf = auth_client.cookies.get("rembly_csrf")
    assert other_csrf
    foreign_report = await auth_client.get(f"/reports/{report['id']}")
    assert foreign_report.status_code == 404
    foreign_approve = await auth_client.post(
        f"/admin/reports/{report['id']}/approve",
        headers={"X-CSRF-Token": other_csrf},
    )
    assert foreign_approve.status_code == 404
    assert other_org.id is not None


@pytest.mark.asyncio
async def test_admin_edits_category_config(auth_client: httpx.AsyncClient) -> None:
    organization, admin = await create_company("810000000", "admin@categories.example.com")
    assert (await login(auth_client, str(admin.email), "correct-password-123")).status_code == 200
    csrf = auth_client.cookies.get("rembly_csrf")
    assert csrf
    created = await auth_client.post(
        "/admin/categories",
        headers={"X-CSRF-Token": csrf},
        json={"name": "Meals", "description": "Lunch", "maxAmount": "25.00"},
    )
    assert created.status_code == 201
    category_id = created.json()["id"]
    other = await auth_client.post(
        "/admin/categories",
        headers={"X-CSRF-Token": csrf},
        json={"name": "Transport"},
    )
    assert other.status_code == 201
    other_id = other.json()["id"]

    updated = await auth_client.patch(
        f"/admin/categories/{category_id}",
        headers={"X-CSRF-Token": csrf},
        json={
            "name": "Business meals",
            "description": (
                "Restaurants and client lunches.\nRules: max 40 EUR per meal, no alcohol."
            ),
            "requiresReceipt": False,
            "maxAmount": "40.00",
        },
    )
    assert updated.status_code == 200
    body = updated.json()
    assert body["name"] == "Business meals"
    assert "no alcohol" in body["description"]
    assert body["requiresReceipt"] is False
    assert body["maxAmount"] == "40.00"

    cleared = await auth_client.patch(
        f"/admin/categories/{category_id}",
        headers={"X-CSRF-Token": csrf},
        json={"maxAmount": None},
    )
    assert cleared.status_code == 200
    assert cleared.json()["maxAmount"] is None
    assert cleared.json()["description"] == body["description"]

    emptied = await auth_client.patch(
        f"/admin/categories/{category_id}",
        headers={"X-CSRF-Token": csrf},
        json={"description": ""},
    )
    assert emptied.status_code == 200
    assert emptied.json()["description"] == ""

    duplicate = await auth_client.patch(
        f"/admin/categories/{other_id}",
        headers={"X-CSRF-Token": csrf},
        json={"name": "Business meals"},
    )
    assert duplicate.status_code == 409
    await auth_client.post("/auth/logout", headers={"X-CSRF-Token": csrf})

    await register_employee(
        auth_client,
        organization,
        str(admin.email),
        "employee@categories.example.com",
    )
    assert (
        await login(auth_client, "employee@categories.example.com", "employee-password-123")
    ).status_code == 200
    employee_csrf = auth_client.cookies.get("rembly_csrf")
    assert employee_csrf
    forbidden = await auth_client.patch(
        f"/admin/categories/{category_id}",
        headers={"X-CSRF-Token": employee_csrf},
        json={"maxAmount": "10.00"},
    )
    assert forbidden.status_code == 403


@pytest.mark.asyncio
async def test_editing_and_submitting_an_expense(auth_client: httpx.AsyncClient) -> None:
    organization, admin = await create_company("900000019", "admin@submit.example.com")
    assert (await login(auth_client, str(admin.email), "correct-password-123")).status_code == 200
    admin_csrf = auth_client.cookies.get("rembly_csrf")
    assert admin_csrf
    category = (
        await auth_client.post(
            "/admin/categories",
            headers={"X-CSRF-Token": admin_csrf},
            json={"name": "Travel"},
        )
    ).json()
    await auth_client.post("/auth/logout", headers={"X-CSRF-Token": admin_csrf})

    await register_employee(
        auth_client,
        organization,
        str(admin.email),
        "employee@submit.example.com",
    )
    assert (
        await login(auth_client, "employee@submit.example.com", "employee-password-123")
    ).status_code == 200
    csrf_cookie = auth_client.cookies.get("rembly_csrf")
    assert csrf_cookie

    created = await auth_client.post(
        "/expenses",
        headers={"X-CSRF-Token": csrf_cookie},
        json={
            "title": "Train",
            "date": "2026-12-20",
            "categoryId": category["id"],
            "amount": "10.00",
            "description": "Ticket",
        },
    )
    assert created.status_code == 201
    expense_id = created.json()["id"]

    edited = await auth_client.patch(
        f"/expenses/{expense_id}",
        headers={"X-CSRF-Token": csrf_cookie},
        json={
            "title": "Train to Paris",
            "date": "2026-12-21",
            "categoryId": category["id"],
            "description": "Ticket",
            "budgetId": None,
            "amount": "12.00",
            "currency": "EUR",
            "country": "FR",
            "receiptId": None,
        },
    )
    assert edited.status_code == 200
    assert edited.json()["title"] == "Train to Paris"
    assert edited.json()["amount"] == "12.00"

    submitted = await auth_client.post(
        f"/expenses/{expense_id}/submit",
        headers={"X-CSRF-Token": csrf_cookie},
    )
    assert submitted.status_code == 200
    assert submitted.json()["status"] == "submitted"
    report_id = submitted.json()["reportId"]
    assert report_id is not None

    reports = await auth_client.get("/reports")
    assert reports.status_code == 200
    assert len(reports.json()) == 1
    assert reports.json()[0]["id"] == report_id
    assert reports.json()[0]["title"] == "Expense report 21/12/2026"
    assert reports.json()[0]["status"] == "submitted"
    assert reports.json()[0]["periodStart"] == "2026-12-21"
    assert reports.json()[0]["expenseCount"] == 1

    again = await auth_client.post(
        f"/expenses/{expense_id}/submit",
        headers={"X-CSRF-Token": csrf_cookie},
    )
    assert again.status_code == 409


@pytest.mark.asyncio
async def test_submitting_an_expense_joins_its_draft_report(auth_client: httpx.AsyncClient) -> None:
    organization, admin = await create_company("900000027", "admin@group.example.com")
    assert (await login(auth_client, str(admin.email), "correct-password-123")).status_code == 200
    admin_csrf = auth_client.cookies.get("rembly_csrf")
    assert admin_csrf
    category = (
        await auth_client.post(
            "/admin/categories",
            headers={"X-CSRF-Token": admin_csrf},
            json={"name": "Travel"},
        )
    ).json()
    await auth_client.post("/auth/logout", headers={"X-CSRF-Token": admin_csrf})

    await register_employee(
        auth_client,
        organization,
        str(admin.email),
        "employee@group.example.com",
    )
    assert (
        await login(auth_client, "employee@group.example.com", "employee-password-123")
    ).status_code == 200
    csrf_cookie = auth_client.cookies.get("rembly_csrf")
    assert csrf_cookie
    report = (
        await auth_client.post(
            "/reports",
            headers={"X-CSRF-Token": csrf_cookie},
            json={"title": "Trip", "description": "Two expenses"},
        )
    ).json()
    expense_ids: list[str] = []
    for title in ("Train", "Hotel"):
        created = await auth_client.post(
            "/expenses",
            headers={"X-CSRF-Token": csrf_cookie},
            json={
                "title": title,
                "date": "2026-12-20",
                "categoryId": category["id"],
                "amount": "20.00",
            },
        )
        assert created.status_code == 201
        expense_ids.append(created.json()["id"])
        attached = await auth_client.post(
            f"/reports/{report['id']}/expenses/{created.json()['id']}",
            headers={"X-CSRF-Token": csrf_cookie},
        )
        assert attached.status_code == 200

    submitted = await auth_client.post(
        f"/expenses/{expense_ids[0]}/submit",
        headers={"X-CSRF-Token": csrf_cookie},
    )
    assert submitted.status_code == 200
    assert submitted.json()["reportId"] == report["id"]
    assert submitted.json()["status"] == "submitted"

    detail = await auth_client.get(f"/reports/{report['id']}")
    assert detail.status_code == 200
    assert detail.json()["status"] == "submitted"
    assert [item["status"] for item in detail.json()["expenses"]] == ["submitted", "submitted"]
    reports = await auth_client.get("/reports")
    assert len(reports.json()) == 1


@pytest.mark.asyncio
async def test_selected_expenses_are_submitted_as_one_report(
    auth_client: httpx.AsyncClient,
) -> None:
    organization, admin = await create_company("900000035", "admin@selection.example.com")
    assert (await login(auth_client, str(admin.email), "correct-password-123")).status_code == 200
    admin_csrf = auth_client.cookies.get("rembly_csrf")
    assert admin_csrf
    category = (
        await auth_client.post(
            "/admin/categories",
            headers={"X-CSRF-Token": admin_csrf},
            json={"name": "Travel"},
        )
    ).json()
    await auth_client.post("/auth/logout", headers={"X-CSRF-Token": admin_csrf})

    await register_employee(
        auth_client,
        organization,
        str(admin.email),
        "employee@selection.example.com",
    )
    assert (
        await login(auth_client, "employee@selection.example.com", "employee-password-123")
    ).status_code == 200
    csrf_cookie = auth_client.cookies.get("rembly_csrf")
    assert csrf_cookie

    expense_ids: list[str] = []
    for title, amount, day in (
        ("Train", "20.00", "2026-12-20"),
        ("Hotel", "80.50", "2026-12-22"),
        ("Taxi", "13.50", "2026-12-21"),
    ):
        created = await auth_client.post(
            "/expenses",
            headers={"X-CSRF-Token": csrf_cookie},
            json={
                "title": title,
                "date": day,
                "categoryId": category["id"],
                "amount": amount,
            },
        )
        assert created.status_code == 201
        expense_ids.append(created.json()["id"])

    submitted = await auth_client.post(
        "/expenses/submit",
        headers={"X-CSRF-Token": csrf_cookie},
        json={"expenseIds": expense_ids[:2]},
    )
    assert submitted.status_code == 200
    report = submitted.json()
    assert report["title"] == "Expense report 20/12/2026 – 22/12/2026"
    assert report["periodStart"] == "2026-12-20"
    assert report["periodEnd"] == "2026-12-22"
    assert report["status"] == "submitted"
    assert report["expenseCount"] == 2
    assert report["total"] == "100.50"
    assert {item["title"] for item in report["expenses"]} == {"Train", "Hotel"}

    expenses = await auth_client.get("/expenses")
    statuses = {item["title"]: item["status"] for item in expenses.json()}
    assert statuses == {"Train": "submitted", "Hotel": "submitted", "Taxi": "draft"}

    already_submitted = await auth_client.post(
        "/expenses/submit",
        headers={"X-CSRF-Token": csrf_cookie},
        json={"expenseIds": [expense_ids[0]]},
    )
    assert already_submitted.status_code == 409
    unknown = await auth_client.post(
        "/expenses/submit",
        headers={"X-CSRF-Token": csrf_cookie},
        json={"expenseIds": ["000000000000000000000000"]},
    )
    assert unknown.status_code == 404
    empty = await auth_client.post(
        "/expenses/submit",
        headers={"X-CSRF-Token": csrf_cookie},
        json={"expenseIds": []},
    )
    assert empty.status_code == 422
