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


def test_hyphenated_program_gets_a_valid_test_class(tmp_path):
    cases = [Case("C1", {}, {"INTEREST-AMT": Decimal("4.31")}, "tier-a")]
    path = emit_junit("MY-PROG", cases, tmp_path)[0]
    source = path.read_text()

    assert path.name == "MY_PROGEquivalenceTest.java"
    assert "class MY_PROGEquivalenceTest" in source
    assert "private final MY_PROGService service" in source
    assert "MY-PROGEquivalenceTest" not in source
