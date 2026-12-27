import httpx
import pytest

from rembly.models.organization import Organization
from tests.integration.test_authentication import create_company, login
from tests.integration.test_expenses import register_employee


async def admin_setup(
    auth_client: httpx.AsyncClient,
    siren: str,
    domain: str,
) -> tuple[str, str, str]:
    organization, admin = await create_company(siren, f"admin@{domain}")
    login_response = await login(auth_client, str(admin.email), "correct-password-123")
    assert login_response.status_code == 200
    admin_id = login_response.json()["user"]["id"]
    csrf = auth_client.cookies.get("rembly_csrf") or ""
    assert csrf
    return str(organization.id), admin_id, str(csrf)


async def employee_session(
    auth_client: httpx.AsyncClient,
    organization_id: str,
    admin_email: str,
    employee_email: str,
) -> tuple[str, str]:
    organization = await Organization.get(organization_id)
    assert organization is not None
    await register_employee(auth_client, organization, admin_email, employee_email)
    login_response = await login(auth_client, employee_email, "employee-password-123")
    assert login_response.status_code == 200
    employee_id = login_response.json()["user"]["id"]
    csrf = auth_client.cookies.get("rembly_csrf") or ""
    assert csrf
    return str(employee_id), str(csrf)


@pytest.mark.asyncio
async def test_mileage_rates_and_mileage_expense(auth_client: httpx.AsyncClient) -> None:
    _, _, admin_csrf = await admin_setup(auth_client, "840000004", "mileage.example.com")
    created = await auth_client.post(
        "/admin/mileage-rates",
        headers={"X-CSRF-Token": admin_csrf},
        json={"name": "Car", "ratePerKm": "0.40"},
    )
    assert created.status_code == 201
    rate_id = created.json()["id"]
    duplicate = await auth_client.post(
        "/admin/mileage-rates",
        headers={"X-CSRF-Token": admin_csrf},
        json={"name": "Car", "ratePerKm": "0.45"},
    )
    assert duplicate.status_code == 409
    updated = await auth_client.patch(
        f"/admin/mileage-rates/{rate_id}",
        headers={"X-CSRF-Token": admin_csrf},
        json={"ratePerKm": "0.50"},
    )
    assert updated.status_code == 200
    assert updated.json()["ratePerKm"] == "0.50"
    category = await auth_client.post(
        "/admin/categories",
        headers={"X-CSRF-Token": admin_csrf},
        json={"name": "Transport"},
    )
    assert category.status_code == 201
    category_id = category.json()["id"]
    await auth_client.post("/auth/logout", headers={"X-CSRF-Token": admin_csrf})

    await register_employee(
        auth_client,
        await _organization("840000004"),
        "admin@mileage.example.com",
        "employee@mileage.example.com",
    )
    assert (
        await login(auth_client, "employee@mileage.example.com", "employee-password-123")
    ).status_code == 200
    csrf = auth_client.cookies.get("rembly_csrf") or ""
    assert csrf
    rates = await auth_client.get("/mileage-rates")
    assert rates.status_code == 200
    assert [item["name"] for item in rates.json()] == ["Car"]
    forbidden = await auth_client.post(
        "/admin/mileage-rates",
        headers={"X-CSRF-Token": csrf},
        json={"name": "Bike", "ratePerKm": "0.10"},
    )
    assert forbidden.status_code == 403

    both = await auth_client.post(
        "/expenses",
        headers={"X-CSRF-Token": csrf},
        json={
            "title": "Drive",
            "date": "2026-12-20",
            "categoryId": category_id,
            "amount": "10.00",
            "mileage": {"rateId": rate_id, "distanceKm": "100"},
        },
    )
    assert both.status_code == 422
    neither = await auth_client.post(
        "/expenses",
        headers={"X-CSRF-Token": csrf},
        json={"title": "Drive", "date": "2026-12-20", "categoryId": category_id},
    )
    assert neither.status_code == 422
    bad_rate = await auth_client.post(
        "/expenses",
        headers={"X-CSRF-Token": csrf},
        json={
            "title": "Drive",
            "date": "2026-12-20",
            "categoryId": category_id,
            "mileage": {"rateId": "6b30d284fe288635ef2b0395", "distanceKm": "10"},
        },
    )
    assert bad_rate.status_code == 422
    created_expense = await auth_client.post(
        "/expenses",
        headers={"X-CSRF-Token": csrf},
        json={
            "title": "Client visit",
            "date": "2026-12-20",
            "categoryId": category_id,
            "mileage": {"rateId": rate_id, "distanceKm": "100"},
        },
    )
    assert created_expense.status_code == 201
    expense = created_expense.json()
    assert expense["amount"] == "50.00"
    assert expense["currency"] == "EUR"
    assert expense["distanceKm"] == "100.00"
    assert expense["mileageRate"] == "0.50"
    assert expense["mileageRateId"] == rate_id
    edited = await auth_client.patch(
        f"/expenses/{expense['id']}",
        headers={"X-CSRF-Token": csrf},
        json={"mileage": {"rateId": rate_id, "distanceKm": "120"}},
    )
    assert edited.status_code == 200
    assert edited.json()["amount"] == "60.00"
    assert edited.json()["distanceKm"] == "120.00"
    await auth_client.post("/auth/logout", headers={"X-CSRF-Token": csrf})

    admin_login = await login(auth_client, "admin@mileage.example.com", "correct-password-123")
    assert admin_login.status_code == 200
    admin_csrf = auth_client.cookies.get("rembly_csrf") or ""
    assert admin_csrf
    deactivated = await auth_client.patch(
        f"/admin/mileage-rates/{rate_id}",
        headers={"X-CSRF-Token": admin_csrf},
        json={"active": False},
    )
    assert deactivated.status_code == 200
    await auth_client.post("/auth/logout", headers={"X-CSRF-Token": admin_csrf})
    assert (
        await login(auth_client, "employee@mileage.example.com", "employee-password-123")
    ).status_code == 200
    csrf = auth_client.cookies.get("rembly_csrf") or ""
    assert csrf
    assert (await auth_client.get("/mileage-rates")).json() == []
    inactive = await auth_client.post(
        "/expenses",
        headers={"X-CSRF-Token": csrf},
        json={
            "title": "Drive",
            "date": "2026-12-21",
            "categoryId": category_id,
            "mileage": {"rateId": rate_id, "distanceKm": "10"},
        },
    )
    assert inactive.status_code == 422


