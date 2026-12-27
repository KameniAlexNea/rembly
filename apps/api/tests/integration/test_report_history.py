import csv
import io

import httpx
import pytest

from rembly.models.organization import Organization
from tests.integration.test_authentication import create_company, login
from tests.integration.test_expenses import register_employee


async def make_reviewer(
    auth_client: httpx.AsyncClient,
    organization: Organization,
    admin_email: str,
    email: str,
) -> None:
    await register_employee(auth_client, organization, admin_email, email)
    assert (await login(auth_client, admin_email, "correct-password-123")).status_code == 200
    csrf = auth_client.cookies.get("rembly_csrf")
    assert csrf
    users = await auth_client.get("/admin/users")
    member = next(item for item in users.json() if item["email"] == email)
    granted = await auth_client.patch(
        f"/admin/users/{member['id']}/roles",
        headers={"X-CSRF-Token": csrf},
        json={"roles": ["employee", "reviewer"]},
    )
    assert granted.status_code == 200
    await auth_client.post("/auth/logout", headers={"X-CSRF-Token": csrf})


async def submit_report(
    auth_client: httpx.AsyncClient,
    category_id: str,
    *,
    title: str = "Business trip",
    description: str = "Flight to Paris",
) -> str:
    csrf = auth_client.cookies.get("rembly_csrf")
    assert csrf
    expense = await auth_client.post(
        "/expenses",
        headers={"X-CSRF-Token": csrf},
        json={
            "title": "AirFrance flight",
            "date": "2026-12-20",
            "categoryId": category_id,
            "amount": "100.00",
            "currency": "EUR",
        },
    )
    assert expense.status_code == 201
    report = await auth_client.post(
        "/reports",
        headers={"X-CSRF-Token": csrf},
        json={"title": title, "description": description},
    )
    assert report.status_code == 201
    report_id = str(report.json()["id"])
    attached = await auth_client.post(
        f"/reports/{report_id}/expenses/{expense.json()['id']}",
        headers={"X-CSRF-Token": csrf},
    )
    assert attached.status_code == 200
    submitted = await auth_client.post(
        f"/reports/{report_id}/submit",
        headers={"X-CSRF-Token": csrf},
    )
    assert submitted.status_code == 200
    return report_id


@pytest.mark.asyncio
async def test_report_description_and_history_timeline(auth_client: httpx.AsyncClient) -> None:
    organization, admin = await create_company("930000005", "admin@history.example.com")
    assert (await login(auth_client, str(admin.email), "correct-password-123")).status_code == 200
    admin_csrf = auth_client.cookies.get("rembly_csrf")
    assert admin_csrf
    category = await auth_client.post(
        "/admin/categories",
        headers={"X-CSRF-Token": admin_csrf},
        json={"name": "Travel", "requiresReceipt": False},
    )
    assert category.status_code == 201
    category_id = category.json()["id"]
    await auth_client.post("/auth/logout", headers={"X-CSRF-Token": admin_csrf})

    await register_employee(
        auth_client,
        organization,
        str(admin.email),
        "employee@history.example.com",
    )
    assert (
        await login(auth_client, "employee@history.example.com", "employee-password-123")
    ).status_code == 200
    report_id = await submit_report(auth_client, category_id, description="Flight to Paris")
    employee_csrf = auth_client.cookies.get("rembly_csrf")
    assert employee_csrf

    detail = await auth_client.get(f"/reports/{report_id}")
    assert detail.status_code == 200
    body = detail.json()
    assert body["description"] == "Flight to Paris"
    assert [event["type"] for event in body["events"]] == ["created", "submitted"]
    assert {event["actorEmail"] for event in body["events"]} == {"employee@history.example.com"}
    await auth_client.post("/auth/logout", headers={"X-CSRF-Token": employee_csrf})

    assert (await login(auth_client, str(admin.email), "correct-password-123")).status_code == 200
    csrf = auth_client.cookies.get("rembly_csrf")
    assert csrf
    approved = await auth_client.post(
        f"/admin/reports/{report_id}/approve",
        headers={"X-CSRF-Token": csrf},
        json={"note": "All right, go for it!"},
    )
    assert approved.status_code == 200
    approved_body = approved.json()
    assert [event["type"] for event in approved_body["events"]] == [
        "created",
        "submitted",
        "approved",
    ]
    assert approved_body["events"][-1]["note"] == "All right, go for it!"
    assert approved_body["events"][-1]["actorEmail"] == "admin@history.example.com"
    assert approved_body["decidedByEmail"] == "admin@history.example.com"
    assert approved_body["decidedAt"] is not None

    reimbursed = await auth_client.post(
        f"/admin/reports/{report_id}/reimburse",
        headers={"X-CSRF-Token": csrf},
    )
    assert reimbursed.status_code == 200
    assert [event["type"] for event in reimbursed.json()["events"]] == [
        "created",
        "submitted",
        "approved",
        "reimbursed",
    ]


