"""P0-7 / P0-8: Java emitter identifiers, control flow and the compile gate."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from xray.codegen.compile_gate import compile_java, javac_path
from xray.codegen.java_emitter import emit_service
from xray.cobol.parser import parse_program
from xray.graph.rules import extract_rules
from xray.ir.lower import lower_program

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "CONTROLFLOW.cbl"

_JAVA_RESERVED = {"class", "default", "int", "record", "return"}


def _bundle(tmp_path: Path):
    ast = parse_program(FIXTURE, [FIXTURE.parent])
    ir = lower_program(ast)
    return ast, ir, emit_service(ir, extract_rules(ir), tmp_path)


def _source(tmp_path: Path) -> str:
    return _bundle(tmp_path)[2].classes[0].read_text(encoding="utf-8")


# --- P0-7: identifiers and local symbols ------------------------------------

def test_reserved_word_identifiers_are_sanitized(tmp_path):
    source = _source(tmp_path)
    for word in _JAVA_RESERVED:
        assert not re.search(rf"BigDecimal\s+{word}\b", source), word

    javalang = pytest.importorskip("javalang")
    javalang.parse.parse(source)


def test_no_duplicate_local_declarations(tmp_path):
    source = _source(tmp_path)
    declared = re.findall(r"BigDecimal\s+(\w+)\s*=", source)
    duplicates = sorted({name for name in declared if declared.count(name) > 1})
    assert duplicates == []


def test_shared_working_storage_is_declared_once(tmp_path):
    source = _source(tmp_path)
    assert source.count("BigDecimal wsRate") == 1


def test_rule_method_declares_self_referencing_target(tmp_path):
    # COMPUTE WS-INT = WS-INT / 2 must take intValue as a parameter; a method
    # that uses an undeclared identifier is a javac error the parser cannot see.
    # WS-INT has two rules (IF branch and CALC-PARA), so both overloads exist.
    source = _source(tmp_path)
    matches = re.findall(r"public BigDecimal computeInt\(([^)]*)\)", source)
    assert matches, source
    assert any("intValue" in parameters for parameters in matches), source
    assert len(matches) == 2, source


def test_one_method_per_paragraph(tmp_path):
    source = _source(tmp_path)
    for method in ("mainPara", "calcPara", "calcExit"):
        assert f"void {method}(Ctx c)" in source


# --- P0-8: statements, not arithmetic only ----------------------------------

def test_move_if_else_are_emitted(tmp_path):
    source = _source(tmp_path)
    assert "c.wsClass = " in source
    assert re.search(r"if \(c\.wsClass\.compareTo\(new BigDecimal\(\"500\"\)\) > 0\)", source)
    assert "} else {" in source


def test_evaluate_arms_are_emitted(tmp_path):
    source = _source(tmp_path)
    assert 'compareTo(new BigDecimal("0")) == 0' in source
    assert "c.wsDefault = " in source


def test_perform_thru_calls_every_paragraph_in_the_range(tmp_path):
    source = _source(tmp_path)
    assert "calcPara(c);" in source
    assert "calcExit(c);" in source


def test_read_write_and_call_are_stubbed_and_compile(tmp_path):
    source = _source(tmp_path)
    assert "// READ ACCOUNT-FILE" in source
    assert "// WRITE OUT-FILE" in source
    assert 'callProgram("SUBPGM"' in source


def test_division_uses_decimal128_context(tmp_path):
    source = _source(tmp_path)
    assert ".divide(" in source
    assert "MathContext.DECIMAL128" in source


def test_emitted_source_has_no_binary_float(tmp_path):
    source = _source(tmp_path)
    assert not re.search(r"\b(double|float)\b", source)


# --- P0-7: real compile gate ------------------------------------------------

def test_emitted_service_compiles_or_parses_cleanly(tmp_path):
    _, _, bundle = _bundle(tmp_path)
    report = compile_java(bundle.classes)
    assert report.ok, report.output
    assert report.mode in ("javac", "javalang")


def test_compile_gate_checks_every_emitted_file(tmp_path):
    _, _, bundle = _bundle(tmp_path)
    report = compile_java(bundle.classes)
    assert len(report.files) == len(bundle.classes)


@pytest.mark.skipif(javac_path() is None, reason="javac is not installed on this machine")
def test_javac_reports_zero_errors(tmp_path):
    _, _, bundle = _bundle(tmp_path)
    report = compile_java(bundle.classes)
    assert report.mode == "javac"
    assert report.ok, report.output
