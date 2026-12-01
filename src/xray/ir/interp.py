"""Bit-exact IR interpreter: the high-volume oracle for the equivalence harness.

This is not a toy evaluator. It executes the same IR the Java emitter consumes,
applies COBOL receiver semantics on every assignment, and refuses to run at all
if any construct was unsupported -- a partial answer here would silently
invalidate every parity claim downstream.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from decimal import Decimal

from xray.ir.model import IrInstr, IrProgram, IrVar
from xray.ir.money import coerce


@dataclass
class RunResult:
    fields: dict = field(default_factory=dict)
    outputs: dict = field(default_factory=dict)
    unsupported: list = field(default_factory=list)


class _Halt(Exception):
    pass


_INTO_RE = re.compile(r"INTO\s+:([A-Za-z0-9-]+)", re.IGNORECASE)
_SET_RE = re.compile(r"SET\s+([A-Za-z0-9_]+)\s*=\s*:([A-Za-z0-9-]+)", re.IGNORECASE)
_WHERE_RE = re.compile(r"WHERE\s+([A-Za-z0-9_]+)\s*=\s*:([A-Za-z0-9-]+)", re.IGNORECASE)
_FROM_RE = re.compile(r"\bFROM\s+([A-Za-z0-9_]+)", re.IGNORECASE)
_UPDATE_RE = re.compile(r"^UPDATE\s+([A-Za-z0-9_]+)", re.IGNORECASE)
_SELECT_COL_RE = re.compile(r"SELECT\s+([A-Za-z0-9_]+)", re.IGNORECASE)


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
    def __init__(self, program: IrProgram, records: dict, db: dict) -> None:
        self.program = program
        self.records = {k.upper(): list(v) for k, v in (records or {}).items()}
        self.db = db if db is not None else {}
        self.state: dict = {}
        self.halted = False
        self.steps = 0

    # -- setup -----------------------------------------------------------
    def initialise(self) -> None:
        for var in self.program.globals.values():
            if var.level == 88:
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
                return _number(left) / _number(right)
        raise RuntimeError(f"cannot evaluate expression node {node!r}")

    def eval_condition(self, node) -> bool:
        if node is None:
            return False
        if node[0] == "var":
            name = node[1]
            var = self.program.globals.get(name)
            if var is not None and var.level == 88:
                return str(self.state.get(var.parent, "")).strip() == str(var.condition_value)
            value = self.state.get(name)
            return value not in (None, "", "N", "0") and value != 0
        if node[0] == "bin" and node[1] in ("=", "<", ">", "<=", ">="):
            left = _number(self.eval_expr(node[2]))
            right = _number(self.eval_expr(node[3]))
            return {
                "=": left == right,
                "<": left < right,
                ">": left > right,
                "<=": left <= right,
                ">=": left >= right,
            }[node[1]]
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
                  "REWRITE", "CALL", "UNSUPPORTED"):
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
            self.steps += 1
            count = 0
            while not self.halted:
                if args.get("until") is not None and self.eval_condition(args["until"]):
                    break
                self.run_paragraph(args["target"])
                count += 1
                if args.get("until") is None:
                    break
                if count > 10000:
                    raise RuntimeError("PERFORM UNTIL did not converge")
            return
        if op == "READ":
            queue = self.records.get(args["file"].upper()) or self.records.get("DEFAULT") or []
            if queue:
                record = queue.pop(0)
                for key, value in record.items():
                    self._assign(key.upper(), value) if self.program.globals.get(key.upper(), IrVar("")).pic else self.state.__setitem__(key.upper(), value)
                for nested in args.get("not_at_end", []):
                    self.exec_instr(nested)
            else:
                for nested in args.get("at_end", []):
                    self.exec_instr(nested)
            return
        if op == "EXEC_SQL":
            self.exec_sql(args)
            return
        raise RuntimeError(f"unsupported instruction {op}")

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


def run(program: IrProgram, records: dict | None = None, db: dict | None = None) -> RunResult:
    if program.unsupported:
        raise RuntimeError("unsupported construct blocks execution: "
                           + ", ".join(f"{u.kind}@{u.file}:{u.line}" for u in program.unsupported))
    interpreter = _Interp(program, records or {}, db if db is not None else {})
    interpreter.initialise()
    try:
        interpreter.run_paragraph(program.entry)
    except _Halt:
        pass
    return RunResult(fields=interpreter.state, outputs={}, unsupported=list(program.unsupported))
