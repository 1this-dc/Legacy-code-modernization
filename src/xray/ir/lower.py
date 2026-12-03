"""AST -> IR lowering. One instruction per statement, order preserved."""

from __future__ import annotations

from xray.cobol.ast_nodes import Program, Stmt
from xray.data.pic import parse_pic
from xray.ir.model import IrBlock, IrInstr, IrProgram, IrVar


def _lower_block(stmts: list[Stmt]) -> IrBlock:
    block: IrBlock = []
    for stmt in stmts:
        args = dict(stmt.data)
        if stmt.kind == "COMPUTE":
            args["rounded"] = stmt.rounded
        if stmt.kind == "READ":
            args["at_end"] = _lower_block(stmt.data.get("at_end", []))
            args["not_at_end"] = _lower_block(stmt.data.get("not_at_end", []))
        if stmt.kind == "IF":
            args["then"] = _lower_block(stmt.data.get("then", []))
            args["else"] = _lower_block(stmt.data.get("else", []))
        if stmt.kind == "EVALUATE":
            args["whens"] = [
                {
                    "test": when.get("test"),
                    "body": _lower_block(when.get("body", [])),
                }
                for when in stmt.data.get("whens", [])
            ]
        if stmt.kind == "ARITH" and stmt.data.get("target"):
            args["rounded"] = stmt.rounded
        block.append(IrInstr(stmt.kind, stmt.line, args))
    return block


def lower_program(program: Program) -> IrProgram:
    globals_: dict[str, IrVar] = {}
    for item in program.data_items:
        pic = None
        if item.pic:
            try:
                pic = parse_pic(item.pic, item.usage)
            except ValueError:
                pic = None
        globals_[item.name] = IrVar(
            name=item.name,
            pic=pic,
            level=item.level,
            value=item.value,
            parent=item.parent,
            condition_value=(item.value if item.level == 88 else None),
        )

    paragraphs = {p.name: _lower_block(p.stmts) for p in program.paragraphs}
    entry = program.paragraphs[0].name if program.paragraphs else ""
    return IrProgram(
        name=program.name,
        globals=globals_,
        paragraphs=paragraphs,
        entry=entry,
        file=program.file,
        unsupported=list(program.coverage.unsupported),
    )
