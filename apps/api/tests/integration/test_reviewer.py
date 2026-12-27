import httpx
import pytest

from tests.integration.test_authentication import create_company, login
from tests.integration.test_expenses import register_employee


async def submit_an_expense_report(auth_client: httpx.AsyncClient, category_id: str) -> str:
    csrf = auth_client.cookies.get("rembly_csrf")
    assert csrf
    expense = await auth_client.post(
        "/expenses",
        headers={"X-CSRF-Token": csrf},
        json={
            "title": "Client lunch",
            "date": "2026-12-20",
            "categoryId": category_id,
            "amount": "42.50",
            "currency": "EUR",
            "description": "Lunch with a client",
        },
    )
    assert expense.status_code == 201
    report = await auth_client.post(
        "/reports",
        headers={"X-CSRF-Token": csrf},
        json={"title": "December report"},
    )
    assert report.status_code == 201
    report_id = report.json()["id"]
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
    assert submitted.json()["status"] == "submitted"
    return str(report_id)


@pytest.mark.asyncio
async def test_admin_grants_reviewer_role_and_reviewer_reviews_reports(
    auth_client: httpx.AsyncClient,
) -> None:
    organization, admin = await create_company("920000007", "admin@review.example.com")
    admin_login = await login(auth_client, str(admin.email), "correct-password-123")
    assert admin_login.status_code == 200
    admin_id = admin_login.json()["user"]["id"]
    csrf = auth_client.cookies.get("rembly_csrf")
    assert csrf
    category_response = await auth_client.post(
        "/admin/categories",
        headers={"X-CSRF-Token": csrf},
        json={"name": "Meals", "requiresReceipt": True},
    )
    assert category_response.status_code == 201
    category_id = category_response.json()["id"]
    await auth_client.post("/auth/logout", headers={"X-CSRF-Token": csrf})

    await register_employee(
        auth_client,
        organization,
        str(admin.email),
        "reviewer@review.example.com",
    )
    employee_login = await login(
        auth_client,
        "reviewer@review.example.com",
        "employee-password-123",
    )
    assert employee_login.status_code == 200
    employee_id = employee_login.json()["user"]["id"]
    report_id = await submit_an_expense_report(auth_client, category_id)

    assert (await auth_client.get("/admin/reports")).status_code == 403
    employee_csrf = auth_client.cookies.get("rembly_csrf")
    assert employee_csrf
    await auth_client.post("/auth/logout", headers={"X-CSRF-Token": employee_csrf})

    admin_login = await login(auth_client, str(admin.email), "correct-password-123")
    assert admin_login.status_code == 200
    csrf = auth_client.cookies.get("rembly_csrf")
    assert csrf
    forbidden_role = await auth_client.patch(
        f"/admin/users/{employee_id}/roles",
        headers={"X-CSRF-Token": csrf},
        json={"roles": ["admin"]},
    )
    assert forbidden_role.status_code == 422
    self_roles = await auth_client.patch(
        f"/admin/users/{admin_id}/roles",
        headers={"X-CSRF-Token": csrf},
        json={"roles": ["employee"]},
    )
    assert self_roles.status_code == 403
    granted = await auth_client.patch(
        f"/admin/users/{employee_id}/roles",
        headers={"X-CSRF-Token": csrf},
        json={"roles": ["employee", "reviewer"]},
    )
    assert granted.status_code == 200
    assert granted.json()["roles"] == ["employee", "reviewer"]
    await auth_client.post("/auth/logout", headers={"X-CSRF-Token": csrf})

    reviewer_login = await login(
        auth_client,
        "reviewer@review.example.com",
        "employee-password-123",
    )
    assert reviewer_login.status_code == 200
    assert "reviewer" in reviewer_login.json()["user"]["roles"]
    reviewer_csrf = auth_client.cookies.get("rembly_csrf")
    assert reviewer_csrf
    queue = await auth_client.get("/admin/reports")
    assert queue.status_code == 200
    assert [item["id"] for item in queue.json()] == [report_id]
    detail = await auth_client.get(f"/reports/{report_id}")
    assert detail.status_code == 200
    approved = await auth_client.post(
        f"/admin/reports/{report_id}/approve",
        headers={"X-CSRF-Token": reviewer_csrf},
        json={"note": "Approved by reviewer"},
    )
    assert approved.status_code == 200
    assert approved.json()["status"] == "approved"
    reimburse = await auth_client.post(
        f"/admin/reports/{report_id}/reimburse",
        headers={"X-CSRF-Token": reviewer_csrf},
    )
    assert reimburse.status_code == 403
    users = await auth_client.get("/admin/users")
    assert users.status_code == 403
    category_attempt = await auth_client.post(
        "/admin/categories",
        headers={"X-CSRF-Token": reviewer_csrf},
        json={"name": "Forged"},
    )
    assert category_attempt.status_code == 403
    re_grant = await auth_client.patch(
        f"/admin/users/{employee_id}/roles",
        headers={"X-CSRF-Token": reviewer_csrf},
        json={"roles": ["employee"]},
    )
    assert re_grant.status_code == 403
    await auth_client.post("/auth/logout", headers={"X-CSRF-Token": reviewer_csrf})

    admin_login = await login(auth_client, str(admin.email), "correct-password-123")
    assert admin_login.status_code == 200
    csrf = auth_client.cookies.get("rembly_csrf")
    assert csrf
    reimburse_admin = await auth_client.post(
        f"/admin/reports/{report_id}/reimburse",
        headers={"X-CSRF-Token": csrf},
    )
    assert reimburse_admin.status_code == 200
    assert reimburse_admin.json()["status"] == "reimbursed"
    revoked = await auth_client.patch(
        f"/admin/users/{employee_id}/roles",
        headers={"X-CSRF-Token": csrf},
        json={"roles": ["employee"]},
    )
    assert revoked.status_code == 200
    assert revoked.json()["roles"] == ["employee"]
