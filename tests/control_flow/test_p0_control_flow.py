"""P0-1..P0-6: control flow in the parser, interpreter and graph.

Every test here was written before the implementation existed and was watched
to fail. They are grouped by the audit defect they lock down.
"""

from decimal import Decimal
from pathlib import Path

import pytest

from xray.cobol.parser import parse_program
from xray.data.pic import parse_pic
from xray.graph.build import build_graph
from xray.ir.interp import run
from xray.ir.lower import lower_program


def _source(tmp_path: Path, name: str, body: str) -> Path:
    """Write a fixed-format program in its own ``cobol/`` directory."""
    cobol = tmp_path / "cobol"
    cobol.mkdir(exist_ok=True)
    path = cobol / name
    path.write_text(body)
    return path


def _program(tmp_path: Path, name: str, body: str):
    path = _source(tmp_path, name, body)
    return parse_program(path, [path.parent])


# --- P0-1: IF / EVALUATE -----------------------------------------------------

def test_if_body_is_not_swallowed(tmp_path):
    ast = _program(
        tmp_path,
        "IFPROBE.cbl",
        "       IDENTIFICATION DIVISION.\n"
        "       PROGRAM-ID. IFPROBE.\n"
        "       DATA DIVISION.\n"
        "       WORKING-STORAGE SECTION.\n"
        "       01  WS-A                       PIC 9(3) VALUE 5.\n"
        "       01  WS-B                       PIC 9(3) VALUE 0.\n"
        "       PROCEDURE DIVISION.\n"
        "       MAIN.\n"
        "           IF WS-A > 3\n"
        "               COMPUTE WS-B = WS-A * 2\n"
        "           ELSE\n"
        "               COMPUTE WS-B = WS-A + 1\n"
        "           END-IF\n"
        "           MOVE 1 TO WS-B\n"
        "           STOP RUN.\n",
    )

    assert ast.coverage.unsupported == []
    main = ast.paragraph("MAIN")
    assert main is not None
    assert [s.kind for s in main.stmts] == ["IF", "MOVE", "HALT"]
    branch = main.stmts[0]
    assert [s.kind for s in branch.data["then"]] == ["COMPUTE"]
    assert [s.kind for s in branch.data["else"]] == ["COMPUTE"]


def test_evaluate_when_branches_execute(tmp_path):
    ast = _program(
        tmp_path,
        "EVALPROBE.cbl",
        "       IDENTIFICATION DIVISION.\n"
        "       PROGRAM-ID. EVALPROBE.\n"
        "       DATA DIVISION.\n"
        "       WORKING-STORAGE SECTION.\n"
        "       01  WS-CODE                    PIC 9(2) VALUE 2.\n"
        "       01  WS-A                       PIC 9(3) VALUE 0.\n"
        "       PROCEDURE DIVISION.\n"
        "       MAIN.\n"
        "           EVALUATE WS-CODE\n"
        "               WHEN 1 MOVE 10 TO WS-A\n"
        "               WHEN 2 MOVE 20 TO WS-A\n"
        "               WHEN OTHER MOVE 99 TO WS-A\n"
        "           END-EVALUATE\n"
        "           STOP RUN.\n",
    )

    assert ast.coverage.unsupported == []
    result = run(lower_program(ast))
    assert result.fields["WS-A"] == Decimal("20")


def test_unhandled_verb_marks_coverage_unsupported(tmp_path):
    ast = _program(
        tmp_path,
        "COVPROBE.cbl",
        "       IDENTIFICATION DIVISION.\n"
        "       PROGRAM-ID. COVPROBE.\n"
        "       DATA DIVISION.\n"
        "       WORKING-STORAGE SECTION.\n"
        "       01  WS-A                       PIC X(10).\n"
        "       01  WS-B                       PIC X(10).\n"
        "       PROCEDURE DIVISION.\n"
        "       MAIN.\n"
        "           STRING WS-A DELIMITED BY SIZE INTO WS-B\n"
        "           STOP RUN.\n",
    )

    assert any(
        u.kind == "STATEMENT" and "STRING" in u.detail.upper()
        for u in ast.coverage.unsupported
    )


