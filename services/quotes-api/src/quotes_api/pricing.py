"""Shipping price rules. Pure functions, so they are easy to test."""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from enum import StrEnum

VOLUMETRIC_DIVISOR = 5000  # cm3 per kg, a common courier convention


class Speed(StrEnum):
    STANDARD = "standard"
    EXPRESS = "express"


_BASE = {Speed.STANDARD: Decimal("6.50"), Speed.EXPRESS: Decimal("14.00")}
_PER_KG = {Speed.STANDARD: Decimal("1.20"), Speed.EXPRESS: Decimal("2.75")}


def billable_weight(weight_kg: Decimal, length: int, width: int, height: int) -> Decimal:
    """Couriers charge for size or weight, whichever is larger."""
    volumetric = Decimal(length * width * height) / VOLUMETRIC_DIVISOR
    return max(weight_kg, volumetric)


def quote(weight_kg: Decimal, length: int, width: int, height: int, speed: Speed) -> Decimal:
    kg = billable_weight(weight_kg, length, width, height)
    price = _BASE[speed] + _PER_KG[speed] * kg
    return price.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
