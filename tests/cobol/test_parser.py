from decimal import Decimal
from pathlib import Path

import pytest

from xray.cobol.parser import CobolSyntaxError, parse_program

FX = Path(__file__).resolve().parents[2] / "fixtures/carddemo"


def test_parses_batch_program_with_no_unsupported_constructs():
    prog = parse_program(FX / "cobol/CBACT04C.cbl", [FX / "copybooks"])
    assert prog.name == "CBACT04C"
    assert prog.paragraphs
    assert prog.coverage.unsupported == []


def test_finds_rounded_compute_on_money_field():
    prog = parse_program(FX / "cobol/CBACT04C.cbl", [FX / "copybooks"])
    computes = prog.find("COMPUTE")
    assert computes and any(c.rounded for c in computes)


def test_packed_decimal_data_items_are_preserved():
    prog = parse_program(FX / "cobol/CBACT04C.cbl", [FX / "copybooks"])
    packed = [d for d in prog.data_items if (d.usage or "") == "COMP-3"]
    assert packed
    assert any("V99" in (d.pic or "") for d in packed)


def test_level_88_condition_name_is_attached_to_parent():
    prog = parse_program(FX / "cobol/CBACT04C.cbl", [FX / "copybooks"])
    cond = [d for d in prog.data_items if d.level == 88]
    assert cond and cond[0].name == "END-OF-FILE"
    assert cond[0].parent == "WS-EOF-SWITCH"
    assert cond[0].value == "Y"


def test_embedded_db2_select_is_parsed_with_table_and_operation():
    prog = parse_program(FX / "cobol/CBTRN02C.cbl", [FX / "copybooks"])
    sql = prog.find("EXEC_SQL")
    assert len(sql) == 2
    assert sql[0].data["operation"] == "SELECT"
    assert sql[0].data["table"] == "ACCT"
    assert "WS-BALANCE" in sql[0].data["host_vars"]


def test_cics_construct_is_reported_not_swallowed(tmp_path):
    p = tmp_path / "cics.cbl"
    p.write_text(
        "       IDENTIFICATION DIVISION.\n"
        "       PROGRAM-ID. CICSPGM.\n"
        "       PROCEDURE DIVISION.\n"
        "       MAIN-PARA.\n"
        "           EXEC CICS RETURN END-EXEC.\n"
    )
    prog = parse_program(p, [])
    assert any(u.kind == "CICS" for u in prog.coverage.unsupported)


def test_syntax_error_names_the_line(tmp_path):
    p = tmp_path / "bad.cbl"
    p.write_text(
        "       IDENTIFICATION DIVISION.\n"
        "       PROGRAM-ID. BADPGM.\n"
        "       PROCEDURE DIVISION.\n"
        "       MAIN-PARA.\n"
        "           COMPUTE = 1 + 2\n"
    )
    with pytest.raises(CobolSyntaxError) as exc:
        parse_program(p, [])
    assert exc.value.line >= 5


def test_arithmetic_prepositions_build_the_right_receiver_expression(tmp_path):
    p = tmp_path / "arith.cbl"
    p.write_text(
        "       IDENTIFICATION DIVISION.\n"
        "       PROGRAM-ID. ARITH.\n"
        "       DATA DIVISION.\n"
        "       WORKING-STORAGE SECTION.\n"
        "       01  WS-A PIC 9(5)V99.\n"
        "       01  WS-B PIC 9(5)V99.\n"
        "       01  WS-C PIC 9(5)V99.\n"
        "       PROCEDURE DIVISION.\n"
        "       MAIN-PARA.\n"
        "           SUBTRACT 1.50 FROM WS-A\n"
        "           MULTIPLY WS-A BY WS-B\n"
        "           DIVIDE WS-A INTO WS-B\n"
        "           DIVIDE WS-B BY WS-C GIVING WS-A\n"
        "           STOP RUN.\n"
    )
    prog = parse_program(p, [])

    assert prog.coverage.unsupported == [], prog.coverage.unsupported
    statements = prog.find("ARITH")
    assert len(statements) == 4
    subtract, multiply, into, by = statements
    assert subtract.data["target"] == "WS-A"
    assert subtract.data["expr"] == (
        "bin", "-", ("var", "WS-A"), ("num", Decimal("1.50"))
    )
    assert multiply.data["target"] == "WS-B"
    assert multiply.data["expr"] == (
        "bin", "*", ("var", "WS-A"), ("var", "WS-B")
    )
    assert into.data["target"] == "WS-B"
    assert into.data["expr"] == (
        "bin", "/", ("var", "WS-B"), ("var", "WS-A")
    )
    assert by.data["target"] == "WS-A"
    assert by.data["expr"] == (
        "bin", "/", ("var", "WS-B"), ("var", "WS-C")
    )


