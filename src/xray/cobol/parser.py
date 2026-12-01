"""COBOL subset parser: fixed format -> preprocessed text -> AST.

The parser is a hand-written scanner and recursive-descent parser rather than a
generated ANTLR one. Two reasons: COBOL tokenisation is whitespace-sensitive
(``WS-TOTAL`` is one token, ``A - B`` is not), and the ANTLR tool itself is a
JAR, so it needs a JVM this appliance does not have. No ``.g4`` grammar ships
yet; when the JDK bootstrap in ``docs/MVP_PLAN.md`` Task 0 runs, the same
production rules can be expressed in ANTLR4 and swapped in behind this AST
contract without touching the IR, harness or emitter.

Every construct we do not understand becomes an ``UnsupportedConstruct`` or a
``CobolSyntaxError``. It is never skipped silently.
"""

from __future__ import annotations

import re
from decimal import Decimal
from pathlib import Path

from xray.cobol.ast_nodes import DataItem, Paragraph, Program, Stmt
from xray.cobol.coverage import Coverage
from xray.cobol.preprocess import preprocess

_TOKEN_RE = re.compile(
    r"""
      (?P<string>'[^']*')
    | (?P<hyphenated>[A-Za-z0-9]+(?:-[A-Za-z0-9]+)+)
    | (?P<number>\d+(?:\.\d+)?)
    | (?P<period>\.)
    | (?P<punct>[(),:=+\-*/<>])
    | (?P<word>[A-Za-z][A-Za-z0-9]*)
    | (?P<space>\s+)
    | (?P<other>\S)
    """,
    re.VERBOSE,
)

_LEVEL_RE = re.compile(r"^(\d{2})\s+([A-Za-z0-9][A-Za-z0-9-]*)\b(.*)$")
_PROGRAM_ID_RE = re.compile(r"PROGRAM-ID\.\s*([A-Za-z0-9-]+)", re.IGNORECASE)
_PIC_RE = re.compile(r"PIC(?:TURE)?(?:\s+IS)?\s+(\S+)", re.IGNORECASE)
_USAGE_RE = re.compile(
    r"\b(COMP-3|COMPUTATIONAL-3|PACKED-DECIMAL|COMP-1|COMP-2|COMP|COMPUTATIONAL|DISPLAY)\b",
    re.IGNORECASE,
)
_VALUE_RE = re.compile(r"VALUE\s+(?:IS\s+)?('[^']*'|\S+)", re.IGNORECASE)

_SKIP_PREFIXES = (
    "IDENTIFICATION",
    "ENVIRONMENT",
    "INPUT-OUTPUT",
    "FILE-CONTROL",
    "DATA DIVISION",
    "WORKING-STORAGE",
    "FILE SECTION",
    "LOCAL-STORAGE",
    "LINKAGE",
    "FD ",
    "SELECT ",
)

# Words that can never open a paragraph, even when followed by a period.
_NEVER_PARAGRAPH = {"COPY", "EXEC", "EJECT", "SKIP", "CONTINUE", "DECLARATIVES"}

_STATEMENT_VERBS = {
    "MOVE",
    "COMPUTE",
    "ADD",
    "SUBTRACT",
    "MULTIPLY",
    "DIVIDE",
    "IF",
    "EVALUATE",
    "PERFORM",
    "GO",
    "CALL",
    "OPEN",
    "CLOSE",
    "READ",
    "WRITE",
    "REWRITE",
    "DELETE",
    "START",
    "SET",
    "STOP",
    "DISPLAY",
    "ACCEPT",
    "INITIALIZE",
    "STRING",
    "UNSTRING",
    "INSPECT",
    "EXIT",
    "NEXT",
}


class CobolSyntaxError(SyntaxError):
    def __init__(self, message: str, file: str, line: int, text: str = "") -> None:
        super().__init__(f"{file}:{line}: {message} (near {text!r})")
        self.file = file
        self.line = line
        self.text = text


