from pathlib import Path

from xray.cobol.parser import parse_program
from xray.graph.rules import extract_rules
from xray.ir.lower import lower_program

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