@pytest.mark.asyncio
async def test_report_assigns_validator_and_restricts_decision(
    auth_client: httpx.AsyncClient,
) -> None:
    organization, admin = await create_company("930000013", "admin@validator.example.com")
    assert (await login(auth_client, str(admin.email), "correct-password-123")).status_code == 200
    admin_csrf = auth_client.cookies.get("rembly_csrf")
    assert admin_csrf
    category = await auth_client.post(
        "/admin/categories",
        headers={"X-CSRF-Token": admin_csrf},
        json={"name": "Travel", "requiresReceipt": False},
    )
    assert category.status_code == 201
    category_id = category.json()["id"]
    await auth_client.post("/auth/logout", headers={"X-CSRF-Token": admin_csrf})

    for email in (
        "employee@validator.example.com",
        "reviewer-one@validator.example.com",
        "reviewer-two@validator.example.com",
    ):
        await make_reviewer(auth_client, organization, str(admin.email), email)

    assert (
        await login(auth_client, "employee@validator.example.com", "employee-password-123")
    ).status_code == 200
    report_id = await submit_report(auth_client, category_id)
    validator = (await auth_client.get(f"/reports/{report_id}")).json()["validatorEmail"]
    assert validator in {
        "reviewer-one@validator.example.com",
        "reviewer-two@validator.example.com",
    }
    assert (await auth_client.get("/admin/users")).status_code == 403
    csrf = auth_client.cookies.get("rembly_csrf")
    assert csrf
    await auth_client.post("/auth/logout", headers={"X-CSRF-Token": csrf})

    other_reviewer = (
        "reviewer-two@validator.example.com"
        if validator == "reviewer-one@validator.example.com"
        else "reviewer-one@validator.example.com"
    )
    assert (await login(auth_client, other_reviewer, "employee-password-123")).status_code == 200
    other_csrf = auth_client.cookies.get("rembly_csrf")
    assert other_csrf
    forbidden = await auth_client.post(
        f"/admin/reports/{report_id}/approve",
        headers={"X-CSRF-Token": other_csrf},
        json={"note": "Not my report"},
    )
    assert forbidden.status_code == 403
    assert forbidden.json()["detail"] == "Report is assigned to another validator"
    await auth_client.post("/auth/logout", headers={"X-CSRF-Token": other_csrf})

    assert (await login(auth_client, str(validator), "employee-password-123")).status_code == 200
    validator_csrf = auth_client.cookies.get("rembly_csrf")
    assert validator_csrf
    approved = await auth_client.post(
        f"/admin/reports/{report_id}/approve",
        headers={"X-CSRF-Token": validator_csrf},
        json={"note": "Approved by the assigned validator"},
    )
    assert approved.status_code == 200
    assert approved.json()["status"] == "approved"


@pytest.mark.asyncio
async def test_reports_csv_export(auth_client: httpx.AsyncClient) -> None:
    organization, admin = await create_company("930000021", "admin@export.example.com")
    assert (await login(auth_client, str(admin.email), "correct-password-123")).status_code == 200
    admin_csrf = auth_client.cookies.get("rembly_csrf")
    assert admin_csrf
    category = await auth_client.post(
        "/admin/categories",
        headers={"X-CSRF-Token": admin_csrf},
        json={"name": "Travel", "requiresReceipt": False},
    )
    assert category.status_code == 201
    category_id = category.json()["id"]
    await auth_client.post("/auth/logout", headers={"X-CSRF-Token": admin_csrf})

    await register_employee(
        auth_client,
        organization,
        str(admin.email),
        "employee@export.example.com",
    )
    assert (
        await login(auth_client, "employee@export.example.com", "employee-password-123")
    ).status_code == 200
    report_id = await submit_report(auth_client, category_id, title="Business trip")
    csrf = auth_client.cookies.get("rembly_csrf")
    assert csrf

    exported = await auth_client.get("/reports/export")
    assert exported.status_code == 200
    assert exported.headers["content-type"].startswith("text/csv")
    assert "attachment" in exported.headers["content-disposition"]
    employee_rows = list(csv.DictReader(io.StringIO(exported.text)))
    assert [row["id"] for row in employee_rows] == [report_id]
    assert employee_rows[0]["title"] == "Business trip"
    assert employee_rows[0]["status"] == "submitted"
    assert employee_rows[0]["employee"] == "employee@export.example.com"
    await auth_client.post("/auth/logout", headers={"X-CSRF-Token": csrf})

    assert (await login(auth_client, str(admin.email), "correct-password-123")).status_code == 200
    admin_csrf = auth_client.cookies.get("rembly_csrf")
    assert admin_csrf
    admin_export = await auth_client.get("/admin/reports/export", params={"status": "submitted"})
    assert admin_export.status_code == 200
    admin_rows = list(csv.DictReader(io.StringIO(admin_export.text)))
    assert [row["id"] for row in admin_rows] == [report_id]
    empty_export = await auth_client.get("/admin/reports/export", params={"status": "approved"})
    assert empty_export.status_code == 200
    assert list(csv.DictReader(io.StringIO(empty_export.text))) == []


