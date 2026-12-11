from pathlib import Path

from xray.codegen.java_emitter import emit_service
from xray.cobol.parser import parse_program
from xray.graph.rules import extract_rules
from xray.ir.lower import lower_program
from xray.ir.model import IrProgram

FX = Path(__file__).resolve().parents[2] / "fixtures/carddemo"


def _bundle(tmp_path, name="CBACT04C"):
    prog = lower_program(parse_program(FX / f"cobol/{name}.cbl", [FX / "copybooks"]))
    return emit_service(prog, extract_rules(prog), tmp_path)


def test_emits_spring_service_using_bigdecimal(tmp_path):
    src = _bundle(tmp_path).classes[0].read_text()
    assert "@Service" in src
    assert "BigDecimal" in src
    assert "package com.acme.modernized;" in src


def test_truncating_rule_uses_rounding_down(tmp_path):
    src = _bundle(tmp_path).classes[0].read_text()
    assert "RoundingMode.DOWN" in src
    assert "setScale(" in src


def test_never_emits_primitive_floating_point(tmp_path):
    src = _bundle(tmp_path).classes[0].read_text()
    assert "double" not in src
    assert "float" not in src


def test_emission_is_byte_identical_across_runs(tmp_path):
    a = [p.read_bytes() for p in _bundle(tmp_path / "a").classes]
    b = [p.read_bytes() for p in _bundle(tmp_path / "b").classes]
    assert a == b


def test_pom_targets_java_21_and_junit5(tmp_path):
    root = _bundle(tmp_path).root
    pom = (root / "pom.xml").read_text()
    assert "<maven.compiler.release>21</maven.compiler.release>" in pom
    assert "junit-jupiter" in pom


def test_hyphenated_program_gets_a_valid_java_class(tmp_path):
    program = IrProgram(
        name="MY-PROG",
        globals={},
        paragraphs={"MAIN": []},
        entry="MAIN",
        file="MY-PROG.cbl",
    )
    bundle = emit_service(program, [], tmp_path)

    assert "MY_PROGService.java" in {path.name for path in bundle.classes}
    source = (tmp_path / "src/main/java/com/acme/modernized/MY_PROGService.java").read_text()
    assert "public class MY_PROGService" in source
    assert "MY-PROGService" not in source
