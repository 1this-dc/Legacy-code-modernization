"""extract_business_rules: auditable statements with line citations."""

from __future__ import annotations

from pathlib import Path

import pytest

from xray.mcp.service import extract_business_rules

CARD = "fixtures/carddemo/cobol"


def test_rules_cite_the_exact_source_line(repo_root: Path) -> None:
    result = extract_business_rules(repo_root, f"{CARD}/CBACT04C.cbl")

    assert result.rule_count == 2
    assert [rule.citation for rule in result.rules] == ["CBACT04C.cbl:41", "CBACT04C.cbl:43"]
    assert [rule.line for rule in result.rules] == [41, 43]
    assert "rounded to 6 decimal places" in result.rules[0].statement
    assert "WS-DAILY-INT-CALC = ACCT-CURR-BAL × WS-INTEREST-RATE ÷ WS-DAYS-IN-YEAR" in (
        result.rules[0].statement
    )
    assert "truncated to 2 decimal places" in result.rules[1].statement


def test_rules_carry_source_evidence(repo_root: Path) -> None:
    result = extract_business_rules(repo_root, f"{CARD}/CBACT04C.cbl")
    evidence = result.rules[0].evidence

    assert evidence is not None
    assert evidence.strip().startswith("COMPUTE WS-DAILY-INT-CALC ROUNDED")


def test_rule_ids_are_deterministic_across_runs(repo_root: Path) -> None:
    first = extract_business_rules(repo_root, f"{CARD}/CBACT04C.cbl")
    second = extract_business_rules(repo_root, f"{CARD}/CBACT04C.cbl")

    assert first.ruleset_sha256 == second.ruleset_sha256
    assert [rule.id for rule in first.rules] == [rule.id for rule in second.rules]
    assert first.rules[0].computes == [
        "ACCT-CURR-BAL",
        "WS-INTEREST-RATE",
        "WS-DAYS-IN-YEAR",
    ]
    assert first.rules[0].scale == 6
    assert all(rule.reachable for rule in first.rules)


def test_program_without_arithmetic_has_no_rules(
    tmp_path: Path, cobol_module, xray_error
) -> None:
    name = cobol_module("PLAIN.cbl", "           MOVE 1 TO WS-COUNTER.\n")

    with xray_error("NO_RULES"):
        extract_business_rules(tmp_path, name)


def test_rule_statements_name_fields_instead_of_leaking_scientific_notation(
    repo_root: Path,
) -> None:
    result = extract_business_rules(repo_root, f"{CARD}/CBACT04C.cbl")

    joined = " ".join(rule.statement for rule in result.rules)
    assert "0.0525" not in joined
    assert "WS-INTEREST-RATE" in joined
    assert "WS-DAYS-IN-YEAR" in joined
