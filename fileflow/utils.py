from __future__ import annotations

from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from typing import Iterable, TypeVar


T = TypeVar("T")
CENT = Decimal("0.01")


def money(value: str | int | float | Decimal) -> Decimal:
    return Decimal(str(value or "0")).quantize(CENT, rounding=ROUND_HALF_UP)


def money_float(value: str | int | float | Decimal) -> float:
    return float(money(value))


def parse_csv_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    return datetime.fromisoformat(value.strip())


def unique_limited(values: Iterable[T], limit: int = 5) -> list[T]:
    result: list[T] = []
    for value in values:
        if value not in result:
            result.append(value)
        if len(result) == limit:
            break
    return result

