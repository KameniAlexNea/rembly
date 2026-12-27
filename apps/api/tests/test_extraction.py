import json
from types import SimpleNamespace
from typing import Any

import pytest
from pydantic import MongoDsn

from rembly.config import Settings
from rembly.expenses import extraction
from rembly.expenses.extraction import CategorySpec, ExtractionPolicy, extract_expense

PNG_BYTES = b"\x89PNG\r\n\x1a\n" + b"0" * 32
CATEGORIES = [
    CategorySpec(
        id="cat-meals",
        name="Meals",
        description="Restaurants and business lunches",
        requires_receipt=True,
        max_amount="50.00",
    ),
    CategorySpec(
        id="cat-transport",
        name="Transport",
        description="Taxi, train and fuel",
        requires_receipt=True,
        max_amount=None,
    ),
]


def make_settings(**overrides: Any) -> Settings:
    return Settings(
        REMBLY_ENV="test",
        MONGODB_URI=MongoDsn("mongodb://localhost:27017/rembly?replicaSet=rs0"),
        SESSION_SECRET="unit-test-session-secret-32-characters",
        WEB_ORIGIN="http://localhost:3000",
        **overrides,
    )


def fake_response(payload: dict[str, Any]) -> SimpleNamespace:
    return SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(payload)))],
    )


@pytest.mark.asyncio
async def test_extraction_uses_llm_with_admin_categories(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, Any] = {}

    async def fake_acompletion(**kwargs: Any) -> Any:
        captured.update(kwargs)
        return fake_response(
            {
                "title": "Team lunch",
                "date": "2026-12-20",
                "amount": "18.2",
                "currency": "eur",
                "country": "fr",
                "categoryId": "cat-meals",
                "description": "Lunch with a client",
            }
        )

    monkeypatch.setattr(extraction, "acompletion", fake_acompletion)
    settings = make_settings(LLM_MODEL="groq/llama-test", LLM_API_KEY="test-key")

    result = await extract_expense(
        settings=settings,
        filename="note.png",
        content_type="image/png",
        data=PNG_BYTES,
        categories=CATEGORIES,
    )

    assert result.engine == "llm"
    assert result.title == "Team lunch"
    assert result.amount == "18.20"
    assert result.currency == "EUR"
    assert result.category_id == "cat-meals"
    assert result.country == "FR"
    assert result.warnings == []
    assert captured["model"] == "groq/llama-test"
    assert captured["api_key"] == "test-key"
    user_content = captured["messages"][1]["content"]
    prompt = user_content[0]["text"]
    assert "cat-meals" in prompt
    assert "Restaurants and business lunches" in prompt
    assert "Company country: FR" in prompt
    assert "Company default currency: EUR" in prompt
    assert any(part.get("type") == "image_url" for part in user_content)


@pytest.mark.asyncio
async def test_extraction_rejects_unknown_category_and_keeps_missing_fields(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def fake_acompletion(**kwargs: Any) -> Any:
        return fake_response(
            {
                "title": "Parking ticket",
                "date": "not a date",
                "amount": "hidden",
                "currency": "zz",
                "categoryId": "invented-category",
                "description": "",
            }
        )

    monkeypatch.setattr(extraction, "acompletion", fake_acompletion)
    settings = make_settings(LLM_MODEL="openai/gpt-4o-mini", LLM_API_KEY="test-key")

    result = await extract_expense(
        settings=settings,
        filename="parking.png",
        content_type="image/png",
        data=PNG_BYTES,
        categories=CATEGORIES,
    )

    assert result.engine == "llm"
    assert result.category_id is None
    assert result.amount is None
    assert result.currency == "EUR"
    assert "amount_missing" in result.warnings
    assert "category_missing" in result.warnings


@pytest.mark.asyncio
async def test_extraction_falls_back_when_llm_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    async def failing_acompletion(**kwargs: Any) -> Any:
        raise RuntimeError("provider unavailable")

    monkeypatch.setattr(extraction, "acompletion", failing_acompletion)
    settings = make_settings(LLM_MODEL="anthropic/claude-test", LLM_API_KEY="test-key")

    result = await extract_expense(
        settings=settings,
        filename="meals-lunch.png",
        content_type="image/png",
        data=PNG_BYTES,
        categories=CATEGORIES,
    )

    assert result.engine == "fallback"
    assert result.category_id == "cat-meals"
    assert "llm_failed" in result.warnings


@pytest.mark.asyncio
async def test_extraction_sends_pdf_document_directly(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, Any] = {}

    async def fake_acompletion(**kwargs: Any) -> Any:
        captured.update(kwargs)
        return fake_response(
            {
                "title": "Hotel invoice",
                "date": "2026-12-21",
                "amount": "120.00",
                "currency": "EUR",
                "categoryId": "cat-transport",
                "description": "Taxi to the station",
            }
        )

    monkeypatch.setattr(extraction, "acompletion", fake_acompletion)
    settings = make_settings(LLM_MODEL="anthropic/claude-3-5-haiku-latest", LLM_API_KEY="test-key")

    result = await extract_expense(
        settings=settings,
        filename="invoice.pdf",
        content_type="application/pdf",
        data=b"%PDF-1.4\n%fake receipt",
        categories=CATEGORIES,
    )

    assert result.engine == "llm"
    assert result.amount == "120.00"
    user_content = captured["messages"][1]["content"]
    file_parts = [part for part in user_content if part.get("type") == "file"]
    assert len(file_parts) == 1
    assert file_parts[0]["file"]["file_data"].startswith("data:application/pdf;base64,")
    assert "Extracted receipt text" not in user_content[0]["text"]


@pytest.mark.asyncio
async def test_extraction_flags_policy_violations(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_acompletion(**kwargs: Any) -> Any:
        return fake_response(
            {
                "title": "Flight to New York",
                "date": "2026-12-20",
                "amount": "320.00",
                "currency": "USD",
                "country": "US",
                "categoryId": "cat-transport",
                "description": "Flight",
            }
        )

    monkeypatch.setattr(extraction, "acompletion", fake_acompletion)
    settings = make_settings(LLM_MODEL="openai/gpt-4o-mini", LLM_API_KEY="test-key")
    policy = ExtractionPolicy(
        default_currency="EUR",
        country="FR",
        allow_foreign_currency=False,
        allow_international_expenses=False,
    )

    result = await extract_expense(
        settings=settings,
        filename="flight.png",
        content_type="image/png",
        data=PNG_BYTES,
        categories=CATEGORIES,
        policy=policy,
    )

    assert result.currency == "USD"
    assert result.country == "US"
    assert "currency_not_allowed" in result.warnings
    assert "country_not_allowed" in result.warnings


@pytest.mark.asyncio
async def test_extraction_fallback_uses_policy_default_currency() -> None:
    settings = make_settings()
    policy = ExtractionPolicy(default_currency="CHF", country="CH")

    result = await extract_expense(
        settings=settings,
        filename="meals-lunch.png",
        content_type="image/png",
        data=PNG_BYTES,
        categories=CATEGORIES,
        policy=policy,
    )

    assert result.engine == "fallback"
    assert result.currency == "CHF"
    assert result.country is None
    assert "llm_not_configured" in result.warnings
