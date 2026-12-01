"""Ingest mainframe transaction logs: CSV extracts and fixed-width EBCDIC.

A transaction log is evidence, so parsing is strict. A record whose length is
off by one byte, whose packed sign nibble is invalid, or whose amount cannot be
read as a decimal is rejected with the record index; it is never zero-filled
into a passing test.
"""

from __future__ import annotations

import csv
import hashlib
import io
import re
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation

from xray.data.pic import PicType, decode_field, unpack
from xray.mcp.errors import XrayToolError

_ID_COLUMN = "TXN-ID"
_PROGRAM_COLUMN = "PROGRAM"
_RESERVED = {_ID_COLUMN, _PROGRAM_COLUMN}
_WHITESPACE = re.compile(r"\s+")


@dataclass(frozen=True)
class FieldSpec:
    name: str
    start: int
    length: int
    kind: str = "text"
    scale: int = 0
    signed: bool = False


@dataclass
class TxnRecord:
    txn_id: str
    program: str
    fields: dict[str, Decimal | str] = field(default_factory=dict)


@dataclass
class ParsedLog:
    records: list[TxnRecord]
    columns: list[str]
    encoding: str
    fmt: str
    sha256: str


def normalise(name: str) -> str:
    return _WHITESPACE.sub("-", name.strip().upper().replace("_", "-"))


def _number(value: str) -> Decimal:
    text = value.strip().replace(",", "")
    if not text:
        raise InvalidOperation("empty numeric cell")
    return Decimal(text)


def parse_csv(data: bytes, required: set[str]) -> ParsedLog:
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise XrayToolError(
            "TXNLOG_ENCODING",
            "CSV transaction log is not UTF-8",
            hint="Re-export the extract as UTF-8, or send a fixed-width log with encoding=cp037.",
        ) from exc

    reader = csv.reader(io.StringIO(text))
    rows = [row for row in reader if any(cell.strip() for cell in row)]
    if not rows:
        raise XrayToolError("TXNLOG_EMPTY", "transaction log contains no header row")

    header = [normalise(cell) for cell in rows[0]]
    if len(set(header)) != len(header):
        raise XrayToolError(
            "TXNLOG_BAD_HEADER",
            f"transaction log has duplicate columns: {header}",
        )
    missing = sorted(required - set(header))
    if missing:
        raise XrayToolError(
            "TXNLOG_COLUMN_MISSING",
            f"transaction log is missing required column(s): {', '.join(missing)}",
            hint=f"Available columns: {', '.join(sorted(header))}",
            details={"missing": missing},
        )

    records: list[TxnRecord] = []
    for offset, row in enumerate(rows[1:], start=2):
        cells = {header[index]: value for index, value in enumerate(row) if index < len(header)}
        txn_id = (cells.get(_ID_COLUMN) or f"REC-{offset - 1:04d}").strip()
        program = (cells.get(_PROGRAM_COLUMN) or "").strip().upper()
        fields: dict[str, Decimal | str] = {}
        for name, raw in cells.items():
            if name in _RESERVED:
                continue
            try:
                fields[name] = _number(raw)
            except InvalidOperation:
                if name in required:
                    raise XrayToolError(
                        "TXNLOG_BAD_VALUE",
                        f"record {offset} ({txn_id}) has non-numeric {name}={raw!r}",
                        hint="Money fields must be plain decimals such as 1234.56.",
                    )
                fields[name] = raw.strip()
        missing_values = sorted(name for name in required if name not in fields)
        if missing_values:
            raise XrayToolError(
                "TXNLOG_BAD_VALUE",
                f"record {offset} ({txn_id}) has no value for {', '.join(missing_values)}",
            )
        records.append(TxnRecord(txn_id=txn_id, program=program, fields=fields))

    if not records:
        raise XrayToolError("TXNLOG_EMPTY", "transaction log contains a header but no records")
    return ParsedLog(
        records=records,
        columns=sorted(header),
        encoding="utf-8",
        fmt="csv",
        sha256=hashlib.sha256(data).hexdigest(),
    )


