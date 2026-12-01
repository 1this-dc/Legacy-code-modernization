"""COBOL money semantics: truncation by default, half-away-from-zero on ROUNDED.

IBM Enterprise COBOL rounds a receiver to its PICTURE. Without the ROUNDED
phrase the low-order digits are simply dropped (toward zero); with ROUNDED the
value goes to nearest, ties away from zero. Banker's rounding is never correct
here, which is why we never use Python's default Decimal context.
"""

from __future__ import annotations

from decimal import ROUND_DOWN, ROUND_HALF_UP, Decimal

from xray.data.pic import PicType


class SizeError(ArithmeticError):
    pass


def coerce(value: Decimal, target: PicType, rounded: bool = False) -> Decimal:
    quantum = Decimal(1).scaleb(-target.scale)
    mode = ROUND_HALF_UP if rounded else ROUND_DOWN
    result = value.quantize(quantum, rounding=mode)
    if abs(result) >= target.limit:
        raise SizeError(f"{value} overflows PIC with {target.digits} digits")
    return result


def mode_name(rounded: bool) -> str:
    return "HALF_UP" if rounded else "DOWN"