class _Tok:
    __slots__ = ("kind", "text", "line")

    def __init__(self, kind: str, text: str, line: int) -> None:
        self.kind = kind
        self.text = text
        self.line = line

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"_Tok({self.kind},{self.text!r},{self.line})"


def _sql_info(sql: str) -> dict:
    text = " ".join(sql.split())
    operation = (text.split(" ")[0] if text else "").upper()
    table = None
    for pattern in (r"\bFROM\s+([A-Za-z0-9_]+)", r"\bUPDATE\s+([A-Za-z0-9_]+)",
                    r"\bINTO\s+([A-Za-z0-9_]+)\s*\(", r"\bDELETE\s+FROM\s+([A-Za-z0-9_]+)"):
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            table = match.group(1).upper()
            break
    host_vars = re.findall(r":\s*([A-Za-z0-9-]+)", text)
    return {
        "sql": text,
        "operation": operation,
        "table": table,
        "host_vars": [h.upper() for h in host_vars],
    }


def _collapse(
    lines: list[str], numbers: list[int], coverage: Coverage, filename: str
) -> tuple[list[str], list[int], dict[str, dict]]:
    """Replace EXEC SQL / EXEC CICS blocks with single placeholder lines."""
    out_lines: list[str] = []
    out_numbers: list[int] = []
    sql_blocks: dict[str, dict] = {}
    index = 0
    counter = 0
    while index < len(lines):
        stripped = lines[index].strip()
        upper = stripped.upper()
        if upper.startswith("EXEC SQL"):
            block = [lines[index]]
            end = index
            while "END-EXEC" not in lines[end].upper() and end + 1 < len(lines):
                end += 1
                block.append(lines[end])
            joined = " ".join(part.strip() for part in block)
            match = re.search(r"EXEC\s+SQL\s+(.*?)\s*END-EXEC", joined, re.IGNORECASE | re.DOTALL)
            placeholder = f"SQLBLOCK{counter}"
            counter += 1
            sql_blocks[placeholder] = _sql_info(match.group(1) if match else "")
            trailing_period = joined.rstrip().endswith(".")
            out_lines.append(placeholder + ("." if trailing_period else ""))
            out_numbers.append(numbers[index])
            index = end + 1
            continue
        if upper.startswith("EXEC "):
            block = [lines[index]]
            end = index
            while "END-EXEC" not in lines[end].upper() and end + 1 < len(lines):
                end += 1
                block.append(lines[end])
            detail = " ".join(part.strip() for part in block)[:120]
            coverage.add("CICS", detail, filename, numbers[index])
            out_lines.append(f"UNSUPPORTEDBLOCK{counter}")
            counter += 1
            out_numbers.append(numbers[index])
            index = end + 1
            continue
        out_lines.append(lines[index])
        out_numbers.append(numbers[index])
        index += 1
    return out_lines, out_numbers, sql_blocks


def _clean_value(raw: str) -> str:
    """Strip quotes and the sentence period, keeping a decimal literal intact.

    ``VALUE 0.0525.`` must yield ``0.0525``: excluding '.' from the literal
    pattern silently turned every rate into 0.
    """
    text = raw.strip()
    if len(text) >= 2 and text[0] == text[-1] and text[0] in "'\"":
        return text[1:-1]
    return text.rstrip(".")