def _validate_layout(layout: list[FieldSpec]) -> int:
    if not layout:
        raise XrayToolError(
            "TXNLOG_BAD_LAYOUT", "fixed-width log requires a layout", hint="Pass layout=[...]."
        )
    names: set[str] = set()
    ordered = sorted(layout, key=lambda spec: spec.start)
    end = 0
    for spec in ordered:
        if not spec.name or spec.name in names:
            raise XrayToolError(
                "TXNLOG_BAD_LAYOUT", f"layout field name is empty or duplicated: {spec.name!r}"
            )
        names.add(spec.name)
        if spec.start < end:
            raise XrayToolError(
                "TXNLOG_BAD_LAYOUT",
                f"layout field {spec.name} starts at {spec.start}, overlapping the previous field",
            )
        if spec.kind not in {"text", "zoned", "comp3"}:
            raise XrayToolError(
                "TXNLOG_BAD_LAYOUT",
                f"layout field {spec.name} has unknown kind {spec.kind!r}",
                hint="Use text, zoned or comp3.",
            )
        if spec.scale < 0 or spec.scale > 18:
            raise XrayToolError(
                "TXNLOG_BAD_LAYOUT", f"layout field {spec.name} has invalid scale {spec.scale}"
            )
        if spec.kind in {"zoned", "comp3"} and spec.scale > spec.length * 2:
            raise XrayToolError(
                "TXNLOG_BAD_LAYOUT",
                f"layout field {spec.name} scale {spec.scale} cannot fit {spec.length} bytes",
            )
        end = spec.start + spec.length
    return end


def parse_fixed(
    data: bytes,
    layout: list[FieldSpec],
    required: set[str],
    encoding: str = "cp037",
) -> ParsedLog:
    record_length = _validate_layout(layout)
    names = {spec.name for spec in layout}
    missing = sorted(required - names)
    if missing:
        raise XrayToolError(
            "TXNLOG_COLUMN_MISSING",
            f"layout is missing required field(s): {', '.join(missing)}",
            hint=f"Layout fields: {', '.join(sorted(names))}",
            details={"missing": missing},
        )

    # Fixed-width records are byte blocks and 0x0A is a legal packed-digit byte,
    # so newline splitting is only used when every line is exactly one record.
    # Otherwise a COMP-3 value ending in 0x0A would shorten a valid record.
    raw_records: list[bytes] | None = None
    if len(data) % record_length:
        lines = data.splitlines()
        if lines and all(len(line) == record_length for line in lines):
            raw_records = lines
    if raw_records is None:
        if len(data) % record_length:
            raise XrayToolError(
                "TXNLOG_TRUNCATED",
                f"fixed-width log is {len(data)} bytes, not a multiple of {record_length}",
                hint="Every record must be exactly the layout length.",
            )
        raw_records = [
            data[index : index + record_length]
            for index in range(0, len(data), record_length)
        ]

    records: list[TxnRecord] = []
    for index, raw in enumerate(raw_records, start=1):
        if len(raw) != record_length:
            raise XrayToolError(
                "TXNLOG_TRUNCATED",
                f"record {index} is {len(raw)} bytes; layout requires {record_length}",
            )
        fields: dict[str, Decimal | str] = {}
        for spec in layout:
            chunk = raw[spec.start : spec.start + spec.length]
            if spec.kind == "text":
                try:
                    fields[spec.name] = chunk.decode(encoding).strip()
                except UnicodeDecodeError as exc:
                    raise XrayToolError(
                        "TXNLOG_ENCODING",
                        f"record {index} field {spec.name} cannot be decoded as {encoding}",
                    ) from exc
            elif spec.kind == "comp3":
                pic = PicType(
                    digits=spec.length * 2 - 1,
                    scale=spec.scale,
                    signed=True,
                    usage="COMP-3",
                )
                try:
                    fields[spec.name] = unpack(chunk, pic)
                except ValueError as exc:
                    raise XrayToolError(
                        "TXNLOG_BAD_PACKED",
                        f"record {index} field {spec.name} is not valid COMP-3: {exc}",
                    ) from exc
            else:
                pic = PicType(
                    digits=spec.length,
                    scale=spec.scale,
                    signed=spec.signed,
                    usage="DISPLAY",
                )
                try:
                    fields[spec.name] = decode_field(chunk, pic)
                except ValueError as exc:
                    raise XrayToolError(
                        "TXNLOG_BAD_ZONED",
                        f"record {index} field {spec.name} is not valid zoned decimal: {exc}",
                    ) from exc

        txn_id = str(fields.get(_ID_COLUMN) or f"REC-{index:04d}")
        program = str(fields.get(_PROGRAM_COLUMN) or "").upper()
        records.append(TxnRecord(txn_id=txn_id, program=program, fields=fields))

    if not records:
        raise XrayToolError("TXNLOG_EMPTY", "fixed-width transaction log contains no records")
    return ParsedLog(
        records=records,
        columns=sorted(names),
        encoding=encoding,
        fmt="fixed",
        sha256=hashlib.sha256(data).hexdigest(),
    )
