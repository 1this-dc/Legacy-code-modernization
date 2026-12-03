"""JSON form of the IR, so a snapshot can be replayed without the sources.

``harness emit`` and ``generate`` must work from ``snapshot.json`` alone: an
appliance archives the snapshot and may delete the COBOL tree afterwards.
Paragraph and global order are stored as lists rather than objects because the
snapshot is written with ``sort_keys=True`` and COBOL fall-through depends on
source order.
"""

from __future__ import annotations

from decimal import Decimal

from xray.cobol.coverage import UnsupportedConstruct
from xray.data.pic import PicType
from xray.ir.model import IrInstr, IrProgram, IrVar


def _encode(value):
    if isinstance(value, IrInstr):
        return {"$instr": {"op": value.op, "line": value.line,
                           "args": {key: _encode(item) for key, item in value.args.items()}}}
    if isinstance(value, Decimal):
        return {"$decimal": str(value)}
    if isinstance(value, PicType):
        return {"$pic": {"digits": value.digits, "scale": value.scale,
                         "signed": value.signed, "usage": value.usage}}
    if isinstance(value, UnsupportedConstruct):
        return {"$unsupported": {"kind": value.kind, "detail": value.detail,
                                 "file": value.file, "line": value.line}}
    if isinstance(value, dict):
        return {key: _encode(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_encode(item) for item in value]
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    raise TypeError(f"cannot serialise IR value of type {type(value).__name__}: {value!r}")


def _decode(value):
    if isinstance(value, list):
        return [_decode(item) for item in value]
    if isinstance(value, dict):
        keys = set(value)
        if keys == {"$decimal"}:
            return Decimal(value["$decimal"])
        if keys == {"$pic"}:
            return PicType(**value["$pic"])
        if keys == {"$unsupported"}:
            return UnsupportedConstruct(**value["$unsupported"])
        if keys == {"$instr"}:
            body = value["$instr"]
            return IrInstr(body["op"], body["line"],
                           {key: _decode(item) for key, item in body["args"].items()})
        return {key: _decode(item) for key, item in value.items()}
    return value


def _dump_var(var: IrVar) -> dict:
    return {
        "name": var.name,
        "pic": _encode(var.pic),
        "level": var.level,
        "value": var.value,
        "parent": var.parent,
        "condition_value": var.condition_value,
    }


def _load_var(data: dict) -> IrVar:
    return IrVar(
        name=data["name"],
        pic=_decode(data["pic"]),
        level=data.get("level", 1),
        value=data.get("value"),
        parent=data.get("parent"),
        condition_value=data.get("condition_value"),
    )


def dump_program(program: IrProgram) -> dict:
    """Encode one lowered program; the result is JSON-serialisable."""
    return {
        "name": program.name,
        "file": program.file,
        "entry": program.entry,
        "globals": [_dump_var(var) for var in program.globals.values()],
        "paragraphs": [
            {"name": name, "instructions": [_encode(instr) for instr in block]}
            for name, block in program.paragraphs.items()
        ],
        "unsupported": [_encode(item) for item in program.unsupported],
    }


def load_program(data: dict) -> IrProgram:
    """Rebuild the dataclasses the emitter and interpreter expect."""
    return IrProgram(
        name=data["name"],
        globals={var["name"]: _load_var(var) for var in data.get("globals", [])},
        paragraphs={
            entry["name"]: [_decode(instr) for instr in entry.get("instructions", [])]
            for entry in data.get("paragraphs", [])
        },
        entry=data.get("entry", ""),
        file=data.get("file", ""),
        unsupported=[_decode(item) for item in data.get("unsupported", [])],
    )
