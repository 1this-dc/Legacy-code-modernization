from decimal import Decimal

from xray.harness.corpus import Case
from xray.harness.junit import emit_junit


def test_emits_parameterized_junit5_with_bigdecimal(tmp_path):
    cases = [
        Case("C1", {}, {"INTEREST-AMT": Decimal("4.31")}, "tier-a"),
        Case("C2", {}, {"INTEREST-AMT": Decimal("0.00")}, "tier-a"),
    ]
    paths = emit_junit("CBACT04C", cases, tmp_path)
    src = paths[0].read_text()
    assert "@ParameterizedTest" in src
    assert "BigDecimal" in src
    assert "double" not in src and "float" not in src


def test_case_values_are_exact_decimal_strings(tmp_path):
    cases = [Case("C1", {}, {"INTEREST-AMT": Decimal("4.31")}, "tier-a")]
    src = emit_junit("CBACT04C", cases, tmp_path)[0].read_text()
    assert "new BigDecimal(\"4.31\")" in src
