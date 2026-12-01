"""Field-level output comparison: the thing that proves penny-for-penny parity."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal


@dataclass
class Delta:
    case_id: str
    field: str
    expected: str
    actual: str
    delta: str


def compare(expected: dict, actual: dict, case_id: str) -> list[Delta]:
    deltas: list[Delta] = []
    for field, value in sorted(expected.items()):
        if field not in actual:
            deltas.append(Delta(case_id, field, str(value), "<missing>", "<missing>"))
            continue
        if Decimal(value).normalize() != Decimal(actual[field]).normalize():
            deltas.append(
                Delta(case_id, field, str(value), str(actual[field]),
                      str(Decimal(actual[field]) - Decimal(value)))
            )
    for field, value in sorted(actual.items()):
        if field not in expected:
            deltas.append(Delta(case_id, field, "<missing>", str(value), "<extra>"))
    return deltas
