"""The emitted JUnit suite must cover the same programs as the evidence matrix."""

from pathlib import Path

from xray import pipeline

FX = Path(__file__).resolve().parents[2] / "fixtures/carddemo"


def test_harness_emits_tests_for_every_parity_program(tmp_path):
    snapshot = tmp_path / "snap"
    java = tmp_path / "java"
    pipeline.analyze(FX, snapshot)
    written = pipeline.harness_emit(snapshot, java)

    names = {path.name for path in written}
    assert {"CBACT04CEquivalenceTest.java", "CBTRN02CEquivalenceTest.java"} <= names

    interest = (java / "src/test/java/com/acme/modernized/CBACT04CEquivalenceTest.java").read_text(
        encoding="utf-8"
    )
    transaction = (
        java / "src/test/java/com/acme/modernized/CBTRN02CEquivalenceTest.java"
    ).read_text(encoding="utf-8")
    assert interest.count("Arguments.of(") == 8
    assert transaction.count("Arguments.of(") == 2
    assert 'new BigDecimal("1250.75")' in transaction
    assert "WS-TRAN-AMT" not in transaction
