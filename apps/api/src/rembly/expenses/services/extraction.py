import base64
import datetime
import io
import json
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import PurePosixPath
from typing import Any

import litellm
import pypdfium2 as pdfium  # type: ignore[import-untyped]
from litellm import acompletion, supports_pdf_input

from rembly.config import Settings
from rembly.models.organization import Organization
from rembly.parsing import (
    find_date,
    parse_amount,
    parse_country,
    parse_currency,
    parse_date,
)

litellm.drop_params = True
litellm.suppress_debug_info = True

TOKEN_PATTERN = re.compile(r"[a-z0-9]+")

SYSTEM_PROMPT = (
    "You extract structured data from a single expense receipt. "
    "Reply with only a JSON object containing the keys title, date, amount, currency, "
    "country, categoryId and description. date must be ISO YYYY-MM-DD, amount a decimal "
    'string with two decimals such as "42.50", currency an ISO 4217 code, country the ISO '
    "3166-1 alpha-2 code of where the expense was incurred (or null), and categoryId must be "
    "one of the category ids provided by the user. Never invent a category id."
)


@dataclass(frozen=True)
class CategorySpec:
    id: str
    name: str
    description: str
    requires_receipt: bool
    max_amount: str | None

    def as_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "requiresReceipt": self.requires_receipt,
            "maxAmount": self.max_amount,
        }


@dataclass(frozen=True)
class LlmSettings:
    model: str = ""
    api_key: str | None = None
    api_base: str | None = None
    timeout_seconds: float = 30.0

    @property
    def configured(self) -> bool:
        return bool(self.model.strip())


def llm_settings(organization: Organization | None, settings: Settings) -> LlmSettings:
    """Company LLM configuration wins over the deployment-wide LLM_* variables."""
    org_model = (organization.llm_model if organization is not None else "") or ""
    org_key = (organization.llm_api_key if organization is not None else None) or None
    org_base = (organization.llm_api_base if organization is not None else None) or None
    return LlmSettings(
        model=org_model.strip() or settings.llm_model.strip(),
        api_key=org_key or settings.llm_api_key or None,
        api_base=org_base or settings.llm_api_base or None,
        timeout_seconds=settings.llm_timeout_seconds,
    )


@dataclass(frozen=True)
class ExtractionPolicy:
    default_currency: str = "EUR"
    country: str = "FR"
    allow_foreign_currency: bool = True
    allow_international_expenses: bool = True


@dataclass(frozen=True)
class Extraction:
    engine: str
    title: str
    date: datetime.date
    amount: str | None
    currency: str
    category_id: str | None
    description: str
    country: str | None = None
    warnings: list[str] = field(default_factory=list)


def _clean_title(filename: str) -> str:
    stem = PurePosixPath(filename).stem
    cleaned = re.sub(r"[-_]+", " ", stem).strip()
    return (cleaned or "Expense")[:120]


def _normalize(value: str) -> str:
    decomposed = unicodedata.normalize("NFKD", value.casefold())
    return "".join(character for character in decomposed if not unicodedata.combining(character))


def _tokens(value: str) -> set[str]:
    return {token for token in TOKEN_PATTERN.findall(_normalize(value)) if len(token) >= 3}


def _overlap(source: set[str], haystack: set[str]) -> int:
    matches = 0
    for token in source:
        stem = token[:5]
        if any(token == word or (len(stem) >= 4 and word.startswith(stem)) for word in haystack):
            matches += 1
    return matches


def _match_category(raw_id: object, raw_name: object, categories: list[CategorySpec]) -> str | None:
    if isinstance(raw_id, str):
        for category in categories:
            if category.id == raw_id.strip():
                return category.id
    if isinstance(raw_name, str):
        wanted = _normalize(raw_name.strip())
        for category in categories:
            if _normalize(category.name) == wanted:
                return category.id
    return None


def _score_category(match_text: str, categories: list[CategorySpec]) -> str | None:
    haystack = _tokens(match_text)
    if not haystack:
        return None
    best_id: str | None = None
    best_score = 0
    for category in categories:
        score = 3 * _overlap(_tokens(category.name), haystack)
        score += _overlap(_tokens(category.description), haystack)
        if score > best_score:
            best_score = score
            best_id = category.id
    return best_id


