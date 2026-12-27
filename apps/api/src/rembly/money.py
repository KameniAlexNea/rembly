from decimal import Decimal, InvalidOperation
from typing import Any

from bson.decimal128 import Decimal128
from pydantic_core import core_schema

CENT = Decimal("0.01")


class Money(Decimal128):
    """Decimal128 wrapper that Pydantic can validate and serialize."""

    @classmethod
    def _coerce(cls, value: object) -> "Money":
        if isinstance(value, Money):
            return value
        if isinstance(value, Decimal128):
            return cls(value.to_decimal())
        if isinstance(value, Decimal):
            return cls(value)
        if isinstance(value, str):
            return cls(value)
        raise ValueError("Invalid money value")

    @classmethod
    def __get_pydantic_core_schema__(
        cls,
        source_type: Any,
        handler: Any,
    ) -> core_schema.CoreSchema:
        return core_schema.no_info_after_validator_function(
            cls._coerce,
            core_schema.union_schema(
                [
                    core_schema.is_instance_schema(Decimal128),
                    core_schema.str_schema(),
                    core_schema.decimal_schema(),
                ]
            ),
        )


def parse_amount(value: str) -> Money:
    try:
        parsed = Decimal(value)
    except InvalidOperation as error:
        raise ValueError("Enter a valid amount") from error
    if not parsed.is_finite() or parsed < 0:
        raise ValueError("Amount must be positive")
    if parsed != parsed.quantize(CENT):
        raise ValueError("Amount supports at most two decimal places")
    return Money(parsed)


def format_amount(value: Decimal128) -> str:
    return str(value.to_decimal().quantize(CENT))
