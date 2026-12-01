#!/usr/bin/env python3
"""Deterministic compliance checks for cobol-financial-precision.

Each check maps to one rule id in SKILL.md. The checks read Java source rather
than executing it: the appliance has no JDK, so this gate covers the properties
that can be proven statically (types, scales, modes, byte arithmetic, ordering)
and never claims a compile or a runtime result.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path

BINARY_FLOAT = re.compile(r"\b(double|float|Double|Float)\b")
FORBIDDEN_PARSE = re.compile(
    r"Double\.parseDouble|Float\.parseFloat|BigDecimal\.valueOf"
    r"|\.doubleValue\s*\(|\.floatValue\s*\("
)


def strip_comments(source: str) -> str:
    """Remove comments so prose like 'no double' cannot satisfy a check."""
    without_blocks = re.sub(
        r"/\*.*?\*/",
        lambda match: "\n" * match.group(0).count("\n"),
        source,
        flags=re.S,
    )
    return re.sub(r"//[^\n]*", "", without_blocks)


def check(check_id: str, name: str, passed: bool, evidence: str) -> dict:
    return {"id": check_id, "name": name, "passed": bool(passed), "evidence": evidence}


def evaluate(java_path: Path, entry: dict, snippet_path: Path | None = None) -> list[dict]:
    source = Path(java_path).read_text(encoding="utf-8")
    code = strip_comments(source)
    checks: list[dict] = []

    klass = entry["java_class"]
    class_ok = re.search(
        rf"\bpublic\s+(?:final\s+)?class\s+{re.escape(klass)}\b", code
    )
    checks.append(
        check(
            "FP-CLASS-00",
            "Class matches the manifest",
            class_ok is not None,
            f"expected public class {klass}",
        )
    )

    binary = sorted(set(BINARY_FLOAT.findall(code)))
    bad_parse = sorted(set(FORBIDDEN_PARSE.findall(code)))
    checks.append(
        check(
            "FP-NOFLOAT-07",
            "No binary floating point or double-based parsing",
            not binary and not bad_parse,
            (
                "found " + ", ".join(binary + bad_parse)
                if binary or bad_parse
                else "no double/float tokens, no double-based construction"
            ),
        )
    )

    packed = entry.get("packed")
    if packed:
        constants = {
            match.group(1): int(match.group(2))
            for match in re.finditer(
                r"LEGACY_PACKED_(DIGITS|SCALE|BYTES)\s*=\s*(\d+)", code
            )
        }
        digits = constants.get("DIGITS")
        scale = constants.get("SCALE")
        size = constants.get("BYTES")
        arithmetic_ok = (
            digits == packed["digits"]
            and scale == packed["scale"]
            and size == packed["bytes"]
            and digits is not None
            and size == (digits + 2) // 2
        )
        checks.append(
            check(
                "FP-PACKED-01",
                "COMP-3 constants and byte arithmetic",
                arithmetic_ok,
                f"digits={digits} scale={scale} bytes={size}; expected "
                f"{packed['digits']}/{packed['scale']}/{packed['bytes']} and "
                f"bytes=(digits+2)//2",
            )
        )

    rounding = entry.get("rounding")
    if rounding and packed:
        scale = packed["scale"]
        scaled = re.search(
            rf"setScale\(\s*{scale}\s*,\s*RoundingMode\.[A-Z_]+\s*\)", code
        )
        checks.append(
            check(
                "FP-SCALE-02",
                "Receiver scale matches PICTURE",
                scaled is not None,
                f"expected setScale({scale}, RoundingMode.<explicit>)",
            )
        )

        exact = re.search(
            rf"setScale\(\s*{scale}\s*,\s*RoundingMode\.{rounding['mode']}\s*\)",
            code,
        )
        modes = set(re.findall(r"RoundingMode\.([A-Z_]+)", code))
        allowed = {rounding["mode"]}
        checks.append(
            check(
                "FP-ROUND-03",
                "Rounding mode matches receiver",
                exact is not None and modes <= allowed,
                f"expected only {sorted(allowed)}, found {sorted(modes)}",
            )
        )

    if entry.get("arithmetic") and packed:
        maximum = re.search(
            r'LEGACY_MAX\s*=\s*new\s+BigDecimal\("([^"]+)"\)', code
        )
        expected = Decimal(10) ** (packed["digits"] - packed["scale"])
        max_ok = False
        max_detail = "LEGACY_MAX missing"
        if maximum:
            try:
                max_ok = Decimal(maximum.group(1)) == expected
                max_detail = f"LEGACY_MAX={maximum.group(1)}, expected {expected}"
            except InvalidOperation:
                max_detail = f"LEGACY_MAX is not a decimal: {maximum.group(1)!r}"
        guard_ok = re.search(r"compareTo\s*\(\s*LEGACY_MAX\s*\)", code) and "throw new" in code
        checks.append(
            check(
                "FP-SIZE-04",
                "Size guard throws",
                bool(max_ok and guard_ok),
                max_detail + ("; throw present" if guard_ok else "; throw missing"),
            )
        )

    redefines = entry.get("redefines")
    if redefines:
        storage = re.search(r"private\s+final\s+byte\[\]\s+\w+", code)
        target = redefines["target"].lower() in source.lower()
        views = all(
            re.search(rf"\b{re.escape(view)}\s*\(", code)
            for view in redefines["views"]
        )
        charset = "IBM037" in code
        duplicate = re.search(
            r"private\s+(?!static)(?:final\s+)?BigDecimal\s+\w+\s*;", code
        )
        checks.append(
            check(
                "FP-REDEF-05",
                "REDEFINES uses one storage field",
                bool(storage and target and views and charset and not duplicate),
                f"storage={bool(storage)} target={target} views={views} "
                f"charset={charset} duplicate_state={bool(duplicate)}",
            )
        )

    ebcdic = entry.get("ebcdic_sort")
    if ebcdic:
        charset = ebcdic["charset"] in code
        unsigned = "compareUnsigned" in code
        forbidden = re.search(
            r"String::compareTo|compareToIgnoreCase|Collator", code
        )
        cursor = -1
        ordered = True
        for literal in ebcdic["golden"]:
            found = source.find(f'"{literal}"', cursor + 1)
            if found < 0:
                ordered = False
                break
            cursor = found
        checks.append(
            check(
                "FP-EBCDIC-06",
                "EBCDIC ordering by cp037 bytes",
                bool(charset and unsigned and not forbidden and ordered),
                f"charset={charset} unsigned={unsigned} "
                f"unicode_compare={bool(forbidden)} golden_order={ordered}",
            )
        )

    goldens = entry.get("golden_values") or []
    if goldens:
        missing = [
            value for value in goldens if f'new BigDecimal("{value}")' not in code
        ]
        checks.append(
            check(
                "FP-GOLDEN-09",
                "Golden value present",
                not missing,
                "missing " + ", ".join(missing) if missing else "all golden values present",
            )
        )

    return checks


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--java", required=True)
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--entry", required=True)
    parser.add_argument("--snippet", default=None)
    args = parser.parse_args(argv)

    manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
    entries = {item["id"]: item for item in manifest["snippets"]}
    if args.entry not in entries:
        print(f"unknown entry {args.entry!r}", file=sys.stderr)
        return 2
    checks = evaluate(
        Path(args.java),
        entries[args.entry],
        Path(args.snippet) if args.snippet else None,
    )
    payload = {
        "skill": "cobol-financial-precision",
        "eval_id": args.entry,
        "passed": sum(1 for item in checks if item["passed"]),
        "total": len(checks),
        "checks": checks,
    }
    print(json.dumps(payload, indent=2))
    return 0 if payload["passed"] == payload["total"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