# --- P0-2: PERFORM THRU ------------------------------------------------------

def test_perform_thru_runs_inclusive_range(tmp_path):
    ast = _program(
        tmp_path,
        "THRUPROBE.cbl",
        "       IDENTIFICATION DIVISION.\n"
        "       PROGRAM-ID. THRUPROBE.\n"
        "       DATA DIVISION.\n"
        "       WORKING-STORAGE SECTION.\n"
        "       01  WS-A                       PIC 9(3) VALUE 0.\n"
        "       PROCEDURE DIVISION.\n"
        "       MAIN.\n"
        "           PERFORM P1 THRU P1-EXIT\n"
        "           STOP RUN.\n"
        "       P1.\n"
        "           MOVE 2 TO WS-A.\n"
        "       P1-EXIT.\n"
        "           COMPUTE WS-A = WS-A * 2\n"
        "           END-COMPUTE.\n",
    )

    assert ast.coverage.unsupported == []
    result = run(lower_program(ast))
    assert result.fields["WS-A"] == Decimal("4")


# --- P0-4 / P0-5: fall-through and GO TO -------------------------------------

def test_mainline_falls_through_to_next_paragraph(tmp_path):
    ast = _program(
        tmp_path,
        "FALLPROBE.cbl",
        "       IDENTIFICATION DIVISION.\n"
        "       PROGRAM-ID. FALLPROBE.\n"
        "       DATA DIVISION.\n"
        "       WORKING-STORAGE SECTION.\n"
        "       01  WS-A                       PIC 9(3) VALUE 0.\n"
        "       01  WS-B                       PIC 9(3) VALUE 0.\n"
        "       PROCEDURE DIVISION.\n"
        "       MAIN.\n"
        "           MOVE 2 TO WS-A.\n"
        "       NEXT-PARA.\n"
        "           COMPUTE WS-B = WS-A * 2\n"
        "           END-COMPUTE.\n",
    )

    assert ast.coverage.unsupported == []
    result = run(lower_program(ast))
    assert result.fields["WS-B"] == Decimal("4")


def test_goto_transfers_control_and_marks_reachable(tmp_path):
    ast = _program(
        tmp_path,
        "GOTOPROBE.cbl",
        "       IDENTIFICATION DIVISION.\n"
        "       PROGRAM-ID. GOTOPROBE.\n"
        "       DATA DIVISION.\n"
        "       WORKING-STORAGE SECTION.\n"
        "       01  WS-A                       PIC 9(3) VALUE 0.\n"
        "       01  WS-B                       PIC 9(3) VALUE 0.\n"
        "       PROCEDURE DIVISION.\n"
        "       MAIN.\n"
        "           GO TO SKIP-PARA\n"
        "           MOVE 99 TO WS-A.\n"
        "       SKIP-PARA.\n"
        "           MOVE 1 TO WS-B\n"
        "           STOP RUN.\n",
    )

    assert ast.coverage.unsupported == []
    ir = lower_program(ast)
    result = run(ir)
    assert result.fields["WS-B"] == Decimal("1")
    assert result.fields["WS-A"] == Decimal("0")

    graph = build_graph(tmp_path, [(ast, ir)])
    dead = {entry["paragraph"] for entry in graph["dead"]}
    assert "SKIP-PARA" not in dead


