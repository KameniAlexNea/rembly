import httpx
import pytest

from tests.integration.test_authentication import create_company, login
from tests.integration.test_expenses import register_employee


@pytest.mark.asyncio
async def test_admin_policy_settings_and_expense_enforcement(
    auth_client: httpx.AsyncClient,
) -> None:
    organization, admin = await create_company("830000006", "admin@policy.example.com")
    assert (await login(auth_client, str(admin.email), "correct-password-123")).status_code == 200
    admin_csrf = auth_client.cookies.get("rembly_csrf")
    assert admin_csrf
    defaults = await auth_client.get("/admin/settings")
    assert defaults.status_code == 200
    assert defaults.json() == {
        "defaultCurrency": "EUR",
        "country": "FR",
        "allowForeignCurrency": True,
        "allowInternationalExpenses": True,
        "llmModel": "",
        "llmApiKeySet": False,
        "llmApiKeyHint": None,
        "llmApiBase": None,
    }
    category = await auth_client.post(
        "/admin/categories",
        headers={"X-CSRF-Token": admin_csrf},
        json={"name": "Travel"},
    )
    assert category.status_code == 201
    category_id = category.json()["id"]
    await auth_client.post("/auth/logout", headers={"X-CSRF-Token": admin_csrf})

    await register_employee(
        auth_client,
        organization,
        str(admin.email),
        "employee@policy.example.com",
    )
    assert (
        await login(auth_client, "employee@policy.example.com", "employee-password-123")
    ).status_code == 200
    employee_csrf = auth_client.cookies.get("rembly_csrf")
    assert employee_csrf
    assert (await auth_client.get("/admin/settings")).status_code == 403
    patch_forbidden = await auth_client.patch(
        "/admin/settings",
        headers={"X-CSRF-Token": employee_csrf},
        json={
            "defaultCurrency": "USD",
            "country": "US",
            "allowForeignCurrency": True,
            "allowInternationalExpenses": True,
        },
    )
    assert patch_forbidden.status_code == 403

    def expense_payload(**overrides: str | None) -> dict[str, str]:
        payload = {
            "title": "Flight",
            "date": "2026-12-20",
            "categoryId": category_id,
            "amount": "120.00",
            "currency": "EUR",
        }
        for key, value in overrides.items():
            if value is not None:
                payload[key] = value
        return payload

    allowed_foreign = await auth_client.post(
        "/expenses",
        headers={"X-CSRF-Token": employee_csrf},
        json=expense_payload(currency="USD", country="US"),
    )
    assert allowed_foreign.status_code == 201
    assert allowed_foreign.json()["country"] == "US"
    await auth_client.post("/auth/logout", headers={"X-CSRF-Token": employee_csrf})

    assert (await login(auth_client, str(admin.email), "correct-password-123")).status_code == 200
    admin_csrf = auth_client.cookies.get("rembly_csrf")
    assert admin_csrf
    restricted = await auth_client.patch(
        "/admin/settings",
        headers={"X-CSRF-Token": admin_csrf},
        json={
            "defaultCurrency": "EUR",
            "country": "FR",
            "allowForeignCurrency": False,
            "allowInternationalExpenses": False,
        },
    )
    assert restricted.status_code == 200
    assert restricted.json()["allowForeignCurrency"] is False
    assert restricted.json()["allowInternationalExpenses"] is False
    await auth_client.post("/auth/logout", headers={"X-CSRF-Token": admin_csrf})

    assert (
        await login(auth_client, "employee@policy.example.com", "employee-password-123")
    ).status_code == 200
    employee_csrf = auth_client.cookies.get("rembly_csrf")
    assert employee_csrf
    blocked_currency = await auth_client.post(
        "/expenses",
        headers={"X-CSRF-Token": employee_csrf},
        json=expense_payload(currency="USD"),
    )
    assert blocked_currency.status_code == 422
    blocked_country = await auth_client.post(
        "/expenses",
        headers={"X-CSRF-Token": employee_csrf},
        json=expense_payload(country="US"),
    )
    assert blocked_country.status_code == 422
    allowed_local = await auth_client.post(
        "/expenses",
        headers={"X-CSRF-Token": employee_csrf},
        json=expense_payload(country="FR"),
    )
    assert allowed_local.status_code == 201
    expense_id = allowed_local.json()["id"]
    blocked_update = await auth_client.patch(
        f"/expenses/{expense_id}",
        headers={"X-CSRF-Token": employee_csrf},
        json={"country": "US"},
    )
    assert blocked_update.status_code == 422

    extract_without_receipt = await auth_client.post(
        "/expenses/receipts",
        headers={"X-CSRF-Token": employee_csrf},
        files={"file": ("meals-lunch.png", b"\x89PNG\r\n\x1a\n" + b"0" * 16, "image/png")},
    )
    assert extract_without_receipt.status_code == 201
    receipt_id = extract_without_receipt.json()["id"]
    extracted = await auth_client.post(
        f"/expenses/receipts/{receipt_id}/extract",
        headers={"X-CSRF-Token": employee_csrf},
    )
    assert extracted.status_code == 200
    assert extracted.json()["country"] is None
    assert extracted.json()["currency"] == "EUR"


