from decimal import Decimal

from xray.data.ebcdic import decode, encode
from xray.data.pic import decode_field, parse_pic


def test_cp037_roundtrip():
    assert encode("A1 ") == b"\xC1\xF1\x40"
    assert decode(b"\xC1\xF1\x40") == "A1 "


def test_zoned_decimal_negative_overpunch():
    t = parse_pic("S9(3)V99", "DISPLAY")
    assert decode_field(b"\xF1\xF2\xF3\xF4\xD5", t) == Decimal("-123.45")
