import base64
import datetime
import json
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import PurePosixPath
from typing import Any

import litellm
from litellm import acompletion

from rembly.config import Settings
from rembly.money import format_amount, parse_amount

litellm.drop_params = True
litellm.suppress_debug_info = True

AMOUNT_PATTERN = re.compile(r"\d{1,3}(?:[ .,]\d{3})*[.,]\d{2}|\d+[.,]\d{2}")
ISO_DATE_PATTERN = re.compile(r"(\d{4})-(\d{2})-(\d{2})")
LOCAL_DATE_PATTERN = re.compile(r"(\d{2})[/.-](\d{2})[/.-](\d{4})")
TOKEN_PATTERN = re.compile(r"[a-z0-9]+")
CURRENCY_PATTERN = re.compile(r"^[A-Z]{3}$")

SYSTEM_PROMPT = (
    "You extract structured data from a single expense receipt. "
    "Reply with only a JSON object containing the keys title, date, amount, currency, "
    "categoryId and description. date must be ISO YYYY-MM-DD, amount a decimal string with "
    "two decimals such as \"42.50\", currency an ISO 4217 code, and categoryId must be one of "
    "the category ids provided by the user. Never invent a category id."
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
class Extraction:
    engine: str
    title: str
    date: datetime.date
    amount: str | None
    currency: str
    category_id: str | None
    description: str
    warnings: list[str] = field(default_factory=list)


def _clean_title(filename: str) -> str:
    stem = PurePosixPath(filename).stem
    cleaned = re.sub(r"[-_]+", " ", stem).strip()
    return (cleaned or "Expense")[:120]


def _parse_date(raw: object, *, today: datetime.date) -> datetime.date:
    if isinstance(raw, str):
        value = raw.strip()[:10]
        iso = ISO_DATE_PATTERN.match(value)
        if iso:
            try:
                return datetime.date(int(iso.group(1)), int(iso.group(2)), int(iso.group(3)))
            except ValueError:
                pass
        local = LOCAL_DATE_PATTERN.match(value)
        if local:
            try:
                return datetime.date(int(local.group(3)), int(local.group(2)), int(local.group(1)))
            except ValueError:
                pass
    return today


def _parse_amount(raw: object) -> str | None:
    if isinstance(raw, (int, float)) and not isinstance(raw, bool):
        raw = f"{raw:.2f}"
    if not isinstance(raw, str):
        return None
    candidate: str | None = None
    compact = raw.strip().replace(" ", "")
    for value in (compact, compact.replace(",", ".")):
        if re.fullmatch(r"\d+(?:\.\d+)?", value):
            candidate = value
            break
    if candidate is None:
        match = AMOUNT_PATTERN.search(raw)
        if match is None:
            return None
        candidate = match.group(0).replace(" ", "").replace(",", ".")
    if candidate.count(".") > 1:
        parts = candidate.split(".")
        candidate = "".join(parts[:-1]) + "." + parts[-1]
    try:
        return format_amount(parse_amount(candidate))
    except ValueError:
        return None


def _parse_currency(raw: object) -> str:
    if isinstance(raw, str):
        candidate = raw.strip().upper()
        if CURRENCY_PATTERN.match(candidate):
            return candidate
    return "EUR"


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
) -> dict[str, Any]:
    date = today
    for pattern in (ISO_DATE_PATTERN, LOCAL_DATE_PATTERN):
        found = pattern.search(filename)
        if found:
            date = _parse_date(found.group(0), today=today)
            break

    currency = "EUR"
    upper = filename.upper()
    for code, symbol in (("EUR", "€"), ("USD", "$"), ("GBP", "£")):
        if symbol in filename or code in upper:
            currency = code
            break

    return {
        "title": _clean_title(filename),
        "date": date.isoformat(),
        "amount": _parse_amount(filename),
        "currency": currency,
        "categoryId": _score_category(filename, categories),
        "description": _clean_title(filename),
    }


def _sanitize(
    raw: dict[str, Any],
    *,
    filename: str,
    categories: list[CategorySpec],
    today: datetime.date,
) -> tuple[dict[str, Any], list[str]]:
    warnings: list[str] = []
    title_raw = raw.get("title")
    title = title_raw.strip()[:120] if isinstance(title_raw, str) and title_raw.strip() else ""
    if not title:
        title = _clean_title(filename)

    date = _parse_date(raw.get("date"), today=today)
    amount = _parse_amount(raw.get("amount"))
    if amount is None:
        warnings.append("amount_missing")
    currency = _parse_currency(raw.get("currency"))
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
) -> list[dict[str, Any]]:
    lines = ["Administrator-configured expense categories:"]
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
    lines.append("The receipt document is attached to this message. Read it directly.")
    return [{"type": "text", "text": "\n".join(lines)}]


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


async def _call_llm(
    settings: Settings,
    *,
    filename: str,
    content_type: str,
    data: bytes,
    categories: list[CategorySpec],
) -> dict[str, Any] | None:
    content = _build_user_content(
        filename=filename,
        content_type=content_type,
        categories=categories,
    )
    content.append(_attachment_part(content_type, data))
    response = await acompletion(
        model=settings.llm_model,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": content},
        ],
        temperature=0,
        response_format={"type": "json_object"},
        api_key=settings.llm_api_key or None,
        api_base=settings.llm_api_base or None,
        timeout=settings.llm_timeout_seconds,
    )
    content_value = response.choices[0].message.content
    if not isinstance(content_value, str):
        return None
    return _parse_json_object(content_value)


async def extract_expense(
    *,
    settings: Settings,
    filename: str,
    content_type: str,
    data: bytes,
    categories: list[CategorySpec],
) -> Extraction:
    today = datetime.datetime.now(datetime.UTC).date()

    warnings: list[str] = []
    parsed: dict[str, Any] | None = None
    if settings.llm_model.strip():
        try:
            parsed = await _call_llm(
                settings,
                filename=filename,
                content_type=content_type,
                data=data,
                categories=categories,
            )
        except Exception:
            parsed = None
        if parsed is None:
            warnings.append("llm_failed")
    else:
        warnings.append("llm_not_configured")

    raw = parsed if parsed is not None else _heuristics(
        filename=filename,
        categories=categories,
        today=today,
    )
    sanitized, extra_warnings = _sanitize(
        raw,
        filename=filename,
        categories=categories,
        today=today,
    )
    for warning in extra_warnings:
        if warning not in warnings:
            warnings.append(warning)
    return Extraction(
        engine="llm" if parsed is not None else "fallback",
        title=str(sanitized["title"]),
        date=datetime.date.fromisoformat(str(sanitized["date"])),
        amount=sanitized["amount"] if isinstance(sanitized["amount"], str) else None,
        currency=str(sanitized["currency"]),
        category_id=sanitized["categoryId"] if isinstance(sanitized["categoryId"], str) else None,
        description=str(sanitized["description"]),
        warnings=warnings,
    )
