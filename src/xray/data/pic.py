"""COBOL PIC clause semantics and the packed-decimal / zoned-decimal codecs.

Every money value in this project is an exact ``Decimal``; ``float`` is never
used because binary floats cannot represent cents exactly.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import ROUND_DOWN, Decimal

_ALIASES = {
    "": "DISPLAY",
    "DISPLAY": "DISPLAY",
    "COMP": "COMP",
    "COMPUTATIONAL": "COMP",
    "COMP-3": "COMP-3",
    "COMPUTATIONAL-3": "COMP-3",
    "PACKED-DECIMAL": "COMP-3",
}


@dataclass(frozen=True)
class PicType:
    digits: int
    scale: int
    signed: bool
    usage: str

    @property
    def byte_length(self) -> int:
        if self.usage == "COMP-3":
            return (self.digits + 2) // 2
        return self.digits

    @property
    def limit(self) -> Decimal:
        return Decimal(10) ** (self.digits - self.scale)


def _expand(text: str) -> str:
    """Expand ``9(3)``, ``X(10)`` and friends into repeated characters."""
    out: list[str] = []
    i = 0
    while i < len(text):
        ch = text[i]
        if ch in "9XAVP" and i + 1 < len(text) and text[i + 1] == "(":
            end = text.index(")", i)
            out.append(ch * int(text[i + 2 : end]))
            i = end + 1
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def parse_pic(pic: str, usage: str | None = None) -> PicType:
    raw = pic.strip().upper().replace(" ", "")
    if not raw:
        raise ValueError("empty PIC clause")
    signed = raw.startswith("S")
    body = raw[1:] if signed else raw
    if "V" in body:
        whole, frac = body.split("V", 1)
    else:
        # No assumed decimal point: a trailing P run scales the value up
        # (9(3)P(2) stores 123 for 12,300), i.e. a negative scale.
        trailing = re.search(r"(P(?:\(\d+\))*)$", body)
        if trailing:
            whole, frac = body[: trailing.start()], trailing.group(1)
        else:
            whole, frac = body, ""
    whole = _expand(whole)
    frac = _expand(frac)
    if any(ch in "XA" for ch in whole + frac):
        raise ValueError(f"not a numeric PIC: {pic}")
    if any(ch not in "9P" for ch in whole + frac):
        raise ValueError(f"unsupported PIC: {pic}")
    if "P" in whole:
        raise ValueError(f"leading P scaling is not supported: {pic}")
    scale = frac.count("9") - frac.count("P")
    digits = whole.count("9") + frac.count("9")
    if digits <= 0:
        raise ValueError(f"PIC without digits: {pic}")
    key = (usage or "").strip().upper()
    if key not in _ALIASES:
        raise ValueError(f"unsupported USAGE: {usage}")
    return PicType(digits=digits, scale=scale, signed=signed, usage=_ALIASES[key])


def _scaled_int(value: Decimal, t: PicType) -> tuple[int, bool]:
    scaled = value.scaleb(t.scale)
    integral = int(scaled.to_integral_value(rounding=ROUND_DOWN))
    if abs(integral) >= 10**t.digits:
        raise OverflowError(f"{value} does not fit PIC with {t.digits} digits")
    return abs(integral), value < 0


def pack(value: Decimal, t: PicType) -> bytes:
    if t.usage != "COMP-3":
        raise ValueError("pack() only supports COMP-3")
    magnitude, negative = _scaled_int(value, t)
    digits = str(magnitude).zfill(t.digits)
    nibbles = digits + ("D" if negative else "F")
    if len(nibbles) % 2:
        nibbles = "0" + nibbles
    return bytes.fromhex(nibbles)


def unpack(raw: bytes, t: PicType) -> Decimal:
    if len(raw) != t.byte_length:
        raise ValueError(f"expected {t.byte_length} bytes for {t}, got {len(raw)}")
    nibbles = raw.hex().upper()
    sign = nibbles[-1]
    digits = nibbles[:-1]
    if sign not in "CDF":
        raise ValueError(f"bad sign nibble {sign!r}")
    value = Decimal(int(digits or "0")).scaleb(-t.scale)
    return -value if sign == "D" else value


def decode_field(raw: bytes, t: PicType) -> Decimal:
    """Decode a DISPLAY (zoned) signed/unsigned numeric field from EBCDIC."""
    if not raw:
        return Decimal(0)
    digits = []
    negative = False
    for index, byte in enumerate(raw):
        value = byte & 0x0F
        if value > 9:
            raise ValueError(f"non-numeric byte 0x{byte:02X} in zoned decimal")
        if index == len(raw) - 1:
            zone = byte & 0xF0
            if zone == 0xD0:
                if not t.signed:
                    raise ValueError("unsigned zoned field has a negative sign zone")
                negative = True
            elif zone not in (0xC0, 0xF0):
                raise ValueError(f"bad sign zone 0x{zone:02X}")
        digits.append(str(value))
    value = Decimal(int("".join(digits) or "0")).scaleb(-t.scale)
    return -value if negative else value