def test_call_using_by_reference_skips_the_phrase(tmp_path):
    p = tmp_path / "call.cbl"
    p.write_text(
        "       IDENTIFICATION DIVISION.\n"
        "       PROGRAM-ID. CALLPGM.\n"
        "       DATA DIVISION.\n"
        "       WORKING-STORAGE SECTION.\n"
        "       01  WS-A PIC 9(4).\n"
        "       01  WS-B PIC 9(4).\n"
        "       PROCEDURE DIVISION.\n"
        "       MAIN-PARA.\n"
        "           CALL 'SUBPGM' USING BY REFERENCE WS-A WS-B\n"
        "           STOP RUN.\n"
    )
    prog = parse_program(p, [])

    call = prog.find("CALL")[0]
    assert call.data["target"] == "SUBPGM"
    assert call.data["using"] == ["WS-A", "WS-B"]


def test_procedure_division_using_on_its_own_line(tmp_path):
    p = tmp_path / "using.cbl"
    p.write_text(
        "       IDENTIFICATION DIVISION.\n"
        "       PROGRAM-ID. USINGPGM.\n"
        "       DATA DIVISION.\n"
        "       LINKAGE SECTION.\n"
        "       01  WS-A PIC 9(4).\n"
        "       01  WS-B PIC 9(4).\n"
        "       01  WS-C PIC 9(4).\n"
        "       PROCEDURE DIVISION\n"
        "           USING WS-A WS-B WS-C.\n"
        "       MAIN-PARA.\n"
        "           MOVE WS-A TO WS-B\n"
        "           EXIT PROGRAM.\n"
    )
    prog = parse_program(p, [])

    assert prog.coverage.unsupported == [], prog.coverage.unsupported
    assert [para.name for para in prog.paragraphs] == ["MAIN-PARA"]


def test_zero_figurative_value_is_normalised(tmp_path):
    p = tmp_path / "zero.cbl"
    p.write_text(
        "       IDENTIFICATION DIVISION.\n"
        "       PROGRAM-ID. ZEROPGM.\n"
        "       DATA DIVISION.\n"
        "       WORKING-STORAGE SECTION.\n"
        "       01  WS-N PIC 9(3) VALUE ZERO.\n"
        "       PROCEDURE DIVISION.\n"
        "       MAIN-PARA.\n"
        "           STOP RUN.\n"
    )
    prog = parse_program(p, [])

    assert prog.data_items[0].value == "0"


def test_wrapped_procedure_division_using_clause_is_not_body(tmp_path):
    p = tmp_path / "wrapped.cbl"
    p.write_text(
        "       IDENTIFICATION DIVISION.\n"
        "       PROGRAM-ID. WRAPPED.\n"
        "       DATA DIVISION.\n"
        "       LINKAGE SECTION.\n"
        "       01  WS-A PIC 9(4).\n"
        "       01  WS-B PIC 9(4).\n"
        "       01  WS-C PIC 9(4).\n"
        "       PROCEDURE DIVISION USING WS-A WS-B\n"
        "           WS-C.\n"
        "       MAIN-PARA.\n"
        "           MOVE WS-A TO WS-B\n"
        "           EXIT PROGRAM.\n"
    )
    prog = parse_program(p, [])
    assert prog.coverage.unsupported == [], prog.coverage.unsupported
    assert [para.name for para in prog.paragraphs] == ["MAIN-PARA"]
