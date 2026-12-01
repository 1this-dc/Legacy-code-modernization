"""Explicit record of everything the parser could not interpret.

Nothing is ever silently dropped: an unsupported construct must appear here so
the CLI can refuse to claim coverage it does not have.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class UnsupportedConstruct:
    kind: str
    detail: str
    file: str
    line: int


@dataclass
class Coverage:
    unsupported: list[UnsupportedConstruct] = field(default_factory=list)

    def add(self, kind: str, detail: str, file: str, line: int) -> None:
        self.unsupported.append(UnsupportedConstruct(kind, detail, file, line))