def test_dead_paragraphs_do_not_leak_across_programs(tmp_path):
    # Two programs declare the same paragraph name; only PROGA performs it.
    proga = _program(
        tmp_path,
        "PROGA.cbl",
        "       IDENTIFICATION DIVISION.\n"
        "       PROGRAM-ID. PROGA.\n"
        "       DATA DIVISION.\n"
        "       WORKING-STORAGE SECTION.\n"
        "       01  WS-A                       PIC 9(3) VALUE 0.\n"
        "       PROCEDURE DIVISION.\n"
        "       MAIN.\n"
        "           PERFORM COMMON-PARA\n"
        "           STOP RUN.\n"
        "       COMMON-PARA.\n"
        "           MOVE 1 TO WS-A.\n",
    )
    progb = _program(
        tmp_path,
        "PROGB.cbl",
        "       IDENTIFICATION DIVISION.\n"
        "       PROGRAM-ID. PROGB.\n"
        "       DATA DIVISION.\n"
        "       WORKING-STORAGE SECTION.\n"
        "       01  WS-A                       PIC 9(3) VALUE 0.\n"
        "       PROCEDURE DIVISION.\n"
        "       MAIN.\n"
        "           STOP RUN.\n"
        "       COMMON-PARA.\n"
        "           MOVE 1 TO WS-A.\n",
    )

    graph = build_graph(
        tmp_path,
        [(proga, lower_program(proga)), (progb, lower_program(progb))],
    )
    dead = {(entry["program"], entry["paragraph"]) for entry in graph["dead"]}
    assert ("PROGB", "COMMON-PARA") in dead
    assert ("PROGA", "COMMON-PARA") not in dead


# --- P0-3 / P0-11: CALL and WRITE --------------------------------------------

def test_call_executes_subprogram_and_emits_graph_edge(tmp_path):
    main_ast = _program(
        tmp_path,
        "MAINPGM.cbl",
        "       IDENTIFICATION DIVISION.\n"
        "       PROGRAM-ID. MAINPGM.\n"
        "       DATA DIVISION.\n"
        "       WORKING-STORAGE SECTION.\n"
        "       01  WS-AMT                     PIC S9(9)V99 COMP-3.\n"
        "       01  WS-RATE                    PIC S9(3)V9(6) COMP-3.\n"
        "       01  WS-INT                     PIC S9(9)V99 COMP-3.\n"
        "       PROCEDURE DIVISION.\n"
        "       MAIN-PARA.\n"
        "           MOVE 1000 TO WS-AMT\n"
        "           MOVE 0.0525 TO WS-RATE\n"
        "           CALL 'SUBPGM' USING WS-AMT WS-RATE\n"
        "           WRITE OUT-FILE\n"
        "           STOP RUN.\n",
    )
    sub_ast = _program(
        tmp_path,
        "SUBPGM.cbl",
        "       IDENTIFICATION DIVISION.\n"
        "       PROGRAM-ID. SUBPGM.\n"
        "       DATA DIVISION.\n"
        "       WORKING-STORAGE SECTION.\n"
        "       01  WS-AMT                     PIC S9(9)V99 COMP-3.\n"
        "       01  WS-RATE                    PIC S9(3)V9(6) COMP-3.\n"
        "       01  WS-INT                     PIC S9(9)V99 COMP-3.\n"
        "       PROCEDURE DIVISION.\n"
        "       SUB-MAIN.\n"
        "           COMPUTE WS-INT = WS-AMT * WS-RATE\n"
        "           END-COMPUTE\n"
        "           STOP RUN.\n",
    )

    assert main_ast.coverage.unsupported == []
    main_ir = lower_program(main_ast)
    sub_ir = lower_program(sub_ast)

    result = run(main_ir, programs={"SUBPGM": sub_ir})
    assert result.fields["WS-INT"] == Decimal("52.50")

    graph = build_graph(tmp_path, [(main_ast, main_ir), (sub_ast, sub_ir)])
    edges = {(e["source"], e["target"], e["kind"]) for e in graph["edges"]}
    assert ("MAINPGM", "SUBPGM", "CALL") in edges
    assert ("MAINPGM", "DS:OUT-FILE", "WRITE") in edges


# --- P0-6 / P1: comparisons, 88 levels, PIC P, Decimal128 --------------------

