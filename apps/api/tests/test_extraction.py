import json
from types import SimpleNamespace
from typing import Any

import pytest
from pydantic import MongoDsn

from rembly.config import Settings
from rembly.expenses.services import extraction
from rembly.expenses.services.extraction import (
    CategorySpec,
    ExtractionPolicy,
    LlmSettings,
    check_llm,
    extract_expense,
    llm_settings,
    pdf_page_images,
)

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
    values: dict[str, Any] = {"LLM_MODEL": "", "LLM_API_KEY": "", "LLM_API_BASE": ""}
    values.update(overrides)
    return Settings(
        REMBLY_ENV="test",
        MONGODB_URI=MongoDsn("mongodb://localhost:27017/rembly?replicaSet=rs0"),
        SESSION_SECRET="unit-test-session-secret-32-characters",
        WEB_ORIGIN="http://localhost:3000",
        **values,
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
    settings = make_settings(LLM_MODEL="openai/gpt-4o-mini", LLM_API_KEY="test-key")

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


def build_pdf(text: str) -> bytes:
    stream = f"BT /F1 12 Tf 20 100 Td ({text}) Tj ET".encode()
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 200] /Contents 4 0 R "
        b"/Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream,
        b"\nendstream\n" if False else b"\nendstream",
    ]
    objects[3] = objects[3] + objects[4]
    objects[4] = b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for index, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{index} 0 obj\n".encode() + body + b"\nendobj\n"
    xref_position = len(out)
    out += f"xref\n0 {len(objects) + 1}\n".encode() + b"0000000000 65535 f \n"
    for offset in offsets:
        out += f"{offset:010d} 00000 n \n".encode()
    out += (
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_position}\n%%EOF\n"
    ).encode()
    return bytes(out)


def test_pdf_pages_are_rendered_to_png_images() -> None:
    images = pdf_page_images(build_pdf("Netflix 19.99 EUR 27/12/2026"))
    assert len(images) == 1
    assert images[0].startswith(b"\x89PNG\r\n\x1a\n")
    assert pdf_page_images(b"not a pdf") == []


@pytest.mark.asyncio
async def test_pdf_receipt_sends_page_images_when_model_cannot_read_pdfs(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, Any] = {}

    async def fake_acompletion(**kwargs: Any) -> Any:
        captured.update(kwargs)
        return fake_response(
            {
                "title": "Netflix",
                "date": "2026-12-27",
                "amount": "19.99",
                "currency": "EUR",
                "categoryId": "cat-meals",
                "description": "Netflix subscription",
            }
        )

    monkeypatch.setattr(extraction, "acompletion", fake_acompletion)
    result = await extract_expense(
        settings=make_settings(),
        llm=LlmSettings(model="deepseek/deepseek-flash", api_key="test-key"),
        filename="NetflixDecembre.pdf",
        content_type="application/pdf",
        data=build_pdf("Netflix 19.99 EUR 27/12/2026"),
        categories=CATEGORIES,
    )

    assert result.engine == "llm"
    assert result.amount == "19.99"
    parts = captured["messages"][1]["content"]
    image_parts = [part for part in parts if part.get("type") == "image_url"]
    assert len(image_parts) == 1
    assert image_parts[0]["image_url"]["url"].startswith("data:image/png;base64,")
    assert not any(part.get("type") == "file" for part in parts)


@pytest.mark.asyncio
async def test_pdf_receipt_keeps_document_part_for_pdf_capable_models(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, Any] = {}

    async def fake_acompletion(**kwargs: Any) -> Any:
        captured.update(kwargs)
        return fake_response(
            {
                "title": "Netflix",
                "date": "2026-12-27",
                "amount": "19.99",
                "currency": "EUR",
                "categoryId": "cat-meals",
                "description": "Netflix subscription",
            }
        )

    monkeypatch.setattr(extraction, "acompletion", fake_acompletion)
    await extract_expense(
        settings=make_settings(),
        llm=LlmSettings(model="openai/gpt-4o-mini", api_key="test-key"),
        filename="NetflixDecembre.pdf",
        content_type="application/pdf",
        data=build_pdf("Netflix 19.99 EUR 27/12/2026"),
        categories=CATEGORIES,
    )

    parts = captured["messages"][1]["content"]
    assert any(part.get("type") == "file" for part in parts)
    assert not any(part.get("type") == "image_url" for part in parts)


def test_company_llm_settings_override_environment() -> None:
    settings = make_settings(LLM_MODEL="openai/gpt-4o-mini", LLM_API_KEY="env-key")

    class FakeOrganization:
        llm_model = "deepseek/deepseek-flash"
        llm_api_key = "org-key"
        llm_api_base = ""

    resolved = llm_settings(FakeOrganization(), settings)  # type: ignore[arg-type]
    assert resolved.model == "deepseek/deepseek-flash"
    assert resolved.api_key == "org-key"
    assert resolved.api_base is None
    fallback = llm_settings(None, settings)
    assert fallback.model == "openai/gpt-4o-mini"
    assert fallback.api_key == "env-key"
    assert fallback.configured is True


@pytest.mark.asyncio
async def test_check_llm_reports_success_and_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    async def ok_acompletion(**kwargs: Any) -> Any:
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content="OK"))])

    monkeypatch.setattr(extraction, "acompletion", ok_acompletion)
    ok, detail = await check_llm(LlmSettings(model="deepseek/deepseek-flash", api_key="k"))
    assert ok is True
    assert detail == "OK"

    async def failing_acompletion(**kwargs: Any) -> Any:
        raise RuntimeError("bad key")

    monkeypatch.setattr(extraction, "acompletion", failing_acompletion)
    failed, message = await check_llm(LlmSettings(model="deepseek/deepseek-flash", api_key="k"))
    assert failed is False
    assert "bad key" in message
    unconfigured, label = await check_llm(LlmSettings())
    assert unconfigured is False
    assert label == "llm_not_configured"