async def _organization(siren: str) -> Organization:
    organization = await Organization.find_one({"siren": siren})
    assert organization is not None
    return organization


@pytest.mark.asyncio
async def test_member_policy_and_category_limits(auth_client: httpx.AsyncClient) -> None:
    org_id, admin_id, admin_csrf = await admin_setup(auth_client, "850000001", "limits.example.com")
    meals = await auth_client.post(
        "/admin/categories",
        headers={"X-CSRF-Token": admin_csrf},
        json={"name": "Meals", "maxAmount": "50.00"},
    )
    assert meals.status_code == 201
    meals_id = meals.json()["id"]
    transport = await auth_client.post(
        "/admin/categories",
        headers={"X-CSRF-Token": admin_csrf},
        json={
            "name": "Transport",
            "periodMaxAmount": "100.00",
            "periodDays": 30,
        },
    )
    assert transport.status_code == 201
    transport_body = transport.json()
    assert transport_body["periodMaxAmount"] == "100.00"
    assert transport_body["periodDays"] == 30
    transport_id = transport_body["id"]
    invalid_period = await auth_client.post(
        "/admin/categories",
        headers={"X-CSRF-Token": admin_csrf},
        json={"name": "Broken", "periodMaxAmount": "10.00"},
    )
    assert invalid_period.status_code == 422
    await auth_client.post("/auth/logout", headers={"X-CSRF-Token": admin_csrf})

    organization = await Organization.get(org_id)
    assert organization is not None
    await register_employee(
        auth_client,
        organization,
        "admin@limits.example.com",
        "employee@limits.example.com",
    )
    employee_login = await login(
        auth_client,
        "employee@limits.example.com",
        "employee-password-123",
    )
    assert employee_login.status_code == 200
    employee_id = employee_login.json()["user"]["id"]
    csrf = auth_client.cookies.get("rembly_csrf") or ""
    assert csrf

    def payload(category_id: str, amount: str, **extra: str) -> dict[str, str]:
        body = {
            "title": "Expense",
            "date": "2026-12-20",
            "categoryId": category_id,
            "amount": amount,
        }
        body.update(extra)
        return body

    over_category = await auth_client.post(
        "/expenses",
        headers={"X-CSRF-Token": csrf},
        json=payload(meals_id, "60.00"),
    )
    assert over_category.status_code == 422
    first = await auth_client.post(
        "/expenses",
        headers={"X-CSRF-Token": csrf},
        json=payload(transport_id, "60.00"),
    )
    assert first.status_code == 201
    second = await auth_client.post(
        "/expenses",
        headers={"X-CSRF-Token": csrf},
        json=payload(transport_id, "30.00"),
    )
    assert second.status_code == 201
    over_period = await auth_client.post(
        "/expenses",
        headers={"X-CSRF-Token": csrf},
        json=payload(transport_id, "20.00"),
    )
    assert over_period.status_code == 422
    await auth_client.post("/auth/logout", headers={"X-CSRF-Token": csrf})

    admin_login = await login(auth_client, "admin@limits.example.com", "correct-password-123")
    assert admin_login.status_code == 200
    admin_csrf = auth_client.cookies.get("rembly_csrf") or ""
    assert admin_csrf
    wrong_pair = await auth_client.patch(
        f"/admin/users/{employee_id}/policy",
        headers={"X-CSRF-Token": admin_csrf},
        json={"spendingLimit": "100.00"},
    )
    assert wrong_pair.status_code == 422
    admin_policy = await auth_client.patch(
        f"/admin/users/{admin_id}/policy",
        headers={"X-CSRF-Token": admin_csrf},
        json={"spendingLimit": "100.00", "spendingPeriodDays": 30},
    )
    assert admin_policy.status_code == 403
    assigned = await auth_client.patch(
        f"/admin/users/{employee_id}/policy",
        headers={"X-CSRF-Token": admin_csrf},
        json={
            "spendingLimit": "200.00",
            "spendingPeriodDays": 30,
            "allowedCategoryIds": [meals_id],
            "allowForeignCurrency": False,
            "allowInternationalExpenses": False,
        },
    )
    assert assigned.status_code == 200
    policy_user = assigned.json()
    assert policy_user["spendingLimit"] == "200.00"
    assert policy_user["spendingPeriodDays"] == 30
    assert policy_user["allowedCategoryIds"] == [meals_id]
    assert policy_user["allowForeignCurrency"] is False
    assert policy_user["allowInternationalExpenses"] is False
    await auth_client.post("/auth/logout", headers={"X-CSRF-Token": admin_csrf})

    assert (
        await login(auth_client, "employee@limits.example.com", "employee-password-123")
    ).status_code == 200
    csrf = auth_client.cookies.get("rembly_csrf") or ""
    assert csrf
    blocked_category = await auth_client.post(
        "/expenses",
        headers={"X-CSRF-Token": csrf},
        json=payload(transport_id, "5.00"),
    )
    assert blocked_category.status_code == 422
    blocked_currency = await auth_client.post(
        "/expenses",
        headers={"X-CSRF-Token": csrf},
        json=payload(meals_id, "10.00", currency="USD"),
    )
    assert blocked_currency.status_code == 422
    blocked_country = await auth_client.post(
        "/expenses",
        headers={"X-CSRF-Token": csrf},
        json=payload(meals_id, "10.00", country="US"),
    )
    assert blocked_country.status_code == 422
    allowed = await auth_client.post(
        "/expenses",
        headers={"X-CSRF-Token": csrf},
        json=payload(meals_id, "45.00"),
    )
    assert allowed.status_code == 201
    await auth_client.post("/auth/logout", headers={"X-CSRF-Token": csrf})

    admin_login = await login(auth_client, "admin@limits.example.com", "correct-password-123")
    assert admin_login.status_code == 200
    admin_csrf = auth_client.cookies.get("rembly_csrf") or ""
    assert admin_csrf
    cleared = await auth_client.patch(
        f"/admin/users/{employee_id}/policy",
        headers={"X-CSRF-Token": admin_csrf},
        json={
            "spendingLimit": None,
            "spendingPeriodDays": None,
            "allowedCategoryIds": None,
        },
    )
    assert cleared.status_code == 200
    assert cleared.json()["spendingLimit"] is None
    assert cleared.json()["allowedCategoryIds"] is None


