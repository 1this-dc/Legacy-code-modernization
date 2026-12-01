from decimal import Decimal

from xray.data.pic import parse_pic
from xray.ir.money import coerce

T = parse_pic("S9(3)V99", "COMP-3")


def test_default_is_truncation_toward_zero():
    assert coerce(Decimal("1.005"), T, rounded=False) == Decimal("1.00")
    assert coerce(Decimal("-1.005"), T, rounded=False) == Decimal("-1.00")


def test_rounded_is_half_away_from_zero():
    assert coerce(Decimal("1.005"), T, rounded=True) == Decimal("1.01")
    assert coerce(Decimal("-1.005"), T, rounded=True) == Decimal("-1.01")


def test_bankers_rounding_is_never_used():
    # 2.5 at scale 0 is the discriminating case: HALF_UP gives 3, HALF_EVEN gives 2.
    whole = parse_pic("S9(1)", "COMP-3")
    assert coerce(Decimal("2.5"), whole, rounded=True) == Decimal("3")
