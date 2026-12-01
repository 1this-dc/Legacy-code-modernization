from decimal import Decimal
from pathlib import Path

import pytest

from xray.codegen.java_emitter import emit_service
from xray.cobol.parser import parse_program
from xray.graph.rules import extract_rules
from xray.harness.corpus import Case
from xray.harness.junit import emit_junit
from xray.ir.lower import lower_program

FX = Path(__file__).resolve().parents[2] / "fixtures/carddemo"


def _emit(tmp_path):
    prog = lower_program(parse_program(FX / "cobol/CBACT04C.cbl", [FX / "copybooks"]))
    rules = extract_rules(prog)
    bundle = emit_service(prog, rules, tmp_path / "java")
    cases = [Case("C1", {"ACCT-CURR-BAL": "1000.00"}, {"WS-TOTAL-INT": Decimal("4.31")}, "tier-a")]
    tests = emit_junit("CBACT04C", cases, tmp_path / "java")
    return bundle, tests


def test_service_class_name_matches_the_name_the_test_imports(tmp_path):
    bundle, tests = _emit(tmp_path)
    service = bundle.classes[0]
    assert service.stem == "CBACT04CService"
    assert f"public class {service.stem}" in service.read_text()
    assert service.stem in tests[0].read_text()


def test_emitted_java_is_syntactically_valid(tmp_path):
    javalang = pytest.importorskip("javalang")
    _emit(tmp_path)
    files = list((tmp_path / "java").rglob("*.java"))
    assert files
    for path in files:
        javalang.parse.parse(path.read_text())
