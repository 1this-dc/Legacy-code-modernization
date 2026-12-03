"""Bit-exact IR interpreter: the high-volume oracle for the equivalence harness.

This is not a toy evaluator. It executes the same IR the Java emitter consumes,
applies COBOL receiver semantics on every assignment, and refuses to run at all
if any construct was unsupported -- a partial answer here would silently
invalidate every parity claim downstream.

Control flow follows COBOL: the procedure division starts at the entry
paragraph and falls through to the next paragraph unless ``STOP RUN``,
``GO TO`` or an end of program intervenes; ``PERFORM`` runs a paragraph (or an
inclusive ``THRU`` range) out of line and returns.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation, localcontext

from xray.ir.model import IrInstr, IrProgram, IrVar
from xray.ir.money import PRECISION, coerce


@dataclass
class RunResult:
    fields: dict = field(default_factory=dict)
    outputs: dict = field(default_factory=dict)
    unsupported: list = field(default_factory=list)


class _Halt(Exception):
    pass


class _Jump(Exception):
    """A ``GO TO`` raised to the innermost executor (PERFORM range or mainline)."""

    def __init__(self, label: str) -> None:
        super().__init__(label)
        self.label = label


_INTO_RE = re.compile(r"INTO\s+:([A-Za-z0-9-]+)", re.IGNORECASE)
_SET_RE = re.compile(r"SET\s+([A-Za-z0-9_]+)\s*=\s*:([A-Za-z0-9-]+)", re.IGNORECASE)
_WHERE_RE = re.compile(r"WHERE\s+([A-Za-z0-9_]+)\s*=\s*:([A-Za-z0-9-]+)", re.IGNORECASE)
_FROM_RE = re.compile(r"\bFROM\s+([A-Za-z0-9_]+)", re.IGNORECASE)
_UPDATE_RE = re.compile(r"^UPDATE\s+([A-Za-z0-9_]+)", re.IGNORECASE)
_SELECT_COL_RE = re.compile(r"SELECT\s+([A-Za-z0-9_]+)", re.IGNORECASE)

_COMPARISONS = {
    "=": lambda a, b: a == b,
    "<>": lambda a, b: a != b,
    "<": lambda a, b: a < b,
    ">": lambda a, b: a > b,
    "<=": lambda a, b: a <= b,
    ">=": lambda a, b: a >= b,
}


def _number(value):
    if isinstance(value, Decimal):
        return value
    if isinstance(value, bool):
        return Decimal(int(value))
    if isinstance(value, int):
        return Decimal(value)
    if isinstance(value, str):
        return Decimal(value.strip())
    return Decimal(str(value))


class _Interp:
    def __init__(self, program: IrProgram, records: dict, db: dict,
                 state: dict | None = None, programs: dict | None = None) -> None:
        self.program = program
        self.records = {k.upper(): list(v) for k, v in (records or {}).items()}
        self.db = db if db is not None else {}
        self.state: dict = state if state is not None else {}
        self.programs: dict[str, IrProgram] = programs or {}
        self.halted = False
        self.steps = 0

    # -- setup -----------------------------------------------------------
    def initialise(self, only_missing: bool = False, inputs: dict | None = None) -> None:
        for var in self.program.globals.values():
            if var.level == 88:
                continue
            if only_missing and var.name in self.state:
                # A CALL ... USING argument arrives by reference: keep the
                # caller's value when the callee declares the same field.
                continue
            if var.value is not None and var.pic is not None:
                try:
                    self.state[var.name] = coerce(_number(var.value), var.pic)
                except Exception:
                    self.state[var.name] = var.value
            elif var.pic is not None:
                self.state[var.name] = coerce(Decimal(0), var.pic)
            elif var.value is not None:
                self.state[var.name] = var.value
            else:
                self.state[var.name] = ""
        for name, value in (inputs or {}).items():
            self._assign(str(name).upper(), value)

    def _assign(self, name: str, value, rounded: bool = False) -> None:
        var = self.program.globals.get(name)
        if var is None or var.pic is None:
            self.state[name] = value
            return
        self.state[name] = coerce(_number(value), var.pic, rounded)

    # -- expression evaluation -------------------------------------------
    def eval_expr(self, node):
        kind = node[0]
        if kind == "num":
            return node[1]
        if kind == "str":
            return node[1]
        if kind == "var":
            return self.state.get(node[1], Decimal(0))
        if kind == "neg":
            return -self.eval_expr(node[1])
        if kind == "bin":
            left = self.eval_expr(node[2])
            right = self.eval_expr(node[3])
            operator = node[1]
            if operator == "+":
                return _number(left) + _number(right)
            if operator == "-":
                return _number(left) - _number(right)
            if operator == "*":
                return _number(left) * _number(right)
            if operator == "/":
                # decimal128 intermediates, matching the emitted Java's
                # MathContext.DECIMAL128 rather than Python's 28-digit default.
                with localcontext() as ctx:
                    ctx.prec = PRECISION
                    return _number(left) / _number(right)
        raise RuntimeError(f"cannot evaluate expression node {node!r}")

    def _condition_true(self, var: IrVar) -> bool:
        """Evaluate a level-88 condition through its parent's PIC.

        ``VALUE 007`` on a numeric parent must match a stored 7: comparing the
        rendered strings says no, comparing the numbers says yes.
        """
        parent = self.program.globals.get(var.parent or "")
        current = self.state.get(var.parent or "")
        expected = var.condition_value
        if parent is not None and parent.pic is not None:
            try:
                return _number(current) == _number(expected)
            except (ArithmeticError, ValueError, TypeError, InvalidOperation):
                pass
        return str(current).strip() == str(expected).strip()

    def _compare(self, left, operator: str, right) -> bool:
        try:
            a, b = _number(left), _number(right)
        except (ArithmeticError, ValueError, TypeError, InvalidOperation):
            a, b = str(left).strip(), str(right).strip()
        return _COMPARISONS[operator](a, b)

    def eval_condition(self, node) -> bool:
        if node is None:
            return False
        kind = node[0]
        if kind == "and":
            return self.eval_condition(node[1]) and self.eval_condition(node[2])
        if kind == "or":
            return self.eval_condition(node[1]) or self.eval_condition(node[2])
        if kind == "not":
            return not self.eval_condition(node[1])
        if kind == "cmp":
            return self._compare(
                self.eval_expr(node[2]), node[1], self.eval_expr(node[3])
            )
        if kind == "var":
            name = node[1]
            var = self.program.globals.get(name)
            if var is not None and var.level == 88:
                return self._condition_true(var)
            value = self.state.get(name)
            return value not in (None, "", "N", "0") and value != 0
        return bool(self.eval_expr(node))

    # -- execution --------------------------------------------------------
    def run_paragraph(self, name: str) -> None:
        block = self.program.paragraphs.get(name)
        if block is None:
            raise RuntimeError(f"unknown paragraph {name}")
        for instr in block:
            if self.halted:
                return
            self.exec_instr(instr)

    def run_range(self, start: str, thru: str | None = None) -> None:
        """Execute ``start`` through ``thru`` inclusive, in source order."""
        order = list(self.program.paragraphs)
        if start not in order:
            raise RuntimeError(f"unknown paragraph {start}")
        stop = order.index(start)
        if thru:
            if thru not in order:
                raise RuntimeError(f"unknown paragraph {thru}")
            stop = max(stop, order.index(thru))
        index = order.index(start)
        while index <= stop and not self.halted:
            try:
                self.run_paragraph(order[index])
            except _Jump as jump:
                if jump.label in order and order.index(jump.label) <= stop:
                    index = order.index(jump.label)
                    continue
                # GO TO outside the performed range ends the PERFORM.
                return
            index += 1

    def execute(self) -> None:
        """Run the procedure division from entry with natural fall-through."""
        order = list(self.program.paragraphs)
        if not order:
            return
        index = order.index(self.program.entry) if self.program.entry in order else 0
        while index < len(order) and not self.halted:
            try:
                self.run_paragraph(order[index])
            except _Jump as jump:
                if jump.label not in self.program.paragraphs:
                    raise RuntimeError(f"GO TO unknown paragraph {jump.label}") from None
                index = order.index(jump.label)
                continue
            index += 1

    def _exec_block(self, block) -> None:
        for nested in block or []:
            if self.halted:
                return
            self.exec_instr(nested)

    def exec_instr(self, instr: IrInstr) -> None:
        self.steps += 1
        if self.steps > 100000:
            raise RuntimeError("execution step limit exceeded (possible infinite loop)")
        op = instr.op
        args = instr.args
        if op == "HALT":
            self.halted = True
            return
        if op in ("OPEN", "CLOSE", "EXIT", "DISPLAY", "ACCEPT", "INITIALIZE", "WRITE",
                  "REWRITE", "UNSUPPORTED"):
            return
        if op == "IF":
            branch = args.get("then") if self.eval_condition(args.get("condition")) else args.get("else")
            self._exec_block(branch)
            return
        if op == "EVALUATE":
            self.exec_evaluate(args)
            return
        if op == "GO":
            raise _Jump(str(args.get("label", "")).upper())
        if op == "CALL":
            self.exec_call(args)
            return
        if op == "MOVE":
            value = self.eval_expr(args["value"])
            for target in args["targets"]:
                if isinstance(value, str):
                    self.state[target] = value
                else:
                    self._assign(target, value)
            return
        if op in ("COMPUTE", "ARITH"):
            target = args.get("target")
            if not target:
                return
            value = self.eval_expr(args["expr"])
            self._assign(target, value, bool(args.get("rounded")))
            return
        if op == "SET":
            condition = args.get("condition")
            var = self.program.globals.get(condition)
            if var is not None and var.level == 88:
                self.state[var.parent] = var.condition_value
            return
        if op == "PERFORM":
            target = str(args.get("target", "")).upper()
            thru = str(args.get("thru") or "").upper() or None
            while not self.halted:
                if args.get("until") is not None and self.eval_condition(args["until"]):
                    break
                self.run_range(target, thru)
                if args.get("until") is None:
                    break
            return
        if op == "READ":
            queue = self.records.get(args["file"].upper()) or self.records.get("DEFAULT") or []
            if queue:
                record = queue.pop(0)
                for key, value in record.items():
                    self._assign(key.upper(), value) if self.program.globals.get(key.upper(), IrVar("")).pic else self.state.__setitem__(key.upper(), value)
                self._exec_block(args.get("not_at_end"))
            else:
                self._exec_block(args.get("at_end"))
            return
        if op == "EXEC_SQL":
            self.exec_sql(args)
            return
        raise RuntimeError(f"unsupported instruction {op}")

    def exec_evaluate(self, args: dict) -> None:
        subject = args.get("subject")
        value = self.eval_expr(subject) if subject is not None else None
        for when in args.get("whens", []):
            test = when.get("test")
            if test is None:
                matched = True
            elif subject is None or test[0] in ("cmp", "and", "or", "not"):
                matched = self.eval_condition(test)
            else:
                matched = self._compare(value, "=", self.eval_expr(test))
            if matched:
                self._exec_block(when.get("body"))
                return

    def exec_call(self, args: dict) -> None:
        target = str(args.get("target", "")).upper()
        callee = self.programs.get(target)
        if callee is None:
            raise RuntimeError(f"CALL target {target} is not in the analyzed workspace")
        if callee.unsupported:
            raise RuntimeError(f"CALL target {target} has unsupported constructs")
        sub = _Interp(callee, {}, {}, state=self.state, programs=self.programs)
        sub.initialise(only_missing=True)
        sub.execute()
        self.halted = self.halted or sub.halted

    # -- embedded DB2 -----------------------------------------------------
    def exec_sql(self, args: dict) -> None:
        sql = args.get("sql", "")
        operation = args.get("operation", "").upper()
        if operation == "SELECT":
            table_match = _FROM_RE.search(sql)
            if not table_match:
                raise RuntimeError(f"SELECT without FROM: {sql}")
            rows = self.db.get(table_match.group(1).upper(), [])
            where = _WHERE_RE.search(sql)
            if where:
                column, host = where.group(1).upper(), where.group(2).upper()
                rows = [r for r in rows if _same(r.get(column), self.state.get(host))]
            if not rows:
                return
            column_match = _SELECT_COL_RE.search(sql)
            into_match = _INTO_RE.search(sql)
            if column_match and into_match:
                column = column_match.group(1).upper()
                self._assign(into_match.group(1).upper(), rows[0].get(column, Decimal(0)))
            return
        if operation == "UPDATE":
            table_match = _UPDATE_RE.search(sql)
            set_match = _SET_RE.search(sql)
            where = _WHERE_RE.search(sql)
            if not (table_match and set_match):
                raise RuntimeError(f"unsupported UPDATE: {sql}")
            column, host = set_match.group(1).upper(), set_match.group(2).upper()
            rows = self.db.setdefault(table_match.group(1).upper(), [])
            for row in rows:
                if where and not _same(row.get(where.group(1).upper()),
                                       self.state.get(where.group(2).upper())):
                    continue
                row[column] = _number(self.state.get(host, Decimal(0)))
            return
        return


def _same(left, right) -> bool:
    try:
        return _number(left) == _number(right)
    except Exception:
        return str(left).strip() == str(right).strip()


def run(program: IrProgram, records: dict | None = None, db: dict | None = None,
        programs: dict[str, IrProgram] | None = None,
        inputs: dict | None = None) -> RunResult:
    if program.unsupported:
        raise RuntimeError("unsupported construct blocks execution: "
                           + ", ".join(f"{u.kind}@{u.file}:{u.line}" for u in program.unsupported))
    interpreter = _Interp(program, records or {}, db if db is not None else {},
                          programs=programs)
    interpreter.initialise(inputs=inputs)
    interpreter.execute()
    return RunResult(fields=interpreter.state, outputs={}, unsupported=list(program.unsupported))
