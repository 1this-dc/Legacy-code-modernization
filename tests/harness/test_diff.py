from decimal import Decimal

from xray.harness.diff import compare


def test_penny_delta_is_reported_with_exact_difference():
    d = compare({"AMT": Decimal("123.45")}, {"AMT": Decimal("123.44")}, "C1")
    assert len(d) == 1
    assert d[0].field == "AMT"
    assert d[0].delta == "-0.01"


def test_missing_and_extra_fields_are_deltas():
    d = compare({"A": Decimal("1"), "B": Decimal("2")}, {"A": Decimal("1"), "C": Decimal("3")}, "C1")
    assert {x.field for x in d} == {"B", "C"}


def test_scale_only_difference_is_not_a_delta():
    assert compare({"A": Decimal("1.00")}, {"A": Decimal("1.0")}, "C1") == []