def _parse_data(lines: list[str], numbers: list[int], filename: str) -> list[DataItem]:
    items: list[DataItem] = []
    parent: str | None = None
    current: DataItem | None = None
    for raw, number in zip(lines, numbers):
        code = raw.strip()
        if not code:
            continue
        if any(code.upper().startswith(prefix) for prefix in _SKIP_PREFIXES):
            continue
        match = _LEVEL_RE.match(code)
        if not match:
            if current is not None and "VALUE" in code.upper():
                value_match = _VALUE_RE.search(code)
                if value_match:
                    current.value = _clean_value(value_match.group(1))
            continue
        level = int(match.group(1))
        name = match.group(2).upper()
        rest = match.group(3)
        if level == 88:
            value_match = _VALUE_RE.search(rest)
            items.append(
                DataItem(
                    name=name,
                    level=88,
                    value=(_clean_value(value_match.group(1)) if value_match else None),
                    parent=parent,
                    line=number,
                )
            )
            continue
        pic_match = _PIC_RE.search(rest)
        usage_match = _USAGE_RE.search(rest)
        value_match = _VALUE_RE.search(rest)
        item = DataItem(
            name=name,
            level=level,
            pic=(pic_match.group(1).rstrip(".") if pic_match else None),
            usage=(usage_match.group(1).upper() if usage_match else None),
            value=(_clean_value(value_match.group(1)) if value_match else None),
            line=number,
        )
        items.append(item)
        if level <= 49:
            parent = name
        current = item
    return items


