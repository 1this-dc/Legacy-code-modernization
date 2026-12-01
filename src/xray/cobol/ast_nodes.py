"""AST node types produced by the COBOL parser."""

from __future__ import annotations

from dataclasses import dataclass, field

from xray.cobol.coverage import Coverage


@dataclass
class DataItem:
    name: str
    level: int
    pic: str | None = None
    usage: str | None = None
    value: str | None = None
    parent: str | None = None
    line: int = 0


@dataclass
class Stmt:
    kind: str
    line: int
    text: str = ""
    rounded: bool = False
    data: dict = field(default_factory=dict)


@dataclass
class Paragraph:
    name: str
    stmts: list[Stmt] = field(default_factory=list)
    line: int = 0


@dataclass
class Program:
    name: str
    data_items: list[DataItem] = field(default_factory=list)
    paragraphs: list[Paragraph] = field(default_factory=list)
    coverage: Coverage = field(default_factory=Coverage)
    file: str = ""

    def statements(self) -> list[Stmt]:
        return [s for p in self.paragraphs for s in p.stmts]

    def find(self, kind: str) -> list[Stmt]:
        return [s for s in self.statements() if s.kind == kind]

    def paragraph(self, name: str) -> Paragraph | None:
        for p in self.paragraphs:
            if p.name == name:
                return p
        return None
