"""Guardrail: a model may suggest names and prose, never money math.

The whole value of the deterministic path is that a reviewer can say "no model
touched this arithmetic" and prove it by diffing two runs. This module is that
promise, enforced.
"""

from __future__ import annotations

import re

_ALLOWED = {"name", "javadoc", "structure"}
_ARITHMETIC = re.compile(
    r"(=|\+|\*|/|BigDecimal|setScale|RoundingMode|\bif\s*\(|\bfor\s*\(|\bwhile\s*\()"
)


class UnsafeProposalError(ValueError):
    pass


def validate(proposal) -> None:
    if proposal.kind not in _ALLOWED:
        raise UnsafeProposalError(
            f"proposal kind {proposal.kind!r} is not allowed; "
            "only name/javadoc/structure may be proposed"
        )
    if _ARITHMETIC.search(proposal.text):
        raise UnsafeProposalError(
            "proposal contains arithmetic or control flow; the deterministic "
            "emitter owns all money math"
        )