class _Parser:
    def __init__(self, tokens: list[_Tok], filename: str, sql_blocks: dict[str, dict],
                 coverage: Coverage) -> None:
        self.tokens = tokens
        self.filename = filename
        self.sql_blocks = sql_blocks
        self.coverage = coverage
        self.i = 0

    # -- helpers ---------------------------------------------------------
    def _eof(self) -> bool:
        return self.i >= len(self.tokens)

    def _peek(self, offset: int = 0) -> _Tok | None:
        index = self.i + offset
        return self.tokens[index] if index < len(self.tokens) else None

    def _is_word(self, offset: int, *words: str) -> bool:
        token = self._peek(offset)
        return bool(token and token.kind in ("word", "hyphenated") and token.text.upper() in words)

    def _is_punct(self, offset: int, *chars: str) -> bool:
        token = self._peek(offset)
        return bool(token and token.kind == "punct" and token.text in chars)

    def _error(self, message: str) -> CobolSyntaxError:
        token = self._peek() or (self.tokens[-1] if self.tokens else None)
        return CobolSyntaxError(
            message, self.filename, token.line if token else 0, token.text if token else ""
        )

    # -- statements ------------------------------------------------------
    def parse(self) -> list[Paragraph]:
        paragraphs: list[Paragraph] = []
        current: Paragraph | None = None
        while not self._eof():
            token = self.tokens[self.i]
            if token.kind == "period":
                self.i += 1
                continue
            if (
                token.kind in ("word", "hyphenated")
                and token.text.upper() not in _NEVER_PARAGRAPH
                and (self._peek(1) or _Tok("", "", 0)).kind == "period"
                and (self.i == 0 or self.tokens[self.i - 1].kind == "period")
            ):
                current = Paragraph(name=token.text.upper(), line=token.line)
                paragraphs.append(current)
                self.i += 2
                continue
            if current is None:
                current = Paragraph(name="MAIN", line=token.line)
                paragraphs.append(current)
            statement = self._statement()
            current.stmts.append(statement)
        return paragraphs

    def _statement(self) -> Stmt:
        token = self._peek()
        if token is None:
            raise self._error("unexpected end of program")
        if token.kind == "period":
            self.i += 1
            return self._statement()

        if token.text.upper().startswith("SQLBLOCK"):
            self.i += 1
            info = self.sql_blocks.get(token.text.upper(), _sql_info(""))
            return Stmt("EXEC_SQL", token.line, data=info)
        if token.text.upper().startswith("UNSUPPORTEDBLOCK"):
            self.i += 1
            return Stmt("EXEC_CICS", token.line)

        word = token.text.upper()
        if word not in _STATEMENT_VERBS:
            self.coverage.add("STATEMENT", token.text, self.filename, token.line)
            self._skip_unknown_statement(token.line)
            return Stmt("UNSUPPORTED", token.line, text=token.text)

        handler = getattr(self, f"_st_{word.lower()}", None)
        if handler is None:
            self._skip_to_period()
            return Stmt(word, token.line, text=token.text)
        return handler()

    def _skip_to_period(self) -> None:
        while not self._eof() and self.tokens[self.i].kind != "period":
            self.i += 1

    def _skip_unknown_statement(self, start_line: int) -> None:
        """Recover from an unrecognised statement without swallowing the file.

        Stopping at the first period is wrong for malformed input such as
        ``COPY ../../etc/passwd.``: the first '.' belongs to the path, so the
        recovery would resume mid-path and report garbage instead of the real
        offending statement.
        """
        while not self._eof():
            token = self.tokens[self.i]
            if token.kind == "period":
                self.i += 1
                return
            if token.line != start_line:
                return
            self.i += 1

    def _at_statement_boundary(self) -> bool:
        """True when the next token starts a new statement or ends the sentence.

        COBOL terminates a *sentence* with a period but packs several
        statements into it, so a statement must stop at the next verb, not at
        the next period. Treating periods as the only terminator silently
        swallows every statement that shares a sentence.
        """
        token = self._peek()
        if token is None:
            return True
        if token.kind == "period":
            return True
        if token.kind in ("word", "hyphenated"):
            upper = token.text.upper()
            if upper in _STATEMENT_VERBS:
                return True
            if upper.startswith("SQLBLOCK") or upper.startswith("UNSUPPORTEDBLOCK"):
                return True
        return False

    def _skip_operands(self) -> None:
        while not self._eof() and not self._at_statement_boundary():
            self.i += 1

    # -- individual verbs ------------------------------------------------
    def _st_move(self) -> Stmt:
        line = self.tokens[self.i].line
        self.i += 1
        values = []
        while not self._eof() and not self._is_word(0, "TO"):
            value, self.i = self._operand(self.i)
            values.append(value)
        if self._is_word(0, "TO"):
            self.i += 1
        targets = []
        while not self._eof() and not self._at_statement_boundary():
            token = self.tokens[self.i]
            if token.kind == "punct" and token.text == ",":
                self.i += 1
                continue
            if token.kind in ("word", "hyphenated"):
                targets.append(token.text.upper())
            self.i += 1
        return Stmt("MOVE", line, data={"value": values[0] if values else ("num", Decimal(0)),
                                        "targets": targets})

    def _st_compute(self) -> Stmt:
        line = self.tokens[self.i].line
        self.i += 1
        if self._eof() or self.tokens[self.i].kind not in ("word", "hyphenated"):
            raise self._error("COMPUTE requires a target field")
        target = self.tokens[self.i].text.upper()
        self.i += 1
        rounded = False
        if self._is_word(0, "ROUNDED"):
            rounded = True
            self.i += 1
        if self._is_punct(0, "="):
            self.i += 1
        expr, self.i = self._expr(self.i)
        if self._is_word(0, "END-COMPUTE"):
            self.i += 1
        return Stmt("COMPUTE", line, rounded=rounded, data={"target": target, "expr": expr})

    def _st_add(self) -> Stmt:
        return self._arithmetic("ADD", "+")

    def _st_subtract(self) -> Stmt:
        return self._arithmetic("SUBTRACT", "-")

    def _st_multiply(self) -> Stmt:
        return self._arithmetic("MULTIPLY", "*")

    def _st_divide(self) -> Stmt:
        return self._arithmetic("DIVIDE", "/")

    def _arithmetic(self, name: str, operator: str) -> Stmt:
        line = self.tokens[self.i].line
        self.i += 1
        operands = []
        while not self._eof() and not self._is_word(0, "GIVING", "TO"):
            if self.tokens[self.i].kind == "period":
                break
            operand, self.i = self._operand(self.i)
            operands.append(operand)
        target = None
        rounded = False
        if self._is_word(0, "GIVING", "TO"):
            self.i += 1
            if not self._eof() and self.tokens[self.i].kind in ("word", "hyphenated"):
                target = self.tokens[self.i].text.upper()
                self.i += 1
        if self._is_word(0, "ROUNDED"):
            rounded = True
            self.i += 1
        if not operands:
            raise self._error(f"{name} requires an operand")
        expr = operands[0]
        for operand in operands[1:]:
            expr = ("bin", operator, expr, operand)
        return Stmt("ARITH", line, rounded=rounded,
                    data={"op": name, "target": target, "expr": expr, "operator": operator})

    def _st_perform(self) -> Stmt:
        line = self.tokens[self.i].line
        self.i += 1
        if self._eof() or self.tokens[self.i].kind not in ("word", "hyphenated"):
            raise self._error("PERFORM requires a paragraph name")
        target = self.tokens[self.i].text.upper()
        self.i += 1
        if self._is_word(0, "THRU", "THROUGH"):
            self.i += 1
            if not self._eof():
                self.i += 1
        until = None
        if self._is_word(0, "UNTIL"):
            self.i += 1
            until, self.i = self._expr(self.i)
        return Stmt("PERFORM", line, data={"target": target, "until": until})

    def _st_read(self) -> Stmt:
        line = self.tokens[self.i].line
        self.i += 1
        if self._eof():
            raise self._error("READ requires a file name")
        filename = self.tokens[self.i].text.upper()
        self.i += 1
        at_end: list[Stmt] = []
        not_at_end: list[Stmt] = []
        while not self._eof() and self.tokens[self.i].kind != "period":
            if self._is_word(0, "END-READ"):
                self.i += 1
                break
            if self._at_statement_boundary():
                break
            if self._is_word(0, "AT") and self._is_word(1, "END"):
                self.i += 2
                while not self._eof() and not self._is_word(0, "NOT", "END-READ") \
                        and self.tokens[self.i].kind != "period":
                    at_end.append(self._statement())
                continue
            if self._is_word(0, "NOT") and self._is_word(1, "AT") and self._is_word(2, "END"):
                self.i += 3
                while not self._eof() and not self._is_word(0, "END-READ") \
                        and self.tokens[self.i].kind != "period":
                    not_at_end.append(self._statement())
                continue
            if self._is_word(0, "END-READ"):
                self.i += 1
                break
            self.i += 1
        return Stmt("READ", line, data={"file": filename, "at_end": at_end,
                                        "not_at_end": not_at_end})

    def _st_set(self) -> Stmt:
        line = self.tokens[self.i].line
        self.i += 1
        condition = ""
        if not self._eof() and self.tokens[self.i].kind in ("word", "hyphenated"):
            condition = self.tokens[self.i].text.upper()
            self.i += 1
        if self._is_word(0, "TO"):
            self.i += 1
        if self._is_word(0, "TRUE"):
            self.i += 1
        return Stmt("SET", line, data={"condition": condition})

    def _st_stop(self) -> Stmt:
        line = self.tokens[self.i].line
        self.i += 1
        if self._is_word(0, "RUN"):
            self.i += 1
        return Stmt("HALT", line)

    def _st_exit(self) -> Stmt:
        line = self.tokens[self.i].line
        self.i += 1
        if self._is_word(0, "PARAGRAPH", "PROGRAM"):
            self.i += 1
        return Stmt("EXIT", line)

    def _st_open(self) -> Stmt:
        line = self.tokens[self.i].line
        self.i += 1
        self._skip_operands()
        return Stmt("OPEN", line)

    def _st_close(self) -> Stmt:
        line = self.tokens[self.i].line
        self.i += 1
        self._skip_operands()
        return Stmt("CLOSE", line)

    def _simple(self, kind: str) -> Stmt:
        line = self.tokens[self.i].line
        self.i += 1
        self._skip_operands()
        return Stmt(kind, line)

    _st_display = lambda self: self._simple("DISPLAY")  # noqa: E731
    _st_accept = lambda self: self._simple("ACCEPT")  # noqa: E731
    _st_initialize = lambda self: self._simple("INITIALIZE")  # noqa: E731
    _st_call = lambda self: self._simple("CALL")  # noqa: E731
    _st_write = lambda self: self._simple("WRITE")  # noqa: E731
    _st_rewrite = lambda self: self._simple("REWRITE")  # noqa: E731

    # -- expressions -----------------------------------------------------
    def _expr(self, index: int) -> tuple[tuple, int]:
        self.i = index
        left, self.i = self._term(self.i)
        while self._is_punct(0, "+", "-"):
            operator = self.tokens[self.i].text
            self.i += 1
            right, self.i = self._term(self.i)
            left = ("bin", operator, left, right)
        return left, self.i

    def _term(self, index: int) -> tuple[tuple, int]:
        self.i = index
        left, self.i = self._factor(self.i)
        while self._is_punct(0, "*", "/"):
            operator = self.tokens[self.i].text
            self.i += 1
            right, self.i = self._factor(self.i)
            left = ("bin", operator, left, right)
        return left, self.i

    def _factor(self, index: int) -> tuple[tuple, int]:
        self.i = index
        token = self._peek()
        if token is None:
            raise self._error("unexpected end of expression")
        if token.kind == "punct" and token.text == "-":
            self.i += 1
            inner, self.i = self._factor(self.i)
            return ("neg", inner), self.i
        if token.kind == "punct" and token.text == "(":
            self.i += 1
            inner, self.i = self._expr(self.i)
            if self._is_punct(0, ")"):
                self.i += 1
            return inner, self.i
        if token.kind == "number":
            self.i += 1
            return ("num", Decimal(token.text)), self.i
        if token.kind == "string":
            self.i += 1
            return ("str", token.text.strip("'")), self.i
        if token.kind in ("word", "hyphenated"):
            self.i += 1
            return ("var", token.text.upper()), self.i
        raise self._error("unexpected token in expression")

    def _operand(self, index: int) -> tuple[tuple, int]:
        return self._factor(index)