@pytest.mark.asyncio
async def test_reviewer_accepts_some_receipts_and_rejects_others(
    auth_client: httpx.AsyncClient,
) -> None:
    organization, admin = await create_company("930000047", "admin@partial.example.com")
    assert (await login(auth_client, str(admin.email), "correct-password-123")).status_code == 200
    admin_csrf = auth_client.cookies.get("rembly_csrf")
    assert admin_csrf
    category = await auth_client.post(
        "/admin/categories",
        headers={"X-CSRF-Token": admin_csrf},
        json={"name": "Travel", "requiresReceipt": False},
    )
    assert category.status_code == 201
    category_id = category.json()["id"]
    await auth_client.post("/auth/logout", headers={"X-CSRF-Token": admin_csrf})

    await register_employee(
        auth_client,
        organization,
        str(admin.email),
        "employee@partial.example.com",
    )
    assert (
        await login(auth_client, "employee@partial.example.com", "employee-password-123")
    ).status_code == 200
    csrf = auth_client.cookies.get("rembly_csrf")
    assert csrf
    report = (
        await auth_client.post(
            "/reports",
            headers={"X-CSRF-Token": csrf},
            json={"title": "Business trip"},
        )
    ).json()
    expense_ids: list[str] = []
    for title, amount in (("Train", "30.00"), ("Hotel", "100.00"), ("Taxi", "20.00")):
        expense = await auth_client.post(
            "/expenses",
            headers={"X-CSRF-Token": csrf},
            json={
                "title": title,
                "date": "2026-12-20",
                "categoryId": category_id,
                "amount": amount,
            },
        )
        assert expense.status_code == 201
        expense_ids.append(expense.json()["id"])
        attached = await auth_client.post(
            f"/reports/{report['id']}/expenses/{expense.json()['id']}",
            headers={"X-CSRF-Token": csrf},
        )
        assert attached.status_code == 200
    submitted = await auth_client.post(
        f"/reports/{report['id']}/submit",
        headers={"X-CSRF-Token": csrf},
    )
    assert submitted.status_code == 200
    await auth_client.post("/auth/logout", headers={"X-CSRF-Token": csrf})

    assert (await login(auth_client, str(admin.email), "correct-password-123")).status_code == 200
    admin_csrf = auth_client.cookies.get("rembly_csrf")
    assert admin_csrf

    approved_expense = await auth_client.post(
        f"/admin/reports/{report['id']}/expenses/{expense_ids[0]}/decision",
        headers={"X-CSRF-Token": admin_csrf},
        json={"decision": "approve"},
    )
    assert approved_expense.status_code == 200
    partial = approved_expense.json()
    assert partial["status"] == "submitted"
    assert {item["title"]: item["status"] for item in partial["expenses"]} == {
        "Train": "approved",
        "Hotel": "submitted",
        "Taxi": "submitted",
    }
    assert partial["reimbursableTotal"] == "30.00"

    rejected_expense = await auth_client.post(
        f"/admin/reports/{report['id']}/expenses/{expense_ids[1]}/decision",
        headers={"X-CSRF-Token": admin_csrf},
        json={"decision": "reject"},
    )
    assert rejected_expense.status_code == 200
    assert rejected_expense.json()["status"] == "submitted"

    decided_twice = await auth_client.post(
        f"/admin/reports/{report['id']}/expenses/{expense_ids[0]}/decision",
        headers={"X-CSRF-Token": admin_csrf},
        json={"decision": "reject"},
    )
    assert decided_twice.status_code == 409

    last = await auth_client.post(
        f"/admin/reports/{report['id']}/expenses/{expense_ids[2]}/decision",
        headers={"X-CSRF-Token": admin_csrf},
        json={"decision": "approve", "note": "Taxi ok"},
    )
    assert last.status_code == 200
    closed = last.json()
    assert closed["status"] == "approved"
    assert closed["decisionNote"] == "Taxi ok"
    assert [event["type"] for event in closed["events"]] == ["created", "submitted", "approved"]
    assert closed["total"] == "150.00"
    assert closed["reimbursableTotal"] == "50.00"

    reimbursed = await auth_client.post(
        f"/admin/reports/{report['id']}/reimburse",
        headers={"X-CSRF-Token": admin_csrf},
    )
    assert reimbursed.status_code == 200
    assert {item["title"]: item["status"] for item in reimbursed.json()["expenses"]} == {
        "Train": "reimbursed",
        "Hotel": "rejected",
        "Taxi": "reimbursed",
    }
    assert reimbursed.json()["reimbursableTotal"] == "50.00"

    unknown_expense = await auth_client.post(
        f"/admin/reports/{report['id']}/expenses/{expense_ids[0]}/decision",
        headers={"X-CSRF-Token": admin_csrf},
        json={"decision": "approve"},
    )
    assert unknown_expense.status_code == 409