def _heuristics(
    *,
    filename: str,
    categories: list[CategorySpec],
    today: datetime.date,
    policy: ExtractionPolicy,
) -> dict[str, Any]:
    found = find_date(filename)
    date_text, date = found if found is not None else ("", today)
    without_date = filename.replace(date_text, " ") if date_text else filename

    return {
        "title": _clean_title(filename),
        "date": date.isoformat(),
        "amount": parse_amount(without_date, decimals_required=True),
        "currency": parse_currency(filename) or policy.default_currency,
        "country": None,
        "categoryId": _score_category(filename, categories),
        "description": _clean_title(filename),
    }


def _sanitize(
    raw: dict[str, Any],
    *,
    filename: str,
    categories: list[CategorySpec],
    today: datetime.date,
    policy: ExtractionPolicy,
) -> tuple[dict[str, Any], list[str]]:
    warnings: list[str] = []
    title_raw = raw.get("title")
    title = title_raw.strip()[:120] if isinstance(title_raw, str) and title_raw.strip() else ""
    if not title:
        title = _clean_title(filename)

    date = parse_date(raw.get("date"), fallback=today)
    amount = parse_amount(raw.get("amount"))
    if amount is None:
        warnings.append("amount_missing")
    currency = (
        parse_currency(raw.get("currency"))
        or parse_currency(raw.get("amount"))
        or policy.default_currency
    )
    country = parse_country(raw.get("country"))
    category_id = _match_category(
        raw.get("categoryId") or raw.get("category_id"),
        raw.get("category") or raw.get("categoryName"),
        categories,
    )
    if category_id is None:
        category_id = _score_category(f"{title}\n{raw.get('description', '')}", categories)
    if category_id is None:
        warnings.append("category_missing")

    description_raw = raw.get("description")
    description = description_raw.strip()[:1000] if isinstance(description_raw, str) else ""

    return (
        {
            "title": title,
            "date": date.isoformat(),
            "amount": amount,
            "currency": currency,
            "country": country,
            "categoryId": category_id,
            "description": description,
        },
        warnings,
    )


def _parse_json_object(content: str) -> dict[str, Any] | None:
    text = content.strip()
    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z]*\n?", "", text)
        text = re.sub(r"```$", "", text.strip())
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end <= start:
        return None
    try:
        parsed = json.loads(text[start : end + 1])
    except json.JSONDecodeError:
        return None
    return parsed if isinstance(parsed, dict) else None


def _build_user_content(
    *,
    filename: str,
    content_type: str,
    categories: list[CategorySpec],
    policy: ExtractionPolicy,
) -> list[dict[str, Any]]:
    lines = [
        f"Company country: {policy.country}",
        f"Company default currency: {policy.default_currency}",
        f"Foreign currency expenses allowed: {'yes' if policy.allow_foreign_currency else 'no'}",
        "International expenses allowed: "
        + ("yes" if policy.allow_international_expenses else "no"),
        "Prefer the company default currency unless the receipt clearly states another one.",
        "",
        "Administrator-configured expense categories:",
    ]
    if not categories:
        lines.append("- (no categories configured)")
    for category in categories:
        details = [f"id={category.id}", f"name={category.name}"]
        if category.description:
            details.append(f"description={category.description}")
        if category.max_amount is not None:
            details.append(f"maxAmount={category.max_amount}")
        details.append(f"requiresReceipt={category.requires_receipt}")
        lines.append("- " + " | ".join(details))
    lines.append("")
    lines.append(f"Receipt filename: {filename}")
    lines.append(f"Receipt content type: {content_type}")
    lines.append(
        "The receipt is attached to this message, either as a document or as page images. "
        "Read it directly.",
    )
    return [{"type": "text", "text": "\n".join(lines)}]


def pdf_page_images(
    data: bytes,
    *,
    max_pages: int = 3,
    max_width: int = 1400,
) -> list[bytes]:
    """Render PDF pages to PNG so models without PDF support still read the receipt."""
    try:
        document = pdfium.PdfDocument(data)
    except Exception:
        return []
    images: list[bytes] = []
    try:
        for index in range(min(len(document), max_pages)):
            try:
                page = document[index]
                width = page.get_size()[0]
                scale = min(max_width / width, 3.0) if width > 0 else 2.0
                image = page.render(scale=scale).to_pil()
                buffer = io.BytesIO()
                image.save(buffer, format="PNG", optimize=True)
                images.append(buffer.getvalue())
            except Exception:
                continue
    finally:
        document.close()
    return images


