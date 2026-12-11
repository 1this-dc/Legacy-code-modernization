from decimal import Decimal

import pytest

from xray.data.pic import decode_field, parse_pic, pack, unpack


def test_parses_signed_packed_money():
    t = parse_pic("S9(7)V99", "COMP-3")
    assert (t.digits, t.scale, t.signed, t.usage) == (9, 2, True, "COMP-3")


def test_negative_sign_nibble_is_d():
    assert pack(Decimal("-12345.67"), parse_pic("S9(7)V99", "COMP-3")) == b"\x00\x12\x34\x56\x7D"


def test_positive_sign_nibble_is_hex_f():
    raw = pack(Decimal("12345.67"), parse_pic("S9(7)V99", "COMP-3"))
    # The sign is the low nibble of the final byte, not the final byte itself.
    assert raw[-1] & 0x0F == 0x0F
    assert raw.hex().upper().endswith("F")


def test_roundtrip_is_lossless_for_scale():
    t = parse_pic("S9(5)V99", "COMP-3")
    for v in ("0.00", "0.01", "-0.01", "99999.99", "-99999.99"):
        assert unpack(pack(Decimal(v), t), t) == Decimal(v)


def test_overflow_raises_rather_than_truncating():
    t = parse_pic("S9(3)V99", "COMP-3")
    with pytest.raises(OverflowError):
        pack(Decimal("12345.67"), t)


def test_unsigned_zoned_field_rejects_a_negative_sign():
    t = parse_pic("9(4)", "DISPLAY")
    with pytest.raises(ValueError, match="negative sign"):
        decode_field(bytes.fromhex("F0F0F0D0"), t)