def test_comparison_operators_in_if_and_perform_until(tmp_path):
    ast = _program(
        tmp_path,
        "CMPPROBE.cbl",
        "       IDENTIFICATION DIVISION.\n"
        "       PROGRAM-ID. CMPPROBE.\n"
        "       DATA DIVISION.\n"
        "       WORKING-STORAGE SECTION.\n"
        "       01  WS-A                       PIC 9(3) VALUE 5.\n"
        "       01  WS-I                       PIC 9(3) VALUE 0.\n"
        "       01  WS-FLAG                    PIC 9(1) VALUE 0.\n"
        "       PROCEDURE DIVISION.\n"
        "       MAIN.\n"
        "           IF WS-A >= 5 AND WS-A <> 6\n"
        "               MOVE 1 TO WS-FLAG\n"
        "           END-IF\n"
        "           PERFORM LOOP-PARA UNTIL WS-I > 2\n"
        "           STOP RUN.\n"
        "       LOOP-PARA.\n"
        "           ADD 1 TO WS-I.\n",
    )

    assert ast.coverage.unsupported == []
    result = run(lower_program(ast))
    assert result.fields["WS-FLAG"] == Decimal("1")
    assert result.fields["WS-I"] == Decimal("3")


def test_not_equal_operator_is_parsed(tmp_path):
    ast = _program(
        tmp_path,
        "NOTPROBE.cbl",
        "       IDENTIFICATION DIVISION.\n"
        "       PROGRAM-ID. NOTPROBE.\n"
        "       DATA DIVISION.\n"
        "       WORKING-STORAGE SECTION.\n"
        "       01  WS-A                       PIC 9(3) VALUE 5.\n"
        "       01  WS-FLAG                    PIC 9(1) VALUE 0.\n"
        "       PROCEDURE DIVISION.\n"
        "       MAIN.\n"
        "           IF WS-A NOT = 6\n"
        "               MOVE 1 TO WS-FLAG\n"
        "           END-IF\n"
        "           STOP RUN.\n",
    )

    assert ast.coverage.unsupported == []
    result = run(lower_program(ast))
    assert result.fields["WS-FLAG"] == Decimal("1")


def test_88_level_numeric_comparison(tmp_path):
    ast = _program(
        tmp_path,
        "CONDPROBE.cbl",
        "       IDENTIFICATION DIVISION.\n"
        "       PROGRAM-ID. CONDPROBE.\n"
        "       DATA DIVISION.\n"
        "       WORKING-STORAGE SECTION.\n"
        "       01  WS-CODE                    PIC 9(3) VALUE 7.\n"
        "           88  IS-SEVEN               VALUE 007.\n"
        "       01  WS-FLAG                    PIC 9(1) VALUE 0.\n"
        "       PROCEDURE DIVISION.\n"
        "       MAIN.\n"
        "           IF IS-SEVEN\n"
        "               MOVE 1 TO WS-FLAG\n"
        "           END-IF\n"
        "           STOP RUN.\n",
    )

    result = run(lower_program(ast))
    assert result.fields["WS-FLAG"] == Decimal("1")


def test_pic_p_scaling():
    packed = parse_pic("9(3)P(2)", "COMP-3")
    assert packed.digits == 3
    assert packed.scale == -2


def test_division_uses_decimal128_precision(tmp_path):
    ast = _program(
        tmp_path,
        "PRECPROBE.cbl",
        "       IDENTIFICATION DIVISION.\n"
        "       PROGRAM-ID. PRECPROBE.\n"
        "       DATA DIVISION.\n"
        "       WORKING-STORAGE SECTION.\n"
        "       01  WS-R                       PIC S9(9)V9(30) COMP-3.\n"
        "       PROCEDURE DIVISION.\n"
        "       MAIN.\n"
        "           COMPUTE WS-R = 1 / 3\n"
        "           END-COMPUTE\n"
        "           STOP RUN.\n",
    )

    result = run(lower_program(ast))
    assert result.fields["WS-R"] == Decimal("0." + "3" * 30)
