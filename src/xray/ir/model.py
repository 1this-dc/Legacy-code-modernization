"""Explicit-semantics intermediate representation.

Every node that can move money carries the target PIC type, so rounding and
truncation are decided by the IR rather than by whatever language happens to be
generating or executing it.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass, field

from xray.data.pic import PicType


@dataclass
class IrVar:
    name: str
    pic: PicType | None = None
    level: int = 1
    value: str | None = None
    parent: str | None = None
    condition_value: str | None = None


@dataclass
class IrInstr:
    op: str
    line: int
    args: dict = field(default_factory=dict)


IrBlock = list[IrInstr]


@dataclass
class IrProgram:
    name: str
    globals: dict[str, IrVar]
    paragraphs: dict[str, IrBlock]
    entry: str
    file: str = ""
    unsupported: list = field(default_factory=list)

    def instructions(self) -> list[IrInstr]:
        """Every instruction, including those nested in READ/IF bodies.

        A shallow walk understates the call graph: ``PERFORM`` inside
        ``READ ... NOT AT END`` is exactly where batch programs call their
        calc paragraphs.
        """
        return list(self.walk())

    def walk(self) -> Iterator[IrInstr]:
        for block in self.paragraphs.values():
            yield from walk_block(block)


def walk_block(block: IrBlock) -> Iterator[IrInstr]:
    for instr in block:
        yield instr
        yield from _walk_values(instr.args.values())


def _walk_values(values) -> Iterator[IrInstr]:
    """Walk arbitrary nested structures: lists of instructions, dicts of blocks."""
    for value in values:
        if isinstance(value, IrInstr):
            yield from walk_block([value])
        elif isinstance(value, list):
            yield from _walk_values(value)
        elif isinstance(value, dict):
            yield from _walk_values(value.values())
