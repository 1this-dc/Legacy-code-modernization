"""AST metrics: complexity, dead paragraphs and DB2 dependencies.

The score is a labelled *risk* index, not a cyclomatic-complexity claim dressed
up as an industry standard. Its formula is printed in every response so a
reviewer can recompute it from the per-paragraph numbers.
"""

from __future__ import annotations

from xray.cobol.ast_nodes import Program
from xray.ir.model import IrBlock, IrInstr, IrProgram
from xray.mcp.models import (
    Complexity,
    Db2Dependencies,
    Db2Table,
    DeadCode,
    ParagraphMetric,
)

METHOD = (
    "risk = 100 x (40% cyclomatic density + 30% worst paragraph + 20% dead code "
    "+ 10% unsupported constructs); A<20, B<40, C<60, D<80, F>=80. "
    "Cyclomatic = 1 + PERFORM UNTIL + READ AT END + IF + EVALUATE + GO TO per paragraph."
)


def _walk_value(value, depth: int):
    if isinstance(value, IrInstr):
        yield from _walk([value], depth)
    elif isinstance(value, list):
        for item in value:
            yield from _walk_value(item, depth)
    elif isinstance(value, dict):
        for item in value.values():
            yield from _walk_value(item, depth)


def _walk(block: IrBlock, depth: int = 0):
    for instruction in block:
        yield instruction, depth
        for value in instruction.args.values():
            # EVALUATE stores its branches as a list of dicts, not a flat list
            # of instructions; recurse through both shapes.
            yield from _walk_value(value, depth + 1)


def _is_decision(instruction: IrInstr) -> bool:
    if instruction.op == "PERFORM" and instruction.args.get("until") is not None:
        return True
    if instruction.op == "READ" and "at_end" in instruction.args:
        return True
    return instruction.op in {"IF", "EVALUATE", "GO"}


def reachable_paragraphs(program: IrProgram) -> set[str]:
    """Reachability with fall-through, PERFORM/THRU and GO TO.

    A COBOL mainline falls through paragraph after paragraph until STOP RUN or
    a GO TO. Counting only PERFORM targets overstates dead code, and ignoring
    THRU ranges understates it; both are mapped here the same way as the graph.
    """
    order = list(program.paragraphs)
    if not order:
        return set()
    seen: set[str] = set()
    start = order.index(program.entry) if program.entry in order else 0
    for name in order[start:]:
        seen.add(name)
        if any(
            instruction.op in {"HALT", "GO"}
            for instruction, _ in _walk(program.paragraphs.get(name, []))
        ):
            break

    pending = list(seen)
    while pending:
        name = pending.pop()
        for instruction, _ in _walk(program.paragraphs.get(name, [])):
            targets: list[str] = []
            if instruction.op == "PERFORM":
                target = str(instruction.args.get("target") or "").upper()
                thru = str(instruction.args.get("thru") or "").upper()
                if target:
                    targets.append(target)
                if target in order and thru in order:
                    low, high = sorted((order.index(target), order.index(thru)))
                    targets.extend(order[low : high + 1])
            elif instruction.op == "GO":
                targets.append(str(instruction.args.get("label") or "").upper())
            for target in targets:
                if target in program.paragraphs and target not in seen:
                    seen.add(target)
                    pending.append(target)
    return seen


def _grade(score: float) -> str:
    if score < 20:
        return "A"
    if score < 40:
        return "B"
    if score < 60:
        return "C"
    if score < 80:
        return "D"
    return "F"


def analyse(ast: Program, program: IrProgram, unsupported: int = 0) -> tuple[Complexity, DeadCode]:
    lines = {paragraph.name: paragraph.line for paragraph in ast.paragraphs}
    reachable = reachable_paragraphs(program)
    metrics: list[ParagraphMetric] = []

    for name, block in program.paragraphs.items():
        walked = list(_walk(block))
        decisions = [item for item in walked if _is_decision(item[0])]
        metrics.append(
            ParagraphMetric(
                name=name,
                line=lines.get(name, 0),
                statements=len(walked),
                cyclomatic=1 + len(decisions),
                cognitive=sum(1 + depth for _, depth in decisions),
                max_nesting=max((depth for _, depth in walked), default=0),
            )
        )

    total_statements = sum(metric.statements for metric in metrics)
    dead_names = [metric.name for metric in metrics if metric.name not in reachable]
    dead_statements = sum(metric.statements for metric in metrics if metric.name in dead_names)
    cyclomatic_total = sum(metric.cyclomatic for metric in metrics)
    max_paragraph = max((metric.cyclomatic for metric in metrics), default=1)

    dead_percent = round(100.0 * dead_statements / total_statements, 2) if total_statements else 0.0
    paragraph_percent = (
        round(100.0 * len(dead_names) / len(metrics), 2) if metrics else 0.0
    )

    density = min(1.0, cyclomatic_total / (3 * max(1, total_statements)))
    worst = min(1.0, max_paragraph / 15)
    unsupported_ratio = min(1.0, unsupported / 5)
    score = round(
        100.0
        * (
            0.40 * density
            + 0.30 * worst
            + 0.20 * (dead_percent / 100.0)
            + 0.10 * unsupported_ratio
        ),
        1,
    )

    complexity = Complexity(
        risk_score=score,
        grade=_grade(score),
        method=METHOD,
        statements=total_statements,
        paragraphs=len(metrics),
        cyclomatic_total=cyclomatic_total,
        max_paragraph_cyclomatic=max_paragraph,
        cognitive_total=sum(metric.cognitive for metric in metrics),
        max_nesting_depth=max((metric.max_nesting for metric in metrics), default=0),
        per_paragraph=metrics,
    )
    dead = DeadCode(
        percent=dead_percent,
        paragraph_percent=paragraph_percent,
        statements=total_statements,
        dead_statements=dead_statements,
        paragraphs=dead_names,
    )
    return complexity, dead


def db2_dependencies(program: IrProgram) -> Db2Dependencies:
    grouped: dict[str, dict] = {}
    unresolved: list[int] = []
    count = 0
    for instruction in program.instructions():
        if instruction.op != "EXEC_SQL":
            continue
        count += 1
        table = instruction.args.get("table")
        if not table:
            unresolved.append(instruction.line)
            continue
        name = str(table).upper()
        entry = grouped.setdefault(
            name, {"operations": [], "read": False, "write": False, "lines": []}
        )
        operation = str(instruction.args.get("operation") or "UNKNOWN").upper()
        if operation not in entry["operations"]:
            entry["operations"].append(operation)
        if operation == "SELECT":
            entry["read"] = True
        if operation in {"INSERT", "UPDATE", "DELETE", "MERGE"}:
            entry["write"] = True
        if instruction.line not in entry["lines"]:
            entry["lines"].append(instruction.line)

    tables = [
        Db2Table(
            name=name,
            operations=entry["operations"],
            read=entry["read"],
            write=entry["write"],
            lines=sorted(entry["lines"]),
        )
        for name, entry in sorted(grouped.items())
    ]
    return Db2Dependencies(
        tables=tables, statement_count=count, unresolved_lines=sorted(unresolved)
    )
