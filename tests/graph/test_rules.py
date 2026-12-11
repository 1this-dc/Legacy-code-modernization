from pathlib import Path

from xray.cobol.parser import parse_program
from xray.graph.rules import extract_rules
from xray.ir.lower import lower_program
from xray.ir.model import IrInstr, IrProgram

FX = Path(__file__).resolve().parents[2] / "fixtures/carddemo"


def _prog():
    return lower_program(parse_program(FX / "cobol/CBACT04C.cbl", [FX / "copybooks"]))


def test_rules_are_plain_english_with_file_line_citation():
    rules = extract_rules(_prog())
    assert len(rules) == 2
    assert all(":" in r.citation for r in rules)
    assert "interest" in rules[0].title.lower()


def test_truncating_rule_says_truncated_and_ids_are_stable():
    rules = extract_rules(_prog())
    assert "truncated" in rules[1].statement
    assert [r.id for r in rules] == [r.id for r in extract_rules(_prog())]


def test_rule_inside_a_conditional_is_extracted():
    program = IrProgram(
        name="T",
        globals={},
        paragraphs={
            "MAIN": [
                IrInstr(
                    "IF",
                    1,
                    {
                        "condition": ("var", "FLAG"),
                        "then": [
                            IrInstr("COMPUTE", 2, {"target": "TOTAL", "expr": ("num", 1)})
                        ],
                        "else": [],
                    },
                )
            ]
        },
        entry="MAIN",
    )

    rules = extract_rules(program)

    assert len(rules) == 1
    assert rules[0].target == "TOTAL"
    assert rules[0].citation.endswith(":2")