@pytest.mark.asyncio
async def test_budgets_request_approval_and_consumption(auth_client: httpx.AsyncClient) -> None:
    org_id, _, admin_csrf = await admin_setup(auth_client, "860000009", "budgets.example.com")
    category = await auth_client.post(
        "/admin/categories",
        headers={"X-CSRF-Token": admin_csrf},
        json={"name": "Meals"},
    )
    assert category.status_code == 201
    category_id = category.json()["id"]
    await auth_client.post("/auth/logout", headers={"X-CSRF-Token": admin_csrf})

    organization = await Organization.get(org_id)
    assert organization is not None
    await register_employee(
        auth_client,
        organization,
        "admin@budgets.example.com",
        "employee@budgets.example.com",
    )
    assert (
        await login(auth_client, "employee@budgets.example.com", "employee-password-123")
    ).status_code == 200
    csrf = auth_client.cookies.get("rembly_csrf") or ""
    assert csrf
    assert (await auth_client.get("/admin/budgets")).status_code == 403
    requested = await auth_client.post(
        "/budgets",
        headers={"X-CSRF-Token": csrf},
        json={"title": "Trip to Paris", "purpose": "Client meeting", "amount": "200.00"},
    )
    assert requested.status_code == 201
    budget = requested.json()
    assert budget["status"] == "pending"
    assert budget["remaining"] == "200.00"
    pending_use = await auth_client.post(
        "/expenses",
        headers={"X-CSRF-Token": csrf},
        json={
            "title": "Train",
            "date": "2026-12-20",
            "categoryId": category_id,
            "amount": "150.00",
            "budgetId": budget["id"],
        },
    )
    assert pending_use.status_code == 422
    await auth_client.post("/auth/logout", headers={"X-CSRF-Token": csrf})

    admin_login = await login(auth_client, "admin@budgets.example.com", "correct-password-123")
    assert admin_login.status_code == 200
    admin_csrf = auth_client.cookies.get("rembly_csrf") or ""
    assert admin_csrf
    queue = await auth_client.get("/admin/budgets?status=pending")
    assert queue.status_code == 200
    assert [item["ownerEmail"] for item in queue.json()] == ["employee@budgets.example.com"]
    approved = await auth_client.post(
        f"/admin/budgets/{budget['id']}/approve",
        headers={"X-CSRF-Token": admin_csrf},
        json={"note": "Approved for the client meeting"},
    )
    assert approved.status_code == 200
    assert approved.json()["status"] == "approved"
    assert approved.json()["decisionNote"] == "Approved for the client meeting"
    assert approved.json()["decidedByEmail"] == "admin@budgets.example.com"
    assert approved.json()["decidedAt"] is not None
    again = await auth_client.post(
        f"/admin/budgets/{budget['id']}/approve",
        headers={"X-CSRF-Token": admin_csrf},
    )
    assert again.status_code == 409
    await auth_client.post("/auth/logout", headers={"X-CSRF-Token": admin_csrf})

    assert (
        await login(auth_client, "employee@budgets.example.com", "employee-password-123")
    ).status_code == 200
    csrf = auth_client.cookies.get("rembly_csrf") or ""
    assert csrf

    def expense_payload(amount: str) -> dict[str, str]:
        return {
            "title": "Trip",
            "date": "2026-12-20",
            "categoryId": category_id,
            "amount": amount,
            "budgetId": budget["id"],
        }

    over_budget = await auth_client.post(
        "/expenses",
        headers={"X-CSRF-Token": csrf},
        json=expense_payload("250.00"),
    )
    assert over_budget.status_code == 422
    first = await auth_client.post(
        "/expenses",
        headers={"X-CSRF-Token": csrf},
        json=expense_payload("150.00"),
    )
    assert first.status_code == 201
    assert first.json()["budgetId"] == budget["id"]
    remaining_view = await auth_client.get("/budgets")
    assert remaining_view.status_code == 200
    assert remaining_view.json()[0]["decisionNote"] == "Approved for the client meeting"
    assert remaining_view.json()[0]["decidedByEmail"] == "admin@budgets.example.com"
    assert remaining_view.json()[0]["decidedAt"] is not None
    assert remaining_view.json()[0]["consumed"] == "150.00"
    assert remaining_view.json()[0]["remaining"] == "50.00"
    second = await auth_client.post(
        "/expenses",
        headers={"X-CSRF-Token": csrf},
        json=expense_payload("60.00"),
    )
    assert second.status_code == 422
    deleted = await auth_client.delete(
        f"/expenses/{first.json()['id']}",
        headers={"X-CSRF-Token": csrf},
    )
    assert deleted.status_code == 204
    after_delete = await auth_client.get("/budgets")
    assert after_delete.json()[0]["consumed"] == "0.00"
    await auth_client.post("/auth/logout", headers={"X-CSRF-Token": csrf})