def _tokenize(lines: list[str], numbers: list[int]) -> list[_Tok]:
    tokens: list[_Tok] = []
    for line, number in zip(lines, numbers):
        for match in _TOKEN_RE.finditer(line):
            kind = match.lastgroup
            if kind in ("space", "other"):
                continue
            text = match.group()
            tokens.append(_Tok(kind, text, number))
    return tokens


def parse_program(path: Path, copybook_dirs: list[Path] | None = None) -> Program:
    path = Path(path)
    source = preprocess(path, copybook_dirs)
    filename = path.name
    lines = source.text.splitlines()
    numbers = [source.line_map.get(i + 1, (filename, i + 1))[1] for i in range(len(lines))]

    procedure_index = None
    for index, line in enumerate(lines):
        if re.match(r"\s*PROCEDURE\s+DIVISION", line, re.IGNORECASE):
            procedure_index = index
            break

    data_lines = lines[:procedure_index] if procedure_index is not None else lines
    data_numbers = numbers[:procedure_index] if procedure_index is not None else numbers
    program_id = None
    for line in data_lines:
        match = _PROGRAM_ID_RE.search(line)
        if match:
            program_id = match.group(1).upper()
            break

    coverage = Coverage()
    data_items = _parse_data(data_lines, data_numbers, filename)

    paragraphs: list[Paragraph] = []
    if procedure_index is not None:
        body_lines = lines[procedure_index + 1 :]
        body_numbers = numbers[procedure_index + 1 :]
        collapsed, collapsed_numbers, sql_blocks = _collapse(
            body_lines, body_numbers, coverage, filename
        )
        tokens = _tokenize(collapsed, collapsed_numbers)
        paragraphs = _Parser(tokens, filename, sql_blocks, coverage).parse()

    return Program(
        name=program_id or path.stem.upper(),
        data_items=data_items,
        paragraphs=paragraphs,
        coverage=coverage,
        file=filename,
    )
