import datetime

import pytest

from rembly.parsing import find_date, parse_amount, parse_country, parse_currency, parse_date


def test_parse_date_accepts_iso_and_local_formats() -> None:
    fallback = datetime.date(2026, 12, 27)
    assert parse_date("2026-12-20", fallback=fallback) == datetime.date(2026, 12, 20)
    assert parse_date("2026-12-20T10:15:00Z", fallback=fallback) == datetime.date(2026, 12, 20)
    assert parse_date("20/12/2026", fallback=fallback) == datetime.date(2026, 12, 20)
    assert parse_date("20-12-2026", fallback=fallback) == datetime.date(2026, 12, 20)
    assert parse_date("20.12.2026", fallback=fallback) == datetime.date(2026, 12, 20)
    assert parse_date("not a date", fallback=fallback) == fallback
    assert parse_date("2026-13-40", fallback=fallback) == fallback
    assert parse_date(None, fallback=fallback) == fallback


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("42.50", "42.50"),
        ("42,5", "42.50"),
        ("1 234,56", "1234.56"),
        ("1.234,56 €", "1234.56"),
        ("TOTAL 40,50 EUR", "40.50"),
        ("18.2", "18.20"),
        (18.2, "18.20"),
        ("0", "0.00"),
        ("hidden", None),
        ("-12.00", None),
        ("12.3456", None),
        (None, None),
    ],
)
def test_parse_amount_normalizes_values(raw: object, expected: str | None) -> None:
    assert parse_amount(raw) == expected


def test_parse_amount_requires_decimal_separator_when_asked() -> None:
    assert parse_amount("total 40,50", decimals_required=True) == "40.50"
    assert parse_amount("2026", decimals_required=True) is None
    assert parse_amount("taxi paris 42 50", decimals_required=True) is None


def test_find_date_extracts_date_from_file_name() -> None:
    found = find_date("facture_2026-12-20_total_40,50.pdf")
    assert found == ("2026-12-20", datetime.date(2026, 12, 20))
    assert find_date("IMG_20261220_123456.jpg") is None


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("EUR", "EUR"),
        ("eur", "EUR"),
        ("€", "EUR"),
        ("euro", "EUR"),
        ("USD", "USD"),
        ("$", "USD"),
        ("usd", "USD"),
        ("GBP", "GBP"),
        ("£", "GBP"),
        ("CHF", "CHF"),
        ("JPY", "JPY"),
        ("zz", None),
        ("", None),
        (None, None),
    ],
)
def test_parse_currency_recognizes_codes_symbols_and_names(
    raw: object,
    expected: str | None,
) -> None:
    assert parse_currency(raw) == expected


def test_parse_amount_and_currency_together() -> None:
    raw = "TOTAL TTC 40,50 €"
    assert parse_amount(raw) == "40.50"
    assert parse_currency(raw) == "EUR"


def test_parse_country_requires_two_letter_code() -> None:
    assert parse_country("fr") == "FR"
    assert parse_country(" US ") == "US"
    assert parse_country("France") is None
    assert parse_country(None) is None