@pytest.mark.asyncio
async def test_admin_configures_receipt_extraction_llm(
    auth_client: httpx.AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _, admin = await create_company("830000014", "admin@llm.example.com")
    assert (await login(auth_client, str(admin.email), "correct-password-123")).status_code == 200
    csrf = auth_client.cookies.get("rembly_csrf")
    assert csrf

    configured = await auth_client.patch(
        "/admin/settings",
        headers={"X-CSRF-Token": csrf},
        json={
            "defaultCurrency": "EUR",
            "country": "FR",
            "allowForeignCurrency": True,
            "allowInternationalExpenses": True,
            "llmModel": "deepseek/deepseek-flash",
            "llmApiKey": "sk-secret-key-1234",
            "llmApiBase": "",
        },
    )
    assert configured.status_code == 200
    body = configured.json()
    assert body["llmModel"] == "deepseek/deepseek-flash"
    assert body["llmApiKeySet"] is True
    assert body["llmApiKeyHint"] == "••••1234"
    assert body["llmApiBase"] is None
    assert "sk-secret-key-1234" not in configured.text

    untouched = await auth_client.patch(
        "/admin/settings",
        headers={"X-CSRF-Token": csrf},
        json={
            "defaultCurrency": "EUR",
            "country": "FR",
            "allowForeignCurrency": True,
            "allowInternationalExpenses": True,
            "llmModel": "openai/gpt-4o-mini",
        },
    )
    assert untouched.status_code == 200
    assert untouched.json()["llmModel"] == "openai/gpt-4o-mini"
    assert untouched.json()["llmApiKeySet"] is True

    captured: dict[str, object] = {}

    async def fake_check(llm: object) -> tuple[bool, str]:
        captured["model"] = getattr(llm, "model", "")
        return True, "OK"

    monkeypatch.setattr("rembly.admin.router.check_llm", fake_check)
    tested = await auth_client.post("/admin/settings/llm-test", headers={"X-CSRF-Token": csrf})
    assert tested.status_code == 200
    assert tested.json() == {"ok": True, "model": "openai/gpt-4o-mini", "detail": "OK"}
    assert captured["model"] == "openai/gpt-4o-mini"

    cleared = await auth_client.patch(
        "/admin/settings",
        headers={"X-CSRF-Token": csrf},
        json={
            "defaultCurrency": "EUR",
            "country": "FR",
            "allowForeignCurrency": True,
            "allowInternationalExpenses": True,
            "llmModel": "",
            "llmApiKey": "",
        },
    )
    assert cleared.status_code == 200
    assert cleared.json()["llmModel"] == ""
    assert cleared.json()["llmApiKeySet"] is False
    assert cleared.json()["llmApiKeyHint"] is None
