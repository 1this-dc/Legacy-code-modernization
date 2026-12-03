"""COBOL money semantics: truncation by default, half-away-from-zero on ROUNDED.

IBM Enterprise COBOL rounds a receiver to its PICTURE. Without the ROUNDED
phrase the low-order digits are simply dropped (toward zero); with ROUNDED the
value goes to nearest, ties away from zero. Banker's rounding is never correct
here, which is why we never use Python's default Decimal context.
"""

from __future__ import annotations

from decimal import ROUND_DOWN, ROUND_HALF_UP, Decimal, localcontext

from xray.data.pic import PicType

# IBM Enterprise COBOL carries 34 significant digits (decimal128) through
# intermediate arithmetic. Python's default context holds only 28, so every
# quantize runs in a wide enough context to represent the receiver as well.
PRECISION = 34


class SizeError(ArithmeticError):
    pass


def coerce(value: Decimal, target: PicType, rounded: bool = False) -> Decimal:
    quantum = Decimal(1).scaleb(-target.scale)
    mode = ROUND_HALF_UP if rounded else ROUND_DOWN
    with localcontext() as ctx:
        ctx.prec = max(PRECISION, target.digits + 2)
        result = value.quantize(quantum, rounding=mode)
        if abs(result) >= target.limit:
            raise SizeError(f"{value} overflows PIC with {target.digits} digits")
    return result


def mode_name(rounded: bool) -> str:
    return "HALF_UP" if rounded else "DOWN"
