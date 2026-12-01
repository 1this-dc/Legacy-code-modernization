"""Golden-case corpus: the inputs and expected field values for a program."""

from __future__ import annotations

import csv
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from pathlib import Path


@dataclass
class Case:
    id: str
    inputs: dict = field(default_factory=dict)
    expected: dict = field(default_factory=dict)
    source: str = ""


def load_cases(path: Path) -> list[Case]:
    cases: dict[str, Case] = {}
    with Path(path).open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            try:
                expected = Decimal(row["expected"])
            except (InvalidOperation, KeyError) as exc:
                raise ValueError(f"bad expected value in {path}: {row}") from exc
            case_id = row["case_id"]
            case = cases.setdefault(case_id, Case(case_id, {}, {}, row.get("source", "")))
            case.expected[row["field"]] = expected
    return [cases[key] for key in sorted(cases)]
