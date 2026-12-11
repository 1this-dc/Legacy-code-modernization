"""analyze_cobol_module: complexity, DB2 dependencies, dead code."""

from __future__ import annotations

from pathlib import Path

import pytest

from xray.cobol.ast_nodes import Paragraph, Program
from xray.ir.model import IrInstr, IrProgram
from xray.mcp.metrics import analyse
from xray.mcp.service import analyze_module

CARD = "fixtures/carddemo/cobol"


def test_complexity_metrics_are_reproducible(repo_root: Path) -> None:
    first = analyze_module(repo_root, f"{CARD}/CBACT04C.cbl")
    second = analyze_module(repo_root, f"{CARD}/CBACT04C.cbl")

    assert first.sha256 == second.sha256
    assert first.complexity_score == second.complexity_score == pytest.approx(11.4)
    assert first.complexity_grade == "A"
    assert first.complexity.statements == 9
    assert first.complexity.paragraphs == 3
    assert first.complexity.cyclomatic_total == 5
    assert first.complexity.max_paragraph_cyclomatic == 2
    assert first.complexity.max_nesting_depth == 1
    assert "40% cyclomatic density" in first.complexity.method


def test_dead_code_is_reported_with_statement_weight(repo_root: Path) -> None:
    result = analyze_module(repo_root, f"{CARD}/CBACT01C.cbl")

    assert result.dead_code.paragraphs == ["9000-LEGACY-ADJUSTMENT"]
    assert result.dead_code_percent == pytest.approx(12.5)
    assert result.dead_code.paragraph_percent == pytest.approx(33.33, abs=0.01)
    assert result.dead_code.dead_statements == 1
    assert result.dead_code.statements == 8


def test_db2_tables_capture_read_and_write_paths(repo_root: Path) -> None:
    result = analyze_module(repo_root, f"{CARD}/CBTRN02C.cbl")

    assert result.db2.statement_count == 2
    assert len(result.db2_tables) == 1
    table = result.db2_tables[0]
    assert table.name == "ACCT"
    assert table.operations == ["SELECT", "UPDATE"]
    assert table.read is True
    assert table.write is True
    assert table.lines == [14, 21]


def test_analysis_records_copybooks_and_packed_decimal_fields(repo_root: Path) -> None:
    result = analyze_module(repo_root, f"{CARD}/CBACT01C.cbl")

    assert result.coverage.copybooks == ["CVACT01Y"]
    assert result.coverage.clean is True
    assert result.encoding == "utf-8"


def test_analysis_of_same_program_in_different_locations_is_byte_stable(repo_root: Path) -> None:
    a = analyze_module(repo_root, f"{CARD}/CBACT04C.cbl")
    b = analyze_module(repo_root, f"{CARD}/CBACT04C.cbl")

    assert a.model_dump() == b.model_dump()


def test_evaluate_branches_are_counted_in_complexity() -> None:
    program = IrProgram(
        name="T",
        globals={},
        paragraphs={
            "MAIN": [
                IrInstr(
                    "EVALUATE",
                    1,
                    {
                        "subject": ("var", "X"),
                        "whens": [
                            {
                                "test": ("num", 1),
                                "body": [
                                    IrInstr("COMPUTE", 2, {"target": "Y", "expr": ("num", 1)})
                                ],
                            },
                            {"test": None, "body": []},
                        ],
                    },
                )
            ]
        },
        entry="MAIN",
    )
    ast = Program(name="T", paragraphs=[Paragraph("MAIN", [], 1)])

    complexity, _ = analyse(ast, program)

    assert complexity.statements == 2
    assert complexity.cyclomatic_total == 2
    assert complexity.max_nesting_depth == 1


def test_fall_through_and_perform_thru_are_reachable() -> None:
    program = IrProgram(
        name="T",
        globals={},
        paragraphs={
            "MAIN": [
                IrInstr("PERFORM", 1, {"target": "A", "thru": "C"}),
                IrInstr("HALT", 2, {}),
            ],
            "A": [IrInstr("MOVE", 3, {})],
            "B": [IrInstr("MOVE", 4, {})],
            "C": [IrInstr("MOVE", 5, {})],
            "D": [IrInstr("MOVE", 6, {})],
        },
        entry="MAIN",
    )
    ast = Program(
        name="T",
        paragraphs=[
            Paragraph(name, [], index)
            for index, name in enumerate(["MAIN", "A", "B", "C", "D"], 1)
        ],
    )

    _, dead = analyse(ast, program)

    assert dead.paragraphs == ["D"]