def _attachment_part(content_type: str, data: bytes) -> dict[str, Any]:
    encoded = base64.b64encode(data).decode("ascii")
    if content_type == "application/pdf":
        return {
            "type": "file",
            "file": {"file_data": f"data:application/pdf;base64,{encoded}"},
        }
    return {
        "type": "image_url",
        "image_url": {"url": f"data:{content_type};base64,{encoded}"},
    }


def message_content(response: Any) -> str | None:
    """Return the first choice content; acompletion also types streaming responses."""
    choices = getattr(response, "choices", None)
    if not choices:
        return None
    message = getattr(choices[0], "message", None)
    content = getattr(message, "content", None)
    return content if isinstance(content, str) else None


async def _call_llm(
    llm: LlmSettings,
    *,
    filename: str,
    content_type: str,
    data: bytes,
    categories: list[CategorySpec],
    policy: ExtractionPolicy,
) -> dict[str, Any] | None:
    content = _build_user_content(
        filename=filename,
        content_type=content_type,
        categories=categories,
        policy=policy,
    )
    if content_type == "application/pdf" and not supports_pdf_input(model=llm.model):
        for image in pdf_page_images(data):
            encoded = base64.b64encode(image).decode("ascii")
            content.append(
                {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{encoded}"}},
            )
    else:
        content.append(_attachment_part(content_type, data))
    response = await acompletion(
        model=llm.model,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": content},
        ],
        temperature=0,
        response_format={"type": "json_object"},
        api_key=llm.api_key,
        api_base=llm.api_base,
        timeout=llm.timeout_seconds,
    )
    content_value = message_content(response)
    if content_value is None:
        return None
    return _parse_json_object(content_value)


async def extract_expense(
    *,
    settings: Settings,
    filename: str,
    content_type: str,
    data: bytes,
    categories: list[CategorySpec],
    policy: ExtractionPolicy | None = None,
    llm: LlmSettings | None = None,
) -> Extraction:
    active_policy = policy or ExtractionPolicy()
    active_llm = llm or llm_settings(None, settings)
    today = datetime.datetime.now(datetime.UTC).date()

    warnings: list[str] = []
    parsed: dict[str, Any] | None = None
    if active_llm.configured:
        try:
            parsed = await _call_llm(
                active_llm,
                filename=filename,
                content_type=content_type,
                data=data,
                categories=categories,
                policy=active_policy,
            )
        except Exception:
            parsed = None
        if parsed is None:
            warnings.append("llm_failed")
    else:
        warnings.append("llm_not_configured")

    raw = (
        parsed
        if parsed is not None
        else _heuristics(
            filename=filename,
            categories=categories,
            today=today,
            policy=active_policy,
        )
    )
    sanitized, extra_warnings = _sanitize(
        raw,
        filename=filename,
        categories=categories,
        today=today,
        policy=active_policy,
    )
    for warning in extra_warnings:
        if warning not in warnings:
            warnings.append(warning)
    currency_value = str(sanitized["currency"])
    country_value = sanitized["country"] if isinstance(sanitized["country"], str) else None
    if (
        not active_policy.allow_foreign_currency
        and currency_value != active_policy.default_currency
    ):
        warnings.append("currency_not_allowed")
    if (
        country_value is not None
        and not active_policy.allow_international_expenses
        and country_value != active_policy.country
    ):
        warnings.append("country_not_allowed")
    return Extraction(
        engine="llm" if parsed is not None else "fallback",
        title=str(sanitized["title"]),
        date=datetime.date.fromisoformat(str(sanitized["date"])),
        amount=sanitized["amount"] if isinstance(sanitized["amount"], str) else None,
        currency=currency_value,
        category_id=sanitized["categoryId"] if isinstance(sanitized["categoryId"], str) else None,
        description=str(sanitized["description"]),
        country=country_value,
        warnings=warnings,
    )


async def check_llm(llm: LlmSettings) -> tuple[bool, str]:
    """Run a tiny completion to verify the configured model and credentials."""
    if not llm.configured:
        return False, "llm_not_configured"
    try:
        response = await acompletion(
            model=llm.model,
            messages=[{"role": "user", "content": "Reply with OK."}],
            api_key=llm.api_key,
            api_base=llm.api_base,
            timeout=min(llm.timeout_seconds, 20.0),
        )
    except Exception as error:  # noqa: BLE001 - report provider errors to the admin
        return False, str(error)[:300]
    content = message_content(response)
    return True, content[:120] if content else "OK"
