"""Tier-B oracle: run the same golden vectors through a real GnuCOBOL build.

For every vector in ``expected/parity_vectors.csv`` this script generates a
fixed-format COBOL driver, compiles it together with the corpus programs using
``cobc``, runs the binary and compares each displayed value with the hand
vector and with the Python interpreter. When a snapshot from ``scripts/e2e.py``
is available it also verifies that the emitted Spring Boot gate executed the
same number of vectors and passed every one.

``cobc`` is optional. Without it the script exits 0 and prints ``skipped`` so
that Windows checkouts and minimal Linux images are not blocked; the Linux CI
job installs ``gnucobol`` and runs it for real.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
from decimal import Decimal, InvalidOperation
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from xray.cobol.parser import parse_program  # noqa: E402
from xray.ir.interp import run  # noqa: E402
from xray.ir.lower import lower_program  # noqa: E402


def find_cobc() -> str | None:
    return os.environ.get("COBC") or shutil.which("cobc")


def _scale(pic: str) -> int:
    match = re.search(r"V(9+)", pic.upper())
    return len(match.group(1)) if match else 0


def _display_decimal(text: str, pic: str) -> Decimal:
    cleaned = text.strip().replace(",", "").replace(" ", "")
    if not cleaned:
        raise ValueError("empty numeric DISPLAY")
    try:
        if "." in cleaned:
            return Decimal(cleaned)
        sign = -1 if cleaned.startswith("-") else 1
        digits = cleaned.lstrip("+-")
        if not digits.isdigit():
            raise InvalidOperation(cleaned)
        return sign * Decimal(digits).scaleb(-_scale(pic))
    except InvalidOperation as exc:  # pragma: no cover - cobc output shape changed
        raise ValueError(f"cannot parse {text!r} as {pic}") from exc


def _using_fields(source: str) -> list[str]:
    text = " ".join(line.strip() for line in source.splitlines())
    match = re.search(r"PROCEDURE\s+DIVISION\s+USING\s+(.*?)\.",
                      text, re.IGNORECASE | re.DOTALL)
    if not match:
        raise ValueError("program has no PROCEDURE DIVISION USING clause")
    clause = re.split(r"\bRETURNING\b", match.group(1), flags=re.IGNORECASE)[0]
    return [name.upper() for name in re.split(r"[\s,]+", clause.strip()) if name]


def _pic(item) -> str:
    usage = f" {item.usage}" if item.usage else ""
    return f"PIC {item.pic}{usage}"


def _driver(program: str, using: list[str], metadata: dict, inputs: dict,
            outputs: dict) -> str:
    lines = [
        "       IDENTIFICATION DIVISION.",
        "       PROGRAM-ID. XRAYDRV.",
        "       DATA DIVISION.",
        "       WORKING-STORAGE SECTION.",
    ]
    for name in using:
        item = metadata.get(name)
        if item is None or item.pic is None:
            raise ValueError(f"{program}: no PIC metadata for USING item {name}")
        lines.append(f"       01  {name} {_pic(item)}.")
    lines += [
        "       PROCEDURE DIVISION.",
        "       MAIN-PARA.",
    ]
    for name in using:
        lines.append(f"           MOVE {inputs.get(name, '0')} TO {name}")
    call = f'CALL "{program}" USING ' + " ".join(using)
    lines += [
        "           " + line
        for line in textwrap.wrap(call, 60, break_on_hyphens=False,
                                  break_long_words=False)
    ]
    for name in outputs:
        lines.append(f'           DISPLAY "{name}=" {name}')
    lines.append("           STOP RUN.")
    return "\n".join(lines) + "\n"


def _compile(cobc: str, corpus: Path, driver: Path, output: Path) -> None:
    copybooks = corpus / "copybooks"
    sources = sorted((corpus / "cobol").glob("*.cbl"))
    command = [cobc, "-x", "-std=default", "-fstatic-call",
               "-I", str(copybooks), "-o", str(output),
               str(driver), *map(str, sources)]
    result = subprocess.run(command, capture_output=True, text=True, timeout=120)
    if result.returncode != 0:
        raise RuntimeError(
            "cobc failed:\n" + " ".join(command) + "\n" + result.stdout + result.stderr
        )


def _as_decimal(value) -> Decimal | None:
    """The interpreter keeps 88-level assignments as text; compare numerically."""
    if value is None:
        return None
    try:
        return Decimal(str(value))
    except InvalidOperation:
        return None


def _check_java(snapshot: Path, expected_counts: dict[str, int]) -> dict:
    junit_path = snapshot / "junit.json"
    if not junit_path.is_file():
        raise SystemExit(
            f"Java gate receipt not found at {junit_path}. Run "
            "scripts/e2e.py --engine maven first, or pass --skip-java."
        )
    gate = json.loads(junit_path.read_text(encoding="utf-8"))
    if gate.get("mode") != "maven":
        raise SystemExit(f"Tier-B requires the Maven Spring Boot gate, got {gate.get('mode')!r}")
    if not gate.get("ok"):
        raise SystemExit(f"Maven gate did not pass: {gate.get('detail')}")
    expected_total = sum(expected_counts.values())
    if gate.get("tests") != expected_total:
        raise SystemExit(f"Maven gate ran {gate.get('tests')} tests, expected {expected_total}")
    for program, count in expected_counts.items():
        vector = (gate.get("vector_counts") or {}).get(program, {})
        if vector.get("passed") != count:
            raise SystemExit(
                f"Maven gate {program}: passed {vector.get('passed')}, expected {count}"
            )
    return gate


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus", default="fixtures/corpus_commercial_loan")
    parser.add_argument("--snapshot", default="build/snap-commercial")
    parser.add_argument("--skip-java", action="store_true")
    parser.add_argument("--keep", action="store_true", help="keep generated drivers")
    args = parser.parse_args(argv)

    corpus = (ROOT / args.corpus).resolve()
    cobc = find_cobc()
    if cobc is None:
        print("tier-b: skipped (cobc not found; install gnucobol to run)")
        return 0

    vectors = list(csv.DictReader((corpus / "expected/parity_vectors.csv").open(
        encoding="utf-8", newline="")))
    parsed = {}
    for path in sorted((corpus / "cobol").glob("*.cbl")):
        program = parse_program(path, [corpus / "copybooks"])
        parsed[program.name] = (path, program)
    programs = {name: lower_program(program) for name, (_, program) in parsed.items()}
    metadata = {
        name: {item.name: item for item in program.data_items}
        for name, (_, program) in parsed.items()
    }
    using = {
        name: _using_fields(path.read_text(encoding="utf-8"))
        for name, (path, _) in parsed.items()
    }

    expected_counts: dict[str, int] = {}
    failures: list[str] = []
    work = Path(tempfile.mkdtemp(prefix="xray-tier-b-"))
    try:
        for index, row in enumerate(vectors, 1):
            program = row["program"].upper()
            inputs = {key.upper(): value for key, value in json.loads(row["java_inputs"]).items()}
            expected = {key.upper(): value for key, value in json.loads(row["expected"]).items()}
            expected_counts[program] = expected_counts.get(program, 0) + len(expected)

            case_dir = work / f"{index:02d}-{program}-{row['case_id']}"
            case_dir.mkdir()
            driver = case_dir / "XRAYDRV.cbl"
            driver.write_text(
                _driver(program, using[program], metadata[program], inputs, expected),
                encoding="utf-8",
            )
            binary = case_dir / ("xraydrv.exe" if os.name == "nt" else "xraydrv")
            _compile(cobc, corpus, driver, binary)
            executed = subprocess.run([str(binary)], capture_output=True, text=True, timeout=60)
            if executed.returncode != 0:
                failures.append(f"{program} {row['case_id']}: cobc binary exited "
                                f"{executed.returncode}: {executed.stderr.strip()}")
                continue
            displayed: dict[str, str] = {}
            for line in executed.stdout.splitlines():
                if "=" not in line:
                    continue
                name, value = line.split("=", 1)
                displayed[name.strip().upper()] = value.strip()

            actual = run(programs[program],
                         inputs={k: Decimal(v) for k, v in inputs.items()},
                         programs=programs).fields
            for field, want in expected.items():
                if field not in displayed:
                    failures.append(f"{program} {row['case_id']}: cobc did not display {field}")
                    continue
                item = metadata[program][field]
                got = _display_decimal(displayed[field], item.pic or "")
                reference = Decimal(want)
                if got != reference:
                    failures.append(f"{program} {row['case_id']} {field}: cobc {got} != reference {reference}")
                python = _as_decimal(actual.get(field))
                if python != reference:
                    failures.append(
                        f"{program} {row['case_id']} {field}: python {actual.get(field)} != reference {reference}"
                    )
    finally:
        if not args.keep:
            shutil.rmtree(work, ignore_errors=True)
        else:
            print(f"tier-b: drivers kept in {work}")

    if failures:
        for failure in failures:
            print(f"tier-b: FAIL {failure}", file=sys.stderr)
        return 1

    gate = None
    if not args.skip_java:
        gate = _check_java(ROOT / args.snapshot, expected_counts)

    version = subprocess.run([cobc, "--version"], capture_output=True, text=True,
                             timeout=30).stdout.splitlines()
    print(f"tier-b: ok cobc={version[0] if version else 'unknown'} "
          f"cases={len(vectors)} fields={sum(expected_counts.values())} "
          f"python=ok java={'ok' if gate else 'skipped'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
