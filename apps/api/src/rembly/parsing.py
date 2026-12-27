import datetime
import re

import dateparser
from dateparser.search import search_dates
from price_parser import Price

from rembly.money import format_amount
from rembly.money import parse_amount as parse_money

DATE_SETTINGS: dict[str, object] = {
    "DATE_ORDER": "DMY",
    "PREFER_DAY_OF_MONTH": "current",
}

NEGATIVE_AMOUNT_PATTERN = re.compile(r"-\s*\d")
DECIMAL_SEPARATORS = (".", ",")

CURRENCY_SYMBOLS: dict[str, str] = {
    "€": "EUR",
    "£": "GBP",
    "$": "USD",
    "¥": "JPY",
}

CURRENCY_NAMES: dict[str, str] = {
    "euro": "EUR",
    "euros": "EUR",
    "dollar": "USD",
    "dollars": "USD",
    "pound": "GBP",
    "pounds": "GBP",
    "sterling": "GBP",
    "swiss franc": "CHF",
    "yen": "JPY",
}

CURRENCY_CODES: frozenset[str] = frozenset(
    {
        "AUD",
        "CAD",
        "CHF",
        "CNY",
        "CZK",
        "DKK",
        "EUR",
        "GBP",
        "HKD",
        "JPY",
        "MAD",
        "NOK",
        "PLN",
        "SEK",
        "SGD",
        "TND",
        "USD",
        "ZAR",
    }
)


def _has_year(text: str) -> bool:
    return sum(char.isdigit() for char in text) >= 4


def find_date(text: str) -> tuple[str, datetime.date] | None:
    """Locate the first date in free text such as a receipt file name."""
    for matched, value in search_dates(text.replace("_", " "), settings=DATE_SETTINGS) or []:
        if _has_year(matched):
            return matched, value.date()
    parsed = dateparser.parse(text, settings=DATE_SETTINGS)
    if parsed is None:
        return None
    return text, parsed.date()


def parse_date(raw: object, *, fallback: datetime.date | None = None) -> datetime.date:
    """Parse any date representation understood by dateparser; falls back to today."""
    today = fallback or datetime.datetime.now(datetime.UTC).date()
    if isinstance(raw, datetime.datetime):
        return raw.date()
    if isinstance(raw, datetime.date):
        return raw
    if not isinstance(raw, str) or not raw.strip():
        return today
    found = find_date(raw)
    return found[1] if found is not None else today


def parse_amount(raw: object, *, decimals_required: bool = False) -> str | None:
    """Normalize an amount ("1 234,56 €", 18.2) to a two-decimal string with price-parser."""
    text = str(raw).strip() if raw is not None else ""
    if not text or NEGATIVE_AMOUNT_PATTERN.search(text):
        return None
    price = Price.fromstring(text)
    if price.amount is None or price.amount < 0:
        return None
    if (
        decimals_required
        and price.amount_text is not None
        and not any(separator in price.amount_text for separator in DECIMAL_SEPARATORS)
    ):
        return None
    try:
        return format_amount(parse_money(str(price.amount)))
    except ValueError:
        return None


def _normalize_currency(token: str) -> str | None:
    text = token.strip()
    if not text:
        return None
    for symbol, code in CURRENCY_SYMBOLS.items():
        if symbol in text:
            return code
    lowered = text.casefold()
    if lowered in CURRENCY_NAMES:
        return CURRENCY_NAMES[lowered]
    upper = text.upper()
    if len(upper) == 3 and upper.isalpha() and upper in CURRENCY_CODES:
        return upper
    return None


def parse_currency(raw: object) -> str | None:
    """Recognize an ISO 4217 code, symbol or name; returns None when unknown."""
    if not isinstance(raw, str) or not raw.strip():
        return None
    token = Price.fromstring(raw).currency or raw
    return _normalize_currency(token)


def parse_country(raw: object) -> str | None:
    """Recognize a 2-letter ISO 3166-1 alpha-2 country code."""
    if not isinstance(raw, str):
        return None
    candidate = raw.strip().upper()
    if len(candidate) == 2 and candidate.isalpha():
        return candidate
    return None
