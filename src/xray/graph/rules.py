"""Plain-English business rules extracted from the IR, with source citations."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field

from xray.ir.model import IrInstr, IrProgram, IrVar, walk_block

_OPERATOR_WORDS = {"+": "plus", "-": "minus", "*": "times", "/": "divided by"}
_INFIX = {"+": "+", "-": "-", "*": "\u00d7", "/": "\u00f7"}


@dataclass
class BusinessRule:
    id: str
    title: str
    statement: str
    citation: str
    confidence: str
    computes: list[str] = field(default_factory=list)
    target: str = ""
    expr: tuple = ()
    scale: int = 2
    rounded: bool = False


def humanize(name: str) -> str:
    words = [w.lower() for w in name.replace("_", "-").split("-") if w]
    while words and words[0].isdigit():
        words.pop(0)
    if not words:
        return name
    text = " ".join(words)
    return text[0].upper() + text[1:]


def _variables(node, found: list[str]) -> None:
    if not node:
        return
    if node[0] == "var":
        if node[1] not in found:
            found.append(node[1])
    elif node[0] == "neg":
        _variables(node[1], found)
    elif node[0] == "bin":
        _variables(node[2], found)
        _variables(node[3], found)


def _infix(node) -> str:
    if node[0] == "num":
        return str(node[1])
    if node[0] == "str":
        return f"'{node[1]}'"
    if node[0] == "var":
        return node[1]
    if node[0] == "neg":
        return f"-{_infix(node[1])}"
    if node[0] == "bin":
        return f"{_infix(node[2])} {_INFIX.get(node[1], node[1])} {_infix(node[3])}"
    return "?"


def _find_paragraph(program: IrProgram, instruction: IrInstr) -> str:
    for name, block in program.paragraphs.items():
        if any(i is instruction for i in block):
            return name
    return program.entry


def extract_rules(program: IrProgram) -> list[BusinessRule]:
    rules: list[BusinessRule] = []
    for paragraph_name, block in program.paragraphs.items():
        # COMPUTE inside IF/EVALUATE/READ is still a money rule; a shallow walk
        # silently drops exactly the conditional calculations a reviewer needs.
        for instruction in walk_block(block):
            if instruction.op not in ("COMPUTE", "ARITH"):
                continue
            target = instruction.args.get("target")
            expr = instruction.args.get("expr")
            if not target or not expr:
                continue
            var = program.globals.get(target)
            scale = var.pic.scale if var and var.pic else 2
            rounded = bool(instruction.args.get("rounded"))
            variables: list[str] = []
            _variables(expr, variables)
            variables = [v for v in variables if v != target]
            qualifier = "rounded to" if rounded else "truncated to"
            digest = hashlib.sha1(
                f"{program.name}|{paragraph_name}|{instruction.line}|{target}".encode()
            ).hexdigest()[:12]
            rules.append(
                BusinessRule(
                    id=digest,
                    title=f"{humanize(paragraph_name)} \u2014 {humanize(target)}",
                    statement=(
                        f"{target} = {_infix(expr)}, {qualifier} "
                        f"{scale} decimal place{'s' if scale != 1 else ''}."
                    ),
                    citation=f"{program.file}:{instruction.line}",
                    confidence="high",
                    computes=variables,
                    target=target,
                    expr=expr,
                    scale=scale,
                    rounded=rounded,
                )
            )
    return rules
