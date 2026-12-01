"""COMP-3 decimal safety gates.

Packed decimal is where a modernization project quietly loses money: a field is
retyped as ``double``, a rounded receiver becomes banker's rounding, or a
division drops its MathContext. Each of those is a check here, and a failure
refuses the translation instead of producing plausible-looking Java.
"""

from __future__ import annotations

import re
from decimal import Decimal

from xray.cobol.ast_nodes import Program
from xray.data.pic import PicType, pack, unpack
from xray.ir.model import IrProgram
from xray.mcp.models import Comp3Check, Comp3Field

COMP3_USAGES = {"COMP-3", "COMPUTATIONAL-3", "PACKED-DECIMAL"}

_BINARY_FLOAT = re.compile(r"\b(double|float|Double|Float)\b")
_HALF_EVEN = re.compile(r"\bHALF_EVEN\b")
_DIVIDE = re.compile(r"\.divide\s*\(")


def _camel(name: str) -> str:
    parts = re.split(r"[-_]", name.strip().upper())
    if parts and parts[0] == "WS":
        parts = parts[1:]
    if not parts:
        return name.lower()
    head = parts[0].lower()
    return head + "".join(part.capitalize() for part in parts[1:])


def _pascal(name: str) -> str:
    camel = _camel(name)
    return camel[0].upper() + camel[1:] if camel else name


def _call_text(source: str, open_paren: int) -> str:
    depth = 0
    for index in range(open_paren, min(len(source), open_paren + 400)):
        char = source[index]
        if char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
            if depth == 0:
                return source[open_paren : index + 1]
    return source[open_paren : open_paren + 400]


def collect_fields(ast: Program, program: IrProgram) -> list[Comp3Field]:
    fields: list[Comp3Field] = []
    for item in ast.data_items:
        usage = (item.usage or "").upper()
        if usage not in COMP3_USAGES or item.level == 88:
            continue
        pic = program.globals[item.name].pic if item.name in program.globals else None
        fields.append(
            Comp3Field(
                name=item.name,
                pic=item.pic or "",
                digits=pic.digits if pic else None,
                scale=pic.scale if pic else None,
                signed=pic.signed if pic else None,
                usage=usage,
                byte_length=pic.byte_length if pic else None,
            )
        )
    return fields


def _roundtrip_failure(field: Comp3Field, pic: PicType) -> str | None:
    quantum = Decimal(1).scaleb(-pic.scale)
    maximum = (Decimal(10) ** (pic.digits - pic.scale)) - quantum
    for value in (Decimal(0), quantum, -quantum, maximum, -maximum):
        try:
            if unpack(pack(value, pic), pic) != value:
                return f"{field.name}: {value} does not round-trip through {pic.byte_length} bytes"
        except (ValueError, OverflowError, ArithmeticError) as exc:
            return f"{field.name}: codec refused {value}: {exc}"
    return None


def audit_fields(ast: Program, program: IrProgram) -> tuple[list[Comp3Field], list[Comp3Check]]:
    fields = collect_fields(ast, program)
    unparsed: list[str] = []
    too_wide: list[str] = []
    bad_scale: list[str] = []
    roundtrip: list[str] = []

    for field in fields:
        if field.digits is None or field.scale is None:
            unparsed.append(field.name)
            continue
        if field.digits < 1 or field.digits > 18:
            too_wide.append(f"{field.name} ({field.digits} digits)")
            continue
        if field.scale > field.digits:
            bad_scale.append(f"{field.name} (scale {field.scale} > digits {field.digits})")
            continue
        pic = program.globals[field.name].pic
        failure = _roundtrip_failure(field, pic) if pic else "missing PIC"
        if failure:
            roundtrip.append(failure)

    checks = [
        Comp3Check(
            id="COMP3_PIC_UNPARSED",
            status="fail" if unparsed else "pass",
            detail=(
                f"{len(unparsed)} packed field(s) have an unusable PICTURE: {', '.join(unparsed)}"
                if unparsed
                else f"all {len(fields)} packed field(s) carry a parsed PICTURE"
            ),
        ),
        Comp3Check(
            id="COMP3_DIGIT_LIMIT",
            status="fail" if too_wide else "pass",
            detail=(
                "packed fields exceed the 18-digit COBOL limit: " + ", ".join(too_wide)
                if too_wide
                else "every packed field is within the 18-digit limit"
            ),
        ),
        Comp3Check(
            id="COMP3_SCALE",
            status="fail" if bad_scale else "pass",
            detail=(
                "packed scale exceeds precision: " + ", ".join(bad_scale)
                if bad_scale
                else "every packed scale fits its precision"
            ),
        ),
        Comp3Check(
            id="COMP3_ROUNDTRIP",
            status="fail" if roundtrip else "pass",
            detail=(
                "packed codec is not exact: " + "; ".join(roundtrip)
                if roundtrip
                else "zero, +/- one quantum and +/- maximum survive pack/unpack exactly"
            ),
        ),
    ]
    return fields, checks


def audit_java_source(source: str, expected_targets: list[str] | None = None) -> list[Comp3Check]:
    binary = sorted(set(_BINARY_FLOAT.findall(source)))
    half_even = len(_HALF_EVEN.findall(source))

    offenders: list[str] = []
    for match in _DIVIDE.finditer(source):
        call = _call_text(source, match.end() - 1)
        if "MathContext" in call or "RoundingMode" in call:
            continue
        if re.search(r",\s*\d+\s*,", call):
            continue
        offenders.append(call[:80])

    checks = [
        Comp3Check(
            id="JAVA_NO_BINARY_FLOAT",
            status="fail" if binary else "pass",
            detail=(
                "binary floating point on a money path: " + ", ".join(binary)
                if binary
                else "no double/float primitives or wrappers in emitted Java"
            ),
        ),
        Comp3Check(
            id="JAVA_ROUNDING_MODE",
            status="fail" if half_even else "pass",
            detail=(
                f"HALF_EVEN (banker's rounding) appears {half_even} time(s)"
                if half_even
                else "no HALF_EVEN rounding; COBOL truncation maps to RoundingMode.DOWN"
            ),
        ),
        Comp3Check(
            id="JAVA_DIVIDE_CONTEXT",
            status="fail" if offenders else "pass",
            detail=(
                "division without an explicit context: " + "; ".join(offenders)
                if offenders
                else "every BigDecimal.divide carries MathContext or scale+rounding"
            ),
        ),
    ]

    if expected_targets:
        missing = [
            target
            for target in expected_targets
            if f"compute{_pascal(target)}" not in source
        ]
        checks.append(
            Comp3Check(
                id="JAVA_TARGET_COVERAGE",
                status="fail" if missing else "pass",
                detail=(
                    "rule targets without a generated method: " + ", ".join(missing)
                    if missing
                    else f"all {len(expected_targets)} rule targets have a generated method"
                ),
            )
        )
    return checks
